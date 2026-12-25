"""C10's load client, both paths (docs/phase1-m4-spec.md §5 "Load test", §9 Q10 and Q14): one
program, run as its own process for every repetition of either path, so both paths are
measured by the same client with the same pacing, timing points and lag accounting (the
user's decision D3, c3, 2026-12-09); or, in a shared window, as one process that loads both
paths at once. `loom-m4-acceptance` pipes it on stdin:

    python - c10-direct <run id>              # a direct repetition (M4_DATA below); JSON
    python - c10-gateway <run id>             # a gateway repetition
    python - c10-direct-preflight <run id>    # 3 sequential streams: reuse, TCP_INFO, salt
    python - c10-gateway-preflight <run id>   # 3 sequential streams through the gateway
    python - c10-shared <run id>              # a shared window: both paths at once
    python - c10-shared-preflight <run id>    # both paths' preflights in the shared form
    python - c10-direct-stop <run id>         # stop a run of that run id (any of the above)

- The direct path runs in the poolmgr container (`PoolmgrExec.module`): the Lab's requests
  at the Lab's times, sent straight to the pod's proxy with the manager's client
  certificate (mTLS, TLS 1.3, SNI = the pod id, the pod token in `X-Loom-Pod-Token`): the
  gateway's own upstream request, without the gateway. The body is the one the gateway
  would send for the same request (`upstream_payload`: usage on every chunk, an explicit
  `max_tokens`), plus a `cache_salt` per repetition so the engine's prefix cache never
  serves one path's prompts to the other.
- The gateway path runs in the driver's own container (`acceptance`), as a child process
  of the driver (`m4_items_load.Deps.local_module`): the same requests at the same times,
  their bodies as the Lab's, through `http://gateway:8080/v1` with the tenant's key.
  Before 2026-12-09 this generator ran inside the driver's process, next to its observer
  threads.
- A shared window (`c10-shared`) runs in the poolmgr container: one process, one event loop
  and one clock, running two of the open loops below together, one per path, over the same
  window. Each loop has its own address, credential, connection pool (its own transport)
  and request list, given to it as that path's own block of the data, so no code holds a
  request that could go either way.

The generator is the bench's open loop (`run_open_loop`, which keeps its connections
alive) on both paths; this module adds the transport (`TimingTransport`) that times each
request: TCP_INFO min_rtt of the connection that carried it, when it went on the wire,
the response headers and the first body byte, and the request id (the gateway's, from its
`X-Jacamar-Request-Id` answer header; on the direct path the one this client sets in
`X-Loom-Request-Id`, the header the gateway sends the pod). Each
request's times sit next to its bench record (bench `CURRENT_RECORD`), and the output
holds a row per request (`requests`: send, wire, headers, first byte, first token, last
token, tokens, status, request id, and the min_rtt (ms) of its connection when the
response headers arrived): the driver joins the gateway path's rows to the gateway's
request log by that id (C10's rule c2) and stores them all. Rules (a), (b) and c2 read the
direct rows' min_rtt on rows with `new_conn` (`m4_c10_judge.own_handshakes`, the spec's §9
items 28 and 42: two of it off each direct request that had to open its own connection);
otherwise it is
information only ((a)'s RTT term comes from the `rtt_per_request_ms` /
`rtt_per_connection_ms` lists); on the gateway path it is the round trip to the gateway
on the Docker bridge, not to the pod. A repetition's output also
holds its longest all-stream chunk gap (`longest_chunk_gap_ms`): C10's bare arm compares
B's with the paired direct repetition's; on the gateway path it is information only.

`M4_DATA` (stdin, never argv) for `c10-direct`: url, server_name, token, model, requests
(`PreparedRequest` fields), arrivals, duration_s, warmup_s, drain_timeout_s,
request_timeout_s, max_inflight, rate_req_s, gpus, cache_salt, start_at_unix. For
`c10-gateway`: base_url, api_key and the same others, without url, server_name, token and
cache_salt. For the preflights: those of their path with requests (3).

`M4_DATA` for `c10-shared`: two blocks and the fields both loops share, each of which is
given once, at the top, and never in a block:

    {"gateway": {base_url, api_key, model, requests, arrivals, max_inflight, rate_req_s},
     "direct": {url, server_name, token, cache_salt, model, requests, arrivals,
                max_inflight, rate_req_s},
     duration_s, warmup_s, drain_timeout_s, request_timeout_s, gpus, start_at_unix,
     pass_split_s}

`pass_split_s` is where pass 2 begins, in s from the loops' t0 as `arrivals` are (the
warm-up is part of it). Every field is required. For `c10-shared-preflight`: `{"gateway":
{...}, "direct": {...}}`, each block that path's own preflight data (its address and
credential fields, the salt, model, requests (1), request_timeout_s). In both modes a
block without its path's address and credential fields (the direct block's salt too), or
with one of the other path's, is refused: the tenant's key never goes to the pod, nor the
pod's token or the salt to the gateway.

The output of `c10-shared`: `shared` (true); `gateway` and `direct`, each what a repetition
of that path prints from its own records and transport (`outcome`), plus
`pass_ttft_p95_ms` (the TTFT p95, as the summary's, of the measured requests scheduled
before `pass_split_s` and of those from it: a list of two, None for a pass without one)
and `not_ok_by_status` (the measured requests that did not end ok, those cancelled at the
drain's end included, which `failed_by_status` leaves out); `t0_ms` (each loop's t0 by
path, in ms from the process's own start of the window, `t0_unix`, bounded as
`request_rows` does; None when unknown) and `t0_gap_ms` (how far apart they are, None when
either is unknown); `t0_unix`, `start_late_s`, and the process's CPU slices `cpu_pct` and
`cpu_t` (the same lists are in both blocks: there is one process). The output of
`c10-shared-preflight`: `shared` (true) and each path's preflight output by path. One loop
that raises cancels the other and fails the process: never one path's figures alone.

Stop and bounds: the process writes `/tmp/loom-m4-c10-<run id>.pid` (0600) before its
heavy imports, then checks for `/tmp/loom-m4-c10-<run id>.stop`, at the start and every
second; `c10-direct-stop` writes that marker, then SIGTERMs the pid if its command line
holds the run id (never another process: a pid file that outlived a container restart
names some other process, without the run id). SIGTERM cancels the run; a hard deadline
(start + duration + drain + 60 s) ends it if the driver is lost.

Standard library, httpx and loom_bench only: the poolmgr image has no loom_devstack. It
prints counts, times, request ids and summaries; never the token, the key, a prompt or the
pool hash. A failure prints only its exception type (a validation error's repr could hold
prompt text, and the driver records the stderr tail).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import math
import os
import re
import signal
import socket
import struct
import sys
import time
import uuid
from collections import Counter
from collections.abc import Awaitable, Callable, Coroutine, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

PID_DIR = "/tmp"
KEEPALIVE_S = 60.0  # below the pod proxy's 75 s idle timeout; the gateway's (track A) too
CPU_SLICE_S = 5.0
DEADLINE_SLACK_S = 60.0
STOP_POLL_S = 1.0
STOP_WAIT_S = 10.0
MAX_ERRORS = 5
RUN_ID = re.compile(r"^[a-z0-9-]{8,64}$")
PATHS = ("direct", "gateway")
# A shared window's data (`shared_blocks`): the fields only that path's block holds, and
# those both loops share.
OWN_FIELDS = {
    "direct": ("url", "server_name", "token", "cache_salt"),
    "gateway": ("base_url", "api_key"),
}
SHARED_FIELDS = (
    "duration_s", "warmup_s", "drain_timeout_s", "request_timeout_s", "gpus", "start_at_unix",
    "pass_split_s",
)  # fmt: skip
# The request id has two headers (the owner's decision 3 of 2026-12-20, "Keep it internal"):
# the direct path sends the pod the one the gateway sends it upstream (loom_gateway.proxy's
# upstream request, unchanged), and the gateway path reads the gateway's answer header (a
# client header, renamed then from `X-Loom-Request-Id`). The ids read and joined are the same.
POD_REQUEST_ID_HEADER = "X-Loom-Request-Id"
GATEWAY_REQUEST_ID_HEADER = "X-Jacamar-Request-Id"
# A row per request in the output's `requests` (times in ms from the run's t0, rounded to
# the µs; None when not reached). `min_rtt_ms`: the connection's TCP_INFO min_rtt (ms, to
# the µs) read when the response headers arrived; None when it was not read. Rules
# (a), (b) and c2 read it on direct rows with `new_conn` (`m4_c10_judge.own_handshakes`, §9
# items 28 and 42); otherwise information only.
REQUEST_FIELDS = (
    "request_id", "x_request_id", "status", "http_status", "warmup", "scheduled_ms",
    "sent_ms", "wire_ms", "headers_ms", "first_byte_ms", "first_token_ms", "last_token_ms",
    "done_ms", "prompt_tokens", "completion_tokens", "cached_tokens", "new_conn", "conn",
    "min_rtt_ms",
)  # fmt: skip
# httpcore trace events (httpcore/_async/connection.py, http11.py).
TCP_CONNECTED = "connection.connect_tcp.complete"
WIRE = frozenset({"http11.send_request_headers.started", "http2.send_request_headers.started"})
# struct tcp_info (linux/tcp.h): __u32 tcpi_min_rtt (µs) at byte 148, as the gateway reads
# it (loom_gateway.upstream_timing, which this image cannot import).
_MIN_RTT_OFFSET = 148
_TCP_INFO_LEN = 256
_NO_SAMPLE = 0xFFFFFFFF


# ---------------------------------------------------------------------------- files


def pid_path(run_id: str, pid_dir: str = PID_DIR) -> str:
    return os.path.join(pid_dir, f"loom-m4-c10-{run_id}.pid")


def stop_path(run_id: str, pid_dir: str = PID_DIR) -> str:
    return os.path.join(pid_dir, f"loom-m4-c10-{run_id}.stop")


def _write_private(path: str, text: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, text.encode())
    finally:
        os.close(fd)


def stop_requested(run_id: str, pid_dir: str = PID_DIR) -> bool:
    return os.path.exists(stop_path(run_id, pid_dir))


def _holds_run_id(pid: int, run_id: str) -> bool:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            argv = f.read().split(b"\0")
    except OSError:
        return False
    return run_id.encode() in argv


def stop(run_id: str, pid_dir: str = PID_DIR, wait_s: float = STOP_WAIT_S) -> dict[str, Any]:
    """Write the stop marker (a repetition not started yet then never starts), then
    SIGTERM the repetition's process if it runs, SIGKILL after `wait_s`."""
    _write_private(stop_path(run_id, pid_dir), "stop\n")
    out: dict[str, Any] = {"found": False, "signalled": False, "killed": False}
    try:
        with open(pid_path(run_id, pid_dir)) as f:
            pid = int(f.read().strip())
    except (OSError, ValueError):
        return out
    if not _holds_run_id(pid, run_id):
        return out
    out["found"] = True
    try:
        os.kill(pid, signal.SIGTERM)
        out["signalled"] = True
    except ProcessLookupError:
        return out
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        if not _holds_run_id(pid, run_id):
            return out
        time.sleep(0.2)
    try:
        os.kill(pid, signal.SIGKILL)
        out["killed"] = True
    except ProcessLookupError:
        pass
    return out


