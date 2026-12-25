"""Spare connections to a busy pod (contracts §9 "Transport", "Spare connections";
loom_gateway.upstream_warm).

- Under load (8 streams open), ten bursts of 3 requests, each a new peak of open streams:
  no burst request opens a connection, each is the first on one opened ahead; every
  connection counts once in the connect metrics. Through the gateway's own transport, and
  through the whole gateway and the real pod proxy with client certificates (Postgres and
  Redis), where the request log and the proxy's request lines are read too.
- Below 8 open requests nothing is opened ahead: 7 streams open 7 connections, a hang-up
  is followed by exactly one new connection (C11's rotation), and after an idle time over
  the connections' life the next request opens its own (C19's recipe, rule (b)'s cold
  start).
- An unused spare is closed at the end of its life and replaced only under load. Those a
  load leaves behind serve the next requests until then.
- A request that takes an idle pooled connection leaves the stock full.
- With `LOOM_UPSTREAM_SPARES=0` every request connects as before spares existed.
- The trust probe's request (no pod named) gets no spare and is not counted.

These run again on uvloop, production's loop (tests/uvloop/test_gateway_uvloop_stack.py).
"""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
import pytest
from gateway_m3_cert_kit import issue, new_ca
from gateway_spares_kit import pki, rig, spare_lines, stub_pod, until
from gateway_testkit import HIGH_LIMITS, POD_TOKEN, replica, serve, set_ready
from test_gateway_m4_conn_reuse import (
    GatedEngine,
    behind_the_pod_proxy,
    connects,
    request_fields,
    sample,
    stream_chat,
    wait_logged,
)

from loom_gateway.trust_probe import TrustProbe
from loom_podproxy.proxy import PodProxy, ProxyConfig, server_ssl_context

BURSTS, BURST = 10, 3


async def test_bursts_at_a_new_peak_find_their_connections_open(tmp_path: Path) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        first = await r.hold(pod.port, 8)
        assert [h.kind for h in first] == ["new"] * 8
        for _ in range(BURSTS):
            await r.full()
            assert [h.kind for h in await r.hold(pod.port, BURST)] == ["ahead"] * BURST
        await r.full()
        sent = 8 + BURSTS * BURST
        opened = sent + 3  # each once: a request's own, or ahead (3 are still unused)
        assert r.connects("tcp") == r.connects("tls") == r.new_connections() == opened
        # Apart: what a request was the first to use, and what was opened ahead.
        assert r.counted("used_connections") == sent
        assert r.counted("spare_openings") == opened - 8
        await until(lambda: len(pod.conns) == opened, "the pod's handshakes")
        assert pod.requests == sent
        assert len(pod.unused()) == 3  # a handshake and then nothing: no request


