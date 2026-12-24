"""A tick with Redis unreachable (Postgres, the provider and SSH fine) still lists pods,
checks them, renews leases, ends drains and retries terminates; demand is unknown, so it
creates nothing, and drains for idleness only once Redis has been unreadable for
`idle_stop_s` (audit finding F7). In memory: no Postgres,
no Redis."""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

import httpx
import pytest
from poolmgr_memory_kit import MemoryServing

from loom_platform.pool import wake_key
from loom_poolmgr import health

MODEL = "qwen3-8b"
IDLE_S = 60


def serving(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **model: Any) -> MemoryServing:
    """`MODEL`, idle after 60 s; leases of 600 s renewed every 60 s."""
    return MemoryServing(tmp_path, monkeypatch, {MODEL: {"idle_stop_s": IDLE_S, **model}})


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MemoryServing:
    return serving(tmp_path, monkeypatch)


async def ticks(env: MemoryServing, n: int, *, advance: float = 5) -> None:
    """`n` ticks as `run()` makes them: one that raises is logged, and the next runs."""
    for _ in range(n):
        with contextlib.suppress(Exception):
            await env.step(advance=advance)


# "*": Redis is down; "exists": only the wake key's read fails.
@pytest.mark.parametrize("failing", ["*", "exists"])
async def test_failed_and_draining_pods_are_terminated(env: MemoryServing, failing: str) -> None:
    """Only `*` shows F7. `exists` is a guard: with that read alone failing, a tick already
    listed and checked the pods before it raised."""
    failed = env.ready_pod(MODEL, "pod-failed", state="failed")
    draining = env.ready_pod(MODEL, "pod-draining", state="draining")
    draining.drain_started = env.clock()
    env.redis.failing = {failing}
    await ticks(env, 3)
    assert sorted(env.provider.terminates) == ["pod-draining", "pod-failed"]
    assert failed.state == draining.state == "terminated"
    assert env.provider.listings == 3