# ---------------------------------------------------------------------------- the request


def upstream_payload(
    payload: dict[str, Any], endpoint: str, cache_salt: str | None = None
) -> dict[str, Any]:
    """The body the gateway sends upstream for a streamed `payload`
    (loom_gateway.request_body.prepare): usage on every chunk and an explicit `max_tokens`
    (chat: the smaller of `max_tokens` and `max_completion_tokens`, written to both when
    the latter is there), plus `cache_salt`. A request without a `max_tokens` is refused:
    the gateway would fill in its own default, which this module cannot know."""
    out = dict(payload)
    if endpoint == "chat":
        given = [
            v
            for v in (out.get("max_completion_tokens"), out.get("max_tokens"))
            if isinstance(v, int) and not isinstance(v, bool)
        ]
        if not given:
            raise ValueError("a request without max_tokens")
        n = min(given)
        if out.get("max_completion_tokens") is not None:
            out["max_completion_tokens"] = n
        out["max_tokens"] = n
    else:
        n_raw = out.get("max_tokens")
        if not isinstance(n_raw, int) or isinstance(n_raw, bool):
            raise ValueError("a request without max_tokens")
    out["stream"] = True
    out["stream_options"] = {"include_usage": True, "continuous_usage_stats": True}
    if cache_salt:
        out["cache_salt"] = cache_salt
    return out


