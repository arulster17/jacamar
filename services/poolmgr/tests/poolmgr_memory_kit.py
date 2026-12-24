"""A `PoolManager` with nothing outside the process: Redis, the `serving_pods` rows, the
provider and the pods' SSH are all in memory, so these tests run without Postgres or Redis
and can make one of them fail on its own.

    env = MemoryServing(tmp_path, monkeypatch, [model])
    pod = env.ready_pod(model)
    await env.step(advance=5)      # one real `reconcile_once()`, then its tasks

The manager is the real one but for `start()` (not called: it needs Postgres) and
`_db_call`, which answers the few store and spend queries a tick makes.
"""

from __future__ import annotations

import asyncio
import dataclasses
import datetime as dt
import re
import uuid
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest
from poolmgr_fakes import FakeClock, deployment, make_bundle, make_ssh_identity, serving_config
from redis.exceptions import ConnectionError as RedisConnectionError

from loom_bench.providers.runpod_ssh import ExecResult
from loom_platform.pool import pool_key
from loom_poolmgr import health, spend, store
from loom_poolmgr.leases import MemoryLeaseRecords
from loom_poolmgr.manager import PoolManager, _Pod, push_admin
from loom_poolmgr.pki import Pki
from loom_poolmgr.provider import Deployment, Endpoints, PodInfo, pod_name


class MemoryRedis:
    """The Redis calls the manager's tick makes. `failing` names commands that raise a
    ConnectionError ("*": all of them); one in `failing_once` raises on its next call only.
    A list command in `answer_lost` is carried out once, and then raises: the
    connection dropped before the answer."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        self.failing: set[str] = set()
        self.failing_once: set[str] = set()
        self.answer_lost: set[str] = set()

    def _check(self, command: str) -> None:
        if command in self.failing or "*" in self.failing or command in self.failing_once:
            self.failing_once.discard(command)
            raise RedisConnectionError(f"injected: {command} failed")

    def _answer(self, command: str) -> None:
        if command in self.answer_lost:
            self.answer_lost.discard(command)
            raise RedisConnectionError(f"injected: the answer to {command} was lost")

    def _list(self, key: str) -> list[bytes]:
        items: list[bytes] = self.data.setdefault(key, [])
        return items

    async def rpush(self, key: str, value: str) -> int:
        self._check("rpush")
        self._list(key).append(value.encode())
        return len(self._list(key))

    async def lpush(self, key: str, value: bytes) -> int:
        self._check("lpush")
        self._list(key).insert(0, value)
        return len(self._list(key))

    async def lpop(self, key: str) -> bytes | None:
        self._check("lpop")
        items = self._list(key)
        item = items.pop(0) if items else None
        self._answer("lpop")
        return item

    async def lindex(self, key: str, index: int) -> bytes | None:
        self._check("lindex")
        items = self._list(key)
        self._answer("lindex")
        return items[index] if index < len(items) else None

    async def lrem(self, key: str, count: int, value: bytes) -> int:
        self._check("lrem")
        assert count == 1, count
        items = self._list(key)
        removed = int(value in items)
        if removed:
            items.remove(value)
        self._answer("lrem")
        return removed

    async def exists(self, key: str) -> int:
        self._check("exists")
        return int(key in self.data)

    async def delete(self, key: str) -> int:
        self._check("delete")
        return int(self.data.pop(key, None) is not None)

    async def set(self, key: str, value: Any, ex: int | None = None) -> None:
        self._check("set")
        self.data[key] = value

    async def mget(self, keys: list[str]) -> list[Any]:
        self._check("mget")
        return [self.data.get(k) for k in keys]

    def pipeline(self, transaction: bool = True) -> _Pipeline:
        return _Pipeline(self)


class _Pipeline:
    """`set_pool`'s transaction."""

    def __init__(self, redis: MemoryRedis) -> None:
        self.redis = redis
        self.writes: list[tuple[str, dict[str, Any] | None]] = []

    async def __aenter__(self) -> _Pipeline:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    def hdel(self, key: str, name: str) -> None:
        self.writes.append((key, None))

    def hset(self, key: str, mapping: dict[str, Any]) -> None:
        self.writes.append((key, dict(mapping)))

    async def execute(self) -> None:
        self.redis._check("execute")
        for key, mapping in self.writes:
            if mapping is None:
                self.redis.data.get(key, {}).pop("reason", None)
            else:
                self.redis.data.setdefault(key, {}).update(mapping)


class MemoryProvider:
    """Pods in a dict; counts the listings and terminates asked for."""

    def __init__(self) -> None:
        self.pods: dict[str, PodInfo] = {}
        self.listings = 0
        self.creates: list[str] = []
        self.terminates: list[str] = []

    async def create(self, model: Deployment, name: str, env: dict[str, str]) -> PodInfo:
        self.creates.append(name)
        raise AssertionError(f"unexpected create of {name}")

    async def list(self) -> list[PodInfo]:
        self.listings += 1
        return [*self.pods.values()]

    async def get(self, pod_id: str) -> PodInfo | None:
        return self.pods.get(pod_id)

    async def terminate(self, pod_id: str) -> None:
        self.terminates.append(pod_id)
        self.pods.pop(pod_id, None)

    def endpoints(self, pod: PodInfo) -> Endpoints | None:
        return ENDPOINTS