async def test_a_healthy_pod_keeps_its_lease(env: MemoryServing) -> None:
    """Down for longer than a lease: the pod's lease never comes near its end."""
    pod = env.ready_pod(MODEL)
    env.running = 1
    env.redis.failing = {"*"}
    ttl = env.manager.config.lifecycle.lease_ttl_s
    await ticks(env, 2 * ttl // 30, advance=30)
    assert env.ssh.leases, "no lease was renewed"
    assert env.ssh.leases[-1] - env.clock() >= ttl - 60
    assert pod.state == "ready" and pod.routable


@pytest.mark.parametrize("failing", ["*", "exists"])
async def test_an_idle_pod_is_not_drained_until_redis_answers(
    env: MemoryServing, failing: str
) -> None:
    """A guard: F7's fix must not drain on unknown demand (a tick that raised never did)."""
    pod = env.ready_pod(MODEL)
    await env.step(advance=IDLE_S - 5)
    env.redis.failing = {failing}
    await ticks(env, 3)  # idle by the clock on the last two
    assert pod.state == "ready" and env.provider.terminates == []

    env.redis.failing = set()
    await env.step(advance=5)
    assert pod.state == "draining"


@pytest.mark.parametrize("failing", ["*", "exists", "mget"])
async def test_a_long_outage_does_not_keep_an_idle_pod_billing(
    env: MemoryServing, failing: str
) -> None:
    """Unused, with Redis unreadable for `idle_stop_s`: drained, terminated, and no lease
    is renewed after that. Not one tick earlier."""
    pod = env.ready_pod(MODEL)
    await env.step(advance=IDLE_S - 5)
    env.redis.failing = {failing}
    await env.step(advance=5)  # the first failed read
    await ticks(env, IDLE_S // 5 - 1)
    assert pod.state == "ready"
    await env.step(advance=5)
    assert pod.state == "draining"
    await env.step(advance=5)
    assert pod.state == "terminated" and env.provider.terminates == ["pod1"]
    renewed = len(env.ssh.leases)
    await ticks(env, 30, advance=60)
    assert len(env.ssh.leases) == renewed


async def test_an_idle_pod_ends_with_postgres_refusing_writes_too(env: MemoryServing) -> None:
    """The drain, its end and the terminate go on from memory; no lease is renewed after the
    terminate, and the row is written once Postgres takes writes again."""
    pod = env.ready_pod(MODEL)
    env.redis.failing = {"*"}
    env.manager.updates_fail = 1_000
    await ticks(env, IDLE_S // 5 + 2)
    assert env.provider.pods == {}, "never terminated"
    renewed = len(env.ssh.leases)
    await ticks(env, 10, advance=60)
    assert len(env.ssh.leases) == renewed

    env.manager.updates_fail = 0
    await env.step(advance=5)
    assert pod.state == "terminated" and pod.row.terminated_by == "manager"
    assert not env.manager._pods


async def test_a_pod_in_use_is_kept_through_a_long_outage(env: MemoryServing) -> None:
    """Requests on the pod's own `/metrics` are demand without Redis: idle time runs from
    the last tick that saw one."""
    pod = env.ready_pod(MODEL)
    env.running = 1
    env.redis.failing = {"*"}
    await ticks(env, 60, advance=30)
    env.running = 0
    await ticks(env, 1, advance=IDLE_S - 5)
    assert pod.state == "ready"
    await env.step(advance=5)
    assert pod.state == "draining"


async def test_a_failed_metrics_read_is_not_a_request_in_flight(
    env: MemoryServing, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pins the current rule on purpose: with Redis unreadable and the pod's `/metrics`
    failing too (its health check passes), the pod is drained for idleness after
    `idle_stop_s` of failed Redis reads. The owner decided not to treat a failed `/metrics`
    as unknown here: such a pod would then bill with no end. The drain itself does wait for
    a good reading of 0, so with none it lasts `drain_max_s`."""
    reads = 0

    async def engine_metrics(*_: Any, **__: Any) -> health.EngineMetrics:
        nonlocal reads
        reads += 1
        raise httpx.ConnectError("injected: /metrics failed")

    monkeypatch.setattr(health, "engine_metrics", engine_metrics)
    pod = env.ready_pod(MODEL)
    env.redis.failing = {"*"}
    await env.step(advance=5)  # the first failed read of Redis
    await ticks(env, IDLE_S // 5 - 1)
    assert pod.state == "ready" and pod.routable
    assert reads == IDLE_S // 5, "/metrics was not read on every tick"
    await env.step(advance=5)
    assert pod.state == "draining" and pod.drain_by == "manager"

    drain_max_s = env.manager.config.lifecycle.drain_max_s
    reads = 0
    await ticks(env, drain_max_s // 5 - 1)
    assert reads > 0, "the drain never read /metrics"
    assert pod.state == "draining" and env.provider.terminates == []
    await env.step(advance=5)
    assert pod.state == "terminated" and env.provider.terminates == ["pod1"]


async def test_short_outages_do_not_add_up(env: MemoryServing) -> None:
    """A good read ends an outage: the next one is counted from its own first tick. A guard
    on F7's fix."""
    pod = env.ready_pod(MODEL)
    env.redis.failing = {"*"}
    await ticks(env, IDLE_S // 5 - 1)
    env.redis.failing = set()
    await env.step(advance=0)
    env.redis.failing = {"*"}
    await ticks(env, 3)
    assert pod.state == "ready"


@pytest.mark.parametrize("failing", ["*", "exists"])
@pytest.mark.parametrize("min_replicas", [0, 1])
async def test_nothing_is_created_while_the_wake_key_cannot_be_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failing: str, min_replicas: int
) -> None:
    """A wake key is set but cannot be read, or the model is always on: no pod is started
    (it could not be published, and the gateway serves nothing without Redis). Once Redis
    answers, the model is asked for as before."""
    env = serving(tmp_path, monkeypatch, min_replicas=min_replicas)
    tried: list[str] = []

    async def try_create(dep: Any, *_: Any) -> bool:
        tried.append(dep.model_id)
        return True

    monkeypatch.setattr(env.manager, "_try_create", try_create)
    env.redis.data[wake_key(MODEL)] = b"1"
    env.redis.failing = {failing}
    for _ in range(3):
        await env.step(advance=5)
    assert tried == []

    env.redis.failing = set()
    await env.step(advance=5)
    assert tried == [MODEL]
