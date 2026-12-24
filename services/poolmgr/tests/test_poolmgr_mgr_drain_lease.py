"""A draining pod's lease (docs/phase1-m2-spec.md §5 "Leases and the watchdog"): renewed
while the drain waits for requests in flight, and no longer once the drain is over. So if
RunPod keeps refusing the manager's terminate, the lease runs out and the pod's own
watchdog ends the pod, and the lease record goes stale for the reaper.

Timings: lease_ttl_s 600, lease_renew_every_s 60, ticks of 20 s.
"""

from __future__ import annotations

import json

import pytest
from poolmgr_fakes import FakePod, FakeServing, bring_up, serving_config, tick, unique_model_id
from poolmgr_faults import metrics_fail
from poolmgr_offline import Offline, offline_fixture  # noqa: F401

from loom_platform.pool import wake_key
from loom_poolmgr import health
from loom_poolmgr.manager import PoolManager

TTL_S, RENEW_S, TICK_S = 600, 60, 20


async def draining_pod(offline: Offline, *, drain_max_s: int) -> tuple[PoolManager, FakePod]:
    """A ready pod whose drain the last tick started (`loom-poolmgr drain`)."""
    env, model = offline.env, unique_model_id()
    lifecycle = {
        "lease_ttl_s": TTL_S,
        "lease_renew_every_s": RENEW_S,
        "drain_max_s": drain_max_s,
    }
    manager = await offline.start(serving_config([model], lifecycle=lifecycle))
    pod = await bring_up(env, manager, model)
    await env.redis.delete(wake_key(model))
    await env.admin({"op": "drain", "pod_id": pod.pod_id})
    await tick(manager, env.clock)
    assert offline.db.row(pod.pod_id).state == "draining"
    return manager, pod


def record_written_at(env: FakeServing, pod: FakePod) -> str:
    written: str = json.loads(env.leases.records[pod.pod_id])["written_at"]
    return written


@pytest.mark.parametrize("over", ["nothing_in_flight", "drain_max_s_passed"])
async def test_no_renewal_after_the_drain_when_terminate_keeps_failing(
    offline: Offline, over: str
) -> None:
    env = offline.env
    drain_max_s = 600 if over == "nothing_in_flight" else 60
    manager, pod = await draining_pod(offline, drain_max_s=drain_max_s)
    drain_started = env.clock()
    if over == "drain_max_s_passed":
        assert pod.engine is not None
        metrics_fail(pod.engine)  # in flight unknown: the drain waits for drain_max_s
    env.runpod.terminate_fails = True
    while env.runpod.terminate_requests(pod.pod_id) == 0:
        await tick(manager, env.clock, advance=TICK_S)
        assert env.clock() <= drain_started + 100, "never terminated"
    lease_until, written_at = pod.lease_epoch, record_written_at(env, pod)
    assert lease_until is not None

    # Every terminate refused, for longer than one lease.
    tried = env.runpod.terminate_requests(pod.pod_id)
    end = env.clock() + TTL_S + 2 * RENEW_S
    while env.clock() < end:
        await tick(manager, env.clock, advance=TICK_S)
    assert env.runpod.terminate_requests(pod.pod_id) > tried, "the terminate is not retried"
    assert pod.lease_epoch == lease_until, "the lease was renewed after the drain was over"
    assert env.clock() > pod.lease_epoch  # the watchdog's rule: `now >= lease`
    assert record_written_at(env, pod) == written_at  # the reaper judges `written_at`

    env.runpod.terminate_fails = False
    await tick(manager, env.clock, advance=TICK_S)
    assert not env.runpod.has(pod.pod_id)
    assert offline.db.row(pod.pod_id).state == "terminated"


@pytest.mark.parametrize("why", ["in_flight", "metrics_unreadable"])
async def test_a_drain_still_waiting_keeps_its_lease(
    offline: Offline, monkeypatch: pytest.MonkeyPatch, why: str
) -> None:
    """A drain longer than one lease, with a request in flight (or unknown) all along."""
    env = offline.env
    manager, pod = await draining_pod(offline, drain_max_s=1200)
    if why == "in_flight":

        async def busy(*_: object, **__: object) -> health.EngineMetrics:
            return health.EngineMetrics(1, 0, 0)

        monkeypatch.setattr(health, "engine_metrics", busy)
    else:
        assert pod.engine is not None
        metrics_fail(pod.engine)
    end = env.clock() + TTL_S + 2 * RENEW_S
    while env.clock() < end:
        await tick(manager, env.clock, advance=TICK_S)
        assert pod.lease_epoch is not None
        assert pod.lease_epoch - env.clock() >= TTL_S - RENEW_S - 1
    assert env.runpod.terminate_requests(pod.pod_id) == 0
