"""The bare client's read path (`m4_c10_bare.Reply`, the owner's decision of 2026-12-25, M4 spec
§9 item 44) against the one it replaced (`devstack_m4_c10_bare_old_read.py`, a frozen copy):
the same bytes, in the same pieces, end in the same record.

Each case is a script of what one connection's socket gives (bytes, the peer's close, a
reset) and what the run does (its timeout, its abort), played to both clients' whole `send`
in memory: the old one through asyncio's own `StreamReader`, `StreamReaderProtocol` and
`StreamWriter`, the new one through its `Reply`. The clock is virtual and moves only between
two steps of the script, and each step is worked off before the next, so nothing here depends
on the machine's speed and every stamp must be equal too. The three cases that end in another
record are the tests named `..._in_the_same_turn` and `..._write_that_fails_at_once`. What
the new path changes, how soon after a step's bytes a stamp is taken, is what this clock
cannot show; `test_a_token_is_stamped_in_the_data_callback` pins it.
"""

from __future__ import annotations

import asyncio
import json
import random
import time
from collections.abc import Callable
from itertools import pairwise
from typing import Any

import devstack_m4_c10_bare_old_read as old
import pytest
from devstack_m4_c10_bare_stub import MODEL, Plan, VClock, events, framed, request, sse

from loom_devstack import m4_c10_bare as bare

Step = tuple[str, Any]  # ("data", bytes) | ("eof" | "timeout" | "abort", None) | ("reset", exc)

SSE = b"content-type: text/event-stream; charset=utf-8\r\n"
OK_CHUNKED = b"HTTP/1.1 200 OK\r\n" + SSE + b"transfer-encoding: chunked\r\n\r\n"
OK_TO_CLOSE = b"HTTP/1.1 200 OK\r\n" + SSE + b"\r\n"
LAST = b"0\r\n\r\n"
TURNS = 8  # loop turns after each step: more than either client needs to work one off


def body_of(endpoint: str = "completions", every: bool = False, **plan: Any) -> list[bytes]:
    """A response's SSE events as vLLM sends them; `every`: usage in every chunk."""
    asked = dict(request(1, endpoint)["payload"])
    asked["stream_options"] = {"include_usage": True, "continuous_usage_stats": every}
    return [data for _, data in events(Plan(**plan), asked)]


def chunked(parts: list[bytes], last: bytes = LAST) -> bytes:
    return b"".join(framed(p) for p in parts) + last


def with_length(status: str, body: bytes, length: str | None = None) -> bytes:
    n = str(len(body)) if length is None else length
    return f"HTTP/1.1 {status}\r\ncontent-length: {n}\r\n\r\n".encode() + body


def tok(text: str, finish: str | None = None, **over: Any) -> bytes:
    return sse({"choices": [{"index": 0, "text": text, "finish_reason": finish}], **over})


FULL = OK_CHUNKED + chunked(body_of())
CHAT = OK_CHUNKED + chunked(body_of("chat"))
ERROR = json.dumps({"error": {"message": "overloaded é"}}).encode()
LONG = json.dumps({"error": {"message": "long"}, "pad": "x" * 200_000}).encode()
TWO = [tok("a"), tok("b")]

