"""An admin command stays queued until it has been applied: one failed database write or
Redis call does not lose a `stop` or a `drain` (audit finding F3). In memory: no Postgres,
no Redis."""

from __future__ import annotations

import contextlib
from pathlib import Path

import pytest
from poolmgr_memory_kit import MemoryServing

from loom_poolmgr.manager import ADMIN_QUEUE

MODEL = "qwen3-8b"
STOP = {"op": "stop", "model": MODEL}


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MemoryServing:
    return MemoryServing(tmp_path, monkeypatch, [MODEL])


@pytest.mark.parametrize(
    "command", [STOP, {"op": "drain", "pod_id": "pod1"}], ids=["stop", "drain"]
)
async def test_a_failed_row_update_does_not_lose_the_command(
    env: MemoryServing, command: dict[str, str]
) -> None:
    """The model has traffic and the command's one row UPDATE fails: the next tick applies
    the command, and the pod is drained and terminated."""
    pod = env.ready_pod(MODEL)
    env.running = 1
    await env.admin(command)
    env.manager.updates_fail = 1
    with contextlib.suppress(Exception):  # `run()` logs a failed tick and goes on
        await env.step(advance=5)
    assert env.manager.updates_fail == 0, "the UPDATE was never tried"
    assert pod.state == "ready"

    await env.step(advance=5)
    assert pod.state == "draining", f"the command was lost: {pod.state}, routable={pod.routable}"
    assert env.pool_state(MODEL) == "cold"
    assert env.queued() == []
    env.running = 0
    await env.step(advance=5)
    assert pod.state == "terminated" and pod.row.terminated_by == "admin"
    assert env.provider.terminates == ["pod1"]


async def test_the_rest_of_the_tick_runs_while_a_command_cannot_be_applied(
    env: MemoryServing,
) -> None:
    """A command retried on every tick must not stop the ticks' other work: with every
    UPDATE failing for a while, the listing still runs and a failed pod is terminated."""
    env.ready_pod(MODEL)
    env.running = 1
    failed = env.ready_pod(MODEL, "pod2", state="failed")
    await env.admin(STOP)
    env.manager.updates_fail = 1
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
    env.manager.updates_fail = 1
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
    for raw in ("not json", "[1]", "{}", '"stop"', '{"op": "nope"}', '{"op": ["stop"]}'):
        await env.redis.rpush(ADMIN_QUEUE, raw)
    pod = env.ready_pod(MODEL)
    env.running = 1
    await env.admin(STOP)
    await env.step(advance=5)
    assert env.queued() == [] and pod.state == "draining"


async def test_an_applied_command_is_not_applied_again_when_its_removal_fails(
    env: MemoryServing,
) -> None:
    """Redis answers reads but refuses the removal, on two ticks: the `reset` ran once, so
    a hold set after it stays. Then the removal works and a new `reset` is applied."""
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
