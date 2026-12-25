"""C10's bare-engine arm B: a load client run on the serving pod itself, against the engine on
loopback (docs/phase1-m4-spec.md §4 C10, §5 "Load test"; the owner's decision of
2026-12-12T18:42Z: rules (a) and (c) judged against "a bare-engine arm on the same pod (the
note's choice 3 arm: loopback client on the pod, the Lab's request body)"). The pass limits
that compare against it, and the texts, are the package of 2026-12-12, approved by the owner
on 2026-12-13T03:39:01Z (§9 item 28; `m4_c10_judge`); this module only measures.

Standard library only, one file, nothing imported from the repository: the pod has neither
the repository nor its packages. The driver sends it for every repetition over the
manager's SSH and the pod runs it from stdin, writing no file on the pod (`ssh_script`,
`frame_input`). It needs CPython `MIN_PYTHON` or newer; the loader refuses an older one
with one `LOOM-C10-BARE-REFUSED` line before it compiles the program.

How it is started (`ssh_script(mode, run_id)`, then `frame_input(source, data)`): the SSH
session runs `bash -s`, whose stdin is the channel. The script's lines find the image's
python3 (PID 1's PATH first, as serve_engine.sh does, else root's), `cd /`, and `exec` it
as `python3 -I -B -c <LOADER> <mode> <run id>`; bash reads a script from a pipe one byte at
a time, so python's stdin starts right after that line. The loader reads one frame from
stdin: a header line (`LOOM-C10-BARE-IN <protocol> <source bytes> <source sha256> <data
bytes>`), this file's text, then the data as JSON (`M4_DATA`: the requests and the
schedule, the direct path's fields). It checks the sha256 and runs the text as `__main__`.
Not `python3 -`: that reads stdin to its end before it runs anything, which would close
the lifeline below. The data never goes in argv.

After the frame, stdin stays open for the whole run and is the lifeline: when it closes
(the SSH session lost, the driver gone) or any byte arrives on it, the run stops at once,
so a lost session leaves no client running on the pod. So the driver keeps ssh's stdin
open until the program has printed its result. SIGTERM, SIGINT and SIGHUP stop it too
(`c10-bare-stop <run id>` sends SIGTERM to that run's process, found by its command line:
no pid file, no file at all), and a hard deadline ends it if all else fails: the loop is
cancelled at start wait + duration + drain + `DEADLINE_SLACK_S`, and the process exits
`HARD_KILL_GRACE_S` after that whatever the loop does.

Modes (argv: `<mode> <run id>`):

- `c10-bare`: one repetition. The repetition's requests (the request set's body exactly as
  it is, as the bench's client sends it: `stream`, usage once at the end, the model; plus
  the repetition's fresh `cache_salt`) to plain HTTP `127.0.0.1:<engine_port>` (8000) at
  the paired repetitions' arrival times from `start_at_unix`, one new connection per
  request, closed at `[DONE]` (the Lab's way: the Lab's client of October left each
  connection at `[DONE]`). The open loop is the bench's (`loom_bench.loadgen.native.
  run_open_loop`): `max_inflight` slots, a saturated count, nothing sent after
  `duration_s`, `drain_timeout_s` for what is in flight, then those are cancelled
  (aborted). Each request's times are the bench client's (`loom_bench.client.
  openai_stream`): the send stamped just before the request (here: before its connect,
  as the Lab's new connection per request), the first token at the first SSE line of a
  chunk with content text or other generated tokens, each later one's gap (ITL), the end
  at `[DONE]`; TTFT, TPOT and tok/s as `loom_bench.records` and `loom_bench.metrics.
  summary` define them. The output has the direct client's shape (`m4_c10_direct.outcome`):
  the summary (the bench's `RunSummary` fields), send lag, loop lag, CPU slices, counts,
  the per-request rows (`REQUEST_FIELDS`, the direct client's), plus B's own: the
  `cpu.stat` of the cgroup this process sees at `/sys/fs/cgroup` at the run's start and
  end (information only: B's throttling check reads the engine cgroup's `nr_throttled`
  from the pod sampler's lines, `m4_pod_checks.bare_window_summary`), the python version
  and this file's sha256. `path` is "bare".
- `c10-bare-preflight`: the data's requests (3) one after the other, each on a new
  connection, with the salt: their statuses, whether each had a first token, cached
  prompt tokens read, the salt accepted or refused (one more request without it when a
  salted one got a 400), the python version, the sha256, the cgroup file read.
- `c10-bare-stop`: SIGTERM to the processes whose command line is a `c10-bare` or
  `c10-bare-preflight` run of that run id (never itself), SIGKILL after `STOP_WAIT_S`.

What it prints (stdout; `read_output` reads it back): `LOOM-C10-BARE-READY <run id> <python
version> <sha256>` once the frame is loaded; then one result block, `LOOM-C10-BARE-BEGIN <run
id> <gzip bytes> <sha256 of the gzip bytes>`, the gzip of the JSON result in base64 lines,
`LOOM-C10-BARE-END <run id>`; or one `LOOM-C10-BARE-REFUSED <reason>` line. A repetition
(`c10-bare`) holds all of it, the READY line included, until its window and drain end (or
its stop), so nothing crosses the SSH session while it measures (the package of
2026-12-12). A stopped run's result is `{"stopped": true, "why": ...}`. The client never
prints a prompt or the salt itself, but a request's error keeps up to `MAX_ERROR_CHARS` of
the engine's own error text, which may echo request fields; a failure of the client
prints only its exception's type.

The per-repetition result also holds `longest_chunk_gap_ms` (`longest_chunk_gap_ms`, as
`m4_c10_direct` reports it for the gateway and direct repetitions, but over B's window and
drain, `chunk_gap_window`).

How a response is read (`Reply`, since 2026-12-25): parsed in the socket's data callback, with
no reader object and no task wake-up per chunk, so a step's chunks cost the client less CPU
and each is stamped nearer to its arrival. Every stamp is still taken at the same point of
the protocol: the send before the body is encoded, the wire just before the write, the
headers once the response head is parsed, the first byte at the first body bytes, each token
as its SSE line is parsed, the end at `[DONE]`. The headers', first byte's and tokens' stamps
no longer wait for the request's task to wake after the loop has read the socket.

It also holds `client_load` (`load_records`), information only: each loop-lag sample with its
time, the chunks' bursts, chunks per loop turn, and the client's CPU time and wait for a CPU.

Changes after the trial pod (the package of 2026-12-12, approved 2026-12-13): this module
and the judge's B parts change only to fix a fault the trial's plumbing checks found, each
fault named in the record with its evidence; never because of the trial's TTFT, TPOT or
tok/s figures. The one exception is the change above, the owner's own decision by name
(M4 spec §9 item 44). The stub agreement test runs on the client as it ships.

Nothing in it may share code with the bench by import, so its tests pin the timing points,
the body, the open loop and the summary against the bench's and `m4_c10_direct`'s own
(`services/devstack/tests/test_devstack_m4_c10_bare*.py`).
"""

from __future__ import annotations

import asyncio
import base64
import codecs
import contextlib
import gzip
import hashlib
import json
import math
import os
import re
import signal
import sys
import threading
import time
from array import array
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable, Sequence
from itertools import pairwise
from typing import Any

# The oldest python3 the client runs on: the serving pod's interpreter as the repository
# assumes it (services/podproxy/src/loom_podproxy/bundle.py TARGET_PYTHON "3.12": "vLLM
# images ship CPython 3.12"; config/serving-artifacts.lock's `python` is that bundle's wheel
# target, not a check of the pod). The package's item 28 (approved 2026-12-13): "CPython
# 3.12 or newer", the stricter reading in place of this build's earlier 3.10 hedge. Nothing
# checks the pod's python3 before B's preflight records it (NOT KNOWN until then); an older
# one refuses every B run, a test-client fault (1) on every repetition.
MIN_PYTHON = (3, 12)
PROTOCOL = "1"
FRAME_IN = "LOOM-C10-BARE-IN"
READY = "LOOM-C10-BARE-READY"
BEGIN = "LOOM-C10-BARE-BEGIN"
END = "LOOM-C10-BARE-END"
REFUSED = "LOOM-C10-BARE-REFUSED"
RUN_MODES = ("c10-bare", "c10-bare-preflight")
STOP_MODE = "c10-bare-stop"
MODES = (*RUN_MODES, STOP_MODE)
RUN_ID = re.compile(r"^[a-z0-9-]{8,64}$")
PATH = "bare"

