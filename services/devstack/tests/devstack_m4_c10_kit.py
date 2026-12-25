"""Fakes for C10's tests (docs/phase1-m4-spec.md §4 C10, §5, §9 Q10, Q14): a prepared request
set in the `loom-m4-requests/1` format, fakes of both paths' client program
(`m4_c10_direct`: a repetition with its per-request rows, the preflight, the stop; the
gateway path's as the driver's local process, the direct path's and the shared window's
piped into the poolmgr container; records built from a profile, no network, no clock), a
fake of the bare arm B
(`m4_pod_checks pod-bare`, `pod-bare-stop` and `bare-window` in the poolmgr container: it
reads the launch lines and the frame the driver sends, checks the program's sha256 and
answers as `m4_c10_bare` would, from a profile), a fake gateway metrics page (RTT,
overhead, new upstream connections, the client certificate's expiry), the gateway's log
(by default a request line per gateway row, so rule c2 can join them) and `docker stats`.

Not a test module (no `test_` prefix); `test_devstack_m4_load_c10*.py` use it.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import math
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from devstack_m4_driver_kit import T0, Kit, make_ctx
from devstack_m4_shared_kit import add_shared_set

from loom_bench.client.openai_stream import PreparedRequest
from loom_bench.loadgen.arrivals import poisson
from loom_bench.metrics.summary import summarize_run
from loom_bench.records import RequestRecord, RequestStatus
from loom_devstack import deploy
from loom_devstack import m4_c10_bare as bare_client
from loom_devstack import m4_c10_direct as client
from loom_devstack import m4_items_load as load
from loom_devstack.acceptance import AcceptanceError, ItemResult
from loom_devstack.m4_requests import SHARED_TARGETS, TARGETS, SharedTarget, set_file
from loom_devstack.m4_session import (
    INCONCLUSIVE,
    MODEL_OF,
    Inconclusive,
    M4Start,
    NotRun,
    SessionCtx,
    Tenant,
)

REPO = Path(__file__).resolve().parents[3]
KEY = "jac_sk_c10tenantsecret"
TOKEN = "podtoken-c10secret"
RATE_8B = 2.213363839400643  # reports/8b-config-sweep-v1/leaderboard.csv, bf16 on chat-sharegpt
WORDS = (
    "amber basil cobalt delta ember fjord garnet harbor indigo juniper kestrel lagoon "
    "meadow nickel orchid pepper quartz raven saffron tundra umber violet willow xenon"
).split()
# A profile: TTFT and TPOT (s), output tokens, send lag (s), saturated count, failed
# requests (the first `fail` get a 502), the connection counts the client reports, the
# cached prompt share (the gateway always reports cached tokens; None: no usage details),
# the generator's CPU slices and each request's time outside the pod round trip (rule c2,
# ms: client TTFT minus the pod's first byte).
PROFILE = {
    "ttft": 0.30, "tpot": 0.030, "tokens": 400, "lag": 0.0, "saturated": 0, "fail": 0,
    "new_in_window": 2, "loop_lag_p99": 2.0, "cached": 0.0, "rtt_ms": [], "cpu": [20.0] * 3,
    "oop_ms": 5.0, "chunk_gap_ms": 40.0,
}  # fmt: skip
DIRECT = {**PROFILE, "ttft": 0.295, "rtt_ms": [20.0, 21.0, 22.0, 24.0], "cpu": [30.0] * 3,
          "oop_ms": 3.5}  # fmt: skip
# The bare arm's profile: a loopback client on the pod (no RTT), the engine cgroup's
# `nr_throttled` rise over the repetition as the pod sampler's lines show it
# (`throttle_rise`, in the `bare-window` read that follows the repetition), and how its SSH
# session ends (`session`: "end", or "eof" for a session lost before the result).
BARE = {**PROFILE, "ttft": 0.290, "rtt_ms": [], "cpu": [15.0] * 3, "oop_ms": 0.5,
        "throttle_rise": 0, "session": "end", "start_late_s": 0.0}  # fmt: skip
BARE_PYTHON = "3.12.3"
# The shared sets' window in these tests (`setup` puts it in `SHARED_TARGETS`): a 2 s warmup
# and passes of 8 s, as `write_set`'s windows; the pinned traces, seeds and rate.
SHORT = {
    phase: SharedTarget(t.reps, t.seeds, t.rate_req_s, warmup_s=2.0, pass_s=8.0)
    for phase, t in SHARED_TARGETS.items()
}
SHORT_SHARED = SHORT["8b"]
SHARED_LIMITS = {"drain_timeout_s": 2.0, "request_timeout_s": 30.0, "max_inflight": 64}


def prompt(rep: int, i: int) -> str:
    rng = np.random.default_rng(1000 * rep + i)
    words = " ".join(WORDS[int(j)] for j in rng.integers(0, len(WORDS), 40))
    return f"Question {rep}-{i}: {words}"


def write_set(
    d: Path, phase: str = "8b", *, rate: float | None = None, reps: int = 3, duration: float = 10.0
) -> None:
    """A `loom-m4-requests/1` set: `duration` s windows, 2 s warmup, Poisson arrivals at the
    phase's Lab rate; with a small shared set, which C0 asks for. The bodies are chat ones for
    both phases."""
    d.mkdir(parents=True, exist_ok=True)
    rate = SHORT[phase].rate_req_s if rate is None else rate
    lines, meta = [], []
    for rep in range(reps):
        arrivals = poisson(rate, duration, np.random.default_rng(rep))
        for i, a in enumerate(arrivals):
            row = {
                "rep": rep,
                "i": i,
                "request_id": f"r{rep}-{i}",
                "arrival_s": float(a),
                "warmup": bool(a < 2.0),
                "endpoint": "chat",
                "path": "/v1/chat/completions",
                "expected_prompt_tokens": 50,
                "max_tokens": 400,
                "meta": {},
                "body": {
                    "model": MODEL_OF[phase],
                    "messages": [{"role": "user", "content": prompt(rep, i)}],
                    "max_tokens": 400,
                    "ignore_eos": True,
                },
            }
            lines.append(json.dumps(row, sort_keys=True))
        meta.append({"rep": rep, "seed": 100 + rep, "requests": len(arrivals)})
    data = ("\n".join(lines) + "\n").encode()
    name = set_file(phase)
    (d / name).write_bytes(data)
    info = {
        "file": name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "workload": TARGETS[phase].workload,
        "rate_req_s": rate,
        "duration_s": duration,
        "warmup_s": 2.0,
        "drain_timeout_s": 2.0,
        "request_timeout_s": 30.0,
        "max_inflight": 64,
        "repetitions": reps,
        "reps": meta,
    }
    doc = json.dumps({"format": "loom-m4-requests/1", "sets": {phase: info}}).encode()
    (d / "sets.json").write_bytes(doc)
    manifest = {name: info["sha256"], "sets.json": hashlib.sha256(doc).hexdigest()}
    (d / "manifest.json").write_text(json.dumps(manifest))
    if phase in SHARED_TARGETS:
        add_shared_set(d, phase, edit=lambda info: info.update(SHARED_LIMITS))


def records(
    requests: Sequence[Any], arrivals: Sequence[float], warmup_s: float, p: dict[str, Any]
) -> list[RequestRecord]:
    out = []
    for i, (req, a) in enumerate(zip(requests, arrivals, strict=False)):
        sent = float(a) + p["lag"]
        rid = req.request_id if isinstance(req, PreparedRequest) else req["request_id"]
        rec = RequestRecord(
            request_id=rid,
            status=RequestStatus.OK,
            sent_at_s=sent,
            scheduled_at_s=float(a),
            warmup=bool(a < warmup_s),
            http_status=200,
        )
        if i < p["fail"]:
            rec.status = RequestStatus.ERROR
            rec.http_status = 502
        else:
            rec.first_token_at_s = sent + p["ttft"]
            rec.finished_at_s = rec.first_token_at_s + p["tpot"] * (p["tokens"] - 1)
            rec.completion_tokens = p["tokens"]
            rec.prompt_tokens = 50
            if p["cached"] is not None:
                rec.cached_prompt_tokens = round(50 * p["cached"])
        out.append(rec)
    return out


class FakeLoad:
    """The gateway path's client program (`c10-gateway`, a local process in the driver):
    each call takes the next profile (the last one repeats) and prints what the program
    would, with a row per request whose `x_request_id` is the gateway's; `log_lines` gets
    the gateway's request line for each of them (`upstream_first_byte_ms` = the client's
    TTFT - the profile's `oop_ms`). `hook`, when set, runs with the data first."""

    def __init__(self, *profiles: dict[str, Any]) -> None:
        self.profiles = list(profiles) or [{}]
        self.calls: list[dict[str, Any]] = []
        self.log_lines: list[str] = []
        self.hook: Callable[[dict[str, Any]], None] | None = None

    def __call__(self, args: list[str], data: dict[str, Any]) -> str:
        if self.hook is not None:
            self.hook(data)
        p = {**PROFILE, **self.profiles[min(len(self.calls), len(self.profiles) - 1)]}
        n = len(data["arrivals"])
        self.calls.append(
            {
                "args": args,
                "n": n,
                "arrivals": [float(a) for a in data["arrivals"]],
                "request_ids": [r["request_id"] for r in data["requests"][:n]],
                "load_value": data["rate_req_s"],
                **{k: v for k, v in data.items() if k not in ("arrivals", "requests")},
            }
        )
        out = client_output(data, p, "gateway", len(self.calls))
        self.log_lines += gateway_log_lines(data, out["requests"], p["oop_ms"])
        return json.dumps(out) + "\n"


