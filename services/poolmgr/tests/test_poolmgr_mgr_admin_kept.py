"""An admin command stays queued until it has been applied and its rows are written: a failed
Redis call, a manager that dies, or a restart with a row not yet written does not lose a
`stop` or a `drain` (audit finding F3). In memory: no Postgres, no Redis.

A row UPDATE that Postgres refuses does not stop a command by itself (the manager drains
from memory: test_poolmgr_mgr_db_readonly.py). `broken_pod` stands for an error that is not
Postgres's, such as a row that is missing."""

from __future__ import annotations

import asyncio
import contextlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from poolmgr_fakes import bring_up, serving_config, tick, unique_model_id
from poolmgr_faults import metrics_fail
from poolmgr_memory_kit import MemoryServing
from poolmgr_offline import Offline, offline_fixture  # noqa: F401

from loom_platform.pool import wake_key
from loom_poolmgr import manager as manager_module
from loom_poolmgr import store
from loom_poolmgr.manager import ADMIN_QUEUE

MODEL = "qwen3-8b"
STOP = {"op": "stop", "model": MODEL}


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MemoryServing:
    return MemoryServing(tmp_path, monkeypatch, [MODEL])


either = pytest.mark.parametrize(
    "command", [STOP, {"op": "drain", "pod_id": "pod1"}], ids=["stop", "drain"]
)


@either
async def test_a_lost_answer_from_the_queue_does_not_lose_the_command(
    env: MemoryServing, command: dict[str, str]
) -> None:
    """The connection drops after Redis has carried out the manager's call on the queue and
    before its answer: whichever call that is, the pod is drained and terminated."""
    pod = env.ready_pod(MODEL)
    env.running = 1
    await env.admin(command)
    env.redis.answer_lost = {"lpop", "lindex", "lrem"}
    for _ in range(3):
        with contextlib.suppress(Exception):  # `run()` logs a failed tick and goes on
            await env.step(advance=5)
    assert pod.state == "draining", f"the command was lost: {pod.state}, routable={pod.routable}"
    assert env.pool_state(MODEL) == "cold"
    assert env.queued() == []
    env.running = 0
    await env.step(advance=5)
    assert pod.state == "terminated" and pod.row.terminated_by == "admin"
    assert env.provider.terminates == ["pod1"]


@either
async def test_a_manager_that_dies_while_applying_leaves_the_command_queued(
    env: MemoryServing, monkeypatch: pytest.MonkeyPatch, command: dict[str, str]
) -> None:
    """Its process ends during the row UPDATE: the next manager finds the command."""
    env.ready_pod(MODEL)
    env.running = 1
    await env.admin(command)
    sent = asyncio.Event()

    async def never_answers(fn: Any, *_: Any, **__: Any) -> Any:
        assert fn is store.update
        sent.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(env.manager, "_db_call", never_answers)
    dying = asyncio.ensure_future(env.manager.reconcile_once())
    await asyncio.wait_for(sent.wait(), 30)
    dying.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await dying
    assert len(env.queued()) == 1


@pytest.mark.parametrize("op", ["stop", "drain"])
async def test_a_restart_before_the_row_is_written_does_not_lose_the_command(
    offline: Offline, op: str
) -> None:
    """Postgres goes away as the command is applied, so the manager drains from memory, then
    stops for its lost lock (`ManagerLocked`). The row still says `ready`: the next manager
    adopts the pod, and drains it."""
    env, db, model = offline.env, offline.db, unique_model_id()
    manager = await offline.start(serving_config([model]))
    pod = await bring_up(env, manager, model)
    assert pod.engine is not None
    metrics_fail(pod.engine)  # requests in flight unknown: the drain waits
    command = {"op": op, "model": model} if op == "stop" else {"op": op, "pod_id": pod.pod_id}
    await env.admin(command)
    db.refuse_writes = True
    await tick(manager, env.clock)
    assert db.refused > 0 and db.row(pod.pod_id).state == "ready"
    assert not (await env.pool(model)).routable  # drained from memory at once
    await manager.stop()

    db.refuse_writes = False
    restarted = await offline.start(manager.config)
    for _ in range(2):
        await tick(restarted, env.clock, advance=1)
    assert db.row(pod.pod_id).state == "draining", "the command was lost"
    assert not (await env.pool(model)).routable
    assert await env.redis.lindex(env.admin_queue, 0) is None


