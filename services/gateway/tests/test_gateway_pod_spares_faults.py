"""What can go wrong with a spare connection to a pod (contracts §9 "Spare connections";
loom_gateway.upstream_warm): none of it may fail a request, use a connection checked for
another pod or an old certificate, or leave a socket or a task behind.

- A spare the pod closed is dropped and the next one is used; if all are closed the request
  opens its own. One log line, and no opening for the pause.
- A new pod at the same address under another server name never gets the old pod's spare.
- A refused handshake, a stalled one (the connect timeout), and a pod that refuses the
  client certificate after the handshake: requests go on, one log line, the pause.
- A certificate replaced while openings are in their handshake: they are not kept.
- A trust failure inside a pause is logged, and the pause stays as long as it was.
- An untrusted pod certificate met only by an opening is found by the trust scan's filter.
- A new client certificate: the next request closes the old spares at once and new ones
  carry it; until then none is opened on the old one.
- An ended spare below 8 open requests: logged by a request that tries it, else not.
- The gateway stops during an opening: no task, no socket, no warning left.
- The load falls below 8 during an opening: the connection is closed when it completes.

These run again on uvloop, production's loop (tests/uvloop/test_gateway_uvloop_stack.py).
"""

from __future__ import annotations

import asyncio
import gc
import json
import warnings
from pathlib import Path

import pytest
from gateway_m3_cert_kit import new_ca
from gateway_spares_kit import Rig, StubPod, Where, front, pki, rig, spare_lines, stub_pod, until
from gateway_testkit import SERVER_NAME
from test_gateway_b20_tls_reason import SPARE_MSG, runbook_filter

from loom_gateway.logs import JsonFormatter

OTHER_NAME = "mock-pod-2"


async def paused_then_refilled(
    r: Rig, port: int, caplog: pytest.LogCaptureFixture, lines: int = 1
) -> None:
    """During the pause requests open their own connections and nothing is opened ahead;
    after it the stock fills again. No log line more than the `lines` there were."""
    for _ in range(2):
        assert (await r.send(port)).kind == "new"
        assert (r.ready(), r.opening()) == (0, 0)
    r.end_pause()
    await r.send(port)
    await r.full()
    assert (await r.send(port)).kind == "ahead"
    assert len(spare_lines(caplog)) == lines


