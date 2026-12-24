"""Postgres answers reads and refuses every UPDATE of `serving_pods` (a read-only state, a
lost grant), so the manager keeps its lock and its ticks. A pod that must end still ends
(its row is written once writes work again), and a lease whose last renewal could not be
recorded is not renewed again. A short refusal costs a healthy pod nothing.

Timings: lease_ttl_s 600, lease_renew_every_s 60, idle_stop_s 60, ticks of 20 s.
"""

from __future__ import annotations

import asyncio
from typing import Any

import psycopg
import pytest
from poolmgr_fakes import FakePod, bring_up, serving_config, tick, unique_model_id, wait_until
from poolmgr_faults import metrics_fail
from poolmgr_offline import Offline, offline_fixture  # noqa: F401

from loom_platform.pool import wake_key
from loom_poolmgr import store
from loom_poolmgr.manager import PoolManager

TTL_S, RENEW_S, TICK_S = 600, 60, 20


async def ready_pod(offline: Offline, *, idle_stop_s: int = 0) -> tuple[PoolManager, FakePod]:
    """A ready pod with no wake key (idle_stop_s 0: never idle)."""
    env, model = offline.env, unique_model_id()
    config = serving_config(
        {model: {"idle_stop_s": idle_stop_s}},
        lifecycle={"lease_ttl_s": TTL_S, "lease_renew_every_s": RENEW_S, "drain_max_s": 300},
    )
    manager = await offline.start(config)
    pod = await bring_up(env, manager, model)
    await env.redis.delete(wake_key(model))
    return manager, pod


async def ticks(offline: Offline, manager: PoolManager, seconds: float) -> None:
    end = offline.env.clock() + seconds
    while offline.env.clock() < end:
        await tick(manager, offline.env.clock, advance=TICK_S)


async def routed(offline: Offline, pod: FakePod) -> bool:
    return pod.pod_id in [r.id for r in (await offline.env.pool(pod.model)).replicas]


@pytest.mark.parametrize("why", ["idle", "unhealthy", "admin"])
async def test_a_pod_that_must_end_is_terminated_while_writes_are_refused(
    offline: Offline, why: str
) -> None:
    env, db = offline.env, offline.db
    manager, pod = await ready_pod(offline, idle_stop_s=60 if why == "idle" else 0)
    db.refuse_writes = True
    if why == "unhealthy":
        assert pod.engine is not None
        pod.engine.set_healthy(False)
    elif why == "admin":
        await env.admin({"op": "drain", "pod_id": pod.pod_id})
    for _ in range(15):  # 300 s: every rule above is due well before
        try:
            await tick(manager, env.clock, advance=TICK_S)
        except Exception:  # `run()` logs a failed tick and goes on
            continue
    assert db.refused > 0
    assert not env.runpod.has(pod.pod_id), "never terminated"
    assert db.row(pod.pod_id).state == "ready"  # what a refused UPDATE left

    db.refuse_writes = False
    await ticks(offline, manager, 2 * TICK_S)
    row = db.row(pod.pod_id)
    assert row.state == "terminated"
    assert row.terminated_by == ("admin" if why == "admin" else "manager")
    assert row.failure == ("unhealthy" if why == "unhealthy" else None)
    assert pod.pod_id not in env.leases.records


async def test_an_unrecorded_renewal_is_not_followed_by_another(offline: Offline) -> None:
    """A pod in use: its lease runs down, and the manager ends the pod by its rule for
    renewals that fail (the lease ends within 2 periods), before the watchdog would."""
    env, db = offline.env, offline.db
    manager, pod = await ready_pod(offline)
    db.refuse_writes = True
    before = len(pod.leases)
    await ticks(offline, manager, 300)
    assert len(pod.leases) <= before + 1, "renewed again with the last renewal unrecorded"
    assert await routed(offline, pod)  # it still serves meanwhile
    lease_until = pod.lease_epoch
    assert lease_until is not None
    await ticks(offline, manager, lease_until - env.clock() - RENEW_S)
    assert not env.runpod.has(pod.pod_id)
    assert not await routed(offline, pod)

    db.refuse_writes = False
    await ticks(offline, manager, 2 * TICK_S)
    row = db.row(pod.pod_id)
    assert (row.state, row.failure) == ("terminated", "lease_renewal_failed")