ENGINE_HOST = "127.0.0.1"  # never anything else: the bare arm is loopback only
ENGINE_PORT = 8000
API_PREFIX = "/v1"
API_PATHS = {"chat": "/chat/completions", "completions": "/completions"}  # the bench's
USER_AGENT = "loom-m4-c10-bare/1"
MAX_ERROR_CHARS = 500  # the bench client's
MAX_ERRORS = 5  # m4_c10_direct's
CPU_SLICE_S = 5.0  # m4_c10_direct's
LOOP_LAG_TICK_S = 0.01  # the bench's open loop
DEADLINE_SLACK_S = 60.0  # m4_c10_direct's: past start + duration + drain
HARD_KILL_GRACE_S = 15.0  # past the loop's deadline: the process exits whatever it does
MAX_START_WAIT_S = 120.0  # a start further ahead is refused (the driver leads by 20 s)
PREFLIGHT_SLACK_S = 30.0
STOP_WAIT_S = 10.0
READ_SIZE = 65536
MAX_HEAD_BYTES = 65536
HEAD_END = b"\r\n\r\n"
MAX_ERROR_BODY = 65536
FRAME_HEAD_MAX = 512
OUT_LINE = 76  # base64 line length
PERCENTILES = {"p50": 50.0, "p90": 90.0, "p95": 95.0, "p99": 99.0}  # the bench's
STATUSES = ("ok", "error", "timeout", "aborted")  # the bench's RequestStatus, in order
# A row per request in the output's `requests`, the direct client's fields (times in ms from
# the run's t0, to the µs; None when not reached). `x_request_id` is None (no gateway),
# `new_conn` always true (one connection per request), `conn` the connection's index,
# `min_rtt_ms` None (loopback: not read).
REQUEST_FIELDS = (
    "request_id", "x_request_id", "status", "http_status", "warmup", "scheduled_ms",
    "sent_ms", "wire_ms", "headers_ms", "first_byte_ms", "first_token_ms", "last_token_ms",
    "done_ms", "prompt_tokens", "completion_tokens", "cached_tokens", "new_conn", "conn",
    "min_rtt_ms",
)  # fmt: skip
# `load_records`: chunks less than this apart are one burst. Read by nobody but whoever lays
# the late ticks over the engine's steps; no rule reads it. The operator's number: on the
# paid pods a step came every 26 to 37 ms, and the client took a step's chunks in within
# about 3 to 4 ms (an estimate, 55 chunks at 70 µs; not observed there), so any value between
# those two finds the same bursts.
BURST_GAP_S = 0.005
SCHEDSTAT = "/proc/self/schedstat"  # Linux: this thread's run time, wait for a CPU (ns), slices
CGROUP_CPU_STAT = ("/sys/fs/cgroup/cpu.stat", "/sys/fs/cgroup/cpu/cpu.stat")  # v2, then v1
# httpx's line splitting (`httpx._decoders.LineDecoder`): str.splitlines' line ends.
NEWLINE_CHARS = "\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"

# The program the SSH session's python3 runs with `-c`: reads the frame from stdin, checks
# it and runs this file as `__main__`. Python 2 syntax up to the version check, so an old
# interpreter refuses with one line; no single quote (it sits in one on the shell line).
_LOADER_TEMPLATE = """import sys
if sys.version_info < (@MAJOR@, @MINOR@):
    _v = sys.version.split()[0]
    sys.stdout.write("@REFUSED@ python " + _v + " is older than @MAJOR@.@MINOR@\\n")
    sys.stdout.flush()
    sys.exit(3)
import hashlib, json
def _read(n):
    b = sys.stdin.buffer.read(n)
    if len(b) != n:
        sys.stdout.write("@REFUSED@ the input ended inside its frame\\n")
        sys.stdout.flush()
        sys.exit(3)
    return b
_h = sys.stdin.buffer.readline(@HEAD_MAX@).decode("ascii", "replace").split()
if len(_h) != 5 or _h[0] != "@FRAME_IN@" or _h[1] != "@PROTOCOL@":
    sys.stdout.write("@REFUSED@ no input frame\\n")
    sys.stdout.flush()
    sys.exit(3)
_src = _read(int(_h[2]))
if hashlib.sha256(_src).hexdigest() != _h[3]:
    sys.stdout.write("@REFUSED@ the program does not match its sha256\\n")
    sys.stdout.flush()
    sys.exit(3)
_g = {"__name__": "__main__", "__builtins__": __builtins__,
      "M4_DATA": json.loads(_read(int(_h[4])).decode("utf-8")),
      "M4_SOURCE_SHA256": _h[3], "M4_LIFELINE": True}
sys.argv[0] = "m4_c10_bare"
exec(compile(_src, "m4_c10_bare.py", "exec"), _g)
"""


def loader(min_python: tuple[int, int] = MIN_PYTHON) -> str:
    """The loader's text for `min_python` (`LOADER`: for `MIN_PYTHON`)."""
    return (
        _LOADER_TEMPLATE.replace("@MAJOR@", str(min_python[0]))
        .replace("@MINOR@", str(min_python[1]))
        .replace("@REFUSED@", REFUSED)
        .replace("@HEAD_MAX@", str(FRAME_HEAD_MAX))
        .replace("@FRAME_IN@", FRAME_IN)
        .replace("@PROTOCOL@", PROTOCOL)
    )


LOADER = loader()


def clock() -> float:
    """Every time stamp of a request (the bench's clock, `time.perf_counter()`)."""
    return time.perf_counter()


# ---------------------------------------------------------------------------- the driver side


def source_bytes() -> bytes:
    """This file's bytes, as the driver sends them (and as the pod reports their sha256)."""
    with open(__file__, "rb") as f:
        return f.read()


def check_run(mode: str, run_id: str) -> None:
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    if not RUN_ID.match(run_id):
        raise ValueError("a run id is 8-64 of [a-z0-9-]")


def ssh_script(mode: str, run_id: str) -> str:
    """The lines the SSH session's `bash -s` reads before the frame (module docstring).
    Each line either succeeds or exits, so bash never reads the frame as commands."""
    check_run(mode, run_id)
    return (
        "cd / || exit 97\n"
        "py=\"$(PATH=\"$(tr '\\0' '\\n' 2>/dev/null </proc/1/environ"
        " | sed -n 's/^PATH=//p' | head -n 1)\"; command -v python3)\" || py=\n"
        '[ -n "$py" ] || py="$(command -v python3)" || py=\n'
        f'[ -n "$py" ] || {{ echo "{REFUSED} no python3 on the pod"; exit 3; }}\n'
        f"exec \"$py\" -I -B -c '{LOADER}' {mode} {run_id}\n"
    )


def frame_input(source: bytes, data: Any) -> bytes:
    """What follows `ssh_script` on the session's stdin: the frame the loader reads."""
    body = json.dumps(data, separators=(",", ":")).encode("utf-8")
    sha = hashlib.sha256(source).hexdigest()
    head = f"{FRAME_IN} {PROTOCOL} {len(source)} {sha} {len(body)}\n".encode("ascii")
    return head + source + body