# What the peer sends and that it then closes: name -> (the bytes, whether it closes).
RESPONSES: dict[str, tuple[bytes, bool]] = {
    "complete": (FULL, False),
    "complete, chat": (CHAT, False),
    "usage in every chunk": (OK_CHUNKED + chunked(body_of("chat", every=True)), False),
    "many tokens in one chunk": (OK_CHUNKED + chunked([b"".join(body_of(gaps=[0.0] * 40))]), True),
    "one 1xx first": (b"HTTP/1.1 100 Continue\r\n\r\n" + FULL, False),
    "two 1xx first": (b"HTTP/1.1 103 Hints\r\nlink: x\r\n\r\n" * 2 + FULL, False),
    "400 with a length": (with_length("400 Bad Request", ERROR), False),
    "503 plain text": (with_length("503 Unavailable", b"no \xff text"), False),
    "500 with an empty body": (with_length("500 Error", b""), False),
    "429 chunked": (
        b"HTTP/1.1 429 Slow\r\ntransfer-encoding: chunked\r\n\r\n" + chunked([ERROR]), False,
    ),
    "500 to the close": (b"HTTP/1.1 500 Error\r\n\r\n" + ERROR, True),
    "500 cut inside its length": (with_length("500 Error", ERROR, "999"), True),
    "500 over the body limit": (with_length("500 Error", LONG), False),
    "500 over the body limit, chunked": (
        b"HTTP/1.1 500 Error\r\ntransfer-encoding: chunked\r\n\r\n" + chunked([LONG]), False,
    ),
    "cut mid-stream": (OK_CHUNKED + chunked(TWO, b""), True),
    "cut inside a chunk": (OK_CHUNKED + chunked(TWO, b"")[:-20], True),
    "cut inside the head": (FULL[:60], True),
    "closed without a byte": (b"", True),
    "no [DONE], finished": (OK_CHUNKED + chunked([tok("a"), tok("b", "length")]), False),
    "no [DONE], not finished": (OK_CHUNKED + chunked(TWO), False),
    "no [DONE], the last line without its end": (OK_CHUNKED + chunked([tok("a")[:-2]]), False),
    "a stream to the close": (OK_TO_CLOSE + b"".join(body_of()), True),
    "a stream to the close, no [DONE]": (OK_TO_CLOSE + b"".join(TWO), True),
    "a stream with a length": (with_length("200 OK", b"".join(body_of())), False),
    "a stream shorter than its length": (with_length("200 OK", b"".join(TWO), "9999"), True),
    "a stream longer than its length": (with_length("200 OK", b"".join(TWO), "30"), False),
    "200 with no body": (with_length("200 OK", b""), False),
    "a length below 0": (with_length("200 OK", b"".join(TWO), "-5"), False),
    "a length that is no number": (with_length("200 OK", b"".join(TWO), "ten"), False),
    "an error chunk": (
        OK_CHUNKED + chunked([tok("a"), sse({"error": {"message": "boom"}}), tok("b")]), False,
    ),
    "not JSON": (OK_CHUNKED + chunked([tok("a"), b"data: {no\n\n"]), False),
    "not an object": (OK_CHUNKED + chunked([b"data: [1]\n\n"]), False),
    "a reply after [DONE]": (OK_CHUNKED + chunked([tok("a"), sse("[DONE]"), tok("b")]), False),
    "a bad chunk size": (OK_CHUNKED + chunked([tok("a")], b"zz\r\n"), False),
    "a chunk size too long": (OK_CHUNKED + chunked([tok("a")], b"1" * 1100), False),
    "a chunk without its CRLF": (OK_CHUNKED + framed(tok("a"))[:-2] + b"xx5\r\n", False),
    "a trailer": (OK_CHUNKED + chunked(TWO, b"0\r\nx: y\r\n\r\n"), False),
    "a bad status line": (b"HTTQ 200\r\n\r\n", False),
    "a bad header line": (b"HTTP/1.1 200 OK\r\nnope\r\n\r\n", False),
    "a head too long, no end": (b"HTTP/1.1 200 OK\r\nx: " + b"y" * 70_000, False),
    "a head too long, ended": (b"HTTP/1.1 200 OK\r\nx: " + b"y" * 70_000 + b"\r\n\r\n", False),
    "CRLF lines, comments, latin-1": (
        b"HTTP/1.1 200 OK\r\ncontent-type: text/event-stream; charset=latin-1\r\n"
        b"transfer-encoding: chunked\r\n\r\n"
        + chunked([b": hi\r\n\r\nevent: x\r\n", tok("a").replace(b"\n", b"\r\n"),
                   b'data: {"error": "caf\xe9"}\r\n\r\n']),
        False,
    ),
    "utf-8 cut at the end": (OK_CHUNKED + chunked([tok("a"), b"data: \xc3"]), False),
    "a charset that is no text": (
        b"HTTP/1.1 200 OK\r\ncontent-type: text/x; charset=rot13\r\n\r\n" + tok("a"), True,
    ),
    "a usage that is no object": (OK_CHUNKED + chunked([tok("a", usage=[1])]), False),
}  # fmt: skip


class Wire(asyncio.Transport):
    """A connection's transport, in memory."""

    def __init__(self) -> None:
        super().__init__()
        self.sent = b""
        self.closed = False

    def write(self, data: Any) -> None:
        self.sent += bytes(data)

    def is_closing(self) -> bool:
        return self.closed

    def close(self) -> None:
        self.closed = True

    def pause_reading(self) -> None:
        return None

    def resume_reading(self) -> None:
        return None