@either
async def test_a_command_waiting_for_its_row_is_not_applied_again(
    env: MemoryServing, command: dict[str, str]
) -> None:
    """A wake asked for after the `stop` is kept, the drain keeps its start, and the command
    leaves the queue once the row is written."""
    pod = env.ready_pod(MODEL)
    env.running = 1
    await env.admin(command)
    env.manager.updates_fail = 1_000
    await env.step(advance=5)
    started = pod.drain_started
    assert pod.state == "draining" and started == env.clock()
    env.redis.data[wake_key(MODEL)] = b"1"
    await env.step(advance=5)
    assert len(env.queued()) == 1, "removed before its row was written"
    env.manager.updates_fail = 0
    await env.step(advance=5)  # writes the row
    await env.step(advance=5)
    assert env.queued() == [] and not pod.unsaved
    assert wake_key(MODEL) in env.redis.data
    assert pod.state == "draining" and pod.drain_started == started

    # Sent again, it is a new command.
    env.manager._pods.clear()
    again = env.ready_pod(MODEL)
    await env.admin(command)
    await env.step(advance=5)
    assert again.state == "draining" and env.queued() == []


@pytest.mark.parametrize("later", [STOP, {"op": "drain", "pod_id": "pod2"}], ids=["stop", "drain"])
async def test_a_command_waiting_for_its_row_does_not_hold_back_the_next_one(
    env: MemoryServing, later: dict[str, str]
) -> None:
    """Two pods of one model, Postgres refusing writes: pod1's drain has taken effect and
    waits only for its row, so a command for pod2 is applied at once."""
    first, second = env.ready_pod(MODEL), env.ready_pod(MODEL, "pod2")
    env.running = 1
    env.manager.updates_fail = 1_000
    await env.admin({"op": "drain", "pod_id": "pod1"})
    await env.step(advance=5)
    assert first.state == "draining" and second.state == "ready"
    await env.admin(later)
    await env.step(advance=5)
    assert second.state == "draining", "it waited for the first command's row"
    assert len(env.queued()) == 2
    env.manager.updates_fail = 0
    for _ in range(2):
        await env.step(advance=5)
    assert env.queued() == [] and not first.unsaved and not second.unsaved