def read_output(stdout: str, run_id: str) -> dict[str, Any]:
    """The program's stdout read back: `ready` ({"python", "sha256"} from the READY line,
    or None), `refused` (the first refusal's reason, or None), `result` (the decoded JSON
    object of `run_id`'s result block, or None) and `problem` (why there is no result:
    no block, a block cut short, a length or sha256 that does not match, not JSON; None
    with a result). Never raises on what the pod printed."""
    out: dict[str, Any] = {"ready": None, "refused": None, "result": None, "problem": None}
    lines = stdout.splitlines()
    begin_at = None
    for i, line in enumerate(lines):
        parts = line.split()
        if not parts:
            continue
        if parts[0] == READY and len(parts) == 4 and parts[1] == run_id:
            out["ready"] = {"python": parts[2], "sha256": parts[3]}
        elif parts[0] == REFUSED and out["refused"] is None:
            out["refused"] = line[len(REFUSED) :].strip()
        elif parts[0] == BEGIN and len(parts) == 4 and parts[1] == run_id and begin_at is None:
            begin_at = i
    if begin_at is None:
        out["problem"] = "no result block"
        return out
    head = lines[begin_at].split()
    try:
        size = int(head[2])
    except ValueError:
        out["problem"] = "a result block without its length"
        return out
    body: list[str] = []
    for line in lines[begin_at + 1 :]:
        if line.split()[:2] == [END, run_id]:
            break
        body.append(line.strip())
    else:
        out["problem"] = "a result block without its end line"
        return out
    try:
        packed = base64.b64decode("".join(body), validate=True)
    except ValueError:
        out["problem"] = "a result block that is not base64"
        return out
    if len(packed) != size or hashlib.sha256(packed).hexdigest() != head[3]:
        out["problem"] = "a result block whose length or sha256 does not match"
        return out
    try:
        result = json.loads(gzip.decompress(packed).decode("utf-8"))
    except (OSError, EOFError, ValueError):
        out["problem"] = "a result block that is not gzip of JSON"
        return out
    if not isinstance(result, dict):
        out["problem"] = "a result that is not a JSON object"
        return out
    out["result"] = result
    return out


def pack_result(run_id: str, result: dict[str, Any]) -> str:
    """The result block `read_output` reads."""
    raw = json.dumps(result, separators=(",", ":"), default=str).encode("utf-8")
    packed = gzip.compress(raw, mtime=0)
    text = base64.b64encode(packed).decode("ascii")
    rows = [text[i : i + OUT_LINE] for i in range(0, len(text), OUT_LINE)]
    sha = hashlib.sha256(packed).hexdigest()
    return "\n".join([f"{BEGIN} {run_id} {len(packed)} {sha}", *rows, f"{END} {run_id}"]) + "\n"


# ---------------------------------------------------------------------------- the request


def request_body(payload: dict[str, Any], model: str | None, cache_salt: str | None) -> bytes:
    """The bytes the bench's client sends for the set's `payload` (`openai_stream.send`:
    `stream`, `stream_options.include_usage` added to what the set holds, the model), with
    `cache_salt` added first as `m4_c10_direct.prepared` adds it; httpx's JSON encoding
    (`httpx._content.encode_json`)."""
    body = dict(payload)
    if cache_salt:
        body["cache_salt"] = cache_salt
    body["stream"] = True
    body["stream_options"] = {**body.get("stream_options", {}), "include_usage": True}
    if model is not None:
        body["model"] = model
    return json.dumps(body, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )


def request_head(endpoint: str, port: int, length: int) -> bytes:
    """The request line and headers: the bench's (`Accept: text/event-stream`,
    `Accept-Encoding: identity`, JSON), no `Authorization` (the Lab's runs sent none) and
    no `Connection` header (HTTP/1.1's default, as the Lab's client)."""
    path = API_PREFIX + API_PATHS[endpoint]
    return (
        f"POST {path} HTTP/1.1\r\n"
        f"Host: {ENGINE_HOST}:{port}\r\n"
        "Accept: text/event-stream\r\n"
        "Accept-Encoding: identity\r\n"
        f"User-Agent: {USER_AGENT}\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {length}\r\n"
        "\r\n"
    ).encode("ascii")


class Record:
    """One request as the client saw it: the bench's `RequestRecord` fields (times in s from
    the run's t0) and its derived figures, plus this client's transport times."""

    __slots__ = (
        "cached_prompt_tokens",
        "completion_tokens",
        "conn",
        "error",
        "expected_prompt_tokens",
        "finish_reason",
        "finished_at_s",
        "first_byte_at_s",
        "first_token_at_s",
        "headers_at_s",
        "http_status",
        "itl_s",
        "max_tokens",
        "prompt_tokens",
        "request_id",
        "scheduled_at_s",
        "sent_at_s",
        "status",
        "warmup",
        "wire_at_s",
    )

    def __init__(
        self,
        request_id: str,
        sent_at_s: float,
        scheduled_at_s: float | None = None,
        expected_prompt_tokens: int | None = None,
        max_tokens: int | None = None,
    ) -> None:
        self.request_id = request_id
        self.status = "aborted"  # until the send completes it, as the bench's new_record
        self.sent_at_s = sent_at_s
        self.scheduled_at_s = scheduled_at_s
        self.first_token_at_s: float | None = None
        self.finished_at_s: float | None = None
        self.itl_s: list[float] = []
        self.prompt_tokens: int | None = None
        self.completion_tokens: int | None = None
        self.cached_prompt_tokens: int | None = None
        self.expected_prompt_tokens = expected_prompt_tokens
        self.max_tokens = max_tokens
        self.finish_reason: str | None = None
        self.http_status: int | None = None
        self.error: str | None = None
        self.warmup = False
        self.wire_at_s: float | None = None
        self.headers_at_s: float | None = None
        self.first_byte_at_s: float | None = None
        self.conn: int | None = None

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    @property
    def ttft_s(self) -> float | None:
        if self.first_token_at_s is None:
            return None
        return self.first_token_at_s - self.sent_at_s

    @property
    def e2e_s(self) -> float | None:
        if self.finished_at_s is None:
            return None
        return self.finished_at_s - self.sent_at_s

    @property
    def queue_delay_s(self) -> float | None:
        if self.scheduled_at_s is None:
            return None
        return self.sent_at_s - self.scheduled_at_s

    @property
    def tpot_s(self) -> float | None:
        ttft, e2e, n = self.ttft_s, self.e2e_s, self.completion_tokens
        if ttft is None or e2e is None or n is None or n < 2:
            return None
        return (e2e - ttft) / (n - 1)


# ---------------------------------------------------------------------------- the stream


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


def parse_head(raw: bytes) -> tuple[int, dict[str, str]]:
    """The status and the headers (names in lower case, repeats joined with ", ") of one
    response head, its blank line included."""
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
    return status, headers


