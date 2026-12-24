"""A `PoolManager` on the fakes of `poolmgr_fakes`, with neither Postgres nor Redis.

`OfflineDb` holds the `serving_pods` rows in memory and answers the manager's `_db_call`;
with `refuse_writes` every UPDATE raises what a read-only Postgres raises, while reads go
on. A string holding a NUL is refused as psycopg refuses it. `OfflineRedis` has the few
commands the manager sends. `Offline.start` does what `PoolManager.start()` does after it
has its lock and connections (it runs the adoption).

Fixture: `offline` (import `offline_fixture` into the test module).
"""

from __future__ import annotations

import datetime as dt
import sys
import uuid
from collections.abc import AsyncIterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest
from poolmgr_fakes import FakePod, FakeServing

from loom_bench.providers.runpod_ssh import ExecResult
from loom_poolmgr import spend, store
from loom_poolmgr.manager import HEALTH_TIMEOUT_S, PoolManager
from loom_poolmgr.store import PodRow


class OfflineRedis:
    """Only what the manager and `loom_platform.pool` use."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}

    async def get(self, key: str) -> Any:
        return self.data.get(key)

    async def mget(self, keys: list[str]) -> list[Any]:
        return [self.data.get(k) for k in keys]

    async def set(self, key: str, value: Any, **_: Any) -> bool:
        self.data[key] = value
        return True

    async def exists(self, key: str) -> int:
        return int(key in self.data)

    async def delete(self, key: str) -> int:
        return int(self.data.pop(key, None) is not None)

    async def rpush(self, key: str, value: Any) -> int:
        self.data.setdefault(key, []).append(value)
        return len(self.data[key])

    async def lpop(self, key: str) -> Any:
        items = self.data.get(key)
        return items.pop(0) if items else None

    async def lindex(self, key: str, index: int) -> Any:
        items = self.data.get(key, [])
        return items[index] if index < len(items) else None

    async def lrem(self, key: str, count: int, value: Any) -> int:
        assert count == 1, count
        items = self.data.get(key, [])
        if value not in items:
            return 0
        items.remove(value)
        return 1

    async def hgetall(self, key: str) -> dict[str, Any]:
        return dict(self.data.get(key, {}))

    def pipeline(self, transaction: bool = True) -> OfflineRedis:
        return self

    async def __aenter__(self) -> OfflineRedis:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def hdel(self, key: str, name: str) -> None:
        self.data.get(key, {}).pop(name, None)

    def hset(self, key: str, mapping: dict[str, Any]) -> None:
        self.data.setdefault(key, {}).update(mapping)

    async def execute(self) -> None:
        return None


class OfflineDb:
    """`serving_pods` in memory, behind `PoolManager._db_call`."""

    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, PodRow] = {}
        self.refuse_writes = False
        self.refused = 0  # UPDATEs refused

    async def call(self, fn: Any, *args: Any, **kw: Any) -> Any:
        if fn is store.update:
            (row_id,) = args
            assert kw, "an UPDATE of nothing"
            if self.refuse_writes:
                self.refused += 1
                raise psycopg.errors.ReadOnlySqlTransaction(
                    "cannot execute UPDATE in a read-only transaction"
                )
            if any(isinstance(v, str) and "\0" in v for v in kw.values()):
                raise psycopg.DataError("PostgreSQL text fields cannot contain NUL (0x00) bytes")
            self.rows[row_id] = replace(self.rows[row_id], **kw)
            return self.rows[row_id]
        if fn is store.insert_creating:
            live = [r for r in self.rows.values() if r.live and r.model_id == kw["model_id"]]
            if len(live) >= kw["max_replicas"]:
                return None
            row = PodRow(
                id=uuid.uuid4(),
                model_id=kw["model_id"],
                pod_name=kw["pod_name"],
                pod_id=None,
                state="creating",
                created_at=kw["created_at"],
            )
            self.rows[row.id] = row
            return row
        if fn is store.live_rows:
            return [r for r in self.rows.values() if r.live]
        if fn is store.by_pod_id:
            return next((r for r in self.rows.values() if r.pod_id == args[0]), None)
        if fn is store.rows_since:
            since: dt.datetime = args[0]
            return [r for r in self.rows.values() if r.created_at >= since or r.live]
        if fn is spend.month_to_date_micros:
            return 0
        raise AssertionError(f"OfflineDb does not know {fn}")

    def row(self, pod_id: str) -> PodRow:
        """The stored row (what a restarted manager would read)."""
        (row,) = [r for r in self.rows.values() if r.pod_id == pod_id]
        return row


class Offline:
    def __init__(self, root: Path) -> None:
        self.db = OfflineDb()
        redis: Any = OfflineRedis()
        self.env = FakeServing(root, redis=redis, database_url="postgresql://unused.invalid/none")
        if sys.platform == "darwin":
            self._release_port_before_the_proxy_binds()

    def _release_port_before_the_proxy_binds(self) -> None:
        """macOS refuses the proxy's bind beside the fake's own reservation of the port
        (Linux allows it), so there the reservation ends just before the proxy starts."""
        original = self.env.pods._bootstrap

        async def bootstrap(pod: FakePod, script: str, files: dict[str, bytes]) -> ExecResult:
            if pod.proxy_sock is not None:
                pod.proxy_sock.close()
                pod.proxy_sock = None
            return await original(pod, script, files)

        self.env.pods._bootstrap = bootstrap  # type: ignore[method-assign]

    async def start(self, *args: Any, **kw: Any) -> PoolManager:
        """A started manager (`FakeServing.manager`'s arguments), its adoption done."""
        manager = self.env.manager(*args, **kw)
        manager._db_call = self.db.call  # type: ignore[method-assign]
        manager._db = object()  # type: ignore[assignment]  # "started"; never used
        manager._stopped = False
        manager.http = httpx.AsyncClient(
            verify=manager.pki.client_ssl_context(), timeout=HEALTH_TIMEOUT_S, trust_env=False
        )
        await manager._adopt_all()
        return manager


@pytest.fixture(name="offline")
async def offline_fixture(tmp_path: Path) -> AsyncIterator[Offline]:
    offline = Offline(tmp_path)
    try:
        yield offline
    finally:
        await offline.env.aclose()
    assert not offline.env.pods.protocol_errors, offline.env.pods.protocol_errors