async def test_an_equal_command_behind_a_waiting_one_is_applied_itself(
    env: MemoryServing, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second `stop`, sent for a pod that came up after the first one was applied. The
    first one's row is written while the queue is read, between the two: the second is not
    taken for the first, and drains the new pod. A guard on the queue's bookkeeping."""
    first = env.ready_pod(MODEL)
    env.running = 1
    env.manager.updates_fail = 1_000
    await env.admin(STOP)
    await env.step(advance=5)
    second = env.ready_pod(MODEL, "pod2")
    await env.admin(STOP)
    lindex = env.redis.lindex

    async def written_before_the_second_read(key: str, index: int) -> bytes | None:
        if index == 1 and first.unsaved:
            env.manager.updates_fail = 0
            await env.manager._save(first)
        return await lindex(key, index)

    monkeypatch.setattr(env.redis, "lindex", written_before_the_second_read)
    for _ in range(3):
        await env.step(advance=5)
    assert first.state == second.state == "draining", "the second stop was lost"
    assert env.queued() == []


async def test_a_retried_stop_leaves_the_pods_it_already_drained(env: MemoryServing) -> None:
    """Two pods: the first is drained from memory (its UPDATE refused), the second fails. The
    retry drains the second; the first goes on with its own drain and ends once."""
    first, second = env.ready_pod(MODEL), env.ready_pod(MODEL, "pod2")
    env.running = 1
    await env.admin(STOP)
    env.manager.updates_fail = 1
    env.manager.broken_pod = "pod2"
    with contextlib.suppress(Exception):
        await env.step(advance=5)
    started = first.drain_started
    assert first.state == "draining" and second.state == "ready"
    env.manager.broken_pod = None
    await env.step(advance=5)
    assert second.state == "draining", "the command was lost"
    assert first.drain_started == started
    env.running = 0
    for _ in range(2):
        await env.step(advance=5)
    assert first.row.terminated_by == second.row.terminated_by == "admin"
    assert sorted(env.provider.terminates) == ["pod1", "pod2"]
    assert env.queued() == []


async def test_the_rest_of_the_tick_runs_while_a_command_cannot_be_applied(
    env: MemoryServing,
) -> None:
    """A command retried on every tick must not stop the ticks' other work: the listing
    still runs and a failed pod is terminated."""
    env.ready_pod(MODEL)
    env.running = 1
    failed = env.ready_pod(MODEL, "pod2", state="failed")
    await env.admin(STOP)
    env.redis.failing = {"delete"}
    await env.step(advance=5)
    assert env.provider.listings == 1
    assert failed.state == "terminated"
    assert len(env.queued()) == 1


async def test_a_stop_whose_redis_call_fails_is_kept(env: MemoryServing) -> None:
    """`stop` deletes the wake key first: that call failing keeps the command too."""
    pod = env.ready_pod(MODEL)
    env.running = 1
    await env.admin(STOP)
    env.redis.failing = {"delete"}
    await env.step(advance=5)
    assert pod.state == "ready" and len(env.queued()) == 1
    env.redis.failing = set()
    await env.step(advance=5)
    assert pod.state == "draining" and env.queued() == []


async def test_commands_behind_a_failed_one_keep_their_order(env: MemoryServing) -> None:
    pod = env.ready_pod(MODEL)
    env.running = 1
    env.manager._holds[MODEL] = "crash_loop"
    await env.admin(STOP)
    await env.admin({"op": "reset", "model": MODEL})
    env.redis.failing_once = {"delete"}
    await env.step(advance=5)
    assert env.manager._holds == {MODEL: "crash_loop"}, "the reset ran before the stop"
    await env.step(advance=5)
    assert pod.state == "draining" and env.manager._holds == {} and env.queued() == []


@pytest.mark.parametrize("op", ["stop", "drain"])
async def test_a_command_that_keeps_failing_does_not_block_another_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, op: str
) -> None:
    """One model's `stop` or `drain` fails on every tick: the other model's, queued behind
    it, is applied at once. What waits for the failed one is only its own model's."""
    other = "llama-3.3-70b"
    env = MemoryServing(tmp_path, monkeypatch, [MODEL, other])
    stuck, pod = env.ready_pod(MODEL), env.ready_pod(other, "pod2")
    env.running = 1
    env.manager.broken_pod = "pod1"
    env.manager._holds[MODEL] = "crash_loop"
    for model, pod_id in ((MODEL, "pod1"), (other, "pod2")):
        await env.admin(
            {"op": op, "model": model} if op == "stop" else {"op": op, "pod_id": pod_id}
        )
    await env.admin({"op": "reset", "model": MODEL})
    await env.step(advance=5)
    assert stuck.state == "ready"
    assert pod.state == "draining", "the other model's command waited"
    assert len(env.queued()) == 2 and env.manager._holds == {MODEL: "crash_loop"}

    env.manager.broken_pod = None
    await env.step(advance=5)
    assert stuck.state == "draining" and env.manager._holds == {} and env.queued() == []