def min_rtt_s(network_stream: Any) -> float | None:
    """The kernel's minimum RTT (s) of the connection under `network_stream`; None off
    Linux, without a socket, or before any sample."""
    tcp_info = getattr(socket, "TCP_INFO", None)
    if sys.platform != "linux" or tcp_info is None or network_stream is None:
        return None
    try:
        sock = network_stream.get_extra_info("socket")
        if sock is None:
            return None
        buf = sock.getsockopt(socket.IPPROTO_TCP, tcp_info, _TCP_INFO_LEN)
    except Exception:
        return None
    if len(buf) < _MIN_RTT_OFFSET + 4:
        return None
    (us,) = struct.unpack_from("I", buf, _MIN_RTT_OFFSET)
    if us in (0, _NO_SAMPLE):
        return None
    return float(us) / 1e6


@dataclass
class Sample:
    """One request's times (`time.perf_counter()` seconds), on either path."""

    sent: float
    wire: float | None = None  # httpcore began writing it on a connection
    headers: float | None = None
    first_byte: float | None = None
    new_conn: bool = False
    min_rtt_s: float | None = None
    conn: int | None = None  # which connection (an index in the transport's list)
    record: Any = None  # the bench record being sent (bench `CURRENT_RECORD`)
    x_request_id: str | None = None  # the gateway's answer header; direct: the one sent


def _transport_classes() -> tuple[type, type]:
    """Built on first use, so the pid file is written before httpx is imported."""
    import httpx

    from loom_bench.client.openai_stream import CURRENT_RECORD

    class FirstByteStream(httpx.AsyncByteStream):
        def __init__(self, inner: Any, sample: Sample) -> None:
            self._inner = inner
            self._sample = sample

        async def __aiter__(self) -> Any:
            async for chunk in self._inner:
                if chunk and self._sample.first_byte is None:
                    self._sample.first_byte = time.perf_counter()
                yield chunk

        async def aclose(self) -> None:  # the pool gets its connection back through this
            await self._inner.aclose()

    class TimingTransport(httpx.AsyncBaseTransport):
        """Each request's times (`Sample`), next to the bench record being sent. On the
        direct path (a `server_name` and a `token`) also the pod's server name, its token
        and a request id of its own on every request; on the gateway path nothing is
        added (the key is the bench's `Authorization`), and the request id is the one the
        gateway answers with. Pool settings are the inner transport's: httpx ignores a
        client's `limits` when it is given a transport."""

        def __init__(self, inner: Any, server_name: str | None, token: str | None) -> None:
            self.inner = inner
            self.server_name = server_name
            self.token = token
            self.samples: list[Sample] = []
            self.conns: list[Any] = []  # the network streams seen, kept so ids stay unique
            self.conn_rtt: dict[int, tuple[float, float | None]] = {}  # index -> last use

        async def handle_async_request(self, request: Any) -> Any:
            sample = Sample(sent=time.perf_counter(), record=CURRENT_RECORD.get())
            if self.token is not None:
                request.headers["X-Loom-Pod-Token"] = self.token
                sample.x_request_id = str(uuid.uuid4())
                request.headers[POD_REQUEST_ID_HEADER] = sample.x_request_id
            if self.server_name is not None:
                request.extensions["sni_hostname"] = self.server_name
            outer = request.extensions.get("trace")

            async def trace(event: str, info: dict[str, Any]) -> None:
                if event == TCP_CONNECTED:
                    sample.new_conn = True
                elif event in WIRE and sample.wire is None:
                    sample.wire = time.perf_counter()
                if outer is not None:
                    await outer(event, info)

            request.extensions["trace"] = trace
            response = await self.inner.handle_async_request(request)
            sample.headers = time.perf_counter()
            if self.token is None:
                sample.x_request_id = response.headers.get(GATEWAY_REQUEST_ID_HEADER)
            stream = response.extensions.get("network_stream")
            sample.min_rtt_s = min_rtt_s(stream)
            if stream is not None:
                for i, s in enumerate(self.conns):
                    if s is stream:
                        sample.conn = i
                        break
                else:
                    self.conns.append(stream)
                    sample.conn = len(self.conns) - 1
                self.conn_rtt[sample.conn] = (sample.headers, sample.min_rtt_s)
            response.stream = FirstByteStream(response.stream, sample)
            self.samples.append(sample)
            return response

        async def aclose(self) -> None:
            await self.inner.aclose()

    return FirstByteStream, TimingTransport