async def test_with_the_spares_off_every_burst_request_connects_for_itself(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """LOOM_UPSTREAM_SPARES=0: the burst test's sequence as before spares existed. Every
    request at a new peak opens its own connection, and nothing else is opened, counted or
    logged. Connections still go back to the pool and are used again."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p, spares=0) as r:
        held = await r.hold(pod.port, 8)
        for _ in range(BURSTS):
            held += await r.hold(pod.port, BURST)
        sent = 8 + BURSTS * BURST
        assert Counter(h.kind for h in held) == {"new": sent}
        pod.gate.set()
        for h in held[:3]:
            await h.finish()
        assert [h.kind for h in await r.hold(pod.port, 3)] == ["pooled"] * 3
        assert r.spares.total() == sent  # the pool's own: no spare, no opening
        assert r.connects("tcp") == r.connects("tls") == r.new_connections() == sent
        # The used count is the same as with the spares on, for the same requests.
        assert (r.counted("used_connections"), r.counted("spare_openings")) == (sent, 0)
        assert len(pod.conns) == sent and not pod.unused()
        assert r.transport._pods == {}
        assert spare_lines(caplog) == []


async def test_a_fourth_request_at_once_opens_its_own(tmp_path: Path) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        kinds = Counter(h.kind for h in await r.hold(pod.port, 4))
        assert kinds == {"ahead": 3, "new": 1}


async def test_idle_pooled_connections_count_as_ready(tmp_path: Path) -> None:
    """3 streams of 11 end: their connections go back to the pool, and once the spares
    there were have been used, no more are opened while those 3 are idle."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        held = await r.hold(pod.port, 11)
        await r.full()
        assert r.connects() == 14
        pod.gate.set()
        for h in held[:3]:
            await h.finish()
        assert [h.kind for h in await r.hold(pod.port, 3)] == ["pooled"] * 3
        # The refill counted the 3 spares, so the idle ones opened nothing more.
        assert (r.ready(), r.opening(), r.connects()) == (3, 0, 14)


async def test_a_request_that_takes_an_idle_connection_leaves_the_stock_full(
    tmp_path: Path,
) -> None:
    """8 held, 3 idle, no spare. One request takes an idle connection, so 2 idle ones are
    left and a spare must be opened: a burst of 3 then finds every connection ready. (The
    connection a request was just given still reads as idle for a loop turn; counting it
    left the stock one short until the next request started or ended.)"""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        extra = await r.hold(pod.port, 3)
        await r.full()
        pod.gate.set()
        for h in extra:
            await h.finish()
        pod.gate.clear()
        r.expire()
        assert (r.pod().open, r.ready(), r.opening()) == (8, 0, 0)
        assert r.spares._idle(r.pod(), 99) == 3

        assert (await r.send(pod.port)).kind == "pooled"
        # The refill ran before the request's headers came back: nothing to wait for.
        assert r.ready() + r.opening() == 1
        await r.full(n=1)
        kinds = Counter(h.kind for h in await r.hold(pod.port, 3))
        assert kinds == {"pooled": 2, "ahead": 1}


async def test_left_over_spares_serve_the_first_requests_after_a_load(tmp_path: Path) -> None:
    """For up to a spare's life after a load, a request below 8 can still take one: C11's
    hang-ups use them up first, then each is followed by one new connection."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        held = await r.hold(pod.port, 8)
        await r.full()
        for h in held:
            await h.hang_up()
        kinds = []
        for _ in range(5):
            one = await r.send(pod.port)
            kinds.append(one.kind)
            await one.hang_up()
        assert kinds == ["ahead"] * 3 + ["new"] * 2
        assert (r.ready(), r.opening()) == (0, 0)


async def test_below_8_open_requests_nothing_is_opened_ahead(tmp_path: Path) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        assert [h.kind for h in await r.hold(pod.port, 7)] == ["new"] * 7
        assert (r.pod().open, r.ready(), r.opening()) == (7, 0, 0)
        assert r.connects() == r.new_connections() == 7
        # The eighth starts it.
        assert (await r.send(pod.port)).kind == "new"
        await r.full()


async def test_a_hang_up_is_followed_by_exactly_one_new_connection(tmp_path: Path) -> None:
    """C11's rotation (overhead_probe.rotate_gateway), one request at a time."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        pod.gate.set()
        await (await r.send(pod.port)).finish()
        for _ in range(3):
            pod.gate.clear()
            cut = await r.send(pod.port)
            await cut.hang_up()
            pod.gate.set()
            before = r.connects()
            after_cut = await r.send(pod.port)
            await after_cut.finish()
            assert after_cut.kind == "new"
            assert r.connects() - before == 1
        assert (r.ready(), r.opening()) == (0, 0)


async def test_after_an_idle_life_nothing_is_left_and_the_next_request_connects(
    tmp_path: Path,
) -> None:
    """The load ends: nothing is refilled, every spare is closed at the end of its life
    (60 s, shortened here), and the next request makes a handshake."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p, life_s=1.0) as r:
        held = await r.hold(pod.port, 8)
        await until(lambda: r.ready() > 0, "a spare")
        pod.gate.set()
        for h in held:
            await h.finish()
        pool = r.current._pool
        await until(
            lambda: r.ready() + r.opening() == 0 and all(c.has_expired() for c in pool.connections),
            "every connection idle past its life",
        )
        before = r.connects()
        assert (await r.send(pod.port)).kind == "new"
        assert r.connects() == before + 1
        assert (r.ready(), r.opening()) == (0, 0)


async def test_an_unused_spare_is_replaced_at_the_end_of_its_life_under_load(
    tmp_path: Path,
) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p, life_s=0.5) as r:
        await r.hold(pod.port, 8)
        await until(lambda: len(pod.conns) >= 8 + 3 + 3, "a second set of spares")
        old = [c for c in pod.conns if not c.requests][:3]
        await until(lambda: all(c.closed for c in old), "the first set closed")
        # Renewals count as openings, never as used.
        assert r.counted("used_connections") == 8 and r.counted("spare_openings") >= 6
        assert pod.requests == 8 and sum(c.requests > 0 and not c.closed for c in pod.conns) == 8


async def test_the_trust_probe_gets_no_spare_and_is_not_counted(tmp_path: Path) -> None:
    """The probe shows what a new handshake does, so it must make its own, even to a pod
    whose spares are ready under the same address and name."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        pod.gate.set()
        client = httpx.AsyncClient(transport=r.transport, trust_env=False)
        probe = TrustProbe(client, tmp_path / "trust-probe")
        counted = r.connects()
        assert await probe.probe(f"https://127.0.0.1:{pod.port}/", "mock-pod-1") is None
        await until(lambda: len(pod.conns) == 12, "the probe's own handshake")
        assert pod.conns[-1].requests == 1
        assert (r.ready(), r.opening(), r.pod().open, r.connects()) == (3, 0, 8, counted)


@pytest.mark.postgres
@pytest.mark.redis
@pytest.mark.parametrize("spares", [3, 0])
async def test_bursts_through_the_gateway_and_the_real_pod_proxy(
    make_stack: Any, tmp_path: Path, caplog: pytest.LogCaptureFixture, spares: int
) -> None:
    """With the default, and with LOOM_UPSTREAM_SPARES=0 (as before spares existed)."""
    ca = new_ca()
    server, gw = issue(ca, server=True), issue(ca, server=False)
    ca_pem, srv_crt, srv_key, gw_pem = (
        tmp_path / n for n in ("ca.pem", "server.crt", "server.key", "gateway.pem")
    )
    ca_pem.write_bytes(ca.cert_pem())
    srv_crt.write_bytes(server.cert_pem())
    srv_key.write_bytes(server.key_pem())
    gw_pem.write_bytes(gw.combined())
    stack = await make_stack(
        gateway_client_cert=str(gw_pem),
        gateway_client_key=str(gw_pem),
        pod_ca_cert=str(ca_pem),
        upstream_spares=spares,
    )
    engine = GatedEngine("behind-proxy")
    engine_port = await stack.track_server(serve(behind_the_pod_proxy(engine.app())))
    pod = PodProxy(
        ProxyConfig(token=POD_TOKEN, upstream=f"http://127.0.0.1:{engine_port}"),
        server_ssl_context(srv_crt, srv_key, ca_pem),
    )
    pod_port = await pod.start("127.0.0.1", 0)
    try:
        await set_ready(stack.redis, stack.small, [replica("pp", pod_port)])
        client = stack.openai(await stack.tenant(key_limits=HIGH_LIMITS, org_limits=HIGH_LIMITS))
        transport = stack.gateway.client._transport

        async def full() -> None:
            if not spares:
                return

            def check() -> bool:
                [load] = transport._pods.values()
                spares = transport._gen.transport.spares
                return bool(spares.ready(load.key) == 3 and not spares.opening(load.key))

            await until(check, "3 spares")

        with (
            caplog.at_level(logging.INFO, logger="loom_gateway"),
            caplog.at_level(logging.INFO, logger="loom_podproxy"),
        ):
            streams = [asyncio.create_task(stream_chat(stack, client)) for _ in range(8)]
            await until(lambda: engine.held == 8, "8 streams")
            for i in range(BURSTS):
                await full()
                streams += [asyncio.create_task(stream_chat(stack, client)) for _ in range(BURST)]
                await until(lambda n=8 + BURST * (i + 1): engine.held == n, "a burst")
            await full()
            engine.gate.set()
            async with asyncio.timeout(60):
                assert all(await asyncio.gather(*streams))
            sent = 8 + BURSTS * BURST
            await wait_logged(caplog, sent)
        fields = request_fields(caplog)
        assert Counter(
            (
                f["status"],
                f["upstream_new_connection"],
                f["upstream_opened_ahead"],
                f["upstream_connects"],
                f["upstream_connect_ms"] is None,
            )
            for f in fields
        ) == (
            {("ok", True, False, 1, False): 8, ("ok", False, True, 0, True): BURSTS * BURST}
            if spares
            else {("ok", True, False, 1, False): sent}
        )
        assert len({f["upstream_local_port"] for f in fields}) == sent
        for phase in ("tcp", "tls"):
            assert connects(stack, "pp", phase) == sent + spares
        new = sample(stack, "loom_gateway_upstream_new_connections_total", model=stack.small)
        assert new == sent + spares
        used = sample(stack, "loom_gateway_upstream_used_connections_total", model=stack.small)
        ahead = sample(stack, "loom_gateway_upstream_spare_openings_total", model=stack.small)
        assert (used, ahead) == (sent, sent + spares - 8 if spares else 0)
        proxied = [
            rec
            for rec in caplog.records
            if rec.name.startswith("loom_podproxy") and "/v1/chat/completions" in rec.getMessage()
        ]
        assert len(proxied) == len(engine.requests) == sent
        assert engine.headers and all(
            h.get("x-loom-pod-token") == POD_TOKEN for h in engine.headers
        )
    finally:
        await pod.close()