async def old_connection(wire: Wire) -> tuple[asyncio.BaseProtocol, tuple[Any, Any]]:
    """As `asyncio.open_connection` builds it."""
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader(limit=old.MAX_HEAD_BYTES, loop=loop)
    protocol = asyncio.StreamReaderProtocol(reader, loop=loop)
    protocol.connection_made(wire)
    return protocol, (reader, asyncio.StreamWriter(wire, protocol, reader, loop))


async def new_connection(wire: Wire) -> tuple[asyncio.BaseProtocol, tuple[Any, Any]]:
    reply = bare.Reply()
    reply.connection_made(wire)
    return reply, (reply, wire)


async def play(
    module: Any,
    connection: Callable[[Wire], Any],
    early: list[Step],
    script: list[Step],
    clock: VClock,
) -> dict[str, Any]:
    """One request through `module.Client.send`: `early` before its connection is handed
    over, then `script`, 1 ms of the virtual clock before each step."""
    clock.t = 1000.0
    wire = Wire()
    client = module.Client(1, MODEL, "salt", 1000.0)
    job = bare.Job()
    rec = bare.Record("r1", 0.0)
    protocols: list[Any] = []

    def step(what: str, arg: Any) -> None:
        clock.t += 0.001
        if what == "data":
            protocols[0].data_received(arg)
        elif what == "data, then the timeout in the same turn":
            protocols[0].data_received(arg)
            job.time_out()
        elif what == "eof":
            assert protocols[0].eof_received()  # neither lets the transport close itself
        elif what == "reset":
            protocols[0].connection_lost(arg)
        elif what == "timeout":
            job.time_out()
        else:
            job.abort()

    async def connect(port: int) -> Any:
        protocol, pair = await connection(wire)
        protocols.append(protocol)
        for s in early:
            step(*s)
        return pair

    before, module.connect = module.connect, connect
    try:
        job.task = asyncio.ensure_future(client.send(request(1, "completions"), rec, job))
        for _ in range(TURNS):
            await asyncio.sleep(0)
        for s in script:
            step(*s)
            for _ in range(TURNS):
                await asyncio.sleep(0)
        ended = job.task.done()
        job.task.cancel()  # a script that leaves the request open: it is open in both
        (raised,) = await asyncio.gather(job.task, return_exceptions=True)
    finally:
        module.connect = before
    return {
        "ended": ended,
        "raised": None if raised is rec else repr(raised),
        "record": {k: getattr(rec, k) for k in bare.Record.__slots__},
        "row": bare.request_rows([rec])["rows"][0],
        "sent": wire.sent,
        "closed": wire.closed,
        "connected": client.connected,
    }


def both(script: list[Step], clock: VClock, early: list[Step] | None = None) -> dict[str, Any]:
    """The script through both clients; their equal outcome."""
    want = asyncio.run(play(old, old_connection, early or [], script, clock))
    got = asyncio.run(play(bare, new_connection, early or [], script, clock))
    assert got == want, script
    return got


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> VClock:
    c = VClock()
    monkeypatch.setattr(time, "perf_counter", c)
    return c


def pieces(data: bytes, cuts: list[int], closes: bool) -> list[Step]:
    at = [0, *sorted(set(cuts)), len(data)]
    out: list[Step] = [("data", data[a:b]) for a, b in pairwise(at) if data[a:b]]
    return [*out, ("eof", None)] if closes else out


@pytest.mark.parametrize("name", list(RESPONSES))
def test_the_same_bytes_give_the_same_record(name: str, clock: VClock) -> None:
    """Whole, and cut into 12 seeded sets of up to 12 pieces."""
    data, closes = RESPONSES[name]
    both(pieces(data, [], closes), clock)
    rnd = random.Random(name)
    for _ in range(12):
        cuts = [rnd.randrange(len(data) + 1) for _ in range(rnd.randint(1, 12))]
        both(pieces(data, cuts, closes), clock)