async def test_a_refusal_of_one_tick_costs_a_healthy_pod_nothing(offline: Offline) -> None:
    env, db = offline.env, offline.db
    manager, pod = await ready_pod(offline)
    env.clock.advance(RENEW_S)  # a renewal is due on the tick whose writes are refused
    db.refuse_writes = True
    await tick(manager, env.clock)
    assert db.refused > 0
    db.refuse_writes = False
    before = len(pod.leases)
    await tick(manager, env.clock, advance=TICK_S)
    assert len(pod.leases) == before + 1
    assert pod.lease_epoch is not None
    lease_until = db.row(pod.pod_id).lease_until
    assert lease_until is not None and lease_until.timestamp() == pod.lease_epoch
    assert pod.pod_id in env.leases.records
    await ticks(offline, manager, 2 * TTL_S)  # longer than one lease
    assert env.runpod.has(pod.pod_id) and await routed(offline, pod)
    assert db.row(pod.pod_id).state == "ready"
    assert pod.lease_epoch - env.clock() >= TTL_S - RENEW_S - 1


async def test_a_restart_while_writes_are_refused_keeps_a_healthy_pod(offline: Offline) -> None:
    env, db = offline.env, offline.db
    manager, pod = await ready_pod(offline)
    await manager.stop()
    db.refuse_writes = True
    restarted = await offline.start(manager.config)
    await tick(restarted, env.clock, advance=TICK_S)
    assert db.refused > 0
    assert env.runpod.has(pod.pod_id) and await routed(offline, pod)
    db.refuse_writes = False
    await ticks(offline, restarted, 2 * TTL_S)
    assert env.runpod.has(pod.pod_id) and await routed(offline, pod)
    row = db.row(pod.pod_id)
    assert row.state == "ready" and row.lease_until is not None
    assert row.lease_until.timestamp() == pod.lease_epoch
    assert row.cert_not_after is not None and row.cert_not_after.timestamp() > env.clock()


async def test_a_waiting_drain_is_recorded_once_writes_work(offline: Offline) -> None:
    """Else a manager restarted during the drain would adopt the pod again."""
    env, db = offline.env, offline.db
    manager, pod = await ready_pod(offline)
    assert pod.engine is not None
    metrics_fail(pod.engine)  # the drain waits
    db.refuse_writes = True
    await env.admin({"op": "drain", "pod_id": pod.pod_id})
    await tick(manager, env.clock)
    assert not await routed(offline, pod)
    started = env.clock()
    db.refuse_writes = False
    await tick(manager, env.clock, advance=TICK_S)
    row = db.row(pod.pod_id)
    assert row.state == "draining" and row.drain_started_at is not None
    assert abs(row.drain_started_at.timestamp() - started) < 0.001
    assert env.runpod.has(pod.pod_id)


async def test_a_failure_is_recorded_while_runpod_refuses_the_terminate(offline: Offline) -> None:
    env, db = offline.env, offline.db
    manager, pod = await ready_pod(offline)
    assert pod.engine is not None
    pod.engine.set_healthy(False)
    db.refuse_writes = env.runpod.terminate_fails = True
    await ticks(offline, manager, 100)
    assert env.runpod.terminate_requests(pod.pod_id) > 0
    db.refuse_writes = False
    await tick(manager, env.clock, advance=TICK_S)
    row = db.row(pod.pod_id)
    assert (row.state, row.failure) == ("failed", "unhealthy")