def gateway_log_lines(data: dict[str, Any], table: dict[str, Any], oop_ms: float) -> list[str]:
    """The gateway's `request` line for each ok row with a first token, as the gateway logs
    it at the settle (no RTT field: (c)'s RTT term stays the bucket's lower edge)."""
    t0 = dt.datetime.fromtimestamp(float(data["start_at_unix"]), dt.UTC)
    f = {k: i for i, k in enumerate(table["fields"])}
    out = []
    for row in table["rows"]:
        if row[f["status"]] != "ok" or row[f["first_token_ms"]] is None:
            continue
        sent, done = row[f["sent_ms"]], row[f["done_ms"]]
        ttft = row[f["first_token_ms"]] - sent
        doc = {
            "ts": (t0 + dt.timedelta(milliseconds=done)).isoformat(timespec="milliseconds"),
            "msg": "request", "model": data["model"], "stream": True, "status": "ok",
            "request_id": row[f["x_request_id"]], "latency_ms": done - sent,
            "ttft_ms": ttft, "upstream_first_byte_ms": round(ttft - oop_ms, 3),
        }  # fmt: skip
        out.append(json.dumps(doc))
    return out


class FakeGatewayPreflight:
    """The gateway path's preflight (`c10-gateway-preflight`): `n` streams, all at
    `status` (or, per call, the next of `statuses`, the last repeating), `client_new`
    connections, the gateway's request ids read (`ids`). `log_lines` gets the gateway's
    request line for each id it printed (all of them unless `logged` says how many)."""

    def __init__(self, client_new: int = 1, status: int = 200) -> None:
        self.client_new = client_new
        self.status = status
        self.ids: int | None = None  # None: one per stream
        self.logged: int | None = None  # None: every printed id is in the gateway's log
        self.statuses: list[list[int]] = []
        self.calls: list[dict[str, Any]] = []
        self.log_lines: list[str] = []

    def __call__(self, args: list[str], data: dict[str, Any]) -> str:
        self.calls.append({"args": args, "requests": list(data["requests"]), "data": data})
        n = len(data["requests"])
        codes = (
            self.statuses[min(len(self.calls), len(self.statuses)) - 1]
            if self.statuses
            else [self.status] * n
        )
        read = n if self.ids is None else self.ids
        ids = [f"gwp-{len(self.calls)}-{i}" for i in range(read)]
        for rid in ids[: len(ids) if self.logged is None else self.logged]:
            doc = {
                # Before every repetition's window (the split and (c)'s RTT never see it).
                "ts": "2026-12-07T11:00:00.000+00:00", "msg": "request",
                "model": data["model"], "stream": True, "status": "ok", "request_id": rid,
                "latency_ms": 100.0, "ttft_ms": 50.0, "upstream_first_byte_ms": 40.0,
            }  # fmt: skip
            self.log_lines.append(json.dumps(doc))
        return json.dumps({
            "statuses": codes, "ok": sum(1 for c in codes if c == 200),
            "new_connections": self.client_new, "requests": n, "first_byte_read": n,
            "min_rtt_read": 0, "cached_read": n, "records_joined": n,
            "request_id_read": read, "request_ids": ids, "path": "gateway",
            "bench_drains": True, "bench_keepalive": True, "bench_records": True,
        }) + "\n"  # fmt: skip