def test_the_cases_reach_what_they_name(clock: VClock) -> None:
    """The comparison is not of two empty records: what some cases end in."""

    def end(name: str) -> tuple[Any, ...]:
        data, closes = RESPONSES[name]
        out = both(pieces(data, [], closes), clock)
        r = out["record"]
        return r["status"], r["http_status"], r["error"], len(r["itl_s"]), out["raised"]

    assert end("complete") == ("ok", 200, None, 3, None)
    assert end("many tokens in one chunk") == ("ok", 200, None, 40, None)
    assert end("400 with a length") == ("error", 400, "overloaded é", 0, None)
    cut = "IncompleteReadError: 0 bytes read on a total of undefined expected bytes"
    assert end("cut mid-stream") == ("error", 200, cut, 1, None)
    # The one text that differed in the CI run's copy: how much of the head had come.
    cut = "IncompleteReadError: 60 bytes read on a total of undefined expected bytes"
    assert end("cut inside the head") == ("error", None, cut, 0, None)
    assert end("no [DONE], finished")[:3] == ("ok", 200, None)
    assert end("no [DONE], not finished")[2] == "stream ended before completion"
    assert end("a head too long, no end")[2].startswith("LimitOverrunError: Separator is not")
    assert end("a head too long, ended")[2].startswith("LimitOverrunError: Separator is found")
    # An answer outside what either client expects ends the request's task the same way.
    assert "AttributeError" in end("a usage that is no object")[4]


@pytest.mark.parametrize("name", ["complete", "complete, chat", "400 with a length", "429 chunked",
                                  "one 1xx first", "CRLF lines, comments, latin-1"])  # fmt: skip
def test_a_response_cut_at_every_byte(name: str, clock: VClock) -> None:
    """Every boundary: in two pieces at each byte, and a byte at a time."""
    data, closes = RESPONSES[name]
    for i in range(1, len(data)):
        both(pieces(data, [i], closes), clock)
    both(pieces(data, list(range(len(data))), closes), clock)


