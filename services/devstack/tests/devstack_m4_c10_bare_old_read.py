"""FROZEN REFERENCE COPY, for `test_devstack_m4_c10_bare_read.py` only: the bare client's read
path as it was until 2026-12-25 (`loom_devstack.m4_c10_bare` at 06f360f5), its classes and
functions `ChunkedDecoder` to `connect` and `Client`, unchanged, a response read by an
`asyncio.StreamReader` and the request's task. The client no longer has this path; the test
feeds the same bytes to both and expects the same record. Never edit it to follow the
client: a difference is what the test is for.

Not a test module (no `test_` prefix).
"""

from __future__ import annotations

import asyncio
import codecs
import contextlib
import json
from typing import Any

from loom_devstack.m4_c10_bare import Job, Record, clock, request_body, request_head

ENGINE_HOST = "127.0.0.1"
MAX_ERROR_CHARS = 500
READ_SIZE = 65536
MAX_HEAD_BYTES = 65536
MAX_ERROR_BODY = 65536
NEWLINE_CHARS = "\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"


class ChunkedDecoder:
    """HTTP/1.1 chunked transfer coding, fed as bytes arrive: `feed` returns the body bytes
    the input completes; `done` once the last chunk and its trailer are read. A malformed
    framing raises ValueError."""

    def __init__(self) -> None:
        self.buf = b""
        self.left = 0  # bytes of the current chunk still to come
        self.state = "size"  # size, data, crlf, trailer, done
        self.done = False

    def feed(self, data: bytes) -> bytes:
        self.buf += data
        out = []
        while self.buf and not self.done:
            if self.state == "size":
                at = self.buf.find(b"\r\n")
                if at < 0:
                    if len(self.buf) > 1024:
                        raise ValueError("a chunk size line too long")
                    break
                line, self.buf = self.buf[:at], self.buf[at + 2 :]
                size = line.split(b";", 1)[0].strip()
                if not size or any(c not in b"0123456789abcdefABCDEF" for c in size):
                    raise ValueError("a malformed chunk size")
                self.left = int(size, 16)
                self.state = "data" if self.left else "trailer"
            elif self.state == "data":
                take, self.buf = self.buf[: self.left], self.buf[self.left :]
                out.append(take)
                self.left -= len(take)
                if not self.left:
                    self.state = "crlf"
            elif self.state == "crlf":
                if len(self.buf) < 2:
                    break
                if self.buf[:2] != b"\r\n":
                    raise ValueError("a chunk without its CRLF")
                self.buf = self.buf[2:]
                self.state = "size"
            elif self.state == "trailer":
                at = self.buf.find(b"\r\n")
                if at < 0:
                    break
                line, self.buf = self.buf[:at], self.buf[at + 2 :]
                if not line:
                    self.state = "done"
                    self.done = True
        return b"".join(out)


class LineDecoder:
    """httpx's `LineDecoder` (`httpx._decoders`): text in pieces, lines out as
    str.splitlines splits them, a trailing CR held for the next piece."""

    def __init__(self) -> None:
        self.buffer: list[str] = []
        self.trailing_cr = False

    def decode(self, text: str) -> list[str]:
        if self.trailing_cr:
            text = "\r" + text
            self.trailing_cr = False
        if text.endswith("\r"):
            self.trailing_cr = True
            text = text[:-1]
        if not text:
            return []
        trailing_newline = text[-1] in NEWLINE_CHARS
        lines = text.splitlines()
        if len(lines) == 1 and not trailing_newline:
            self.buffer.append(lines[0])
            return []
        if self.buffer:
            lines = ["".join(self.buffer) + lines[0], *lines[1:]]
            self.buffer = []
        if not trailing_newline:
            self.buffer = [lines.pop()]
        return lines

    def flush(self) -> list[str]:
        if not self.buffer and not self.trailing_cr:
            return []
        lines = ["".join(self.buffer)]
        self.buffer = []
        self.trailing_cr = False
        return lines


def _delta(choice: dict[str, Any]) -> tuple[str, bool]:
    """(content text, whether the chunk carried other generated tokens): the bench's."""
    if "text" in choice:  # completions endpoint
        return choice.get("text") or "", False
    delta = choice.get("delta") or {}
    other = bool(
        delta.get("tool_calls") or delta.get("reasoning_content") or delta.get("reasoning")
    )
    return delta.get("content") or "", other