def gateway_page(n: int, connects: float, cert_expiry: float | None) -> str:
    """The gateway's metrics after `n` scrapes: 10 RTT samples per scrape, half under
    10 ms and half in (10, 25] ms, so a window's RTT p95 is 23.5 ms; `connects` new
    upstream TCP connections so far; the client certificate's expiry."""
    model = MODEL_OF["8b"]
    rtt = "loom_gateway_upstream_rtt_seconds"
    lab = f'model="{model}",replica="pod1"'
    lines = [
        f'{rtt}_bucket{{{lab},le="0.005"}} 0',
        f'{rtt}_bucket{{{lab},le="0.01"}} {5 * n}',
        f'{rtt}_bucket{{{lab},le="0.025"}} {10 * n}',
        f'{rtt}_bucket{{{lab},le="+Inf"}} {10 * n}',
        f"{rtt}_count{{{lab}}} {10 * n}",
        f"{rtt}_sum{{{lab}}} {0.15 * n}",
    ]
    ov = "loom_gateway_overhead_seconds"
    for phase in ("pre_dispatch", "settle"):
        lines += [
            f'{ov}_bucket{{phase="{phase}",le="0.002"}} {4 * n}',
            f'{ov}_bucket{{phase="{phase}",le="0.005"}} {5 * n}',
            f'{ov}_bucket{{phase="{phase}",le="+Inf"}} {5 * n}',
            f'{ov}_count{{phase="{phase}"}} {5 * n}',
            f'{ov}_sum{{phase="{phase}"}} {0.01 * n}',
        ]
    cn = "loom_gateway_upstream_connect_seconds"
    for phase in ("tcp", "tls"):
        lab_c = f'model="{model}",replica="pod1",phase="{phase}"'
        lines += [
            f'{cn}_bucket{{{lab_c},le="0.05"}} {connects}',
            f'{cn}_bucket{{{lab_c},le="+Inf"}} {connects}',
            f"{cn}_count{{{lab_c}}} {connects}",
            f"{cn}_sum{{{lab_c}}} {0.03 * connects}",
        ]
    used = "loom_gateway_upstream_used_connections_total"
    lines += [f"# TYPE {used} counter", f'{used}{{model="{model}"}} {connects}']
    ph = "loom_gateway_upstream_phase_seconds"
    lab_p = f'model="{model}",stream="true",phase="headers"'
    lines += [f"{ph}_count{{{lab_p}}} {10 * n}", f"{ph}_sum{{{lab_p}}} {0.05 * n}"]
    if cert_expiry is not None:
        lines.append(f"loom_gateway_client_cert_expiry_seconds {cert_expiry}")
    return "\n".join(lines) + "\n"


def stats_lines(gateway_cpu: str = "20.0%", acceptance_cpu: str = "30.0%") -> str:
    # The driver's container by the name `loom-deploy acceptance --driver m4` gives it, so a
    # rename on either side breaks these tests (the box's project is "loom", as the kit's).
    rows = [
        {"Name": "loom-gateway-1", "CPUPerc": gateway_cpu, "MemUsage": "120MiB / 3.8GiB"},
        {"Name": deploy.m4_container(), "CPUPerc": acceptance_cpu,
         "MemUsage": "300MiB / 3.8GiB"},
        {"Name": "loom-poolmgr-1", "CPUPerc": "99%", "MemUsage": "200MiB / 3.8GiB"},
        {"Name": "other-web-1", "CPUPerc": "99%", "MemUsage": "1GiB / 3.8GiB"},
    ]  # fmt: skip
    return "\n".join(json.dumps(r) for r in rows) + "\n"


# The profile option `row_newconn_rank` (direct path only): the measured TTFTs spread
# (`NEWCONN_SPREAD_MS` apart, below the profile's TTFT) and the last measured request
# opening its own connection, `NEWCONN_HANDSHAKE_MS` slower, with that much before the
# wire; every earlier connection (connection 0) is still carrying a request at its send.
NEWCONN_SPREAD_MS = 1.0
NEWCONN_HANDSHAKE_MS = 65.0
NEWCONN_CONN = 1


def newconn_rank(recs: list[RequestRecord], p: dict[str, Any]) -> int | None:
    """With the profile's `row_newconn_rank`: each measured ok request's TTFT the
    profile's less `NEWCONN_SPREAD_MS` for each later one, and the last one's the
    profile's + `NEWCONN_HANDSHAKE_MS` (the slowest, at or above the p95 rank); its end
    moved with its first token. Returns that request's index (None without the option)."""
    if not p.get("row_newconn_rank"):
        return None
    ok = [i for i, r in enumerate(recs) if not r.warmup and r.first_token_at_s is not None]
    for pos, i in enumerate(ok):
        r = recs[i]
        last = pos == len(ok) - 1
        ttft_ms = p["ttft"] * 1000 + (
            NEWCONN_HANDSHAKE_MS if last else -NEWCONN_SPREAD_MS * (len(ok) - 1 - pos)
        )
        r.first_token_at_s = r.sent_at_s + ttft_ms / 1000
        r.finished_at_s = r.first_token_at_s + p["tpot"] * (p["tokens"] - 1)
    return ok[-1] if ok else None


