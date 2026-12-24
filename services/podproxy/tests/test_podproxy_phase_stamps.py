"""The proxy's log: the phase stamps at the end of each request line, and the 10 s
`proxy state` line (loom_podproxy.proxy's docstring, "The log").

The request tests replace the proxy module's `time` with a clock that moves 1 ms per read,
so a whole line is known in advance and no assertion depends on the machine's speed: every
extra or missing clock read of the proxy, per chunk above all, changes the line.
"""

from __future__ import annotations

import asyncio
import logging
import re
import socket
import struct
import sys
import time
from collections.abc import Callable
from typing import Any

import pytest
from podproxy_testlib import gateway_client, pod_ext, token

from loom_platform import testing_ports
from loom_podproxy import proxy as proxy_module
from loom_podproxy.proxy import ProxyConfig, _Stamps

CHAT = "/v1/chat/completions"
RID = "0b5e3c52-6a0e-4a52-9d0c-3f1d5c9f8a11"
NO_STATE_LINE = 3600.0  # `state_interval_s` that no test reaches
WAIT_S = 20.0  # bound on any one wait; only stops a hang
NONE = "head_ms=- head_out_ms=- chunk_ms=- chunk_out_ms=- conn=- connect_ms=-"
STATE = re.compile(
    r"proxy state: window_s=(\d+\.\d\d) cpu_s=(\d+\.\d{3}) tick_late_max_ms=(\d+\.\d\d) "
    r"tick_late_mean_ms=(\d+\.\d\d) open=(\d+) chunks=(\d+) bytes=(\d+)"
)


class StepClock:
    """Stands in for the `time` module: `monotonic()` is 1 ms later at each read."""

    def __init__(self) -> None:
        self.reads = 0

    def monotonic(self) -> float:
        self.reads += 1
        return self.reads / 1000

    def process_time(self) -> float:
        return time.process_time()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> StepClock:
    clock = StepClock()
    monkeypatch.setattr(proxy_module, "time", clock)
    return clock


def records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "loom_podproxy"]


def lines(caplog: pytest.LogCaptureFixture, having: str = " -> ") -> list[str]:
    return [m for r in records(caplog) if having in (m := r.getMessage())]


async def until(ready: Callable[[], Any], what: str) -> Any:
    deadline = time.monotonic() + WAIT_S
    while not (got := ready()):
        assert time.monotonic() < deadline, f"no {what} after {WAIT_S:.0f} s"
        await asyncio.sleep(0.005)
    return got


async def chat(http: Any, certs: Any, rid: str | None = RID) -> Any:
    headers = {"X-Loom-Pod-Token": token(certs)}
    if rid is not None:
        headers["X-Loom-Request-Id"] = rid
    return await http.post(CHAT, content=b'{"x":1}', headers=headers, extensions=pod_ext())


# ---------------------------------------------------------------- the request line


async def test_request_line_with_a_new_and_a_reused_engine_connection(
    certs, upstream, start_proxy, caplog, clock
):
    caplog.set_level(logging.INFO, logger="loom_podproxy")
    app, upstream_port = upstream
    size = sum(map(len, app.chunks))
    _, port = await start_proxy(upstream_port, state_interval_s=NO_STATE_LINE)
    async with gateway_client(certs, port) as http:
        for n in (1, 2):
            r = await chat(http, certs)
            assert (r.status_code, len(r.content)) == (200, size)
            await until(lambda n=n: len(lines(caplog)) == n, f"line {n}")
    # Up to and including `<total>ms`, the line as it was before the stamps.
    assert lines(caplog) == [
        f"127.0.0.1 POST {CHAT} -> 200 {size}B 9.0ms "
        f"id={RID} read_ms=1.00 sent_ms=4.00 head_ms=5.00 head_out_ms=6.00 "
        "chunk_ms=7.00 chunk_out_ms=8.00 conn=new connect_ms=1.00",
        f"127.0.0.1 POST {CHAT} -> 200 {size}B 7.0ms "
        f"id={RID} read_ms=1.00 sent_ms=2.00 head_ms=3.00 head_out_ms=4.00 "
        "chunk_ms=5.00 chunk_out_ms=6.00 conn=reused connect_ms=-",
    ]
    assert {r.levelno for r in records(caplog)} == {logging.INFO}


