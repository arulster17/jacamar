"""The arithmetic and the rules of `loom_gateway.upstream_warm` (contracts §9 "Spare
connections"): the setting, what a refill opens, the connection cap, the take, and that a
connection is counted once whoever opened it. The whole path: test_gateway_pod_spares.py."""

from __future__ import annotations

import asyncio
import ssl
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import httpcore
import pytest
from gateway_spares_kit import MODEL, pki, rig, spare_lines, stub_pod, until
from pydantic import ValidationError

from loom_gateway.metrics import GatewayMetrics
from loom_gateway.routing import ReloadingTransport, upstream_client
from loom_gateway.settings import GatewaySettings
from loom_gateway.upstream_net import LoopStream
from loom_gateway.upstream_timing import UpstreamTiming, connect_trace
from loom_gateway.upstream_warm import (
    SPARE_PAUSE_S,
    PodLoad,
    PodRef,
    SpareBackend,
    _Handover,
    current_pod,
)
from loom_platform.pod_transport import UPSTREAM_SPARE_START, UPSTREAM_SPARES

ORIGIN = httpcore.Origin(b"https", b"127.0.0.1", 9)
ELSEWHERE = httpcore.Origin(b"https", b"127.0.0.1", 10)


def test_the_pause_is_the_gateways_replica_penalty() -> None:
    assert GatewaySettings().replica_penalty_s == SPARE_PAUSE_S == 10.0


# ------------------------------------------------------------------ the setting

VAR = "LOOM_UPSTREAM_SPARES"


@pytest.mark.parametrize(("value", "spares"), [(None, 3), ("0", 0), ("2", 2), ("3", 3)])
async def test_the_setting_reaches_the_transport(
    monkeypatch: pytest.MonkeyPatch, value: str | None, spares: int
) -> None:
    monkeypatch.delenv(VAR, raising=False)
    if value is not None:
        monkeypatch.setenv(VAR, value)
    s = GatewaySettings()
    assert s.upstream_spares == spares
    async with upstream_client(s) as client:
        transport = client._transport
        assert isinstance(transport, ReloadingTransport) and transport._gen.transport
        assert transport._spares == transport._gen.transport.spares._spares == spares