def tls_context() -> Any:
    """The manager's client certificate and the pods' trust bundle (as the C10 engine
    metrics script), TLS 1.3 only, as the gateway's `TlsSource`."""
    import ssl

    bundle = os.environ.get("LOOM_POOLMGR_CA_BUNDLE") or ""
    ca = bundle if bundle and os.path.isfile(bundle) else os.environ["LOOM_POOLMGR_CA_CERT"]
    ctx = ssl.create_default_context(cafile=ca)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(
        os.environ["LOOM_POOLMGR_CLIENT_CERT"], os.environ["LOOM_POOLMGR_CLIENT_KEY"]
    )
    return ctx


def path_of(d: dict[str, Any]) -> str:
    """ "gateway" when the data names the gateway's base URL, else "direct"."""
    return "gateway" if d.get("base_url") else "direct"


def base_url(d: dict[str, Any]) -> str:
    if path_of(d) == "gateway":
        return str(d["base_url"]).rstrip("/")
    return str(d["url"]).rstrip("/") + "/v1"


def build_transport(d: dict[str, Any], max_conns: int, ssl_context: Any = None) -> Any:
    """The timing transport of either path: on the direct path mTLS to the pod with its
    server name and token; on the gateway path plain HTTP in the compose network. The
    same pool settings on both (`KEEPALIVE_S`, `max_conns`)."""
    import httpx

    _, timing_cls = _transport_classes()
    gateway = path_of(d) == "gateway"
    url = base_url(d)
    if ssl_context is None and url.startswith("https:") and not gateway:
        ssl_context = tls_context()
    inner = httpx.AsyncHTTPTransport(
        verify=ssl_context if ssl_context is not None else True,
        limits=httpx.Limits(
            max_connections=max_conns,
            max_keepalive_connections=max_conns,
            keepalive_expiry=KEEPALIVE_S,
        ),
        trust_env=False,
    )
    if gateway:
        return timing_cls(inner, None, None)
    return timing_cls(inner, str(d["server_name"]), str(d["token"]))


def prepared(d: dict[str, Any]) -> list[Any]:
    """The requests: on the direct path the gateway's upstream body with the salt; on the
    gateway path the client's body as the set holds it (the gateway prepares it)."""
    from loom_bench.client.openai_stream import PreparedRequest

    salt = d.get("cache_salt") or None
    gateway = path_of(d) == "gateway"
    out = []
    for r in d["requests"]:
        endpoint = r["endpoint"]
        body = dict(r["payload"])
        out.append(
            PreparedRequest(
                request_id=str(r["request_id"]),
                endpoint=endpoint,
                payload=body if gateway else upstream_payload(body, endpoint, salt),
                expected_prompt_tokens=r.get("expected_prompt_tokens"),
                max_tokens=r.get("max_tokens"),
                meta=dict(r.get("meta") or {}),
            )
        )
    return out


# ---------------------------------------------------------------------------- summaries


def _ms(values: list[float]) -> list[float]:
    return [round(v * 1000, 3) for v in values]


def sample_lists(
    transport: Any, tstart: float, window: tuple[float, float]
) -> dict[str, list[float]]:
    """In-window lists (by the time the headers arrived): min_rtt per request and per
    connection (each connection's value at its last use in the window), and the headers
    and first-byte times from when the request went on the wire (from when it was sent
    when the wire time is unknown), all in ms."""
    lo, hi = window
    inside = [
        s for s in transport.samples if s.headers is not None and lo <= s.headers - tstart < hi
    ]
    per_conn: dict[int, float] = {}
    for s in inside:  # in order: the last use wins
        if s.conn is not None and s.min_rtt_s is not None:
            per_conn[s.conn] = s.min_rtt_s
    start = [s.wire if s.wire is not None else s.sent for s in inside]
    return {
        "rtt_per_request_ms": _ms([s.min_rtt_s for s in inside if s.min_rtt_s is not None]),
        "rtt_per_connection_ms": _ms(list(per_conn.values())),
        "headers_ms": _ms([s.headers - t for s, t in zip(inside, start, strict=True)]),
        "first_byte_ms": _ms(
            [
                s.first_byte - t
                for s, t in zip(inside, start, strict=True)
                if s.first_byte is not None
            ]
        ),
        "new_connection_requests": [1 for s in inside if s.new_conn],
    }


def _ms_at(v: float | None) -> float | None:
    return None if v is None else round(v * 1000, 3)


def _t0_bounds(transport: Any) -> list[float]:
    """(transport start - the record's send offset) of each request the transport saw, each
    an upper bound of its open loop's t0 (`perf_counter` s); the smallest is the t0 used."""
    return [s.sent - s.record.sent_at_s for s in transport.samples if s.record is not None]


