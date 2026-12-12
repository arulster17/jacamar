"""Fakes for the bare arm's tests (`loom_devstack.m4_c10_bare`): a scripted engine stream
(`Plan`, `events`), a real HTTP/1.1 engine on 127.0.0.1 in its own thread (`Engine`), and a
virtual clock (`VClock`) with in-memory engines for both clients (`DirectFake`, the direct
client's inner httpx transport; `BareFake`, the bare client's `connect`), so that both
clients can be fed the same stream at the same virtual times with no wall clock in what
they measure.

Not a test module (no `test_` prefix); `test_devstack_m4_c10_bare*.py` use it.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import threading
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx

SECRET_PROMPT = "the quick secret prompt text"
RUN_ID = "c10-0123456789abcdef"
MODEL = "qwen3-8b"


class Plan:
    """How the engine answers one request: its status, when its headers go (`head_s`), its
    first token (`first_s`) and the gaps to each later one (`gaps`), all from the request's
    arrival; then the usage chunk and `[DONE]` with the last token. `cut_after`: close
    after that many tokens (no `[DONE]`); `error_after`: an error chunk after that many;
    `finish`: the last token's finish reason (None: none)."""

    def __init__(
        self,
        first_s: float = 0.02,
        gaps: list[float] | None = None,
        *,
        status: int = 200,
        head_s: float = 0.002,
        finish: str | None = "length",
        prompt_tokens: int = 100,
        cached_tokens: int | None = 0,
        cut_after: int | None = None,
        error_after: int | None = None,
        done: bool = True,
    ) -> None:
        self.first_s = first_s
        self.gaps = [0.005] * 3 if gaps is None else gaps
        self.status = status
        self.head_s = head_s
        self.finish = finish
        self.prompt_tokens = prompt_tokens
        self.cached_tokens = cached_tokens
        self.cut_after = cut_after
        self.error_after = error_after
        self.done = done


def index_of(body: dict[str, Any]) -> int:
    """The request's index: the last word of its prompt (`request`)."""
    if "messages" in body:
        text = str(body["messages"][-1]["content"])
    else:
        text = str(body.get("prompt", ""))
    return int(text.split()[-1])


