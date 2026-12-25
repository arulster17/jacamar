"""The stub engine (measurement only): one process, one plain asyncio loop. Copied from the
branch a1-podproxy-load (`a1_stub.py`); changed: it binds port 0 itself and prints the port,
`first_out` is stamped just before a stream's first token is written, `--life-s` ends it.

POST /v1/completions and /v1/chat/completions, streamed. What a request gets is in a marker
in its prompt: `[[a1 i=<index> p=<prompt tokens> n=<output tokens> h=<ms> f=<ms>]]`:

- the response head `h` ms after the request was read (the bare arm's measured head time);
- its first token with the decode step NEAREST to `f` ms after that head time (the bare
  arm's measured head-to-first-token time), so on average at the measured time but, as in
  vLLM's continuous batching, together with the other streams' tokens of that step;
- then one token per step. ONE global step clock: step k is due at `--epoch` + k x step.

Within a step the streams are written in the order they started, the newest last: vLLM's
scheduler lists the running requests first and the newly scheduled after them, and its API
server writes one step's outputs in that order. `--gap-us 0` ("burst") writes them back to
back; `--gap-us G` ("spread") starts each stream's write G us after the one before.

Every HTTP chunk holds one SSE event of `--chunk-bytes` bytes with usage in it (padded with
JSON white space). Chat sends vLLM's role chunk right before the first token. The end: the
last token, a usage-only event, `[DONE]`, the end of the body.

Plain asyncio, not uvloop: its transport's `write` calls `send` at once, so the stamps are
the times of the writes. Garbage collection is off (the process lives for one repetition).
"""

from __future__ import annotations

import argparse
import asyncio
import gc
import json
import math
import re
import signal
import time
import uuid
from array import array
from pathlib import Path
from typing import Any

MARKER = re.compile(rb"\[\[a1 i=(\d+) p=(\d+) n=(\d+) h=([0-9.]+) f=([0-9.]+)\]\]")
WORDS = [b" the", b" model", b" answer", b" is", b" here", b" and", b" we", b" can"]
HEAD = (
    b"HTTP/1.1 200 OK\r\ndate: Thu, 01 Jan 2026 00:00:00 GMT\r\nserver: uvicorn\r\n"
    b"content-type: text/event-stream; charset=utf-8\r\ntransfer-encoding: chunked\r\n\r\n"
)
OK = b"HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: 2\r\n\r\n{}"
BAD = b"HTTP/1.1 400 Bad Request\r\ncontent-type: application/json\r\ncontent-length: 2\r\n\r\n{}"
WAKE_EARLY_S = 0.002  # epoll sleeps to the millisecond: wake early, then poll
LAG_TICK_S = 0.01

now = time.monotonic


def frame(event: bytes) -> bytes:
    return b"%x\r\n%b\r\n" % (len(event), event)


class Stream:
    def __init__(self, conn: Conn, i: int, prompt: int, n: int, chat: bool, size: int) -> None:
        self.conn = conn
        self.i, self.prompt, self.n, self.size = i, prompt, max(1, n), size
        self.sent = 0
        self.closed = False
        self.recv = self.head_out = self.first_out = self.last_out = 0.0
        self.chat = chat
        kind, obj = (
            (b"chatcmpl-", b"chat.completion.chunk") if chat else (b"cmpl-", b"text_completion")
        )
        self.pre = (
            b'data: {"id":"%b%b","object":"%b","created":%d,"model":"stub","choices":['
            % (kind, uuid.uuid4().hex.encode(), obj, int(time.time()))
        )

    def event(self, choice: bytes) -> bytes:
        body = b'%b%b],"usage":{"prompt_tokens":%d,"total_tokens":%d,"completion_tokens":%d}' % (
            self.pre, choice, self.prompt, self.prompt + self.sent, self.sent,
        )  # fmt: skip
        return frame(body + b" " * (self.size - len(body) - 3) + b"}\n\n")

    def choice(self, text: bytes, finish: bytes) -> bytes:
        if self.chat:
            return (
                b'{"index":0,"delta":{"content":"%b"},"logprobs":null,"finish_reason":%b}'
                % (text, finish)
            )
        return b'{"index":0,"text":"%b","logprobs":null,"finish_reason":%b}' % (text, finish)

    def step(self) -> int:
        """This step's token; returns the number of HTTP chunks written."""
        if self.closed:
            return 0
        write = self.conn.transport.write
        chunks = 1
        first = self.sent == 0
        if first and self.chat:
            role = b'{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null}'
            write(self.event(role))
            chunks += 1
        self.sent += 1
        done = self.sent >= self.n
        if first:
            self.first_out = now()
        write(
            self.event(self.choice(WORDS[self.sent % len(WORDS)], b'"length"' if done else b"null"))
        )
        if done:
            write(self.event(b""))
            write(frame(b"data: [DONE]\n\n"))
            write(b"0\r\n\r\n")
            chunks += 2
            self.last_out = now()
            self.closed = True
            self.conn.finished()
        return chunks