ENDPOINTS = Endpoints(ip="127.0.0.1", proxy_port=8443, ssh_port=22)


class LeaseExec:
    """SSH to the pods: every serve_lease works, and its lease epoch is kept."""

    def __init__(self) -> None:
        self.leases: list[int] = []

    async def run(self, target: Any, script: str, *, timeout_s: float) -> ExecResult:
        m = re.search(r"LEASE_EPOCH='?(\d+)", script)
        assert m is not None, "only serve_lease is expected here"
        self.leases.append(int(m.group(1)))
        return ExecResult(0, f"loom-lease {m.group(1)}\n", "")


class MemoryManager(PoolManager):
    """`_db_call` on rows in memory. `updates_fail`: Postgres refuses that many row UPDATEs
    (the manager keeps those in memory); `broken_pod`: every UPDATE of that pod's row raises
    an error that is not Postgres's."""

    updates_fail = 0
    broken_pod: str | None = None

    async def _db_call(self, fn: Any, *args: Any, **kw: Any) -> Any:
        if fn is store.update:
            if self.updates_fail > 0:
                self.updates_fail -= 1
                raise psycopg.OperationalError("injected: the connection was dropped")
            (row_id,) = args
            if self.broken_pod is not None and self._pods[row_id].pod_id == self.broken_pod:
                raise KeyError(row_id)  # as `store.update` does for a missing row
            return dataclasses.replace(self._pods[row_id].row, **kw)
        if fn is store.by_pod_id:
            return None
        if fn is spend.month_to_date_micros:
            return 0
        raise AssertionError(f"unexpected database call {fn}")


class MemoryServing:
    def __init__(
        self,
        root: Path,
        monkeypatch: pytest.MonkeyPatch,
        models: Mapping[str, Mapping[str, Any]] | Iterable[str],
        **sections: Any,
    ) -> None:
        self.clock = FakeClock(1_800_000_000.0)
        self.redis = MemoryRedis()
        self.provider = MemoryProvider()
        self.ssh = LeaseExec()
        self.running = 0.0  # `vllm:num_requests_running` of every pod
        self.tokens = 0.0
        config = serving_config(models, **sections)
        self.manager = MemoryManager(
            config,
            deployments={m: deployment(config, m) for m in config.models},
            provider=self.provider,
            pod_exec=self.ssh,
            redis=self.redis,  # type: ignore[arg-type]
            database_url="postgresql://unused",
            leases=MemoryLeaseRecords(),
            pki=Pki.generate(root / "pki"),
            ssh=make_ssh_identity(root / "ssh"),
            bundle=make_bundle(),
            http=httpx.AsyncClient(
                transport=httpx.MockTransport(lambda _: httpx.Response(500)), trust_env=False
            ),
            clock=self.clock,
            sleep=self.clock.sleep,
        )
        self.manager._db = object()  # type: ignore[assignment]  # "started"; never used

        async def proxy_health(*_: Any, **__: Any) -> bool:
            return True

        async def engine_metrics(*_: Any, **__: Any) -> health.EngineMetrics:
            self.tokens += self.running  # requests in flight make progress
            return health.EngineMetrics(self.running, 0.0, self.tokens)

        monkeypatch.setattr(health, "proxy_health", proxy_health)
        monkeypatch.setattr(health, "engine_metrics", engine_metrics)

    def ready_pod(self, model: str, pod_id: str = "pod1", *, state: Any = "ready") -> _Pod:
        """A pod in `state` that the provider lists, with demand and a lease from now."""
        now = self.clock()
        row = store.PodRow(
            id=uuid.uuid4(),
            model_id=model,
            pod_name=pod_name(model, now),
            pod_id=pod_id,
            state=state,
            created_at=dt.datetime.fromtimestamp(now, dt.UTC),
        )
        ttl = self.manager.config.lifecycle.lease_ttl_s
        pod = _Pod(
            row,
            endpoints=ENDPOINTS,
            token="t",
            routable=state == "ready",
            last_lease=now,
            lease_until=now + ttl,
        )
        self.manager._pods[row.id] = pod
        self.manager._last_demand[model] = now
        self.provider.pods[pod_id] = PodInfo(
            pod_id, row.pod_name, "RUNNING", env={"LOOM_MANAGED": "true"}
        )
        return pod

    async def admin(self, command: Mapping[str, str]) -> None:
        await push_admin(self.redis, command)  # type: ignore[arg-type]

    def queued(self) -> list[bytes]:
        return list(self.redis._list(self.manager.admin_queue))

    def pool_state(self, model: str) -> str:
        """The published pool state."""
        return str(self.redis.data[pool_key(model)]["state"])

    async def step(self, *, advance: float = 0.0) -> None:
        """Advance the clock, run one tick, and let the tasks it started end."""
        self.clock.advance(advance)
        await self.manager.reconcile_once()
        await asyncio.wait_for(self.manager.wait_idle(), 30)