def request(i: int, endpoint: str = "chat", max_tokens: int = 8) -> dict[str, Any]:
    """A request of the set (`PreparedRequest` fields), shaped as `m4_requests` writes the
    chat set's: the model, greedy, `ignore_eos`, the template kwargs, streaming with usage."""
    if endpoint == "chat":
        payload: dict[str, Any] = {
            "model": MODEL,
            "messages": [{"role": "user", "content": f"{SECRET_PROMPT} é {i}"}],
            "max_tokens": max_tokens,
            "temperature": 0.0,
            "ignore_eos": True,
            "chat_template_kwargs": {"enable_thinking": False},
            "stream": True,
            "stream_options": {"include_usage": True},
        }
    else:
        payload = {
            "model": MODEL,
            "prompt": f"{SECRET_PROMPT} {i}",
            "max_tokens": max_tokens,
            "ignore_eos": True,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
    return {"request_id": f"r{i}", "endpoint": endpoint, "payload": payload,
            "expected_prompt_tokens": 100, "max_tokens": max_tokens, "meta": {}}  # fmt: skip


def sse(obj: Any) -> bytes:
    data = obj if isinstance(obj, str) else json.dumps(obj)
    return f"data: {data}\n\n".encode()


def events(plan: Plan, body: dict[str, Any]) -> list[tuple[float, bytes]]:
    """The stream's SSE events with their times from the request's arrival, as vLLM sends
    them: on chat a first chunk with the role and no content; a chunk per token (usage on
    every chunk when the body asks `continuous_usage_stats`); the usage chunk when the body
    asks `include_usage`; `[DONE]`."""
    chat = "messages" in body
    options = body.get("stream_options") or {}
    every = bool(options.get("continuous_usage_stats"))
    n = len(plan.gaps) + 1

    def usage(k: int) -> dict[str, Any]:
        u: dict[str, Any] = {"prompt_tokens": plan.prompt_tokens, "completion_tokens": k,
                             "total_tokens": plan.prompt_tokens + k}  # fmt: skip
        if plan.cached_tokens is not None:
            u["prompt_tokens_details"] = {"cached_tokens": plan.cached_tokens}
        return u

    def chunk(choices: list[dict[str, Any]], k: int) -> dict[str, Any]:
        obj: dict[str, Any] = {"id": "cmpl-x", "model": body.get("model"), "choices": choices}
        if every:
            obj["usage"] = usage(k)
        return obj

    out: list[tuple[float, bytes]] = []
    if chat:
        role = {"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}
        out.append((plan.head_s, sse(chunk([role], 0))))
    t = plan.first_s
    for j in range(n):
        if j:
            t += plan.gaps[j - 1]
        if plan.error_after is not None and j == plan.error_after:
            out.append((t, sse({"error": {"message": "engine failed", "code": 500}})))
            return out
        finish = plan.finish if j == n - 1 else None
        if chat:
            choice: dict[str, Any] = {"index": 0, "delta": {"content": f" t{j}"},
                                      "finish_reason": finish}  # fmt: skip
        else:
            choice = {"index": 0, "text": f" t{j}", "finish_reason": finish}
        out.append((t, sse(chunk([choice], j + 1))))
        if plan.cut_after is not None and j + 1 == plan.cut_after:
            return out
    if options.get("include_usage"):
        out.append((t, sse({"id": "cmpl-x", "choices": [], "usage": usage(n)})))
    if plan.done:
        out.append((t, sse("[DONE]")))
    return out


def framed(data: bytes) -> bytes:
    return f"{len(data):x}\r\n".encode() + data + b"\r\n"


# ---------------------------------------------------------------------------- the real engine


class Engine:
    """An HTTP/1.1 engine on 127.0.0.1 in its own thread: each request answered by its
    `Plan` (`plan(body, index)`, default `Plan()`), its events at their times from the
    request's arrival, chunked, keep-alive. `refuse_salt` answers 400 to a body with
    `cache_salt`. Records each request's head, headers and body, and per connection how
    many requests it carried. Leaving the `with` block stops it: the listener closed, each
    handler cancelled and finished, the loop closed and the thread joined."""

    def __init__(
        self,
        plan: Callable[[dict[str, Any], int], Plan] | None = None,
        *,
        refuse_salt: bool = False,
    ) -> None:
        self.plan = plan or (lambda body, i: Plan())
        self.refuse_salt = refuse_salt
        self.bodies: list[dict[str, Any]] = []
        self.raw_bodies: list[bytes] = []
        self.heads: list[str] = []
        self.headers: list[dict[str, str]] = []
        self.per_connection: list[int] = []
        self.error: BaseException | None = None
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.port = 0
        self.thread = threading.Thread(target=self._run, daemon=True)

    def __enter__(self) -> Engine:
        self.thread.start()
        assert self.ready.wait(10), "the engine did not start"
        if self.error is not None:
            self.thread.join(10)
            raise self.error
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        with contextlib.suppress(RuntimeError):
            self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(10)
        if exc_type is not None:
            return
        assert not self.thread.is_alive(), "the engine's loop did not stop"
        if self.error is not None:
            raise self.error

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        try:
            server = self.loop.run_until_complete(
                asyncio.start_server(self._handle, "127.0.0.1", 0)
            )
            self.port = server.sockets[0].getsockname()[1]
            self.ready.set()
            self.loop.run_forever()
            server.close()
            self.loop.run_until_complete(self._cancel_all())
        except BaseException as e:
            self.error = e
        finally:
            self.ready.set()
            try:
                self.loop.close()
            except BaseException as e:
                if self.error is None:
                    self.error = e
            finally:
                asyncio.set_event_loop(None)

    async def _cancel_all(self) -> None:
        me = asyncio.current_task()
        while pending := asyncio.all_tasks() - {me}:
            for t in pending:
                t.cancel()
            await asyncio.gather(*pending, return_exceptions=True)

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        conn = len(self.per_connection)
        self.per_connection.append(0)
        try:
            while True:
                head = (await reader.readuntil(b"\r\n\r\n")).decode()
                arrived = asyncio.get_running_loop().time()
                hdrs: dict[str, str] = {}
                for line in head.split("\r\n")[1:]:
                    if ":" in line:
                        k, v = line.split(":", 1)
                        hdrs[k.strip().lower()] = v.strip()
                raw = await reader.readexactly(int(hdrs.get("content-length", 0)))
                body = json.loads(raw)
                self.per_connection[conn] += 1
                self.heads.append(head.split("\r\n")[0])
                self.headers.append(hdrs)
                self.raw_bodies.append(raw)
                self.bodies.append(body)
                if self.refuse_salt and "cache_salt" in body:
                    await self._json(writer, 400, {"error": {"message": "cache_salt"}})
                    continue
                plan = self.plan(body, index_of(body))
                if plan.status != 200:
                    await self._json(writer, plan.status, {"error": {"message": "overloaded"}})
                    continue
                await asyncio.sleep(plan.head_s)
                writer.write(
                    b"HTTP/1.1 200 OK\r\ncontent-type: text/event-stream; charset=utf-8\r\n"
                    b"transfer-encoding: chunked\r\n\r\n"
                )
                for t, data in events(plan, body):
                    left = arrived + t - asyncio.get_running_loop().time()
                    if left > 0:
                        await asyncio.sleep(left)
                    writer.write(framed(data))
                    await writer.drain()
                if plan.cut_after is not None or not plan.done:
                    return  # closed without the terminator
                writer.write(b"0\r\n\r\n")
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError, ValueError):
            pass
        finally:
            writer.close()

    @staticmethod
    async def _json(writer: asyncio.StreamWriter, status: int, obj: Any) -> None:
        msg = json.dumps(obj).encode()
        writer.write(
            f"HTTP/1.1 {status} Error\r\ncontent-type: application/json\r\n".encode()
            + f"content-length: {len(msg)}\r\n\r\n".encode()
            + msg
        )
        await writer.drain()


# ---------------------------------------------------------------------------- the virtual clock


class VClock:
    """`time.perf_counter` for a test: it moves only when a fake engine moves it."""

    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


class _Events(httpx.AsyncByteStream):
    def __init__(self, gen: AsyncIterator[bytes]) -> None:
        self.gen = gen

    async def __aiter__(self) -> AsyncIterator[bytes]:
        async for b in self.gen:
            yield b

    async def aclose(self) -> None:
        return None


class DirectFake(httpx.AsyncBaseTransport):
    """The direct client's inner transport, in memory: each request's events, each at its
    virtual time from the request's arrival (the clock does not move between the client's
    send stamp and this call: one request at a time). `body_of` maps the request's
    events; `bodies` records them."""

    def __init__(self, clock: VClock, plan: Callable[[dict[str, Any], int], Plan]) -> None:
        self.clock = clock
        self.plan = plan
        self.bodies: list[dict[str, Any]] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(await request.aread())
        self.bodies.append(body)
        sent = self.clock.t
        plan = self.plan(body, index_of(body))
        evs = events(plan, body)
        self.clock.t = sent + plan.head_s
        clock = self.clock

        async def gen() -> AsyncIterator[bytes]:
            for t, data in evs:
                clock.t = sent + t
                yield data

        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, stream=_Events(gen())
        )