def request_rows(records: list[Any], transport: Any) -> dict[str, Any]:
    """A row per request (`REQUEST_FIELDS`), times in ms from the open loop's t0. The
    transport's times are `perf_counter` instants; the loop's t0 is not handed out, so it
    is bounded from above by the smallest (transport start - record's send offset): the
    send is stamped just before the transport starts, so that bound is within the gap
    between the two (µs), and the transport's times are converted with it. `joined`: rows
    whose record the transport saw (each record goes through the transport once, unless
    it never reached it: a cancelled send, a refused connection pool). `min_rtt_ms`: the
    min_rtt (ms) of the connection when the headers arrived, None when it was not read or
    the transport never saw the record; rules (a), (b) and c2 read it on direct rows with
    `new_conn` (`m4_c10_judge.own_handshakes`, §9 items 28 and 42), otherwise information
    only (on the gateway path, the round trip to the gateway on the Docker bridge)."""
    by_rec = {id(s.record): s for s in transport.samples if s.record is not None}
    offsets = _t0_bounds(transport)
    t0 = min(offsets) if offsets else None

    def at(v: float | None) -> float | None:
        return None if v is None or t0 is None else round((v - t0) * 1000, 3)

    rows = []
    for r in records:
        s = by_rec.get(id(r))
        last = None
        if r.first_token_at_s is not None:
            last = r.first_token_at_s + sum(r.itl_s)
        rows.append(
            [
                r.request_id,
                None if s is None else s.x_request_id,
                r.status.value,
                r.http_status,
                bool(r.warmup),
                _ms_at(r.scheduled_at_s),
                _ms_at(r.sent_at_s),
                None if s is None else at(s.wire),
                None if s is None else at(s.headers),
                None if s is None else at(s.first_byte),
                _ms_at(r.first_token_at_s),
                _ms_at(last),
                _ms_at(r.finished_at_s),
                r.prompt_tokens,
                r.completion_tokens,
                r.cached_prompt_tokens,
                None if s is None else s.new_conn,
                None if s is None else s.conn,
                None if s is None else _ms_at(s.min_rtt_s),
            ]
        )
    return {
        "fields": list(REQUEST_FIELDS),
        "rows": rows,
        "joined": len(by_rec),
        "send_to_transport_spread_ms": (
            None if t0 is None else round((max(offsets) - t0) * 1000, 3)
        ),
    }


def longest_chunk_gap_ms(
    streams: Iterable[tuple[float | None, Sequence[float], float | None]],
    window: tuple[float, float],
) -> float | None:
    """The longest all-stream chunk gap of a repetition (ms, to the µs): the longest time
    inside `window` (s from t0) when no measured stream got a chunk while at least one
    measured stream had its first token and was not done. `streams` holds each measured
    request's (first token, its later chunks' gaps (the bench's `itl_s`), done), in s from
    t0; a chunk is a chunk with content, as the bench times it (its first token and each
    `itl_s` step). None when no measured stream had a first token. The same function as
    `m4_c10_bare.longest_chunk_gap_ms` (that file cannot import this one, nor this one
    that: their tests hold the two equal); C10's bare arm compares B's with the paired
    direct repetition's (`m4_c10_judge.BARE_CHUNK_GAP_MS`), and on the gateway path it is
    information only."""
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


def _errors(records: list[Any]) -> list[str]:
    seen: list[str] = []
    for r in records:
        e = (r.error or "")[:200]
        if e and e not in seen:
            seen.append(e)
        if len(seen) >= MAX_ERRORS:
            break
    return seen


def outcome(
    result: Any,
    transport: Any,
    tstart: float,
    d: dict[str, Any],
    cpu: list[tuple[float, float]],
) -> dict[str, Any]:
    from loom_bench.metrics.summary import summarize_run
    from loom_bench.stats import percentile

    duration, warmup = float(d["duration_s"]), float(d["warmup_s"])
    summary = summarize_run(result.records, window_s=duration - warmup, gpus=int(d["gpus"]))
    measured = [r for r in result.records if not r.warmup]
    lags = [r.queue_delay_s * 1000 for r in measured if r.queue_delay_s is not None]
    failed = Counter(
        f"{r.status.value} {r.http_status}"
        for r in measured
        if r.status.value in ("error", "timeout")
    )
    lists = sample_lists(transport, tstart, (warmup, duration))
    new_req = lists.pop("new_connection_requests")
    return {
        "summary": summary.model_dump(mode="json"),
        "client_saturated_count": result.client_saturated_count,
        "unsent": result.meta.get("unsent"),
        # None, never 0.0, without samples: the driver treats it as not measured.
        "send_lag_p99_ms": round(percentile(lags, 99), 3) if lags else None,
        "send_lag_samples": len(lags),
        "failed_by_status": dict(sorted(failed.items())),
        "connections": result.meta.get("connections"),
        "new_connection_requests_in_window": len(new_req),
        "requests_in_window": len(measured),
        "peak_inflight_window": result.meta.get("peak_inflight_window"),
        "loop_lag_ms": result.meta.get("loop_lag_ms"),
        "cpu_pct": [round(p, 1) for t, p in cpu if warmup <= t < duration],
        "cpu_t": [round(t, 3) for t, p in cpu if warmup <= t < duration],
        "cached_prompt_fraction": summary.cached_prompt_fraction,
        "longest_chunk_gap_ms": longest_chunk_gap_ms(
            [(r.first_token_at_s, r.itl_s, r.finished_at_s) for r in measured], (warmup, duration)
        ),
        "errors": _errors(measured),
        "path": path_of(d),
        "requests": request_rows(result.records, transport),
        **lists,
    }