def client_rows(
    recs: list[RequestRecord], p: dict[str, Any], path: str, call: int,
    newconn_i: int | None = None,
) -> dict[str, Any]:  # fmt: skip
    """The program's per-request rows (`m4_c10_direct.REQUEST_FIELDS`) for `recs`: wire
    0.5 ms after the send, the pod's first byte so that TTFT - first byte (from the wire)
    is the profile's `oop_ms` on the direct path; each row's min_rtt the profile's
    `row_min_rtt_ms` (default 30 ms direct, 0.05 ms gateway), or, with the profile's
    `row_without_min_rtt`, no such field (a client from before it). Row `newconn_i`
    (`newconn_rank`) is the first on its own connection (`NEWCONN_CONN`), its wire
    `NEWCONN_HANDSHAKE_MS` after its send."""
    rows = []
    for i, r in enumerate(recs):
        sent = r.sent_at_s * 1000
        ft = None if r.first_token_at_s is None else r.first_token_at_s * 1000
        wire = sent + (NEWCONN_HANDSHAKE_MS if i == newconn_i else 0.5)
        fb = None if ft is None else ft - p["oop_ms"]
        if fb is not None and path == "direct":
            fb = (ft - sent) - p["oop_ms"] + wire  # first byte - wire = TTFT - oop
        row = {
            "request_id": r.request_id,
            "x_request_id": f"{'gw' if path == 'gateway' else 'd'}-{call}-{i}",
            "status": r.status.value, "http_status": r.http_status, "warmup": r.warmup,
            "scheduled_ms": None if r.scheduled_at_s is None else r.scheduled_at_s * 1000,
            "sent_ms": sent, "wire_ms": wire, "headers_ms": fb, "first_byte_ms": fb,
            "first_token_ms": ft, "last_token_ms": None if r.finished_at_s is None else
            r.finished_at_s * 1000, "done_ms": None if r.finished_at_s is None else
            r.finished_at_s * 1000, "prompt_tokens": r.prompt_tokens,
            "completion_tokens": r.completion_tokens, "cached_tokens": r.cached_prompt_tokens,
            "new_conn": i in (0, newconn_i), "conn": NEWCONN_CONN if i == newconn_i else 0,
            "min_rtt_ms": p.get("row_min_rtt_ms", 30.0 if path == "direct" else 0.05),
        }  # fmt: skip
        rows.append([row[f] for f in client.REQUEST_FIELDS])
    fields = list(client.REQUEST_FIELDS)
    if p.get("row_without_min_rtt"):  # a client from before the field (2026-12-11)
        at = fields.index("min_rtt_ms")
        fields.pop(at)
        rows = [r[:at] + r[at + 1 :] for r in rows]
    return {"fields": fields, "rows": rows, "joined": len(rows)}