async def test_a_failed_removal_behind_a_kept_command_is_finished_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A command applied behind a kept one, whose removal failed, is not applied again."""
    other = "llama-3.3-70b"
    env = MemoryServing(tmp_path, monkeypatch, [MODEL, other])
    env.ready_pod(MODEL)
    env.running = 1
    env.manager.broken_pod = "pod1"
    env.manager._holds[other] = "crash_loop"
    await env.admin(STOP)
    await env.admin({"op": "reset", "model": other})
    env.redis.failing = {"lrem"}
    await env.step(advance=5)
    assert env.manager._holds == {} and len(env.queued()) == 2
    env.manager._holds[other] = "spend_cap"
    env.redis.failing = set()
    await env.step(advance=5)
    assert env.manager._holds == {other: "spend_cap"} and len(env.queued()) == 1


async def test_malformed_and_unknown_commands_are_dropped(env: MemoryServing) -> None:
    """A guard (it held before F3's fix too): such a command must not be kept."""
    for raw in ("not json", "[1]", "{}", '"stop"', '{"op": "nope"}', '{"op": ["stop"]}'):
        await env.redis.rpush(ADMIN_QUEUE, raw)
    pod = env.ready_pod(MODEL)
    env.running = 1
    await env.admin(STOP)
    await env.step(advance=5)
    assert env.queued() == [] and pod.state == "draining"


# More nested than CPython's C recursion limit (10,000 in 3.12); stopped there in under 1 ms.
NESTED = "[" * 20_000


@pytest.mark.parametrize(
    "raw", [NESTED, '{"op": "stop", "model": ' + NESTED, "boom"], ids=["nested", "field", "any"]
)
async def test_an_entry_that_cannot_be_read_is_dropped(
    env: MemoryServing,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raw: str,
) -> None:
    """Whatever reading it raises (`boom`: an error json.loads has no name for): it leaves the
    queue on the first tick, the command behind it is applied and the rest of the tick runs.
    Kept, it would stop every tick for good."""

    def loads(value: Any) -> Any:
        if value == b"boom":
            raise RuntimeError("injected: json.loads failed")
        return json.loads(value)

    fake_json = SimpleNamespace(loads=loads, dumps=json.dumps)
    monkeypatch.setattr(manager_module, "json", fake_json)
    with pytest.raises(RuntimeError):  # RecursionError is one: no ValueError, KeyError, TypeError
        loads(raw.encode())
    pod = env.ready_pod(MODEL)
    failed = env.ready_pod(MODEL, "pod2", state="failed")
    env.running = 1
    await env.redis.rpush(ADMIN_QUEUE, raw)
    await env.admin(STOP)
    raised: list[str] = []
    for tick_no in range(2):
        try:
            await env.step(advance=env.manager.config.lifecycle.lease_renew_every_s)
        except Exception as e:
            raised.append(type(e).__name__)
        if tick_no == 0:
            first = (len(env.queued()), pod.state)
    seen = {
        "raised": raised,
        "queued, pod after the first tick": first,
        "listings": env.provider.listings,
        "leases renewed": len(env.ssh.leases) > 0,
        "failed pod": failed.state,
    }
    assert seen == {
        "raised": [],
        "queued, pod after the first tick": (0, "draining"),
        "listings": 2,
        "leases renewed": True,
        "failed pod": "terminated",
    }
    assert caplog.text.count("malformed admin command") == 1


async def test_any_error_of_the_admin_step_leaves_the_rest_of_the_tick(
    env: MemoryServing, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Not only a RedisError: reading the queue itself fails with something else."""

    async def broken(*_: Any) -> None:
        raise RuntimeError("injected: a bug")

    monkeypatch.setattr(env.redis, "lindex", broken)
    failed = env.ready_pod(MODEL, "pod2", state="failed")
    await env.step(advance=5)
    assert env.provider.listings == 1 and failed.state == "terminated"
    assert "injected: a bug" in caplog.text


async def test_an_applied_command_is_not_applied_again_when_its_removal_fails(
    env: MemoryServing,
) -> None:
    """Redis answers reads but refuses the removal, on two ticks: the `reset` ran once, so
    a hold set after it stays. Then the removal works and a new `reset` is applied. A guard
    on F3's fix: a queue that is popped has no removal to fail."""
    reset = {"op": "reset", "model": MODEL}
    env.manager._holds[MODEL] = "crash_loop"
    await env.admin(reset)
    env.redis.failing = {"lrem"}
    for _ in range(2):
        with contextlib.suppress(Exception):
            await env.step(advance=5)
        env.manager._holds.setdefault(MODEL, "spend_cap")
    assert env.manager._holds == {MODEL: "spend_cap"}
    env.redis.failing = set()
    env.manager._holds[MODEL] = "crash_loop"
    await env.step(advance=5)
    assert env.manager._holds == {MODEL: "crash_loop"} and env.queued() == []
    await env.admin(reset)
    await env.step(advance=5)
    assert env.manager._holds == {} and env.queued() == []