def shared_extras(records: list[Any], pass_split_s: float) -> dict[str, Any]:
    """What a path's block of a shared window holds beside `outcome`: the TTFT p95 of each
    pass (the summary's own figure, over that pass's measured requests) and the measured
    requests that did not end ok, by status, the ones cancelled at the drain's end too."""
    from loom_bench.metrics.summary import summarize_run

    measured = [r for r in records if not r.warmup]
    passes = (
        [r for r in measured if r.scheduled_at_s < pass_split_s],
        [r for r in measured if r.scheduled_at_s >= pass_split_s],
    )
    not_ok = Counter(
        f"{r.status.value} {r.http_status}" for r in measured if r.status.value != "ok"
    )
    return {
        # The window and the GPU count do not enter a TTFT.
        "pass_ttft_p95_ms": [summarize_run(p, window_s=1.0, gpus=1).ttft_ms.p95 for p in passes],
        "not_ok_by_status": dict(sorted(not_ok.items())),
    }


def shared_starts(transports: dict[str, Any], tstart: float) -> dict[str, Any]:
    """Each loop's t0 (ms from `tstart`) as `request_rows` bounds it, and their gap."""
    t0 = {path: min(_t0_bounds(t), default=None) for path, t in transports.items()}
    gateway, direct = t0["gateway"], t0["direct"]
    return {
        "t0_ms": {path: None if v is None else _ms_at(v - tstart) for path, v in t0.items()},
        "t0_gap_ms": None if gateway is None or direct is None else _ms_at(abs(gateway - direct)),
    }


# ---------------------------------------------------------------------------- runs


async def _cpu_slices(tstart: float, out: list[tuple[float, float]]) -> None:
    """The process's CPU use per `CPU_SLICE_S` slice, % of one core, by slice end."""
    wall, cpu = time.perf_counter(), time.process_time()
    while True:
        await asyncio.sleep(CPU_SLICE_S)
        w, c = time.perf_counter(), time.process_time()
        if w > wall:
            out.append((w - tstart, 100.0 * (c - cpu) / (w - wall)))
        wall, cpu = w, c


async def _watch_stop(run_id: str, pid_dir: str, task: asyncio.Task[Any]) -> None:
    while True:
        await asyncio.sleep(STOP_POLL_S)
        if stop_requested(run_id, pid_dir):
            task.cancel()
            return


def _cancel_on_sigterm() -> None:
    """SIGTERM cancels the current task."""
    me = asyncio.current_task()
    assert me is not None
    # Not on Windows (the tests); the stop marker still works there.
    with contextlib.suppress(NotImplementedError, RuntimeError, AttributeError):
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, me.cancel)


@dataclass
class _Window:
    """When a run's load started, and the process's CPU slices while it ran."""

    tstart: float  # `perf_counter`
    t0_unix: float
    start_late_s: float
    cpu: list[tuple[float, float]]

    def times(self) -> dict[str, float]:
        return {"t0_unix": round(self.t0_unix, 3), "start_late_s": round(self.start_late_s, 3)}


async def _run_window(
    run_id: str,
    d: dict[str, Any],
    pid_dir: str,
    transports: Sequence[Any],
    load: Callable[[], Awaitable[Any]],
) -> tuple[Any, _Window]:
    """Waits for `start_at_unix`, then runs `load` under the stop marker's watch, the CPU
    slices and the hard deadline, and closes the transports."""
    me = asyncio.current_task()
    assert me is not None
    duration, drain = float(d["duration_s"]), float(d["drain_timeout_s"])
    start_at = float(d.get("start_at_unix") or time.time())
    while time.time() < start_at:
        if stop_requested(run_id, pid_dir):
            raise asyncio.CancelledError
        await asyncio.sleep(min(STOP_POLL_S, max(0.0, start_at - time.time())))
    start_late_s = max(0.0, time.time() - start_at)
    t0_unix = time.time()
    window = _Window(time.perf_counter(), t0_unix, start_late_s, [])
    helpers = [
        asyncio.create_task(_cpu_slices(window.tstart, window.cpu)),
        asyncio.create_task(_watch_stop(run_id, pid_dir, me)),
    ]
    try:
        async with asyncio.timeout(duration + drain + DEADLINE_SLACK_S):
            result = await load()
    finally:
        for h in helpers:
            h.cancel()
        await asyncio.gather(*helpers, return_exceptions=True)
        for transport in transports:
            await transport.aclose()
    return result, window


async def _open_loop(d: dict[str, Any], requests: list[Any], transport: Any) -> Any:
    """The bench's open loop over one path's data."""
    from loom_bench.loadgen.native import run_open_loop

    return await run_open_loop(
        base_url(d),
        requests,
        [float(a) for a in d["arrivals"]],
        duration_s=float(d["duration_s"]),
        warmup_s=float(d["warmup_s"]),
        max_inflight=int(d["max_inflight"]),
        drain_timeout_s=float(d["drain_timeout_s"]),
        request_timeout_s=float(d["request_timeout_s"]),
        model=str(d["model"]),
        load_value=float(d["rate_req_s"]),
        transport=transport,
        api_key=d.get("api_key") or None,
        loop_lag=True,
    )