class Reply(asyncio.Protocol):
    """One response, read and parsed in the socket's data callback: the head, the body's
    framing (chunked, by length, or to the close), the text decoding and the SSE lines into
    the record, each stamped as its line is parsed. No reader object and no task wake-up per
    chunk: the request's task sleeps on `done` until the record is final, or `error` holds
    what ended the reading. Until 2026-12-25 an `asyncio.StreamReader` and the task did this
    (M4 spec §9 item 44); the same bytes give the same record, but for the times and three
    cases (`test_devstack_m4_c10_bare_read.py`, against a frozen copy of that read path): the
    whole answer, or part of it, in the same loop turn as the request's timeout is now kept
    (it was lost), and a write that fails at once is told by its own error's text.

    Nothing is parsed before `start` (the request is written): what comes earlier is held."""

    def __init__(self) -> None:
        self.done: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.error: Exception | None = None
        self.stream: Stream | None = None  # set by `start`
        self.t0 = 0.0
        self.buf = b""  # the head as it arrives (and what came before `start`)
        self.eof = False
        self.lost: Exception | None = None
        self.in_body = False
        self.chunked: ChunkedDecoder | None = None
        self.left: int | None = None
        self.error_body: list[bytes] | None = None  # the body of a response that is not 2xx
        self.error_size = 0
        self.text: codecs.IncrementalDecoder | None = None
        self.lines = LineDecoder()

    def start(self, rec: Record, t0: float) -> None:
        """The request is on its way: read its response into `rec`, timed from `t0`."""
        self.t0 = t0
        self.stream = Stream(rec)
        if self.lost is not None:
            self.finish(self.lost)
            return
        early, self.buf = self.buf, b""
        if early:
            self.data_received(early)
        if self.eof:
            self.eof_received()

    def finish(self, error: Exception | None = None) -> None:
        if not self.done.done():
            self.error = error
            self.done.set_result(None)

    # -- asyncio.Protocol

    def data_received(self, data: bytes) -> None:
        if self.done.done():
            return
        if self.stream is None:
            self.buf += data
            return
        try:
            if self.in_body:
                self._body(data, self.stream)
            else:
                self._head(data, self.stream)
        except Exception as e:  # raised in the request's task, where `send` sorts it
            self.finish(e)

    def eof_received(self) -> bool:
        self.eof = True
        if self.stream is not None and not self.done.done():
            try:
                if not self.in_body:
                    raise asyncio.IncompleteReadError(self.buf, None)
                if self.chunked is not None or self.left is not None:
                    raise asyncio.IncompleteReadError(b"", None)
                self._end(self.stream)
            except Exception as e:
                self.finish(e)
        return True  # the connection stays open until `send` closes it

    def connection_lost(self, exc: Exception | None) -> None:
        if exc is None:
            self.eof_received()
        elif self.stream is None:
            self.lost = exc
        else:
            self.finish(exc)

    # -- the response

    def _head(self, data: bytes, stream: Stream) -> None:
        self.buf += data
        while True:
            at = self.buf.find(HEAD_END)
            if at < 0:
                seen = len(self.buf) + 1 - len(HEAD_END)
                if seen > MAX_HEAD_BYTES:  # asyncio's `readuntil`, its limit and its words
                    raise asyncio.LimitOverrunError(
                        "Separator is not found, and chunk exceed the limit", seen
                    )
                return
            if at > MAX_HEAD_BYTES:
                raise asyncio.LimitOverrunError(
                    "Separator is found, but chunk is longer than limit", at
                )
            at += len(HEAD_END)
            raw, self.buf = self.buf[:at], self.buf[at:]
            status, headers = parse_head(raw)
            if not 100 <= status < 200:
                break
        rec = stream.rec
        rec.headers_at_s = clock() - self.t0
        rec.http_status = status
        length = headers.get("content-length")
        if "chunked" in headers.get("transfer-encoding", "").lower():
            self.chunked = ChunkedDecoder()
        elif length is not None:
            self.left = int(length)
        if 200 <= status < 300:
            encoding = charset_of(headers.get("content-type", ""))
            self.text = codecs.getincrementaldecoder(encoding)(errors="replace")
        else:
            self.error_body = []
        self.in_body = True
        rest, self.buf = self.buf, b""
        if self.left is not None and self.left <= 0:
            self._end(stream)
        elif rest:
            self._body(rest, stream)

    def _body(self, data: bytes, stream: Stream) -> None:
        """The body's next bytes, at most `READ_SIZE` at a time."""
        if len(data) > READ_SIZE:
            for i in range(0, len(data), READ_SIZE):
                self._body(data[i : i + READ_SIZE], stream)
                if self.done.done():
                    return
            return
        ended = False
        if self.chunked is not None:
            data = self.chunked.feed(data)
            ended = self.chunked.done
        elif self.left is not None:
            data = data[: self.left]
            self.left -= len(data)
            ended = self.left <= 0
        if data:
            self._piece(data, stream)
        if ended and not self.done.done():
            self._end(stream)

    def _piece(self, data: bytes, stream: Stream) -> None:
        if self.text is None:
            assert self.error_body is not None
            self.error_body.append(data)
            self.error_size += len(data)
            if self.error_size >= MAX_ERROR_BODY:
                self._end(stream)
            return
        rec, t0 = stream.rec, self.t0
        if rec.first_byte_at_s is None:
            rec.first_byte_at_s = clock() - t0
        decoded = self.text.decode(data)
        if not decoded:
            return
        for line in self.lines.decode(decoded):
            stream.line(line, clock() - t0)
            if stream.finished:
                self.finish()
                return

    def _end(self, stream: Stream) -> None:
        """The body is over: an error's message, or a stream without `[DONE]`."""
        if self.text is None:
            stream.rec.status = "error"
            stream.rec.error = _error_from_body(b"".join(self.error_body or []))
            self.finish()
            return
        tail = self.text.decode(b"", True)
        rest = self.lines.decode(tail) if tail else []
        for line in [*rest, *self.lines.flush()]:
            stream.line(line, clock() - self.t0)
            if stream.finished:
                break
        else:
            stream.end(clock() - self.t0)
        self.finish()


async def connect(port: int) -> tuple[Reply, asyncio.Transport]:
    """A new connection to the engine on loopback, one per request (the tests replace it)."""
    loop = asyncio.get_running_loop()
    transport, reply = await loop.create_connection(Reply, ENGINE_HOST, port)
    return reply, transport


class Job:
    """A request's task, and why it was cancelled: its timeout or the run (aborted)."""

    __slots__ = ("aborted", "task", "timed_out")

    def __init__(self) -> None:
        self.task: asyncio.Task[Any] | None = None
        self.timed_out = False
        self.aborted = False

    def time_out(self) -> None:
        if self.task is not None and not self.task.done():
            self.timed_out = True
            self.task.cancel()

    def abort(self) -> None:
        if self.task is not None and not self.task.done():
            self.aborted = True
            self.task.cancel()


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
        transport: asyncio.Transport | None = None
        # Stamped where the bench stamps it: before the body is encoded (httpx encodes it
        # inside `stream`) and before the connection (the Lab's: a new one per request).
        rec.sent_at_s = clock() - self.t0
        handle = asyncio.get_running_loop().call_later(self.timeout_s, job.time_out)
        try:
            body = request_body(req["payload"], self.model, self.salt)
            head = request_head(req["endpoint"], self.port, len(body))
            reply, transport = await connect(self.port)
            self.connected.append(clock() - self.t0)
            rec.conn = len(self.connected) - 1
            rec.wire_at_s = clock() - self.t0
            transport.write(head + body)
            reply.start(rec, self.t0)
            await reply.done
            if reply.error is not None:
                raise reply.error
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
            if transport is not None:  # at [DONE]: the Lab's client left each connection there
                with contextlib.suppress(Exception):
                    transport.close()
        return rec


# ---------------------------------------------------------------------------- figures


def percentile(values: list[float], q: float) -> float:
    """numpy's `percentile(values, q, method="linear")` (the bench's `stats.percentile`),
    its arithmetic step by step (`numpy.lib._function_base_impl`: the virtual index
    (n - 1) * q / 100, its floor and gamma, `_lerp`)."""
    xs = sorted(float(v) for v in values)
    n = len(xs)
    if not n:
        raise ValueError("no values")
    virtual = (n - 1) * (q / 100)
    lo = math.floor(virtual)
    if lo >= n - 1:
        return xs[-1]
    if lo < 0:
        return xs[0]
    gamma = virtual - lo
    a, b = xs[lo], xs[lo + 1]
    diff = b - a
    if gamma >= 0.5:
        return b - diff * (1 - gamma)
    return a + diff * gamma


def distribution(values: list[float]) -> dict[str, Any]:
    """The bench's `Distribution.of`: n, mean, min, p50, p90, p95, p99, max."""
    if not values:
        return {"n": 0, "mean": None, "min": None, **dict.fromkeys(PERCENTILES), "max": None}
    return {
        "n": len(values),
        "mean": math.fsum(values) / len(values),
        "min": min(values),
        **{k: percentile(values, q) for k, q in PERCENTILES.items()},
        "max": max(values),
    }


def _ms(values: list[float | None]) -> list[float]:
    return [v * 1000 for v in values if v is not None]