async def test_a_late_lease_write_never_reopens_a_terminated_row(
    offline: Offline, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A lease UPDATE carrying an unrecorded `draining` is still on its way to Postgres
    when the pod's termination is written: the row must end `terminated`."""
    env, db = offline.env, offline.db
    manager, pod = await ready_pod(offline)
    (tracked,) = manager._pods.values()
    db.refuse_writes = True
    await manager._start_drain(tracked, env.clock(), by="manager")
    db.refuse_writes = False
    sent, go = asyncio.Event(), asyncio.Event()

    async def slow(fn: Any, *args: Any, **kw: Any) -> Any:
        if fn is store.update and "lease_until" in kw and not sent.is_set():
            sent.set()
            await go.wait()
        return await db.call(fn, *args, **kw)

    monkeypatch.setattr(manager, "_db_call", slow)
    renewal = asyncio.ensure_future(manager._renew_lease(tracked, env.clock()))
    await sent.wait()
    end = asyncio.ensure_future(manager._terminate(tracked, by="manager"))
    await wait_until(lambda: not env.runpod.has(pod.pod_id))
    go.set()
    await asyncio.gather(renewal, end)
    assert db.row(pod.pod_id).state == "terminated"


@pytest.mark.parametrize("writes", ["accepted", "refused_at_first"])
async def test_a_nul_in_the_engine_log_never_blocks_the_row(offline: Offline, writes: str) -> None:
    """A bootstrap failure carries the engine's log tail, and Postgres text holds no NUL: the
    row must still end, or it counts against max_replicas and the model gets no new pod."""
    env, db = offline.env, offline.db
    model = unique_model_id()
    manager = await offline.start(serving_config([model]))
    env.pods.behaviour.engine = "fail"
    env.pods.behaviour.engine_stderr = "a log\0tail\nloom-error the engine died\n"
    original = manager._fail

    async def fail(*args: Any, **kw: Any) -> None:
        db.refuse_writes = writes == "refused_at_first" and db.refused == 0
        await original(*args, **kw)

    manager._fail = fail  # type: ignore[method-assign]
    await env.wake(model)
    for _ in range(60):
        await tick(manager, env.clock, advance=5)
        if db.refused > 0:
            db.refuse_writes = False
        if any(not row.live for row in db.rows.values()):
            break
    assert (db.refused > 0) == (writes == "refused_at_first")
    first = min(db.rows.values(), key=lambda r: r.created_at)
    assert first.state == "terminated"
    assert first.failure is not None and first.failure.startswith("bootstrap: ")
    assert "log\ufffdtail" in first.failure


async def test_a_value_postgres_cannot_hold_is_not_kept_for_later_writes(
    offline: Offline,
) -> None:
    manager, pod = await ready_pod(offline)
    (tracked,) = manager._pods.values()
    with pytest.raises(psycopg.DataError):
        await manager._update(tracked, defer=True, public_ip="10.0.0.1\0")
    assert not tracked.unsaved
    assert await manager._terminate(tracked, by="manager")
    assert offline.db.row(pod.pod_id).state == "terminated"


async def test_a_failed_terminated_write_never_reopens_a_row_another_call_ended(
    offline: Offline, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two terminations of one pod (a failed renewal's and the tick's retry). The first
    call's `terminated` UPDATE fails while the second call's waits for the row."""
    db = offline.db
    manager, pod = await ready_pod(offline)
    (tracked,) = manager._pods.values()
    calls, second = 0, asyncio.Event()
    original = manager._terminated

    async def terminated(*args: Any, **kw: Any) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            second.set()  # it runs on to the row lock before anything else runs
        await original(*args, **kw)

    failed = False

    async def fail_once(fn: Any, *args: Any, **kw: Any) -> Any:
        nonlocal failed
        if fn is store.update and kw.get("state") == "terminated" and not failed:
            failed = True
            await second.wait()
            raise psycopg.OperationalError("the connection was dropped")
        return await db.call(fn, *args, **kw)

    monkeypatch.setattr(manager, "_terminated", terminated)
    monkeypatch.setattr(manager, "_db_call", fail_once)
    ended = await asyncio.gather(
        manager._terminate(tracked, by="manager"), manager._terminate(tracked, by="manager")
    )
    assert failed
    assert db.row(pod.pod_id).state == "terminated"
    assert ended == [True, True]
    assert not manager._pods