@pytest.mark.parametrize("value", ["4", "-1", "1.5", "off", ""])
def test_a_value_out_of_range_is_refused_at_start(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv(VAR, value)
    with pytest.raises(ValidationError, match="upstream_spares"):
        GatewaySettings()


# ------------------------------------------------------------------ refill


@dataclass
class PoolConn:
    origin: httpcore.Origin = field(default_factory=lambda: ORIGIN)
    idle: bool = False
    expired: bool = False

    def is_idle(self) -> bool:
        return self.idle

    def has_expired(self) -> bool:
        return self.expired

    def can_handle_request(self, origin: httpcore.Origin) -> bool:
        return origin == self.origin


@dataclass
class Pool:
    connections: list[PoolConn] = field(default_factory=list)


class Counting(SpareBackend):
    """Openings that only hang (until cancelled)."""

    async def _open(self, pod: PodLoad) -> None:
        await asyncio.Event().wait()


def load(open_: int) -> PodLoad:
    return PodLoad(ORIGIN, "pod", PodRef(GatewayMetrics(), MODEL, "r1"), open=open_)


def backend(*conns: PoolConn, cap: int = 2048) -> Counting:
    b = Counting(ssl.create_default_context(), life_s=60, max_connections=cap)
    b.pool = cast(Any, Pool(list(conns)))
    return b


BUSY = PoolConn()
IDLE = PoolConn(idle=True)


@pytest.mark.parametrize(
    ("open_", "conns", "cap", "opens"),
    [
        (UPSTREAM_SPARE_START - 1, [BUSY] * 7, 2048, 0),
        (UPSTREAM_SPARE_START, [BUSY] * 8, 2048, UPSTREAM_SPARES),
        (500, [BUSY] * 500, 2048, UPSTREAM_SPARES),
        (8, [BUSY] * 8 + [IDLE], 2048, 2),
        (8, [BUSY] * 8 + [IDLE] * 5, 2048, 0),
        # Idle, but no use to a request to this pod: past its life, or another address.
        (8, [BUSY] * 8 + [PoolConn(idle=True, expired=True)] * 3, 2048, 3),
        (8, [BUSY] * 8 + [PoolConn(ELSEWHERE, idle=True)] * 3, 2048, 3),
        # The connection cap.
        (8, [BUSY] * 8, 10, 2),
        (8, [BUSY] * 8, 8, 0),
    ],
)
async def test_what_a_refill_opens(open_: int, conns: list[PoolConn], cap: int, opens: int) -> None:
    b, pod = backend(*conns, cap=cap), load(open_)
    b.refill(pod)
    assert b.opening(pod.key) == opens
    b.refill(pod)  # an opening in progress counts: not opened twice
    assert b.opening(pod.key) == opens
    assert b.total() == len(conns) + opens <= max(cap, len(conns))
    await b.aclose()
    assert b.opening(pod.key) == 0
    b.refill(pod)  # closed: never again
    assert b.opening(pod.key) == 0


async def test_a_smaller_number_opens_fewer() -> None:
    b = Counting(ssl.create_default_context(), life_s=60, max_connections=2048, spares=1)
    pod = load(8)
    b.refill(pod)
    assert b.opening(pod.key) == 1
    await b.aclose()


async def test_no_opening_during_the_pause() -> None:
    b, pod = backend(), load(8)
    now = asyncio.get_running_loop().time()
    pod.paused_until = now + 1000
    b.refill(pod)
    assert b.opening(pod.key) == 0
    pod.paused_until = now
    b.refill(pod)
    assert b.opening(pod.key) == UPSTREAM_SPARES
    await b.aclose()


async def test_failures_inside_a_pause_neither_log_nor_extend_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    b, pod = backend(), load(8)
    b._failed(pod, httpcore.ConnectError(ConnectionRefusedError("refused")))
    until_ = pod.paused_until
    assert until_ > asyncio.get_running_loop().time() + SPARE_PAUSE_S - 5
    b._failed(pod, httpcore.ConnectTimeout())
    assert pod.paused_until == until_
    [line] = spare_lines(caplog)
    assert line == {
        "model": MODEL,
        "replica": "r1",
        "error": "ConnectError",
        "reason": "ConnectError: refused <- ConnectionRefusedError",
        "tls": None,
        "tls_reason": None,
        "trust": False,
        "probe": False,
    }


# ------------------------------------------------------------------ the take and the cap


async def test_the_refill_runs_at_the_take(tmp_path: Path) -> None:
    """The next opening has started when `connect_tcp` returns, not a loop turn later."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        load_ = r.pod()
        token = current_pod.set(load_)
        try:
            taken = await r.spares.connect_tcp("127.0.0.1", pod.port, timeout=20)
        finally:
            current_pod.reset(token)
        assert isinstance(taken, _Handover)
        assert (r.ready(), r.opening()) == (2, 1)
        await taken.aclose()


async def test_the_pool_and_the_spares_stay_within_the_cap_together(tmp_path: Path) -> None:
    """A request's own connection goes before a spare: at the cap, one is closed."""
    p = pki(tmp_path)
    async with stub_pod(p) as a, stub_pod(p, "mock-pod-2") as b, rig(p, cap=11) as r:
        await r.hold(a.port, 8)
        await r.full()
        await until(lambda: len(a.unused()) == 3, "the pod's side of the spares")
        for i in range(1, 4):
            assert (await r.send(b.port, "mock-pod-2")).kind == "new"
            assert r.spares.total() == 11
            assert r.ready() == 3 - i
        await until(lambda: not a.unused(), "the spares closed")


async def test_a_handover_to_another_name_or_context_is_refused(tmp_path: Path) -> None:
    """Not reachable through httpcore 1.0.9, which passes the name and context the spare
    was chosen by: if it ever changes, the connection is closed, never used."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        ctx = r.spares._ctx
        for context, name in ((ctx, "mock-pod-2"), (ssl.create_default_context(), "mock-pod-1")):
            [stream, *_] = [s.stream for s in r.spares._ready[r.pod().key]]
            handover = _Handover(stream, ctx, "mock-pod-1")
            with pytest.raises(httpcore.ConnectError):
                await handover.start_tls(context, name, 1.0)
            assert stream._raw.is_closing()
            r.spares._remove(r.pod().key, r.spares._ready[r.pod().key][0])


# ------------------------------------------------------------------ counted once


async def test_the_trace_does_not_count_a_connection_opened_ahead() -> None:
    m = GatewayMetrics()
    timing = UpstreamTiming(sent_at=0.0)
    trace = connect_trace(m, MODEL, "r1", timing=timing)
    ahead = cast(LoopStream, type("S", (), {"opened_ahead": True})())
    for step in ("connect_tcp", "start_tls"):
        await trace(f"connection.{step}.started", {})
        await trace(f"connection.{step}.complete", {"return_value": ahead})
    assert timing.opened_ahead and timing.connects == 0 and timing.connect_s is None
    used = "loom_gateway_upstream_used_connections_total"
    assert m.registry.get_sample_value(used, {"model": MODEL}) == 1
    assert (
        m.registry.get_sample_value("loom_gateway_upstream_new_connections_total", {"model": MODEL})
        is None
    )