def summarize(records: list[Record], window_s: float, gpus: int) -> dict[str, Any]:
    """The bench's `summarize_run(records, window_s=..., gpus=...)` as JSON
    (`RunSummary.model_dump(mode="json")`), without an SLO, server or GPU metrics."""
    if gpus < 1:
        raise ValueError("gpus must be >= 1")
    if window_s <= 0:
        raise ValueError(f"measurement window must be positive, got {window_s}")
    measured = [r for r in records if not r.warmup]
    counts = {s: 0 for s in STATUSES}
    for r in measured:
        counts[r.status] += 1
    attempted = counts["ok"] + counts["error"] + counts["timeout"]
    failed = counts["error"] + counts["timeout"]
    ok = [r for r in measured if r.ok]
    out_tokens = sum(r.completion_tokens or 0 for r in ok)
    in_tokens = sum(r.prompt_tokens or 0 for r in ok)
    missing_usage = sum(1 for r in ok if r.completion_tokens is None or r.prompt_tokens is None)
    cached = [r for r in ok if r.cached_prompt_tokens is not None and r.prompt_tokens]
    prompt_with_cache = sum(r.prompt_tokens or 0 for r in cached)
    cached_fraction = (
        sum(r.cached_prompt_tokens or 0 for r in cached) / prompt_with_cache
        if prompt_with_cache
        else None
    )
    per_request_tps = []
    for r in ok:
        e2e = r.e2e_s
        if r.completion_tokens is not None and e2e is not None and e2e > 0:
            per_request_tps.append(r.completion_tokens / e2e)
    tokens_per_chunk = [
        r.completion_tokens / (len(r.itl_s) + 1)
        for r in ok
        if r.completion_tokens and r.first_token_at_s is not None
    ]
    ttft = distribution(_ms([r.ttft_s for r in ok]))
    request_rate = len(ok) / window_s
    return {
        "n_total": len(measured),
        "n_warmup_excluded": len(records) - len(measured),
        "counts": counts,
        "error_rate": failed / attempted if attempted else None,
        "window_s": window_s,
        "gpus": gpus,
        "ttft_ms": ttft,
        "tpot_ms": distribution(_ms([r.tpot_s for r in ok])),
        "itl_ms": distribution(_ms([g for r in ok for g in r.itl_s])),
        "e2e_ms": distribution(_ms([r.e2e_s for r in ok])),
        "queue_delay_ms": distribution(_ms([r.queue_delay_s for r in ok])),
        "per_request_output_tok_s": distribution(per_request_tps),
        "throughput": {
            "request_rate": request_rate,
            "output_tok_s": out_tokens / window_s,
            "input_tok_s": in_tokens / window_s,
            "total_tok_s": (in_tokens + out_tokens) / window_s,
            "output_tok_s_per_gpu": out_tokens / window_s / gpus,
        },
        "tokens_per_chunk": distribution(tokens_per_chunk),
        "cached_prompt_fraction": cached_fraction,
        "requests_missing_usage": missing_usage,
        "slo": None,
        "goodput": None,
        "server": None,
        "gpu": None,
        "prefill_in_flight": (None if ttft["mean"] is None else request_rate * ttft["mean"] / 1000),
    }


def lag_summary_ms(lags_s: list[float]) -> dict[str, Any]:
    """The bench's `lag_summary_ms`: p50, p99 and max of loop-lag samples, in ms."""
    if not lags_s:
        return {"n": 0, "p50": None, "p99": None, "max": None}
    ms = [v * 1000 for v in lags_s]
    return {
        "n": len(ms),
        "p50": round(percentile(ms, 50), 3),
        "p99": round(percentile(ms, 99), 3),
        "max": round(max(ms), 3),
    }


def _at(v: float | None) -> float | None:
    return None if v is None else round(v * 1000, 3)


def request_rows(records: list[Record]) -> dict[str, Any]:
    """A row per request (`REQUEST_FIELDS`), times in ms from the run's t0 (one clock for
    the record and the transport, so `send_to_transport_spread_ms` is 0)."""
    rows = []
    for r in records:
        last = None
        if r.first_token_at_s is not None:
            last = r.first_token_at_s + sum(r.itl_s)
        rows.append(
            [
                r.request_id,
                None,
                r.status,
                r.http_status,
                bool(r.warmup),
                _at(r.scheduled_at_s),
                _at(r.sent_at_s),
                _at(r.wire_at_s),
                _at(r.headers_at_s),
                _at(r.first_byte_at_s),
                _at(r.first_token_at_s),
                _at(last),
                _at(r.finished_at_s),
                r.prompt_tokens,
                r.completion_tokens,
                r.cached_prompt_tokens,
                None if r.conn is None else True,
                r.conn,
                None,
            ]
        )
    joined = sum(1 for r in records if r.headers_at_s is not None)
    return {"fields": list(REQUEST_FIELDS), "rows": rows, "joined": joined,
            "send_to_transport_spread_ms": 0.0}  # fmt: skip


def sample_lists(records: list[Record], window: tuple[float, float]) -> dict[str, Any]:
    """`m4_c10_direct.sample_lists`' lists, in-window by the headers' time: headers and
    first byte from when the request went on the wire (ms); no RTT on loopback."""
    lo, hi = window
    inside = [r for r in records if r.headers_at_s is not None and lo <= r.headers_at_s < hi]
    start = [r.wire_at_s if r.wire_at_s is not None else r.sent_at_s for r in inside]
    return {
        "rtt_per_request_ms": [],
        "rtt_per_connection_ms": [],
        "headers_ms": [
            round((r.headers_at_s - t) * 1000, 3)
            for r, t in zip(inside, start, strict=True)
            if r.headers_at_s is not None
        ],
        "first_byte_ms": [
            round((r.first_byte_at_s - t) * 1000, 3)
            for r, t in zip(inside, start, strict=True)
            if r.first_byte_at_s is not None
        ],
        "new_connection_requests_in_window": sum(1 for r in inside if r.conn is not None),
    }


def longest_chunk_gap_ms(
    streams: Iterable[tuple[float | None, Sequence[float], float | None]],
    window: tuple[float, float],
) -> float | None:
    """The longest all-stream chunk gap of a repetition (ms, to the µs): the longest time
    inside `window` (s from t0) when no measured stream got a chunk while at least one
    measured stream had its first token and was not done. `streams` holds each measured
    request's (first token, its later chunks' gaps (`itl_s`), done), in s from t0; a chunk
    is a chunk with content (its first token and each `itl_s` step). None when no measured
    stream had a first token. `m4_c10_direct.longest_chunk_gap_ms`, copied (this file
    imports nothing of the repository; the tests hold the two equal)."""
    lo, hi = window
    starts: list[tuple[float, float]] = []  # (first token, done) of each stream
    events: list[float] = []
    for first, itl, done in streams:
        if first is None:
            continue
        t = float(first)
        events.append(t)
        for g in itl:
            t += float(g)
            events.append(t)
        end = t if done is None else max(float(done), t)
        starts.append((float(first), end))
    if not starts:
        return None
    starts.sort()
    events.sort()
    best = 0.0
    reach = -math.inf  # the latest done of the streams started so far
    nxt = 0
    for i, a in enumerate(events):
        while nxt < len(starts) and starts[nxt][0] <= a:
            reach = max(reach, starts[nxt][1])
            nxt += 1
        b = events[i + 1] if i + 1 < len(events) else math.inf
        # In (a, b) no chunk comes and no stream starts (a first token is a chunk): the
        # time someone waits is from a to the earlier of b and the last of their ends.
        quiet = min(b, reach, hi) - max(a, lo)
        if quiet > best:
            best = quiet
    return round(best * 1000, 3)


def _errors(records: list[Record]) -> list[str]:
    seen: list[str] = []
    for r in records:
        e = (r.error or "")[:200]
        if e and e not in seen:
            seen.append(e)
        if len(seen) >= MAX_ERRORS:
            break
    return seen


def cgroup_cpu_stat() -> dict[str, Any] | None:
    """The `cpu.stat` (v2, else v1) of the cgroup this process sees, as integers, with its
    path; None when neither is readable. Information only (not the engine cgroup's
    counter that B's throttling check reads, which comes from the pod sampler)."""
    for path in CGROUP_CPU_STAT:
        try:
            with open(path) as f:
                text = f.read()
        except OSError:
            continue
        values: dict[str, Any] = {"path": path}
        for line in text.splitlines():
            key, _, value = line.strip().partition(" ")
            with contextlib.suppress(ValueError):
                values[key] = int(value)
        return values
    return None