def _error_message(obj: Any) -> str:
    """The bench client's message from an error body or chunk."""
    msg: Any = obj
    if isinstance(obj, dict):
        err = obj.get("error")
        if isinstance(err, dict) and err.get("message"):
            msg = err["message"]
        elif isinstance(err, str) and err:
            msg = err
        elif obj.get("message"):
            msg = obj["message"]
        elif obj.get("detail"):
            msg = obj["detail"]
    return str(msg)[:MAX_ERROR_CHARS]


def _error_from_body(body: bytes) -> str:
    try:
        obj = json.loads(body)
    except ValueError:
        return body.decode("utf-8", errors="replace")[:MAX_ERROR_CHARS]
    return _error_message(obj)


class Stream:
    """One response's SSE lines into its record, as the bench client's `_consume` does:
    `line(text, now)` for each line, in order, with the time it was read (s from t0);
    `end(now)` when the body ended without `[DONE]`. `finished` once the record is final
    (an error chunk, a malformed one, or `[DONE]`)."""

    def __init__(self, rec: Record) -> None:
        self.rec = rec
        self.last_content_at: float | None = None
        self.done = False
        self.finished = False

    def line(self, line: str, now: float) -> None:
        rec = self.rec
        if not line.startswith("data:"):
            return  # blank separators, comments, event:/id: fields
        data = line[5:].strip()
        if data == "[DONE]":
            self.done = True
            rec.finished_at_s = now
            rec.status = "ok"
            self.finished = True
            return
        try:
            chunk = json.loads(data)
        except ValueError:
            chunk = None
        if not isinstance(chunk, dict):
            rec.status = "error"
            rec.error = "malformed stream chunk"
            self.finished = True
            return
        if "error" in chunk:
            rec.status = "error"
            rec.error = _error_message(chunk)
            self.finished = True
            return
        usage = chunk.get("usage")
        if usage:
            rec.prompt_tokens = usage.get("prompt_tokens")
            rec.completion_tokens = usage.get("completion_tokens")
            details = usage.get("prompt_tokens_details") or {}
            rec.cached_prompt_tokens = details.get("cached_tokens")
        has_content = False
        for choice in chunk.get("choices") or ():
            text, other = _delta(choice)
            if text or other:
                has_content = True
            if choice.get("finish_reason"):
                rec.finish_reason = choice["finish_reason"]
        if has_content:
            if self.last_content_at is None:
                rec.first_token_at_s = now
            else:
                rec.itl_s.append(now - self.last_content_at)
            self.last_content_at = now

    def end(self, now: float) -> None:
        """The body ended before `[DONE]`: a finish reason still marks a complete answer."""
        rec = self.rec
        rec.finished_at_s = now
        if rec.finish_reason is None:
            rec.status = "error"
            rec.error = "stream ended before completion"
        else:
            rec.status = "ok"
        self.finished = True


def charset_of(content_type: str) -> str:
    """The response's text encoding: the content type's charset when Python knows it,
    else UTF-8 (httpx's choice for a response without one)."""
    for part in content_type.split(";")[1:]:
        key, _, value = part.strip().partition("=")
        if key.strip().lower() == "charset":
            name = value.strip().strip("'\"")
            try:
                codecs.lookup(name)
            except LookupError:
                return "utf-8"
            return name
    return "utf-8"


async def read_head(reader: asyncio.StreamReader) -> tuple[int, dict[str, str]]:
    """The status and the headers (names in lower case, repeats joined with ", ")."""
    while True:
        raw = await reader.readuntil(b"\r\n\r\n")
        lines = raw.decode("iso-8859-1").split("\r\n")
        parts = lines[0].split(" ", 2)
        if len(parts) < 2 or not parts[0].startswith("HTTP/") or not parts[1].isdigit():
            raise ValueError("a malformed status line")
        status = int(parts[1])
        headers: dict[str, str] = {}
        for line in lines[1:]:
            if not line:
                continue
            name, sep, value = line.partition(":")
            if not sep:
                raise ValueError("a malformed header line")
            key = name.strip().lower()
            headers[key] = f"{headers[key]}, {value.strip()}" if key in headers else value.strip()
        if not 100 <= status < 200:
            return status, headers