class Engine:
    def __init__(self, args: argparse.Namespace) -> None:
        self.epoch, self.step_s = args.epoch, args.step_ms / 1000
        self.gap_s, self.size = args.gap_us / 1e6, args.chunk_bytes
        self.running: list[Stream] = []
        self.starting: dict[int, list[Stream]] = {}  # step number -> its new streams
        self.streams: list[Stream] = []
        self.at_step = 0
        self.steps: dict[str, Any] = {
            "due": array("d"), "first": array("d"), "last": array("d"),
            "last_due": array("d"), "streams": array("l"), "chunks": array("l"),
        }  # fmt: skip
        self.lag_at, self.lag_late = array("d"), array("d")

    def request(self, conn: Conn, path: bytes, body: bytes, recv: float) -> None:
        m = MARKER.search(body)
        if m is None or path not in (b"/v1/completions", b"/v1/chat/completions"):
            conn.transport.write(BAD)
            conn.finished()
            return
        head_s, first_s = float(m[4]) / 1000, float(m[5]) / 1000
        s = Stream(conn, int(m[1]), int(m[2]), int(m[3]), b"chat" in path, self.size)
        s.recv = recv
        conn.stream = s
        self.streams.append(s)
        k = round((recv + head_s + first_s - self.epoch) / self.step_s)
        self.starting.setdefault(max(k, self.at_step + 1), []).append(s)
        asyncio.get_running_loop().call_at(recv + head_s, self.head, s)

    def head(self, s: Stream) -> None:
        if not s.closed and s.head_out == 0.0:
            s.conn.transport.write(HEAD)
            s.head_out = now()

    async def clock(self) -> None:
        log = self.steps
        self.at_step = math.ceil((now() - self.epoch) / self.step_s)
        while True:
            self.at_step += 1
            due = self.epoch + self.at_step * self.step_s
            wait = due - now() - WAKE_EARLY_S
            if wait > 0:
                await asyncio.sleep(wait)
            while now() < due:
                await asyncio.sleep(0)
            batch = self.running + self.starting.pop(self.at_step, [])
            if not batch:
                continue
            first = now()
            chunks = 0
            at = due
            for j, s in enumerate(batch):
                if self.gap_s and j:
                    # From the step's real start, so one late step does not squeeze its gaps.
                    at = first + j * self.gap_s
                    while now() < at:
                        await asyncio.sleep(0)  # new requests are read meanwhile
                if s.head_out == 0.0:
                    self.head(s)  # never a token before the head (a head later than its step)
                chunks += s.step()
            last = now()
            self.running = [s for s in batch if not s.closed]
            for key, value in (
                ("due", due), ("first", first), ("last", last), ("last_due", at),
                ("streams", len(batch)), ("chunks", chunks),
            ):  # fmt: skip
                log[key].append(value)

    async def lag(self) -> None:
        while True:
            due = now() + LAG_TICK_S
            await asyncio.sleep(LAG_TICK_S)
            t = now()
            self.lag_at.append(t)
            self.lag_late.append(t - due)

    def doc(self) -> dict[str, Any]:
        return {
            "requests": [
                [s.i, s.recv, s.head_out, s.first_out, s.last_out, s.sent] for s in self.streams
            ],
            "request_fields": ["i", "recv", "head_out", "first_out", "last_out", "tokens"],
            "steps": {k: list(v) for k, v in self.steps.items()},
            "lag_at": list(self.lag_at),
            "lag_late": list(self.lag_late),
        }


class Conn(asyncio.Protocol):
    """One keep-alive HTTP/1.1 connection, one request at a time."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self.buf = b""
        self.busy = False
        self.stream: Stream | None = None
        self.transport: Any = None

    def connection_made(self, transport: Any) -> None:
        self.transport = transport

    def data_received(self, data: bytes) -> None:
        self.buf += data
        self.parse(now())

    def finished(self) -> None:
        self.busy, self.stream = False, None
        if self.buf:
            self.parse(now())

    def parse(self, t: float) -> None:
        if self.busy:
            return
        end = self.buf.find(b"\r\n\r\n")
        if end < 0:
            return
        lines = self.buf[:end].split(b"\r\n")
        size = 0
        for line in lines[1:]:
            name, _, value = line.partition(b":")
            if name.strip().lower() == b"content-length":
                size = int(value)
        if len(self.buf) < end + 4 + size:
            return
        body, self.buf = self.buf[end + 4 : end + 4 + size], self.buf[end + 4 + size :]
        method, path, _ = lines[0].split(b" ", 2)
        self.busy = True
        if method == b"GET":
            self.transport.write(OK)
            self.finished()
            return
        self.engine.request(self, path, body, t)

    def connection_lost(self, exc: Exception | None) -> None:
        if self.stream is not None:
            self.stream.closed = True


async def serve(args: argparse.Namespace) -> None:
    loop = asyncio.get_running_loop()
    engine = Engine(args)
    server = await loop.create_server(lambda: Conn(engine), "127.0.0.1", 0, backlog=1024)
    print(server.sockets[0].getsockname()[1], flush=True)
    stop = asyncio.Event()
    loop.add_signal_handler(signal.SIGTERM, stop.set)
    tasks = [asyncio.create_task(engine.clock()), asyncio.create_task(engine.lag())]
    stopping = asyncio.create_task(stop.wait())
    # A clock that dies must end the process, never leave a silent stub.
    await asyncio.wait([stopping, *tasks], return_when=asyncio.FIRST_COMPLETED)
    failed = [t.exception() for t in tasks if t.done()]
    for t in tasks:
        t.cancel()
    server.close()
    Path(args.out).write_text(json.dumps(engine.doc()))
    if failed:
        raise SystemExit(f"a stub task ended: {failed}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--life-s", type=int, required=True, help="SIGALRM ends it after this")
    p.add_argument("--epoch", type=float, required=True, help="CLOCK_MONOTONIC s of step 0")
    p.add_argument("--step-ms", type=float, required=True)
    p.add_argument("--gap-us", type=float, default=0.0)
    p.add_argument("--chunk-bytes", type=int, required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    signal.alarm(args.life_s)
    gc.collect()
    gc.freeze()
    gc.disable()
    asyncio.run(serve(args))


if __name__ == "__main__":
    main()