def python_version() -> str:
    return ".".join(str(v) for v in sys.version_info[:3])


# ---------------------------------------------------------------------------- the run


class Run:
    """What stops a run: the first reason wins and cancels its main task."""

    def __init__(self) -> None:
        self.why: str | None = None
        self.task: asyncio.Task[Any] | None = None
        self.loop: asyncio.AbstractEventLoop | None = None

    def stop(self, why: str) -> None:
        if self.why is None:
            self.why = why
        if self.task is not None and not self.task.done():
            self.task.cancel()

    def stop_threadsafe(self, why: str) -> None:
        if self.loop is not None:
            with contextlib.suppress(RuntimeError):  # the loop has closed: nothing to stop
                self.loop.call_soon_threadsafe(self.stop, why)


class LoadLog:
    """What `load_records` needs from the running loop, information only: when each loop-lag
    sample was taken, when each loop turn began, and the CPU marks at the window's ends. Per
    turn one clock read and one append; per chunk nothing (their times are in the records)."""

    def __init__(self) -> None:
        self.t0 = 0.0
        self.lag_at = array("d")  # s from t0
        self.turns = array("d")  # the clock when `select` returned
        self.cpu: list[dict[str, Any]] = []
        self.handles: list[asyncio.TimerHandle] = []

    def watch_turns(self, loop: asyncio.AbstractEventLoop) -> bool:
        """Note when each turn of `loop` begins; False (no turns noted) on a loop without a
        selector, as Windows' default one (the tests)."""
        selector: Any = getattr(loop, "_selector", None)
        if selector is None:
            return False
        real, now, begun = selector.select, clock, self.turns.append

        def select(timeout: float | None = None) -> Any:
            events = real(timeout)
            begun(now())
            return events

        selector.select = select
        return True

    def begin(self, t0: float, window: tuple[float, float]) -> None:
        self.t0 = t0
        loop = asyncio.get_running_loop()
        self.handles = [loop.call_later(t0 + at - clock(), self.mark_cpu) for at in window]

    def mark_cpu(self) -> None:
        self.cpu.append({"at_s": round(clock() - self.t0, 6), **cpu_used()})

    def end(self) -> None:
        """The load is over; it may end before the window does: its last mark is taken now."""
        for h in self.handles:
            h.cancel()
        while len(self.cpu) < len(self.handles):
            self.mark_cpu()


def cpu_used() -> dict[str, Any]:
    """This process's CPU time so far (s) and how long its main thread, the loop's, has run
    and has waited for a CPU (ns, `SCHEDSTAT`; None where there is none)."""
    out: dict[str, Any] = {"cpu_s": round(time.process_time(), 6), "run_ns": None, "wait_ns": None}
    with contextlib.suppress(OSError, ValueError, IndexError), open(SCHEDSTAT) as f:
        values = [int(v) for v in f.read().split()]
        out.update(run_ns=values[0], wait_ns=values[1])
    return out


def _us_steps(times_s: Iterable[float]) -> list[int]:
    """Times in whole µs, the first as it is and each later one as its step from the one
    before (short numbers; adding them up gives the times back)."""
    us = [round(t * 1e6) for t in times_s]
    return us[:1] + [b - a for a, b in pairwise(us)]


def load_records(
    log: LoadLog, records: list[Record], lags_s: Sequence[float], window: tuple[float, float]
) -> dict[str, Any]:
    """The client's own load over the window, to lay its late ticks over the engine's steps
    afterwards (M4 spec §9 item 44). Information only: no rule reads it. Times are µs from t0
    (`_us_steps`), computed after the drain from what the run kept.

    - `lag`: every loop-lag sample behind `loop_lag_ms`: when it was taken, how late it was.
    - `bursts`: the content chunks of every request, warm-up ones included, as bursts (chunks
      less than `BURST_GAP_S` apart): when each began, how long it lasted, its chunks.
    - `chunks_per_turn`: how many loop turns took in 1, 2, ... content chunks, and the most in
      one turn; None without a selector to watch.
    - `cpu`: `cpu_used` at the window's two ends."""
    lo, hi = window
    chunks: list[float] = []
    for r in records:
        if r.first_token_at_s is None:
            continue
        t = r.first_token_at_s
        chunks.append(t)
        for g in r.itl_s:
            t += g
            chunks.append(t)
    chunks = sorted(t for t in chunks if lo <= t < hi)
    bursts: list[list[float]] = []  # first chunk, last chunk, chunks
    for t in chunks:
        if bursts and t - bursts[-1][1] < BURST_GAP_S:
            bursts[-1][1] = t
            bursts[-1][2] += 1
        else:
            bursts.append([t, t, 1])
    per_turn = None
    if log.turns:
        # The turn a chunk was taken in: the last one begun by its time (0.5 µs for the
        # rounding of the sums above; a turn's first chunk comes later than that).
        turn_of = Counter(bisect_right(log.turns, log.t0 + t + 5e-7) for t in chunks)
        counts = Counter(turn_of.values())
        per_turn = {
            "turns": {str(n): counts[n] for n in sorted(counts)},
            "max": max(counts, default=0),
        }
    return {
        "window_s": [lo, hi],
        "lag": {"at_us": _us_steps(log.lag_at), "late_us": [round(v * 1e6) for v in lags_s]},
        "bursts": {
            "gap_us": round(BURST_GAP_S * 1e6),
            "at_us": _us_steps(b[0] for b in bursts),
            "long_us": [round((b[1] - b[0]) * 1e6) for b in bursts],
            "chunks": [int(b[2]) for b in bursts],
        },
        "chunks_per_turn": per_turn,
        "cpu": log.cpu,
    }


async def _loop_lag(
    t0: float, window: tuple[float, float], out: list[float], at: array[float]
) -> None:
    """The bench's: every `LOOP_LAG_TICK_S`, how late the loop woke, in the window; `at`:
    when each sample was taken (s from t0)."""
    while True:
        due = time.perf_counter() + LOOP_LAG_TICK_S
        await asyncio.sleep(LOOP_LAG_TICK_S)
        now = time.perf_counter()
        if window[0] <= now - t0 < window[1]:
            out.append(max(0.0, now - due))
            at.append(now - t0)


async def _cpu_slices(tstart: float, out: list[tuple[float, float]]) -> None:
    """m4_c10_direct's: the process's CPU per `CPU_SLICE_S` slice, % of one core."""
    wall, cpu = time.perf_counter(), time.process_time()
    while True:
        await asyncio.sleep(CPU_SLICE_S)
        w, c = time.perf_counter(), time.process_time()
        if w > wall:
            out.append((w - tstart, 100.0 * (c - cpu) / (w - wall)))
        wall, cpu = w, c


async def _acquire_by(slots: asyncio.Semaphore, wait_s: float) -> bool:
    """A slot within `wait_s`, else False (no slot held). The run's own cancel goes on
    (`asyncio.wait` never raises the inner task's cancel, and never swallows the outer)."""
    getting = asyncio.ensure_future(slots.acquire())
    try:
        done, _ = await asyncio.wait({getting}, timeout=max(wait_s, 0.0))
    except BaseException:
        getting.cancel()
        raise
    if getting in done:
        return True
    getting.cancel()
    await asyncio.wait({getting})
    return not getting.cancelled() and getting.exception() is None