class Body:
    """The response body's bytes as they arrive (chunked, by length, or to the close)."""

    def __init__(self, reader: asyncio.StreamReader, headers: dict[str, str]) -> None:
        self.reader = reader
        coding = headers.get("transfer-encoding", "").lower()
        self.chunked = ChunkedDecoder() if "chunked" in coding else None
        length = headers.get("content-length")
        self.left = int(length) if self.chunked is None and length is not None else None
        self.ended = False

    async def next(self) -> bytes | None:
        """The next non-empty piece of the body, or None at its end."""
        while not self.ended:
            if self.left is not None and self.left <= 0:
                self.ended = True
                break
            size = READ_SIZE if self.left is None else min(READ_SIZE, self.left)
            data = await self.reader.read(size)
            if not data:
                if self.chunked is not None or self.left is not None:
                    raise asyncio.IncompleteReadError(b"", None)
                self.ended = True
                break
            if self.chunked is not None:
                data = self.chunked.feed(data)
                if self.chunked.done:
                    self.ended = True
            elif self.left is not None:
                self.left -= len(data)
            if data:
                return data
        return None


async def connect(port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    """A new connection to the engine on loopback, one per request (the tests replace it)."""
    return await asyncio.open_connection(ENGINE_HOST, port, limit=MAX_HEAD_BYTES)


class Client:
    """The requests of one run against the engine on loopback, timed with one t0."""

    def __init__(self, port: int, model: str | None, salt: str | None, timeout_s: float) -> None:
        self.port = port
        self.model = model
        self.salt = salt
        self.timeout_s = timeout_s
        self.t0 = clock()
        self.connected: list[float] = []  # each new connection's connect time, s from t0

    async def send(self, req: dict[str, Any], rec: Record, job: Job) -> Record:
        """Stream one request into `rec`, as the bench client's `send` does: failures are
        recorded, not raised; only the run's cancel goes on (the record ABORTED); its own
        timeout ends it TIMEOUT. A completed record stays OK whatever follows."""
        writer: asyncio.StreamWriter | None = None
        # Stamped where the bench stamps it: before the body is encoded (httpx encodes it
        # inside `stream`) and before the connection (the Lab's: a new one per request).
        rec.sent_at_s = clock() - self.t0
        handle = asyncio.get_running_loop().call_later(self.timeout_s, job.time_out)
        try:
            body = request_body(req["payload"], self.model, self.salt)
            head = request_head(req["endpoint"], self.port, len(body))
            reader, writer = await connect(self.port)
            self.connected.append(clock() - self.t0)
            rec.conn = len(self.connected) - 1
            rec.wire_at_s = clock() - self.t0
            writer.write(head + body)
            await writer.drain()
            status, headers = await read_head(reader)
            rec.headers_at_s = clock() - self.t0
            rec.http_status = status
            stream = Body(reader, headers)
            if 200 <= status < 300:
                await self._consume(stream, rec, charset_of(headers.get("content-type", "")))
            else:
                rec.status = "error"
                rec.error = _error_from_body(await self._read_all(stream))
        except asyncio.CancelledError:
            if job.timed_out and not job.aborted:
                if rec.status != "ok":
                    rec.status = "timeout"
                    rec.error = f"no complete response within {self.timeout_s:g}s"
            else:
                if rec.status != "ok":
                    rec.status = "aborted"
                    rec.error = "cancelled"
                raise
        except (OSError, EOFError, ValueError, asyncio.LimitOverrunError) as e:
            if rec.status != "ok":
                rec.status = "error"
                rec.error = f"{type(e).__name__}: {e}"[:MAX_ERROR_CHARS]
        finally:
            handle.cancel()
            if rec.finished_at_s is None:
                rec.finished_at_s = clock() - self.t0
            if writer is not None:  # at [DONE]: the Lab's client left each connection there
                with contextlib.suppress(Exception):
                    writer.close()
        return rec

    async def _consume(self, body: Body, rec: Record, encoding: str) -> None:
        text = codecs.getincrementaldecoder(encoding)(errors="replace")
        lines = LineDecoder()
        stream = Stream(rec)
        while True:
            piece = await body.next()
            if piece is None:
                break
            if rec.first_byte_at_s is None:
                rec.first_byte_at_s = clock() - self.t0
            decoded = text.decode(piece)
            if not decoded:
                continue
            for line in lines.decode(decoded):
                stream.line(line, clock() - self.t0)
                if stream.finished:
                    return
        tail = text.decode(b"", True)
        rest = lines.decode(tail) if tail else []
        for line in [*rest, *lines.flush()]:
            stream.line(line, clock() - self.t0)
            if stream.finished:
                return
        stream.end(clock() - self.t0)

    async def _read_all(self, body: Body) -> bytes:
        got: list[bytes] = []
        size = 0
        while size < MAX_ERROR_BODY:
            piece = await body.next()
            if piece is None:
                break
            got.append(piece)
            size += len(piece)
        return b"".join(got)