class _Writer:
    def __init__(self) -> None:
        self.data = b""
        self.closed = False

    def write(self, data: bytes) -> None:
        self.data += data

    async def drain(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True


class _Reader:
    """A connection's response, in memory: its head at the plan's header time, then each
    event's chunk at its time (each chunk's CRLF carried with the next event, so the
    decoder keeps state across reads), the terminator, then EOF."""

    def __init__(self, fake: BareFake, writer: _Writer, sent: float) -> None:
        self.fake = fake
        self.writer = writer
        self.sent = sent
        self.reads: list[tuple[float, bytes]] = []

    async def readuntil(self, sep: bytes) -> bytes:
        head, _, raw = self.writer.data.partition(b"\r\n\r\n")
        body = json.loads(raw)
        self.fake.bodies.append(body)
        self.fake.heads.append(head.decode())
        plan = self.fake.plan(body, index_of(body))
        evs = events(plan, body)
        pieces: list[tuple[float, bytes]] = []
        carry = b""
        for t, data in evs:
            chunk = framed(data)
            pieces.append((self.sent + t, carry + chunk[:-2]))
            carry = chunk[-2:]
        end = evs[-1][0] if evs else plan.head_s
        pieces.append((self.sent + end, carry + b"0\r\n\r\n"))
        self.reads = pieces
        self.fake.clock.t = self.sent + plan.head_s
        return (
            b"HTTP/1.1 200 OK\r\ncontent-type: text/event-stream; charset=utf-8\r\n"
            b"transfer-encoding: chunked\r\n\r\n"
        )

    async def read(self, n: int) -> bytes:
        if not self.reads:
            return b""
        t, data = self.reads[0]
        self.fake.clock.t = t
        if len(data) > n:
            self.reads[0] = (t, data[n:])
            return data[:n]
        self.reads.pop(0)
        return data


class BareFake:
    """`m4_c10_bare.connect`, in memory (as `DirectFake` for the direct client)."""

    def __init__(self, clock: VClock, plan: Callable[[dict[str, Any], int], Plan]) -> None:
        self.clock = clock
        self.plan = plan
        self.bodies: list[dict[str, Any]] = []
        self.heads: list[str] = []
        self.connections = 0

    async def connect(self, port: int) -> tuple[Any, Any]:
        self.connections += 1
        writer = _Writer()
        return _Reader(self, writer, self.clock.t), writer