def client_output(
    data: dict[str, Any], p: dict[str, Any], path: str = "direct", call: int = 1
) -> dict[str, Any]:
    """What `m4_c10_direct run_rep` prints on either path, from a profile (no network)."""
    reqs = data["requests"]
    recs = records(reqs, data["arrivals"], data["warmup_s"], p)
    newconn_i = newconn_rank(recs, p) if path == "direct" else None
    summary = summarize_run(
        recs, window_s=data["duration_s"] - data["warmup_s"], gpus=int(data["gpus"])
    )
    measured = [r for r in recs if not r.warmup]
    # One CPU slice every 5 s over the measured window (the profile's values repeated).
    n = max(len(p["cpu"]), int((data["duration_s"] - data["warmup_s"]) // 5.0) + 1)
    cpu = (list(p["cpu"]) * n)[:n] if p["cpu"] and "cpu_t" not in p else list(p["cpu"])
    failed: dict[str, int] = {}
    for r in measured:
        if r.status.value in ("error", "timeout"):
            k = f"{r.status.value} {r.http_status}"
            failed[k] = failed.get(k, 0) + 1
    return {
        "summary": summary.model_dump(mode="json"),
        "client_saturated_count": p["saturated"],
        "unsent": 0,
        "send_lag_p99_ms": p["lag"] * 1000,
        "failed_by_status": failed,
        "connections": {"new_total": p["new_in_window"] + 3, "new_in_window": p["new_in_window"]},
        "requests_in_window": len(measured),
        "peak_inflight_window": 4,
        "loop_lag_ms": {"n": 100, "p50": 0.5, "p99": p["loop_lag_p99"], "max": 5.0},
        "cpu_pct": cpu,
        "cpu_t": p.get("cpu_t", [data["warmup_s"] + 5.0 * i for i in range(len(cpu))]),
        "cached_prompt_fraction": summary.cached_prompt_fraction,
        "longest_chunk_gap_ms": p["chunk_gap_ms"],
        "rtt_per_request_ms": p["rtt_ms"],
        "rtt_per_connection_ms": p["rtt_ms"][:2],
        "headers_ms": [280.0, 290.0],
        "first_byte_ms": [281.0, 291.0],
        "errors": [],
        "t0_unix": data["start_at_unix"],
        "start_late_s": 0.0,
        "path": path,
        "requests": client_rows(recs, p, path, call, newconn_i),
    }


def direct_output(data: dict[str, Any], p: dict[str, Any]) -> dict[str, Any]:
    return client_output(data, p, "direct")


def shared_output(
    data: dict[str, Any], gateway: dict[str, Any], direct: dict[str, Any], call: int
) -> dict[str, Any]:
    """What `m4_c10_direct run_shared` prints, from a profile per path: each block as that
    path's single run and the client's own `shared_extras`."""
    common = {k: v for k, v in data.items() if k not in ("gateway", "direct")}
    out: dict[str, Any] = {"shared": True}
    for path, p in (("gateway", gateway), ("direct", direct)):
        block = {**data[path], **common}
        recs = records(block["requests"], block["arrivals"], block["warmup_s"], p)
        out[path] = {
            **client_output(block, p, path, call),
            **client.shared_extras(recs, data["pass_split_s"]),
        }
    return {
        **out,
        "t0_ms": {"gateway": 0.01, "direct": 0.08},
        "t0_gap_ms": 0.07,
        **{k: out["gateway"][k] for k in ("t0_unix", "start_late_s", "cpu_pct", "cpu_t")},
    }


def parse_bare_stdin(raw: bytes) -> tuple[str, str, bytes, Any]:
    """What the pod's `bash -s` would read from the driver (`m4_items_load.bare_stdin`):
    the launch lines' mode and run id, then the frame's program bytes (checked against
    the sha256 in its header) and its data."""
    at = raw.index(b"\n" + bare_client.FRAME_IN.encode() + b" ") + 1
    mode, rid = raw[:at].rstrip(b"\n").rsplit(b"' ", 1)[1].decode().split()
    head_end = raw.index(b"\n", at)
    _, proto, n_src, sha, n_data = raw[at:head_end].decode().split()
    assert proto == bare_client.PROTOCOL
    src = raw[head_end + 1 : head_end + 1 + int(n_src)]
    assert hashlib.sha256(src).hexdigest() == sha
    body = raw[head_end + 1 + int(n_src) :]
    assert len(body) == int(n_data)
    return mode, rid, src, json.loads(body)


def session_line(
    rid: str, result: dict[str, Any], sha: str, *, ended: str = "end"
) -> dict[str, Any]:
    """`m4_pod_checks pod-bare`'s JSON line for a run whose program printed `result`: its
    READY line and result block; a session lost before the end ("eof") has the READY line
    only."""
    out = f"{bare_client.READY} {rid} {BARE_PYTHON} {sha}\n"
    if ended == "end":
        out += bare_client.pack_result(rid, result)
    return {"rc": 0 if ended == "end" else 255, "ended": ended, "killed": False,
            "write_error": None, "stdout": out, "stdout_bytes": len(out), "cut": False,
            "stderr_tail": "" if ended == "end" else "Connection reset"}  # fmt: skip


def bare_output(data: dict[str, Any], p: dict[str, Any], sha: str) -> dict[str, Any]:
    """What `m4_c10_bare c10-bare` prints, from a profile: the direct client's shape with
    B's rows (no gateway request id, a new connection per request, min_rtt null), no RTT
    lists, its own cgroup's `cpu.stat` at the start and end (information only), the python
    version, the sha256."""
    out = client_output(data, p, "bare")
    late = float(p.get("start_late_s") or 0.0)  # its t0 on the pod's clock, after its start
    out.update(t0_unix=data["start_at_unix"] + late, start_late_s=late)
    table = out["requests"]
    f = {k: i for i, k in enumerate(table["fields"])}
    for i, row in enumerate(table["rows"]):
        row[f["x_request_id"]] = None
        row[f["new_conn"]] = True
        row[f["conn"]] = i
        row[f["min_rtt_ms"]] = None
    cg = {"path": "/sys/fs/cgroup/cpu.stat", "nr_throttled": 7, "throttled_usec": 900}
    end = {**cg, "throttled_usec": 950}
    out.update(
        rtt_per_request_ms=[], rtt_per_connection_ms=[], send_lag_samples=len(table["rows"]),
        new_connection_requests_in_window=out["requests_in_window"],
        cgroup_cpu_stat={"start": cg, "end": end}, python=BARE_PYTHON, sha256=sha,
    )  # fmt: skip
    return out


BARE_PREFLIGHT_OK = {
    "statuses": [200, 200, 200], "ok": 3, "first_token_read": 3, "cached_read": 3,
    "ttft_ms": [20.0, 21.0, 22.0], "new_connections": 3, "requests": 3, "errors": [],
    "cache_salt": "accepted", "path": "bare", "python": BARE_PYTHON,
    "cgroup_cpu_stat": {"path": "/sys/fs/cgroup/cpu.stat", "nr_throttled": 7},
}  # fmt: skip
# `m4_pod_checks pod-clock`: the pod's clock 4 ms either side of the box's.
BARE_CLOCK_OK = {"measured": True, "rounds": 6, "theta_lo": -0.004, "theta_hi": 0.004,
                 "rtt_ms": 8.0}  # fmt: skip
# `m4_pod_checks bare-window`'s read of a window both records cover: "per-second" stands
# for one sampler line a second of the window (a stall could be seen on each of them),
# "per-minute" for one guard summary a minute (the fake fills them in from the window it is
# asked for).
BARE_WINDOW_OK = {
    "clock": "pod",
    "sampler": {"files": 1, "s_lines": "per-second", "first_t": 0.0, "last_t": 0.0,
                "max_gap_s": 1.0, "next_after_end_t": 1.0},
    "guard": {"files": 1, "started_before": 0.0, "stopped_in_window": False,
              "summaries_in_window": "per-minute", "max_gap_s": "per-minute",
              "next_summary_after_end_t": 1.0},
    "signs": {"total": 0, "guard_signs": 0, "guard_sign_kinds": [], "stall_seconds": [],
              "compiler_seconds": 0, "files": 0, "files_not_listed": 0},
    "problems": [],
}  # fmt: skip


def _data(stdin: str) -> dict[str, Any]:
    """`M4_DATA` from a piped program (`with_data`)."""
    line = next(ln for ln in stdin.splitlines() if ln.startswith("M4_DATA = "))
    doc: dict[str, Any] = json.loads(json.loads(line.split("loads(", 1)[1].rsplit(")", 1)[0]))
    return doc


PREFLIGHT_OK = {
    "statuses": [200, 200, 200], "ok": 3, "new_connections": 1, "min_rtt_read": 3,
    "first_byte_read": 3, "requests": 3, "cache_salt": "accepted", "bench_drains": True,
    "bench_keepalive": True, "cached_read": 3, "bench_records": True, "records_joined": 3,
    "request_id_read": 3, "path": "direct",
}  # fmt: skip


SHARED_PREFLIGHT_OK = {
    "shared": True,
    "gateway": {"statuses": [200], "ok": 1, "requests": 1, "path": "gateway"},
    "direct": {"statuses": [200], "ok": 1, "requests": 1, "path": "direct"},
}


# The mock engine's timing before the rehearsal sets C10's shape (`loom_bench.mock`'s
# defaults, as `/mock/timing` reports them).
MOCK_DEFAULT_TIMING = {
    "step_base_ms": 6.0, "decode_ms_per_seq": 0.15, "prefill_ms_per_token": 0.06,
    "first_token_delay_ms": 0.0, "first_token_delay_ms_per_token": 0.0, "step_clock": False,
}  # fmt: skip
MOCK_CLOCK = {"steps": 7000, "empty_steps": 3, "slips": 0, "late_max_ms": 4.2,
              "late_mean_ms": 0.6}  # fmt: skip


class FakeMockEngine:
    """`m4_mock_engine mock-timing <pod id>` in the poolmgr container: the rehearsal's
    mock engine, one per pod (`engines`), its timing as set (`timing`), every call's pod
    id and change (`calls`). `take` False: a change is not taken (the timing stays).
    `lose_on_reads`: the reads (calls without a change, counted from 1) before which the
    engine is back at its default timing (a restarted engine)."""

    def __init__(self) -> None:
        self.engines = 1
        self.take = True
        self.timing: dict[str, Any] = dict(MOCK_DEFAULT_TIMING)
        self.calls: list[tuple[str, dict[str, Any] | None]] = []
        self.lose_on_reads: set[int] = set()
        self.reads = 0

    def __call__(self, args: list[str], stdin: str) -> str:
        assert args[0] == "mock-timing" and len(args) == 2, args
        change = _data(stdin)["set"]
        self.calls.append((args[1], change))
        if change is None:
            self.reads += 1
            if self.reads in self.lose_on_reads:
                self.timing = dict(MOCK_DEFAULT_TIMING)
        if self.engines != 1:
            return json.dumps({"engines": self.engines}) + "\n"
        before = dict(self.timing)
        if change is not None and self.take:
            self.timing.update(change)
        return json.dumps({
            "engines": 1, "previous": before if change is not None else None,
            "timing": self.timing, "clock": MOCK_CLOCK,
        }) + "\n"  # fmt: skip


class Box:
    """The fakes C10 talks to besides `ctx`: the gateway's metrics page and log, docker
    stats, the engine's metrics and the direct path's script through the poolmgr
    container, the box's memory, the gateway path's client program as the driver's local
    process (`fake`, its preflight `closed`, its stop), the rehearsal's mock engine
    (`mock`). The gateway's log holds the preflight's request lines, then the gateway
    client's own (`auto_log`), then `log_lines`; `log_lines` None: no log at all.
    `hide_reads` > 0: that many next log reads lack the gateway client's lines (Docker's
    log copier behind)."""

    def __init__(
        self, ctx: SessionCtx, k: Kit, monkeypatch: pytest.MonkeyPatch, fake: FakeLoad
    ) -> None:
        self.scrapes = 0
        self.metrics_fail = False
        self.metrics_fail_from: int | None = None  # fail every scrape from this one on
        # New upstream connections: the preflight's (between its 2 scrapes), then per scrape.
        self.preflight_new = 1
        self.connect_step = 2
        self.connects = 0.0
        self.cert_expiry: list[float] | None = None  # per scrape; the last repeats
        self.stats: list[str] = []  # outputs in turn; the last repeats
        self.docker_calls: list[list[str]] = []
        self.direct_profiles: list[dict[str, Any]] = [{}]
        self.direct_calls: list[dict[str, Any]] = []
        self.direct_hook: Callable[[dict[str, Any]], None] | None = None
        self.preflight: dict[str, Any] = dict(PREFLIGHT_OK)
        self.preflight_calls: list[dict[str, Any]] = []
        self.stops: list[str] = []
        self.released = threading.Event()
        self.log_lines: list[str] | None = []
        self.auto_log = True
        self.hide_reads = 0
        self.log_reads = 0
        self.closed = FakeGatewayPreflight()
        self.local_calls: list[list[str]] = []
        self.mock = FakeMockEngine()
        # The shared window's client: each call's args and data, its profiles per path in
        # turn (the last repeats), changes to what it prints, its preflight's answer.
        self.shared_calls: list[dict[str, Any]] = []
        self.shared_profiles: list[dict[str, dict[str, Any]]] = [{}]
        self.shared_hook: Callable[[dict[str, Any]], None] | None = None
        self.shared_edit: Callable[[dict[str, Any]], Any] | None = None
        self.shared_preflight: dict[str, Any] = json.loads(json.dumps(SHARED_PREFLIGHT_OK))
        self.shared_preflight_calls: list[dict[str, Any]] = []
        # The bare arm (`pod-bare` in the poolmgr container): each call's mode, run id,
        # data and the sha256 the frame carried; its profiles in turn (the last repeats);
        # its preflight's result; its stops by run id; its windows' reads.
        self.bare_calls: list[dict[str, Any]] = []
        self.bare_profiles: list[dict[str, Any]] = [{}]
        self.bare_hook: Callable[[dict[str, Any]], None] | None = None
        self.bare_preflight: dict[str, Any] = dict(BARE_PREFLIGHT_OK)
        self.bare_stops: list[str] = []
        self.bare_windows: list[dict[str, Any]] = []
        self.bare_window: dict[str, Any] = dict(BARE_WINDOW_OK)
        # `m4_pod_checks pod-clock` before each B repetition: the pod's clock against the
        # box's (theta = pod - box), and how many times it was read.
        self.bare_clock: dict[str, Any] = dict(BARE_CLOCK_OK)
        self.bare_clock_reads = 0
        inner = k.runner

        def metrics(url: str) -> str:
            assert url == "http://gateway:9100/metrics"
            self.scrapes += 1
            if self.metrics_fail or (
                self.metrics_fail_from is not None and self.scrapes >= self.metrics_fail_from
            ):
                raise OSError("down")
            if self.scrapes == 2:
                self.connects += self.preflight_new
            elif self.scrapes > 2:
                self.connects += self.connect_step
            exp = None
            if self.cert_expiry:
                exp = self.cert_expiry[min(self.scrapes, len(self.cert_expiry)) - 1]
            return gateway_page(self.scrapes, self.connects, exp)

        def runner(argv: Sequence[str], stdin: str | None, timeout: float) -> tuple[int, str, str]:
            argv = list(argv)
            if argv[:2] == ["docker", "stats"]:
                self.docker_calls.append(argv)
                if not self.stats:
                    return 0, stats_lines(), ""
                return 0, self.stats[min(len(self.docker_calls), len(self.stats)) - 1], ""
            if argv[:2] == ["docker", "logs"]:
                self.log_reads += 1
                if self.log_lines is None:
                    return 1, "", "no logs"
                shown = self.auto_log and self.hide_reads <= 0
                self.hide_reads -= 1
                lines = self.closed.log_lines + (fake.log_lines if shown else []) + self.log_lines
                return 0, "\n".join(lines) + "\n", ""
            return inner(argv, stdin, timeout)

        def direct(args: list[str], stdin: str) -> str:
            data = _data(stdin)
            self.direct_calls.append({"args": args, "data": data})
            if self.direct_hook is not None:
                self.direct_hook(data)
            n = len(self.direct_calls)
            p = {**DIRECT, **self.direct_profiles[min(n, len(self.direct_profiles)) - 1]}
            return json.dumps(direct_output(data, p)) + "\n"

        def preflight(args: list[str], stdin: str) -> str:
            self.preflight_calls.append({"args": args, "data": _data(stdin)})
            return json.dumps(self.preflight) + "\n"

        def shared(args: list[str], stdin: str) -> str:
            data = _data(stdin)
            self.shared_calls.append({"args": args, "data": data})
            if self.shared_hook is not None:
                self.shared_hook(data)
            n = len(self.shared_calls)
            p = self.shared_profiles[min(n, len(self.shared_profiles)) - 1]
            gw = {**PROFILE, **p.get("gateway", {})}
            # One new connection for its 5 measured requests: V8 allows 0.25 per request.
            dr = {**DIRECT, "new_in_window": 1, **p.get("direct", {})}
            out = shared_output(data, gw, dr, 1000 + n)
            fake.log_lines += gateway_log_lines(
                {**data["gateway"], "start_at_unix": data["start_at_unix"]},
                out["gateway"]["requests"], gw["oop_ms"],
            )  # fmt: skip
            if self.shared_edit is not None:
                self.shared_edit(out)
            return json.dumps(out) + "\n"

        def shared_preflight(args: list[str], stdin: str) -> str:
            self.shared_preflight_calls.append({"args": args, "data": _data(stdin)})
            return json.dumps(self.shared_preflight) + "\n"

        def stop(args: list[str], stdin: str) -> str:
            self.stops.append(args[1])
            self.released.set()
            return json.dumps({"found": True, "signalled": True, "killed": False}) + "\n"

        async def nosleep(seconds: float) -> None:
            return None

        def local_module(name: str, *args: str, data: Any = None, timeout: float = 600) -> str:
            assert name == "m4_c10_direct" and len(args) == 2, args
            assert all(KEY not in a for a in args)  # the key travels in the data only
            self.local_calls.append(list(args))
            if args[0] == "c10-gateway":
                return fake(list(args), data)
            if args[0] == "c10-gateway-preflight":
                return self.closed(list(args), data)
            raise AssertionError(args)

        def local_stop(run_id: str) -> None:
            self.stops.append(run_id)
            self.released.set()

        ctx.poolmgr.runner = runner
        monkeypatch.setattr(load.DEPS, "metrics", metrics)
        monkeypatch.setattr(load.DEPS, "sleep", nosleep)
        monkeypatch.setattr(load.DEPS, "meminfo", lambda: {"MemAvailable": 1_500_000})
        monkeypatch.setattr(load.DEPS, "local_module", local_module)
        monkeypatch.setattr(load.DEPS, "local_stop", local_stop)
        monkeypatch.setattr(load.DEPS, "timeline_period_s", None)

        def pod_bare(args: list[str], stdin: str) -> str:
            data = _data(stdin)
            mode, rid, source, frame = parse_bare_stdin(base64.b64decode(data["stdin_b64"]))
            assert args[1] == rid and mode in bare_client.RUN_MODES, (args, mode)
            sha = hashlib.sha256(source).hexdigest()
            call = {"mode": mode, "run_id": rid, "data": frame, "sha256": sha, "wire": data}
            self.bare_calls.append(call)
            if mode == "c10-bare-preflight":
                result = {**self.bare_preflight, "sha256": sha}
                return json.dumps(session_line(rid, result, sha)) + "\n"
            if self.bare_hook is not None:
                self.bare_hook(frame)
            n = sum(1 for c in self.bare_calls if c["mode"] == "c10-bare")
            p = {**BARE, **self.bare_profiles[min(n, len(self.bare_profiles)) - 1]}
            out = bare_output(frame, p, sha)
            return json.dumps(session_line(rid, out, sha, ended=p["session"])) + "\n"

        def pod_bare_stop(args: list[str], stdin: str) -> str:
            data = _data(stdin)
            mode, rid, _, _ = parse_bare_stdin(base64.b64decode(data["stdin_b64"]))
            assert mode == bare_client.STOP_MODE and rid == args[1], (mode, rid, args)
            self.bare_stops.append(rid)
            self.released.set()
            local = {"found": 1, "signalled": 1, "still_running": 0}
            pod = {"rc": 0, "stdout": "", "stderr_tail": ""}
            return json.dumps({"local": local, "pod": pod}) + "\n"

        def bare_window(args: list[str], stdin: str) -> str:
            data = _data(stdin)
            self.bare_windows.append(data)
            doc = json.loads(json.dumps(self.bare_window))
            if "engine_cgroup" not in doc:  # the last B repetition's profile's rise
                n = sum(1 for c in self.bare_calls if c["mode"] == "c10-bare")
                p = {**BARE, **self.bare_profiles[min(n, len(self.bare_profiles)) - 1]}
                rise = int(p["throttle_rise"])
                doc["engine_cgroup"] = {
                    "source": "the pod sampler's cg_cpu: the engine cgroup's cpu.stat",
                    "start_t": float(data["window"][0]) - 0.5,
                    "end_t": float(data["window"][1]) + 0.5,
                    "nr_throttled_start": 7, "nr_throttled_end": 7 + rise,
                    "nr_throttled_rise": rise,
                }  # fmt: skip
            w = float(data["window"][1]) - float(data["window"][0])
            if (doc.get("sampler") or {}).get("s_lines") == "per-second":
                doc["sampler"]["s_lines"] = math.ceil(w)
                for key in ("gpu_util_lines", "vllm_lines", "stall_readable_lines"):
                    doc["sampler"].setdefault(key, math.ceil(w))
            if (doc.get("guard") or {}).get("summaries_in_window") == "per-minute":
                doc["guard"]["summaries_in_window"] = math.floor(w / 60.0)
            if (doc.get("guard") or {}).get("max_gap_s") == "per-minute":
                doc["guard"]["max_gap_s"] = min(w, 60.0)
            return json.dumps({"rc": 0, "window": data["window"], **doc}) + "\n"

        k.runner.scripts["c10-direct"] = direct
        k.runner.scripts["c10-direct-preflight"] = preflight
        k.runner.scripts["c10-direct-stop"] = stop
        k.runner.scripts["c10-shared"] = shared
        k.runner.scripts["c10-shared-preflight"] = shared_preflight
        k.runner.scripts["pod-bare"] = pod_bare
        k.runner.scripts["pod-bare-stop"] = pod_bare_stop

        def pod_clock(args: list[str], stdin: str) -> str:
            assert args == ["pod-clock"], args
            self.bare_clock_reads += 1
            return json.dumps(self.bare_clock) + "\n"

        k.runner.scripts["bare-window"] = bare_window
        k.runner.scripts["pod-clock"] = pod_clock
        k.runner.scripts["mock-timing"] = self.mock
        # The engine's page: its TTFT counters grow by 10 requests of 250 ms at every read,
        # so every window (a read at each edge) has vLLM's TTFT mean 250 ms (the bare arm's
        # validity compares B's window's with the paired direct one's).
        self.engine_reads = 0

        def engine(args: list[str], stdin: str) -> str:
            self.engine_reads += 1
            n = self.engine_reads
            return (
                f'vllm:time_to_first_token_seconds_bucket{{le="0.5"}} {10 * n}\n'
                f'vllm:time_to_first_token_seconds_bucket{{le="+Inf"}} {10 * n}\n'
                f"vllm:time_to_first_token_seconds_count {10 * n}\n"
                f"vllm:time_to_first_token_seconds_sum {2.5 * n}\n"
            )

        k.runner.scripts["engine-metrics"] = engine


def setup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *profiles: dict[str, Any], **kw: Any
) -> tuple[SessionCtx, Kit, FakeLoad, Box]:
    phase = kw.pop("phase", "8b")
    set_phase = "70b" if phase == "70b" else "8b"  # the rehearsal's is the 8B's
    if set_phase in SHARED_TARGETS:  # a test may have taken the shared set away
        monkeypatch.setitem(SHARED_TARGETS, set_phase, SHORT[set_phase])
    kw.setdefault("lab_root", str(REPO))
    ctx, k = make_ctx(tmp_path, phase=phase, start=M4Start(started_at=T0), **kw)
    write_set(Path(ctx.args.requests_dir), set_phase)
    ctx.tenant = Tenant("org-1", KEY)
    ctx.poolmgr.forbidden.add(KEY)
    k.platform.add_row(
        "pod1", model=ctx.model, ready=True, gpu_count=2 if phase == "70b" else 1,
        public_ip="198.51.100.7", proxy_port=40001, ssh_port=40022,
    )  # fmt: skip
    k.platform.pools[ctx.model]["replicas"][0]["token"] = TOKEN
    fake = FakeLoad(*profiles)
    monkeypatch.delenv(load.LAB_DIR_ENV, raising=False)
    return ctx, k, fake, Box(ctx, k, monkeypatch, fake)


def run_c10(ctx: SessionCtx) -> ItemResult:
    res = ItemResult("c10", "C10")
    try:
        load.c10(ctx, res)
    except AcceptanceError as e:
        res.status = "FAIL"
        res.notes.append(str(e))
    except NotRun as e:  # as the session's item runner records it
        res.status = "NOT RUN"
        res.notes.append(str(e))
    except Inconclusive as e:  # as the session's item runner records it (the noise rule)
        res.status = INCONCLUSIVE
        res.notes.append(str(e))
    return res