@pytest.mark.parametrize("what", ["eof", "reset", "timeout", "abort"])
def test_an_end_at_any_point(what: str, clock: VClock) -> None:
    """The peer's close or reset, the request's timeout, the run's abort: before the head,
    inside it, between tokens, and after `[DONE]`."""
    arg = ConnectionResetError(54, "Connection reset by peer") if what == "reset" else None
    seen = set()
    for i in range(0, len(FULL) + 1, 7):
        out = both([*pieces(FULL[:i], [i // 2], False), (what, arg)], clock)
        seen.add(out["record"]["status"])
    out = both([("data", FULL), (what, arg)], clock)
    assert out["record"]["status"] == "ok"  # complete, whatever follows
    assert seen >= {{"timeout": "timeout", "abort": "aborted"}.get(what, "error")}


@pytest.mark.parametrize("early", [
    [("eof", None)], [("reset", ConnectionResetError(54, "Connection reset by peer"))],
    [("data", FULL)], [("data", FULL[:50])], [("data", FULL[:50]), ("eof", None)],
    [("data", FULL), ("reset", ConnectionResetError(54, "x"))],
], ids=["close", "reset", "whole", "part", "part, close", "whole, reset"])  # fmt: skip
def test_what_comes_before_the_request_is_written(early: list[Step], clock: VClock) -> None:
    rest: list[Step] = [("data", FULL[50:])] if early == [("data", FULL[:50])] else []
    both(rest, clock, early)


def test_an_answer_that_arrived_whole_beats_a_timeout_in_the_same_turn(clock: VClock) -> None:
    """The end of the answer and the request's timeout in one loop turn: the old client had
    the bytes but its task was cancelled before it read them (a timeout), the new one has read
    them (ok)."""
    script: list[Step] = [("data, then the timeout in the same turn", FULL)]
    was = asyncio.run(play(old, old_connection, [], script, clock))
    now = asyncio.run(play(bare, new_connection, [], script, clock))
    assert was["record"]["status"] == "timeout" and now["record"]["status"] == "ok"


def test_part_of_an_answer_and_a_timeout_in_the_same_turn(clock: VClock) -> None:
    """A timeout in both; the new record keeps what came in that turn (here the usage too, all
    but `[DONE]`), the old one had read none of it."""
    part = OK_CHUNKED + chunked(body_of()[:-1], b"")
    script: list[Step] = [("data, then the timeout in the same turn", part)]
    was = asyncio.run(play(old, old_connection, [], script, clock))["record"]
    now = asyncio.run(play(bare, new_connection, [], script, clock))["record"]
    assert was["status"] == now["status"] == "timeout" and was["error"] == now["error"]
    seen = ("http_status", "first_token_at_s", "completion_tokens")
    assert [was[k] for k in seen] == [None] * 3
    assert now["http_status"] == 200 and now["completion_tokens"] == 4
    assert now["first_token_at_s"] is not None


@pytest.mark.parametrize("module, connection", [(old, old_connection), (bare, new_connection)],
                         ids=["old", "new"])  # fmt: skip
def test_the_drain_s_end_loses_no_answer_that_came_in_its_turn(
    module: Any, connection: Callable[[Wire], Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cut-off a repetition does have (its requests' own timeout is longer than it lasts):
    an answer that comes in the loop turn in which the drain's timer fires is kept by both
    clients, because the cancel comes a turn later than the timer. The loop is held past both
    times, so both fall in one turn, the answer's first, on any machine."""
    protocols: list[Any] = []

    async def connect(port: int) -> Any:
        protocol, pair = await connection(Wire())
        protocols.append(protocol)
        return pair

    async def main() -> dict[str, Any]:
        loop = asyncio.get_running_loop()
        loop.call_later(1.9, time.sleep, 0.2)
        loop.call_later(1.95, lambda: protocols[0].data_received(FULL))
        d = {"requests": [request(1, "completions")], "arrivals": [0.0], "duration_s": 1.0,
             "warmup_s": 0.0, "drain_timeout_s": 1.0, "max_inflight": 4}  # fmt: skip
        return await bare.open_loop(d, module.Client(1, MODEL, None, 600.0))

    monkeypatch.setattr(module, "connect", connect)
    (rec,) = asyncio.run(main())["records"]
    assert (rec.status, rec.completion_tokens) == ("ok", 4)


def test_a_write_that_fails_at_once(clock: VClock, monkeypatch: pytest.MonkeyPatch) -> None:
    """The engine accepted and then reset, so the write fails and the transport, closing,
    tells its protocol in the next turn, as asyncio's does. An error with no HTTP status in
    both; only its text differs (the old one's came from `drain`). No rule reads that text."""
    protocols: list[Any] = []

    def failing_write(self: Wire, data: Any) -> None:
        self.closed = True
        lost = protocols[-1].connection_lost
        asyncio.get_running_loop().call_soon(lost, BrokenPipeError(32, "Broken pipe"))

    def noted(connection: Callable[[Wire], Any]) -> Callable[[Wire], Any]:
        async def connect(wire: Wire) -> Any:
            got = await connection(wire)
            protocols.append(got[0])
            return got

        return connect

    monkeypatch.setattr(Wire, "write", failing_write)
    was = asyncio.run(play(old, noted(old_connection), [], [], clock))
    now = asyncio.run(play(bare, noted(new_connection), [], [], clock))
    assert was["record"].pop("error") == "ConnectionResetError: Connection lost"
    assert now["record"].pop("error") == "BrokenPipeError: [Errno 32] Broken pipe"
    assert was == now and now["record"]["status"] == "error" and now["ended"]
    assert now["record"]["http_status"] is None


def test_a_token_is_stamped_in_the_data_callback(clock: VClock) -> None:
    """What the change is: the head, the first byte and each token are stamped inside
    `data_received`, before the loop goes on to anything else; the old client's task had to
    wake first (after the bytes, the clock here moves before the loop turns)."""

    async def stamps(connection: Callable[[Wire], Any], module: Any) -> tuple[Any, ...]:
        clock.t = 1000.0
        client = module.Client(1, MODEL, None, 1000.0)
        rec, job = bare.Record("r1", 0.0), bare.Job()
        wire = Wire()
        protocol, pair = await connection(wire)

        async def connect(port: int) -> Any:
            return pair

        before, module.connect = module.connect, connect
        try:
            task = asyncio.ensure_future(client.send(request(1, "completions"), rec, job))
            for _ in range(TURNS):
                await asyncio.sleep(0)
            protocol.data_received(FULL)
            clock.t += 0.002  # 2 ms of other streams' work in the same loop turn
            await task
        finally:
            module.connect = before
        return rec.headers_at_s, rec.first_byte_at_s, rec.first_token_at_s, rec.finished_at_s

    assert asyncio.run(stamps(new_connection, bare)) == (0.0, 0.0, 0.0, 0.0)
    assert asyncio.run(stamps(old_connection, old)) == pytest.approx((0.002,) * 4)