async def _rep(run_id: str, d: dict[str, Any], pid_dir: str, ssl_context: Any) -> dict[str, Any]:
    from loom_bench.loadgen import native  # noqa: F401  # imported before the start, not at it

    _cancel_on_sigterm()
    requests = prepared(d)
    transport = build_transport(d, int(d["max_inflight"]), ssl_context)
    result, window = await _run_window(
        run_id, d, pid_dir, [transport], lambda: _open_loop(d, requests, transport)
    )
    out = outcome(result, transport, window.tstart, d, window.cpu)
    out.update(window.times())
    return out


async def _both(
    gateway: Coroutine[Any, Any, Any], direct: Coroutine[Any, Any, Any]
) -> dict[str, Any]:
    """Both paths' work at once, by path. One that raises cancels the other, and its own
    exception is raised once both have ended."""
    try:
        async with asyncio.TaskGroup() as tg:
            tasks = {"gateway": tg.create_task(gateway), "direct": tg.create_task(direct)}
    except ExceptionGroup as e:
        raise e.exceptions[0] from None
    return {path: t.result() for path, t in tasks.items()}


async def _shared(
    run_id: str,
    d: dict[str, Any],
    blocks: dict[str, dict[str, Any]],
    pid_dir: str,
    ssl_context: Any,
) -> dict[str, Any]:
    from loom_bench.loadgen import native  # noqa: F401  # imported before the start, not at it

    _cancel_on_sigterm()
    split = float(d["pass_split_s"])
    gateway, direct = blocks["gateway"], blocks["direct"]
    gateway_requests, direct_requests = prepared(gateway), prepared(direct)
    transports = {
        "gateway": build_transport(gateway, int(gateway["max_inflight"])),
        "direct": build_transport(direct, int(direct["max_inflight"]), ssl_context),
    }
    results, window = await _run_window(
        run_id,
        d,
        pid_dir,
        list(transports.values()),
        lambda: _both(
            _open_loop(gateway, gateway_requests, transports["gateway"]),
            _open_loop(direct, direct_requests, transports["direct"]),
        ),
    )
    out: dict[str, Any] = {"shared": True}
    for path, transport in transports.items():
        out[path] = {
            **outcome(results[path], transport, window.tstart, blocks[path], window.cpu),
            **shared_extras(results[path].records, split),
        }
    out.update(shared_starts(transports, window.tstart))
    out.update(window.times())
    out.update({k: out["gateway"][k] for k in ("cpu_pct", "cpu_t")})  # the process's
    return out


def _run_stoppable(
    run_id: str, pid_dir: str, run: Callable[[], Coroutine[Any, Any, dict[str, Any]]]
) -> dict[str, Any]:
    """`run` in an event loop of its own, with the pid file and the stop marker around it:
    `{"stopped": true}` when stopped before or during it, else what it returns."""
    pid = pid_path(run_id, pid_dir)
    _write_private(pid, f"{os.getpid()}\n")
    try:
        if stop_requested(run_id, pid_dir):
            return {"stopped": True}
        try:
            return asyncio.run(run())
        except asyncio.CancelledError:
            return {"stopped": True}
    finally:
        for path in (pid, stop_path(run_id, pid_dir)):
            with contextlib.suppress(OSError):
                os.unlink(path)


def run_rep(
    run_id: str, d: dict[str, Any], *, pid_dir: str = PID_DIR, ssl_context: Any = None
) -> dict[str, Any]:
    """One repetition (`c10-direct` or `c10-gateway`, by its data): `{"stopped": true}`
    when stopped before or during it, else the outcome."""
    return _run_stoppable(run_id, pid_dir, lambda: _rep(run_id, d, pid_dir, ssl_context))


def run_shared(
    run_id: str, d: dict[str, Any], *, pid_dir: str = PID_DIR, ssl_context: Any = None
) -> dict[str, Any]:
    """One shared window (`c10-shared`; the module docstring has its data and output):
    `{"stopped": true}` when stopped before or during it. `ssl_context` is the direct
    path's."""
    blocks = shared_blocks(d, SHARED_FIELDS)
    return _run_stoppable(run_id, pid_dir, lambda: _shared(run_id, d, blocks, pid_dir, ssl_context))


async def _preflight(d: dict[str, Any], salt: str | None, ssl_context: Any) -> dict[str, Any]:
    from loom_bench.loadgen.native import run_closed_loop
    from loom_bench.metrics.summary import summarize_run

    data = dict(d, cache_salt=salt)
    transport = build_transport(data, 4, ssl_context)
    try:
        result = await run_closed_loop(
            base_url(d),
            prepared(data),
            concurrency=1,
            num_requests=len(d["requests"]),
            request_timeout_s=float(d.get("request_timeout_s") or 60.0),
            model=str(d["model"]),
            transport=transport,
            api_key=d.get("api_key") or None,
        )
    finally:
        await transport.aclose()
    summarize_run(result.records, window_s=1.0, gpus=1)  # the outcome's schema holds
    return {
        "statuses": [r.http_status for r in result.records],
        "ok": sum(1 for r in result.records if r.status.value == "ok"),
        "new_connections": (result.meta.get("connections") or {}).get("new_total"),
        "min_rtt_read": sum(1 for s in transport.samples if s.min_rtt_s is not None),
        "first_byte_read": sum(1 for s in transport.samples if s.first_byte is not None),
        # Usage with prompt_tokens_details.cached_tokens: the prefix-cache rule needs it.
        "cached_read": sum(1 for r in result.records if r.cached_prompt_tokens is not None),
        # C10's rule c2 joins each request's client times to its pod round trip: the
        # transport must see the bench record and, through the gateway, its request id.
        "records_joined": request_rows(result.records, transport)["joined"],
        "request_id_read": sum(1 for s in transport.samples if s.x_request_id),
        # The ids themselves (not secrets): the driver looks each up in the gateway's log
        # before any load (the other half of c2's join).
        "request_ids": [s.x_request_id for s in transport.samples if s.x_request_id],
        "requests": len(result.records),
    }