async def open_loop(d: dict[str, Any], client: Client) -> dict[str, Any]:
    """The bench's `run_open_loop` over this client: `requests[i]` at `arrivals[i]` s after
    t0; warm-up before `warmup_s`; at `max_inflight` in flight dispatch waits (counted
    saturated); nothing sent after `duration_s`; `drain_timeout_s` more for what is in
    flight, then it is cancelled (aborted). Returns the records and the meta."""
    requests = list(d["requests"])
    offsets = [float(a) for a in d["arrivals"]]
    duration, warmup = float(d["duration_s"]), float(d["warmup_s"])
    drain, max_inflight = float(d["drain_timeout_s"]), int(d["max_inflight"])
    if len(requests) < len(offsets):
        raise ValueError(f"{len(offsets)} arrivals but only {len(requests)} requests")
    if not 0 <= warmup < duration:
        raise ValueError("need 0 <= warmup_s < duration_s")
    if max_inflight < 1:
        raise ValueError("max_inflight must be >= 1")
    slots = asyncio.Semaphore(max_inflight)
    records: list[Record] = []
    jobs: list[Job] = []
    saturated = inflight = peak = 0
    window = (warmup, duration)
    lags: list[float] = []
    log = LoadLog()
    log.watch_turns(asyncio.get_running_loop())

    def released(_: object) -> None:
        nonlocal inflight
        inflight -= 1
        slots.release()

    t0 = client.t0 = clock()
    client.connected = []
    deadline = t0 + duration
    log.begin(t0, window)
    lag_task = asyncio.ensure_future(_loop_lag(t0, window, lags, log.lag_at))
    try:
        for i, offset in enumerate(offsets):
            delay = t0 + offset - clock()
            if delay > 0:
                await asyncio.sleep(delay)
            if slots.locked():
                saturated += 1
                if not await _acquire_by(slots, deadline - clock()):
                    break
            else:
                await slots.acquire()  # a free slot: taken without suspending
            req = requests[i]
            rec = Record(
                str(req["request_id"]),
                clock() - t0,
                scheduled_at_s=offset,
                expected_prompt_tokens=req.get("expected_prompt_tokens"),
                max_tokens=req.get("max_tokens"),
            )
            rec.warmup = bool(offset < warmup)
            records.append(rec)
            inflight += 1
            if window[0] <= clock() - t0 < window[1]:
                peak = max(peak, inflight)
            job = Job()
            job.task = asyncio.ensure_future(client.send(req, rec, job))
            job.task.add_done_callback(released)
            jobs.append(job)
        pending = [j.task for j in jobs if j.task is not None and not j.task.done()]
        if pending:
            remaining = deadline + drain - clock()
            _, stragglers = await asyncio.wait(pending, timeout=max(remaining, 0.0))
            for j in jobs:
                if j.task in stragglers:
                    j.abort()
    finally:
        for j in jobs:  # the run was cancelled: every request still running is aborted
            j.abort()
        log.end()
        lag_task.cancel()
        await asyncio.gather(
            lag_task, *(j.task for j in jobs if j.task is not None), return_exceptions=True
        )
    in_window = sum(1 for t in client.connected if window[0] <= t < window[1])
    meta = {
        "scheduled": len(offsets),
        "unsent": len(offsets) - len(records),
        "max_inflight": max_inflight,
        "connections": {"new_total": len(client.connected), "new_in_window": in_window},
        "peak_inflight_window": peak,
        "loop_lag_ms": lag_summary_ms(lags),
    }
    try:
        load = load_records(log, records, lags, window)
    except Exception as e:  # information only: it never costs a measured repetition
        load = {"failed": type(e).__name__}
    return {"records": records, "saturated": saturated, "meta": meta, "load": load}


def chunk_gap_window(warmup: float, duration: float, drain: float) -> tuple[float, float]:
    """The span (s from t0) of B's longest all-stream chunk gap: from the end of its warm-up
    to the end of its drain, where its measured requests are aborted (the package of
    2026-12-12, approved 2026-12-13: the review of 2026-12-12, round 3, found a pause
    in the drain unseen). The paired direct repetition's figure stays over its measured
    window, (warm-up, duration) (`m4_c10_direct`): the stricter reading, since a longer
    direct span could only raise the direct figure B's is compared with."""
    return (warmup, duration + drain)


def outcome(
    d: dict[str, Any], ran: dict[str, Any], cpu: list[tuple[float, float]]
) -> dict[str, Any]:
    """`m4_c10_direct.outcome`'s fields for the bare arm."""
    records: list[Record] = ran["records"]
    meta = ran["meta"]
    duration, warmup = float(d["duration_s"]), float(d["warmup_s"])
    drain = float(d["drain_timeout_s"])
    summary = summarize(records, window_s=duration - warmup, gpus=int(d["gpus"]))
    measured = [r for r in records if not r.warmup]
    lags = [r.queue_delay_s * 1000 for r in measured if r.queue_delay_s is not None]
    failed = Counter(
        f"{r.status} {r.http_status}" for r in measured if r.status in ("error", "timeout")
    )
    lists = sample_lists(records, (warmup, duration))
    new_req = lists.pop("new_connection_requests_in_window")
    return {
        "summary": summary,
        "client_saturated_count": ran["saturated"],
        "unsent": meta["unsent"],
        # None, never 0.0, without samples: not measured.
        "send_lag_p99_ms": round(percentile(lags, 99), 3) if lags else None,
        "send_lag_samples": len(lags),
        "failed_by_status": dict(sorted(failed.items())),
        "connections": meta["connections"],
        "new_connection_requests_in_window": new_req,
        "requests_in_window": len(measured),
        "peak_inflight_window": meta["peak_inflight_window"],
        "loop_lag_ms": meta["loop_lag_ms"],
        "cpu_pct": [round(p, 1) for t, p in cpu if warmup <= t < duration],
        "cpu_t": [round(t, 3) for t, p in cpu if warmup <= t < duration],
        "cached_prompt_fraction": summary["cached_prompt_fraction"],
        # Over the measured window and the drain (`chunk_gap_window`): B's measured
        # requests keep streaming into the drain, so a pause there is seen.
        "longest_chunk_gap_ms": longest_chunk_gap_ms(
            [(r.first_token_at_s, r.itl_s, r.finished_at_s) for r in measured],
            chunk_gap_window(warmup, duration, drain),
        ),
        "errors": _errors(measured),
        "path": PATH,
        "requests": request_rows(records),
        "client_load": ran["load"],
        **lists,
    }