async def test_a_spare_the_pod_closed_is_dropped_and_the_next_is_used(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        await until(lambda: len(pod.unused()) == 3, "the pod's side of the spares")
        stock = r.spares._ready[r.pod().key]
        oldest = stock[0].stream
        port = oldest.get_extra_info("client_addr")[1]
        [conn] = [c for c in pod.unused() if c.writer.get_extra_info("peername")[1] == port]
        conn.writer.close()
        await until(lambda: oldest.ended() is not None, "the close seen")
        assert (await r.send(pod.port)).kind == "ahead"
        [line] = spare_lines(caplog)
        assert line["model"] == "m" and line["replica"] == SERVER_NAME
        assert line["probe"] is False and line["trust"] is False
        assert "request_id" not in line


async def test_when_every_spare_was_closed_the_request_opens_its_own(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        await until(lambda: len(pod.unused()) == 3, "the pod's side of the spares")
        streams = [s.stream for s in r.spares._ready[r.pod().key]]
        for conn in pod.unused():
            conn.writer.close()
        await until(lambda: all(s.ended() is not None for s in streams), "the closes seen")
        await paused_then_refilled(r, pod.port, caplog)


async def test_a_request_below_8_that_finds_an_ended_spare_logs_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """With 6 open no refill looks at the stock: only the request that tries a spare sees
    that the pod ended it. That request opens its own connection."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await _spares_ended_by_the_pod_with_6_open(r, pod)
        assert spare_lines(caplog) == []
        assert (await r.send(pod.port)).kind == "new"
        assert len(spare_lines(caplog)) == 1
        r.end_pause()  # one was running
        assert (r.ready(), r.opening()) == (0, 0)


async def test_an_ended_spare_nobody_looked_at_expires_with_no_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await _spares_ended_by_the_pod_with_6_open(r, pod)
        r.expire()
        assert (r.ready(), r.opening(), r.pod().paused_until) == (0, 0, 0.0)
        assert spare_lines(caplog) == []


async def _spares_ended_by_the_pod_with_6_open(r: Rig, pod: StubPod) -> None:
    held = await r.hold(pod.port, 8)
    await r.full()
    await until(lambda: len(pod.unused()) == 3, "the pod's side of the spares")
    for h in held[:2]:
        await h.hang_up()
    streams = [s.stream for s in r.spares._ready[r.pod().key]]
    for conn in pod.unused():
        conn.writer.close()
    await until(lambda: all(s.ended() is not None for s in streams), "the closes seen")


async def test_a_new_pod_at_the_same_address_never_gets_the_old_pods_spare(
    tmp_path: Path,
) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as old, stub_pod(p, OTHER_NAME) as new, rig(p) as r:
        target: list[Where] = [old.port]
        async with front(lambda n: target[0], old.port) as f:
            await r.hold(f.port, 8)
            await r.full()
            target[0] = new.port
            assert (await r.send(f.port, OTHER_NAME)).kind == "new"
            assert (new.requests, old.requests) == (1, 8)
            assert r.ready() == 3 and r.ready(OTHER_NAME) == 0


async def test_nothing_is_opened_on_a_replaced_certificate(tmp_path: Path) -> None:
    """The gateway reloads (as a metrics scrape makes it) and no request comes: spares that
    expire are not replaced on the old certificate. The next request starts a new stock."""
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        p.new_gateway_cert()
        r.source._next_check = 0.0
        r.source.refresh()
        r.expire()
        assert (r.pod().open, r.ready(), r.opening(), r.connects()) == (8, 0, 0, 11)
        assert (await r.send(pod.port)).kind == "new"
        await r.full()


async def test_an_opening_in_its_handshake_across_a_reload_is_dropped(tmp_path: Path) -> None:
    """The certificate is replaced while 3 openings are in their handshake with the old one,
    and no request comes: when they finish they are closed, not kept, and none follows."""
    p = pki(tmp_path)
    async with (
        stub_pod(p) as pod,
        rig(p) as r,
        front(lambda n: pod.port if n <= 8 else "hold", pod.port) as f,
    ):
        await r.hold(f.port, 8)
        await until(lambda: f.held == 3 and r.opening() == 3, "3 openings in their handshake")
        p.new_gateway_cert()
        r.source._next_check = 0.0
        r.source.refresh()
        f.release.set()
        await until(lambda: r.opening() == 0, "the openings over")
        assert (r.pod().open, r.ready(), r.connects("tls")) == (8, 0, 11)
        await until(lambda: len(pod.conns) == 11 and pod.open() == 8, "closed when they finished")
        assert (pod.requests, f.accepted) == (8, 11)


@pytest.mark.parametrize("how", ["close", "hold"])
async def test_a_failed_opening_fails_no_request(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, how: Where
) -> None:
    """`close`: the pod hangs up on the handshake. `hold`: it never answers it, so the
    opening ends at the connect timeout; requests sent meanwhile do not wait for it."""
    p = pki(tmp_path)
    async with (
        stub_pod(p) as pod,
        rig(p) as r,
        front(lambda n: how if 8 < n <= 11 else pod.port, pod.port) as f,
    ):
        await r.hold(f.port, 7)
        r.connect_timeout_s = 2.0 if how == "hold" else r.connect_timeout_s
        last = asyncio.create_task(r.send(f.port))
        await until(lambda: f.accepted == 11, "3 openings")
        r.connect_timeout_s = 20.0
        assert (await last).kind == "new"
        if how == "hold":
            assert (await r.send(f.port)).kind == "new"
        await until(lambda: r.opening() == 0, "the openings over")
        await until(lambda: f.held == 0, "their sockets closed")
        [line] = spare_lines(caplog)
        assert line["error"] == ("ConnectTimeout" if how == "hold" else "ConnectError")
        assert line["trust"] is False
        accepted = f.accepted
        assert (await r.send(f.port)).kind == "new"
        assert f.accepted == accepted + 1  # its own; none ahead during the pause
        await paused_then_refilled(r, f.port, caplog)


async def test_a_pod_that_refuses_the_client_certificate_pauses_the_openings(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """TLS 1.3: the pod refuses the certificate after the gateway's side of the handshake
    is done, so the opening succeeds and the connection then ends."""
    p = pki(tmp_path)
    async with (
        stub_pod(p) as pod,
        stub_pod(p, client_ca=new_ca("loom-other-ca")) as strict,
        rig(p) as r,
        front(lambda n: strict.port if 8 < n <= 11 else pod.port, pod.port) as f,
    ):
        await r.hold(f.port, 8)
        await until(lambda: f.accepted == 11 and r.opening() == 0, "3 openings")
        streams = [s.stream for s in r.spares._ready.get(r.pod().key, [])]
        await until(lambda: all(s.ended() is not None for s in streams), "the refusals seen")
        assert (await r.send(f.port)).kind == "new"
        assert strict.requests == 0
        [line] = spare_lines(caplog)
        # Under TLS 1.3 the pod checks the gateway's certificate after the gateway's side of
        # the handshake is done, and closes without a TLS alert. So this line cannot name the
        # refusal; the pod proxy's own log does (`CERTIFICATE_VERIFY_FAILED`). If this fails
        # because a later Python or proxy sends the alert, revisit the expectation.
        assert line["trust"] is False
        assert line["tls"] is None and line["tls_reason"] is None
        await paused_then_refilled(r, f.port, caplog)


async def test_an_untrusted_pod_certificate_is_found_by_the_runbooks_filter(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The trust scan of a CA rollover must not miss a trust failure that only an opening
    met: its line carries the reason, and the filter names its message."""
    p = pki(tmp_path)
    (tmp_path / "other").mkdir()
    async with (
        stub_pod(p) as pod,
        stub_pod(pki(tmp_path / "other")) as untrusted,
        rig(p) as r,
        front(lambda n: untrusted.port if 8 < n <= 11 else pod.port, pod.port) as f,
    ):
        await r.hold(f.port, 8)
        await until(lambda: f.accepted == 11 and r.opening() == 0, "3 openings")
        records = [x for x in caplog.records if x.getMessage() == SPARE_MSG]
        assert len(records) == 3  # each opening's: a trust failure is never left out
        for record in records:
            doc = json.loads(JsonFormatter().format(record))
            assert runbook_filter(doc), doc
            assert doc["tls"] == "verify_failed" and "CERTIFICATE_VERIFY_FAILED" in doc["reason"]
        assert runbook_text() == 1
        await paused_then_refilled(r, f.port, caplog, lines=3)


async def test_a_trust_failure_inside_a_pause_is_logged_and_does_not_extend_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One opening is hung up on, which starts the pause; two more, already in their
    handshake, then meet an untrusted pod certificate: each is logged. (This is the gateway
    rejecting the pod's certificate. A pod that refuses the gateway's certificate closes
    without a TLS alert, so its line never has `trust` true: that direction is not covered
    here, and shows in the pod proxy's own log.)"""
    p = pki(tmp_path)
    (tmp_path / "other").mkdir()
    async with (
        stub_pod(p) as pod,
        stub_pod(pki(tmp_path / "other")) as untrusted,
        rig(p) as r,
        front(lambda n: {9: "close", 10: "hold", 11: "hold"}.get(n, pod.port), pod.port) as f,
    ):
        f.target = untrusted.port
        await r.hold(f.port, 8)
        await until(lambda: f.held == 2 and r.opening() == 2, "one failed, two held")
        [first] = spare_lines(caplog)
        assert first["trust"] is False
        paused_until = r.pod().paused_until
        assert paused_until > asyncio.get_running_loop().time()
        f.release.set()
        await until(lambda: r.opening() == 0, "the openings over")
        lines = spare_lines(caplog)
        assert [x["trust"] for x in lines] == [False, True, True]
        assert {x["tls_reason"] for x in lines[1:]} == {"CERTIFICATE_VERIFY_FAILED"}
        assert r.pod().paused_until == paused_until
        await paused_then_refilled(r, f.port, caplog, lines=3)


def runbook_text() -> int:
    """How often docs/runbook-pod-ca.md gives the filter `runbook_filter` stands for."""
    text = (Path(__file__).parents[3] / "docs" / "runbook-pod-ca.md").read_text()
    return text.count(
        '{ ($.msg = "upstream attempt failed" || $.msg = "upstream spare connection failed") '
        "&& $.trust IS TRUE }"
    )


async def test_a_new_client_certificate_closes_the_old_spares_at_once(tmp_path: Path) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod, rig(p) as r:
        await r.hold(pod.port, 8)
        await r.full()
        await until(lambda: len(pod.unused()) == 3, "the pod's side of the spares")
        old, old_spares, old_serial = r.spares, pod.unused(), p.gateway.cert.serial_number
        new_serial = p.new_gateway_cert().cert.serial_number
        r.source._next_check = 0.0  # as if LOOM_GATEWAY_CERT_CHECK_S had passed
        # The open streams keep their old connections; the count goes on across contexts.
        assert (await r.send(pod.port)).kind == "new"
        assert r.spares is not old
        await until(lambda: all(c.closed for c in old_spares), "the old spares closed")
        assert old.total() == 8
        await r.full()
        assert (await r.send(pod.port)).kind == "ahead"
        await until(lambda: len(pod.conns) == 8 + 3 + 1 + 3 + 1, "the new spares")
        assert [c.client_serial for c in pod.conns] == [old_serial] * 11 + [new_serial] * 5
        assert not any(c.requests for c in old_spares)
        assert sum(not c.closed for c in pod.conns[:11]) == 8


async def test_a_stop_during_an_opening_leaves_nothing(tmp_path: Path) -> None:
    p = pki(tmp_path)
    async with (
        stub_pod(p) as pod,
        front(lambda n: pod.port if n <= 8 else "hold", pod.port) as f,
    ):
        before = asyncio.all_tasks()
        gc.collect()  # what earlier tests left warns now, not below
        with warnings.catch_warnings(record=True) as seen:
            warnings.simplefilter("always")
            async with rig(p) as r:
                await r.hold(f.port, 8)
                await until(lambda: f.held == 3, "3 openings in their handshake")
                assert r.opening() == 3
                spares = r.spares
            assert spares.total() == 0
            await until(lambda: f.held == 0, "their sockets closed")
            await until(lambda: pod.open() == 0, "the requests' sockets closed")
            await until(lambda: not (asyncio.all_tasks() - before), "no task left")
            gc.collect()
        assert [str(w.message) for w in seen] == []
        assert f.accepted == 11


async def test_a_stop_with_spares_ready_closes_them(tmp_path: Path) -> None:
    p = pki(tmp_path)
    async with stub_pod(p) as pod:
        async with rig(p) as r:
            await r.hold(pod.port, 8)
            await r.full()
            await until(lambda: len(pod.conns) == 11, "the pod's side of the spares")
        await until(lambda: pod.open() == 0, "every socket closed")


async def test_the_load_falls_during_an_opening(tmp_path: Path) -> None:
    p = pki(tmp_path)
    async with (
        stub_pod(p) as pod,
        rig(p) as r,
        front(lambda n: pod.port if n <= 8 else "hold", pod.port) as f,
    ):
        held = await r.hold(f.port, 8)
        await until(lambda: f.held == 3, "3 openings in their handshake")
        await held[0].hang_up()
        assert (r.pod().open, r.opening()) == (7, 3)
        f.release.set()
        await until(lambda: r.opening() == 0, "the openings over")
        assert r.ready() == 0
        assert r.connects("tls") == 11  # they were made, and count
        await until(lambda: pod.open() == 7, "closed when they completed")
        assert pod.requests == 8