async def _path_preflight(d: dict[str, Any], ssl_context: Any) -> dict[str, Any]:
    """One path's preflight (`preflight`)."""
    from loom_bench.client import openai_stream
    from loom_bench.loadgen import native

    salt = d.get("cache_salt") or None
    out = await _preflight(d, salt, ssl_context)
    out["cache_salt"] = "accepted" if out["ok"] == out["requests"] else "unknown"
    if out["ok"] < out["requests"] and 400 in out["statuses"] and salt:
        bare = await _preflight(dict(d, requests=d["requests"][:1]), None, ssl_context)
        out["cache_salt"] = "refused" if bare["ok"] == 1 else "unknown"
    # The poolmgr image's bench must be this release's: the drain after [DONE] and the
    # keep-alive setting (an older one pays a handshake per request).
    out["bench_drains"] = hasattr(openai_stream, "DRAIN_AFTER_DONE_S")
    out["bench_keepalive"] = hasattr(native, "DEFAULT_KEEPALIVE_EXPIRY_S")
    # ... and the record the transport reads (C10's per-request rows, rule c2).
    out["bench_records"] = hasattr(openai_stream, "CURRENT_RECORD")
    out["path"] = path_of(d)
    return out


def preflight(run_id: str, d: dict[str, Any], *, ssl_context: Any = None) -> dict[str, Any]:
    """`c10-direct-preflight` or `c10-gateway-preflight` (by its data): the requests one
    after the other (on the direct path with the repetition's salt), through the same code
    as a repetition. When the salted requests are refused with a 400, one more without the
    salt tells whether the salt was the reason."""
    return asyncio.run(_path_preflight(d, ssl_context))


async def _shared_preflight(blocks: dict[str, dict[str, Any]], ssl_context: Any) -> dict[str, Any]:
    out = await _both(
        _path_preflight(blocks["gateway"], None), _path_preflight(blocks["direct"], ssl_context)
    )
    return {"shared": True, **out}


def shared_preflight(run_id: str, d: dict[str, Any], *, ssl_context: Any = None) -> dict[str, Any]:
    """`c10-shared-preflight`: each path's `preflight`, both at once in one event loop, each
    with a pool of its own, as a shared window."""
    return asyncio.run(_shared_preflight(shared_blocks(d), ssl_context))


def _data_of(data: Any, path: str) -> dict[str, Any]:
    """The mode's data; a direct mode with the gateway's data, or the other way round, is
    refused (the two paths must never be swapped by a mistake in the driver)."""
    if not isinstance(data, dict):
        raise TypeError("M4_DATA is not an object")
    if path_of(data) != path:
        raise ValueError("M4_DATA is not this path's")
    return dict(data)


def shared_blocks(data: Any, shared: Sequence[str] = ()) -> dict[str, dict[str, Any]]:
    """Each path's own block of a shared mode's data, with the `shared` fields of the top
    level (and nothing else of it) added. Refused: a block that is missing or not its
    path's, lacks one of its path's own fields, or holds one of the other path's (a
    credential must never reach the other side) or a `shared` one (given once)."""
    if not isinstance(data, dict):
        raise TypeError("M4_DATA is not an object")
    common = {k: data[k] for k in shared}
    out = {}
    for path, other in (("gateway", "direct"), ("direct", "gateway")):
        block = _data_of(data.get(path), path)
        if not all(block.get(k) for k in OWN_FIELDS[path]):
            raise ValueError("a block lacks a field of its path")
        if any(k in block for k in (*OWN_FIELDS[other], *shared)):
            raise ValueError("a block holds a field that is not its own")
        out[path] = {**block, **common}
    return out


MODES = {
    "c10-direct": ("rep", "direct"),
    "c10-gateway": ("rep", "gateway"),
    "c10-direct-preflight": ("preflight", "direct"),
    "c10-gateway-preflight": ("preflight", "gateway"),
    "c10-shared": ("rep", "shared"),
    "c10-shared-preflight": ("preflight", "shared"),
}


def main(argv: list[str], data: Any) -> int:
    if len(argv) != 2 or not RUN_ID.match(argv[1]):
        sys.stderr.write(
            "usage: python - c10-direct|c10-gateway|c10-direct-preflight"
            "|c10-gateway-preflight|c10-shared|c10-shared-preflight|c10-direct-stop <run id>\n"
        )
        return 2
    mode, run_id = argv
    if mode != "c10-direct-stop" and mode not in MODES:
        sys.stderr.write(f"m4_c10_direct: unknown mode {mode!r}\n")
        return 2
    try:
        if mode == "c10-direct-stop":
            out = stop(run_id)
        elif mode == "c10-shared":
            out = run_shared(run_id, data)
        elif mode == "c10-shared-preflight":
            out = shared_preflight(run_id, data)
        elif MODES[mode][0] == "rep":
            out = run_rep(run_id, _data_of(data, MODES[mode][1]))
        else:
            out = preflight(run_id, _data_of(data, MODES[mode][1]))
    except Exception as e:  # never the message: it could quote a request
        sys.stderr.write(f"m4_c10_direct {mode}: failed: {type(e).__name__}\n")
        return 1
    print(json.dumps(out, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], globals().get("M4_DATA")))