def _signals(run: Run) -> None:
    loop = asyncio.get_running_loop()
    for name in ("SIGTERM", "SIGINT", "SIGHUP"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        # Not on Windows (the tests): the lifeline and the deadline still work there.
        with contextlib.suppress(NotImplementedError, RuntimeError, ValueError):
            loop.add_signal_handler(sig, run.stop, name.lower())


async def _rep(d: dict[str, Any], run: Run, port: int) -> dict[str, Any]:
    run.task = asyncio.current_task()
    _signals(run)
    duration, drain = float(d["duration_s"]), float(d["drain_timeout_s"])
    client = Client(port, str(d["model"]), d.get("cache_salt") or None,
                    float(d["request_timeout_s"]))  # fmt: skip
    start_at = float(d.get("start_at_unix") or time.time())
    left = start_at - time.time()
    if left > 0:
        await asyncio.sleep(left)
    start_late_s = max(0.0, time.time() - start_at)
    cgroup_start = cgroup_cpu_stat()
    t0_unix = time.time()
    tstart = clock()
    cpu: list[tuple[float, float]] = []
    slicer = asyncio.ensure_future(_cpu_slices(tstart, cpu))
    loop = asyncio.get_running_loop()
    deadline = loop.call_later(duration + drain + DEADLINE_SLACK_S, run.stop, "deadline")
    try:
        ran = await open_loop(d, client)
    finally:
        deadline.cancel()
        slicer.cancel()
        await asyncio.gather(slicer, return_exceptions=True)
    out = outcome(d, ran, cpu)
    out.update(
        t0_unix=round(t0_unix, 3),
        start_late_s=round(start_late_s, 3),
        cgroup_cpu_stat={"start": cgroup_start, "end": cgroup_cpu_stat()},
    )
    return out


async def _preflight(d: dict[str, Any], run: Run, port: int) -> dict[str, Any]:
    run.task = asyncio.current_task()
    _signals(run)
    salt = d.get("cache_salt") or None
    timeout = float(d.get("request_timeout_s") or 60.0)

    async def one_by_one(reqs: list[dict[str, Any]], salt: str | None) -> list[Record]:
        client = Client(port, str(d["model"]), salt, timeout)
        out = []
        for req in reqs:
            rec = Record(str(req["request_id"]), clock() - client.t0)
            job = Job()
            job.task = asyncio.ensure_future(client.send(req, rec, job))
            await job.task
            out.append(rec)
        return out

    records = await one_by_one(list(d["requests"]), salt)
    ok = sum(1 for r in records if r.ok)
    out: dict[str, Any] = {
        "statuses": [r.http_status for r in records],
        "ok": ok,
        "first_token_read": sum(1 for r in records if r.first_token_at_s is not None),
        # Usage with prompt_tokens_details.cached_tokens (the prefix-cache share).
        "cached_read": sum(1 for r in records if r.cached_prompt_tokens is not None),
        "ttft_ms": [_at(r.ttft_s) for r in records],
        "new_connections": sum(1 for r in records if r.conn is not None),
        "requests": len(records),
        "errors": _errors(records),
        "cache_salt": "accepted" if ok == len(records) else "unknown",
    }
    if ok < len(records) and 400 in out["statuses"] and salt:
        bare = await one_by_one(list(d["requests"])[:1], None)
        out["cache_salt"] = "refused" if bare[0].ok else "unknown"
    out["cgroup_cpu_stat"] = cgroup_cpu_stat()
    out["path"] = PATH
    return out


def _engine_port(d: dict[str, Any]) -> int:
    port = d.get("engine_port", ENGINE_PORT)
    if not isinstance(port, int) or isinstance(port, bool) or not 0 < port < 65536:
        raise ValueError("engine_port is not a port")
    return port


def _watch_stdin(run: Run) -> None:
    """The lifeline: stdin closed, or any byte on it, stops the run."""

    def watch() -> None:
        try:
            got = sys.stdin.buffer.read(1)
        except (OSError, ValueError):
            got = b""
        run.stop_threadsafe("stdin closed" if not got else "stdin stop")

    threading.Thread(target=watch, name="c10-bare-stdin", daemon=True).start()


def _hard_deadline(after_s: float) -> None:
    """The last resort: the process exits `after_s` from now whatever its loop does."""

    def kill() -> None:
        with contextlib.suppress(Exception):
            sys.stdout.write(f"{REFUSED} hard deadline: killed\n")
            sys.stdout.flush()
        os._exit(124)

    timer = threading.Timer(after_s, kill)
    timer.daemon = True
    timer.start()


def run_mode(
    mode: str,
    d: dict[str, Any],
    *,
    sha256: str | None = None,
    lifeline: bool = False,
) -> dict[str, Any]:
    """A run of `c10-bare` or `c10-bare-preflight`: its result (`{"stopped": true, "why"}`
    when stopped), with the python version and the program's sha256."""
    port = _engine_port(d)
    run = Run()
    if mode == "c10-bare":
        start_at = float(d.get("start_at_unix") or time.time())
        wait = start_at - time.time()
        if wait > MAX_START_WAIT_S:
            raise ValueError("start_at_unix is too far ahead")
        limit = max(0.0, wait) + float(d["duration_s"]) + float(d["drain_timeout_s"])
        limit += DEADLINE_SLACK_S
        body: Any = _rep
    else:
        limit = len(d["requests"]) * 2 * float(d.get("request_timeout_s") or 60.0)
        limit += PREFLIGHT_SLACK_S
        body = _preflight
    if lifeline:
        _hard_deadline(limit + HARD_KILL_GRACE_S)

    async def main() -> dict[str, Any]:
        run.loop = asyncio.get_running_loop()
        run.task = asyncio.current_task()  # before anything can stop it
        if lifeline:
            _watch_stdin(run)
        if mode != "c10-bare":  # the repetition sets its own, from its t0
            run.loop.call_later(limit, run.stop, "deadline")
        try:
            result: dict[str, Any] = await body(d, run, port)
            return result
        except asyncio.CancelledError:
            return {"stopped": True, "why": run.why or "cancelled"}

    out = asyncio.run(main())
    if run.why is not None and not out.get("stopped"):
        # A stop that came after the run had completed (its cancel found nothing to
        # cancel): the result is whole; the stop is told next to it.
        out["late_stop"] = run.why
    out.update(python=python_version(), sha256=sha256)
    return out


# ---------------------------------------------------------------------------- the stop


def _argv_of(pid: int) -> list[str]:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return [a.decode("utf-8", "replace") for a in f.read().split(b"\0")]
    except OSError:
        return []


def _is_run(pid: int, run_id: str) -> bool:
    argv = _argv_of(pid)
    return run_id in argv and any(a in RUN_MODES for a in argv)


def run_pids(run_id: str) -> list[int]:
    """The processes (not this one) whose command line is a run of `run_id`."""
    try:
        names = os.listdir("/proc")
    except OSError:
        return []
    me = os.getpid()
    return [int(n) for n in names if n.isdigit() and int(n) != me and _is_run(int(n), run_id)]


def stop(run_id: str, wait_s: float = STOP_WAIT_S) -> dict[str, Any]:
    """SIGTERM to `run_id`'s processes, SIGKILL to those still there after `wait_s`."""
    pids = run_pids(run_id)
    out: dict[str, Any] = {"found": len(pids), "signalled": 0, "killed": 0}
    for pid in pids:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.kill(pid, signal.SIGTERM)
            out["signalled"] += 1
    end = time.monotonic() + wait_s
    while time.monotonic() < end and any(_is_run(p, run_id) for p in pids):
        time.sleep(0.2)
    for pid in pids:
        if _is_run(pid, run_id):
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.kill(pid, signal.SIGKILL)
                out["killed"] += 1
    return out


# ---------------------------------------------------------------------------- main


def _emit(text: str) -> None:
    with contextlib.suppress(OSError, ValueError):  # the driver has gone: nobody reads
        sys.stdout.write(text)
        sys.stdout.flush()


def main(argv: list[str], data: Any, sha256: str | None = None, lifeline: bool = False) -> int:
    if len(argv) != 2 or argv[0] not in MODES or not RUN_ID.match(argv[1]):
        _emit(f"{REFUSED} usage: {'|'.join(MODES)} <run id>\n")
        return 2
    mode, run_id = argv
    if sys.version_info < MIN_PYTHON:
        _emit(
            f"{REFUSED} python {python_version()} is older than {MIN_PYTHON[0]}.{MIN_PYTHON[1]}\n"
        )
        return 3
    if mode in RUN_MODES and not lifeline:
        _emit(f"{REFUSED} a run needs the loader's lifeline (ssh_script)\n")
        return 2
    if mode in RUN_MODES and not isinstance(data, dict):
        _emit(f"{REFUSED} M4_DATA is not an object\n")
        return 2
    ready = f"{READY} {run_id} {python_version()} {sha256}\n"
    held = ""
    if mode == "c10-bare":
        # A repetition holds all its output until its window and drain end (the package of
        # 2026-12-12): nothing goes over the SSH session while it measures.
        held = ready
    else:
        _emit(ready)
    try:
        if mode == STOP_MODE:
            out = stop(run_id)
        else:
            out = run_mode(mode, dict(data), sha256=sha256, lifeline=lifeline)
    except Exception as e:  # never the message: it could quote a request
        _emit(f"{held}{REFUSED} {mode} failed: {type(e).__name__}\n")
        return 1
    _emit(held + pack_result(run_id, out))
    return 0


if __name__ == "__main__":
    _g = globals()
    _lifeline = bool(_g.get("M4_LIFELINE"))
    _code = main(sys.argv[1:], _g.get("M4_DATA"), _g.get("M4_SOURCE_SHA256"), _lifeline)
    if _lifeline:
        # Out at once, past the interpreter's shutdown: the lifeline's thread may be woken
        # in it by the driver closing stdin, and the hard deadline's timer is still armed.
        with contextlib.suppress(Exception):
            sys.stdout.flush()
            sys.stderr.flush()
        os._exit(_code)
    raise SystemExit(_code)