async def test_no_clock_read_or_log_call_per_chunk(certs, upstream, start_proxy, caplog, clock):
    """The hot path: 500 chunks cost the clock reads and log calls of one."""
    caplog.set_level(logging.DEBUG, logger="loom_podproxy")
    app, upstream_port = upstream
    proxy, port = await start_proxy(upstream_port, state_interval_s=NO_STATE_LINE)
    cost = []
    for count in (1, 500):
        app.chunks = [b"data: %03d\n\n" % i for i in range(count)]
        reads, logged, relayed = clock.reads, len(records(caplog)), proxy._chunks
        async with gateway_client(certs, port) as http:
            r = await chat(http, certs)
            assert r.content == b"".join(app.chunks)
            await until(lambda n=logged: len(records(caplog)) > n, "request line")
        cost.append((clock.reads - reads, len(records(caplog)) - logged))
        assert proxy._chunks - relayed >= count  # each one went through the loop
    # started, read, sent, head, head out, chunk, chunk out, end; and two more for the first
    # request's new engine connection, which the second reuses.
    assert cost == [(10, 1), (8, 1)]


async def test_stamps_of_a_retry_are_the_second_attempts(certs, start_proxy, caplog, clock):
    caplog.set_level(logging.INFO, logger="loom_podproxy")
    linger = struct.pack("HH" if sys.platform == "win32" else "ii", 1, 0)
    served = 0

    async def engine(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        nonlocal served
        while head := await reader.readuntil(b"\r\n\r\n"):
            assert b"content-length: 7" in head.lower()
            await reader.readexactly(7)
            served += 1
            if served == 2:  # the reused connection: reset it, unanswered
                writer.get_extra_info("socket").setsockopt(
                    socket.SOL_SOCKET, socket.SO_LINGER, linger
                )
                writer.transport.abort()
                return
            writer.write(b"HTTP/1.1 200 OK\r\ncontent-length: 2\r\n\r\nok")

    def on_connection(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        async def run() -> None:
            try:
                await engine(reader, writer)
            except (asyncio.IncompleteReadError, ConnectionError):
                writer.close()  # the proxy closed the connection

        tasks.append(asyncio.create_task(run()))

    tasks: list[asyncio.Task[None]] = []
    server = await asyncio.start_server(on_connection, "127.0.0.1", 0)
    try:
        engine_port = server.sockets[0].getsockname()[1]
        _, port = await start_proxy(engine_port, state_interval_s=NO_STATE_LINE)
        async with gateway_client(certs, port) as http:
            for n in (1, 2):
                r = await chat(http, certs)
                assert (r.status_code, r.content) == (200, b"ok")
                await until(lambda n=n: len(lines(caplog)) == n, f"line {n}")
        assert served == 3
    finally:
        server.close()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    # The first attempt's `sent` was read 2; the line has the second attempt's, read 5.
    assert lines(caplog)[1] == (
        f"127.0.0.1 POST {CHAT} -> 200 2B 10.0ms "
        f"id={RID} read_ms=1.00 sent_ms=5.00 head_ms=6.00 head_out_ms=7.00 "
        "chunk_ms=8.00 chunk_out_ms=9.00 conn=new connect_ms=1.00"
    )


@pytest.mark.parametrize(
    ("headers", "size", "status", "read"),
    [
        pytest.param({}, 2, 403, "-", id="no-token"),
        pytest.param(None, 65, 413, "-", id="too-large"),
        pytest.param(None, 2, 502, "1.00", id="engine-unreachable"),
    ],
)
async def test_moments_an_error_came_before_are_dashes(
    certs, start_proxy, caplog, clock, headers, size, status, read
):
    caplog.set_level(logging.INFO, logger="loom_podproxy")
    _, port = await start_proxy(
        testing_ports.refused_port(), state_interval_s=NO_STATE_LINE, max_body_bytes=64
    )
    headers = {"X-Loom-Pod-Token": token(certs)} if headers is None else headers
    async with gateway_client(certs, port) as http:
        r = await http.post(CHAT, content=b"x" * size, headers=headers, extensions=pod_ext())
    assert r.status_code == status
    (line,) = await until(lambda: lines(caplog), "request line")
    old, _, stamps = line.partition("ms ")
    assert re.fullmatch(rf"127\.0\.0\.1 POST {CHAT} -> {status} 0B \d+\.\d", old), line
    assert stamps == f"id=- read_ms={read} sent_ms=- {NONE}"


async def test_probe_line_is_unchanged(certs, upstream, start_proxy, caplog, clock):
    caplog.set_level(logging.DEBUG, logger="loom_podproxy")
    _, upstream_port = upstream
    _, port = await start_proxy(upstream_port, state_interval_s=NO_STATE_LINE)
    async with gateway_client(certs, port) as http:
        headers = {"X-Loom-Pod-Token": token(certs), "X-Loom-Request-Id": RID}
        r = await http.get("/health", headers=headers, extensions=pod_ext())
        assert r.status_code == 200
        (line,) = await until(lambda: lines(caplog), "request line")
    assert re.fullmatch(r"127\.0\.0\.1 GET /health -> 200 11B \d+\.\dms", line)
    assert [r.levelno for r in records(caplog)] == [logging.DEBUG]


@pytest.mark.parametrize(
    ("sent", "logged"),
    [
        (RID.encode(), RID),
        (b"Req_1.a-b", "Req_1.a-b"),
        (b"a" * 64, "a" * 64),
        (b"a" * 65, "-"),
        (None, "-"),
        (b"", "-"),
        (b"two words", "-"),
        (b"a=b", "-"),
        (b"line\n", "-"),
        ("é".encode(), "-"),
    ],
)
def test_only_a_short_safe_request_id_is_logged(sent, logged):
    assert _Stamps(0.0).fields(sent) == f"id={logged} read_ms=- sent_ms=- {NONE}"


# ---------------------------------------------------------------- the state line


def test_state_line_defaults():
    config = ProxyConfig(token="t")
    assert (config.state_tick_s, config.state_interval_s) == (0.1, 10.0)


async def test_state_line_counts_open_requests_chunks_and_bytes(
    certs, upstream, start_proxy, caplog
):
    caplog.set_level(logging.INFO, logger="loom_podproxy")
    app, upstream_port = upstream
    app.hold_after = 1  # the first chunk, then a wait: the request stays open
    proxy, port = await start_proxy(upstream_port, state_tick_s=0.005, state_interval_s=0.02)

    def states() -> list[tuple[str, ...]]:
        found = []
        for line in lines(caplog, "proxy state"):
            m = STATE.fullmatch(line)
            assert m, line
            found.append(m.groups())
        return found

    def relayed() -> tuple[int, int]:
        return sum(int(s[5]) for s in states()), sum(int(s[6]) for s in states())

    async with gateway_client(certs, port) as http:
        request = asyncio.create_task(chat(http, certs))
        try:
            await until(
                lambda: any(s[4:6] == ("1", "1") for s in states()), "state line of the open stream"
            )
        finally:
            app.release.set()
        assert (await request).status_code == 200
    total = (len(app.chunks), sum(map(len, app.chunks)))
    await until(lambda: relayed() == total, "state lines that add up")
    await until(lambda: states()[-1][4:] == ("0", "0", "0"), "idle state line")
    cpu = [float(s[1]) for s in states()]
    assert cpu == sorted(cpu)
    assert all(float(s[3]) <= float(s[2]) for s in states())  # the mean, the longest
    assert {r.levelno for r in records(caplog)} == {logging.INFO}
    await proxy.close()
    assert proxy._state_task is not None and proxy._state_task.done()


async def test_state_line_shows_a_held_loop(start_proxy, caplog):
    caplog.set_level(logging.INFO, logger="loom_podproxy")
    await start_proxy(testing_ports.refused_port(), state_tick_s=0.005, state_interval_s=0.02)
    await until(lambda: lines(caplog, "proxy state"), "state line")
    time.sleep(0.2)  # noqa: ASYNC251 - hold the proxy's loop, which is this test's
    # The tick was due at most 5 ms into the hold, so it ended at least 195 ms late.
    await until(
        lambda: any(
            float(STATE.fullmatch(line)[3]) >= 194 for line in lines(caplog, "proxy state")
        ),
        "state line with the hold",
    )
