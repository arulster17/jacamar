"""The load client of A1 (measurement only): one process per repetition.

It is C10's own client: the bench's open loop (`loom_bench.loadgen.native.run_open_loop`)
over the transport of C10's load client (`loom_devstack.m4_c10_direct.build_transport`):

- `--arm direct`: mTLS, TLS 1.3, HTTP/1.1, to the pod proxy, with the pod's server name and
  token and a request id per request; connections kept 60 s;
- `--arm bare`: the same client, requests and times, plain HTTP straight to the stub engine.

The requests are the shape file's (arrival times, prompt and output tokens, the engine's
measured head and first-token times, sent to the stub in a marker). Prompts are filler of
the right size. It prints `ready` once everything is prepared, then waits for one line on
stdin: the CLOCK_MONOTONIC second at which the open loop starts.

Writes one JSON document to `--out`; every time in it is CLOCK_MONOTONIC seconds (Linux:
`time.perf_counter()` and `time.monotonic()` are the same clock; the document records the
difference it saw).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import ssl
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from loom_bench.client.openai_stream import PreparedRequest
from loom_bench.loadgen.native import run_open_loop
from loom_devstack import m4_c10_direct

KEEPALIVE_S = 60.0
MAX_INFLIGHT = 4096
REQUEST_TIMEOUT_S = 600.0
MODEL = "stub"
FILLER = "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor "
OPEN_SAMPLE_S = 0.1


def load_items(args: argparse.Namespace) -> list[dict[str, float]]:
    if args.idle:
        # One request at a time: each ends long before the next one starts.
        return [
            {"at": 0.2 + k * args.idle_every_s, "p": 1025, "n": 4, "h": 10.0, "f": 60.0}
            for k in range(args.idle)
        ]
    doc = json.loads(Path(args.shape).read_text())
    fields = doc["fields"]
    out = []
    for row in doc["reps"][str(args.rep)]:
        d = dict(zip(fields, row, strict=True))
        out.append(
            {
                "at": d["arrival_ms"] / 1000,
                "p": int(d["prompt_tokens"]),
                "n": int(d["completion_tokens"]),
                "h": d["engine_head_ms"],
                "f": d["head_to_first_token_ms"],
            }
        )
    return [x for x in out if x["at"] < args.duration]


def payload(item: dict[str, float], i: int, endpoint: str, body_bytes: float) -> dict[str, Any]:
    """The body the gateway (and C10's direct arm) sends, its prompt padded so that the
    encoded body has `body_bytes` bytes (never fewer than the marker needs)."""
    marker = f"[[a1 i={i} p={item['p']} n={item['n']} h={item['h']} f={item['f']}]] "

    def build(text: str) -> dict[str, Any]:
        base: dict[str, Any] = {"max_tokens": int(item["n"]), "temperature": 0, "ignore_eos": True}
        if endpoint == "chat":
            base = {"messages": [{"role": "user", "content": text}], **base}
        else:
            base = {"prompt": text, **base}
        return m4_c10_direct.upstream_payload(base, endpoint, "0" * 16)

    bare = len(json.dumps({**build(marker), "model": MODEL}, separators=(",", ":")).encode())
    more = max(0, round(body_bytes) - bare)
    return build(marker + (FILLER * (more // len(FILLER) + 1))[:more])


def prepare(args: argparse.Namespace, items: list[dict[str, float]]) -> list[PreparedRequest]:
    out = []
    for i, item in enumerate(items):
        size = args.body_fixed + args.body_per_token * item["p"]
        body = payload(item, i, args.endpoint, size)
        out.append(
            PreparedRequest(
                request_id=f"a1-{i}",
                endpoint=args.endpoint,
                payload=body,
                expected_prompt_tokens=int(item["p"]),
                max_tokens=int(item["n"]),
            )
        )
    return out


def transport_data(args: argparse.Namespace) -> tuple[dict[str, Any], Any]:
    if args.arm == "bare":
        return {"base_url": args.url.rstrip("/") + "/v1"}, None
    ctx = ssl.create_default_context(cafile=str(args.certs / "ca.crt"))
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(str(args.certs / "gateway.crt"), str(args.certs / "gateway.key"))
    token = (args.certs / f"{args.pod}.token").read_text().strip()
    return {"url": args.url, "server_name": args.pod, "token": token}, ctx


def request_docs(transport: Any, records: list[Any]) -> tuple[list[dict[str, Any]], float]:
    """A row per request, and the open loop's t0 (`m4_c10_direct.request_rows`' bound: the
    smallest transport start less the record's own send offset)."""
    t0 = min(s.sent - s.record.sent_at_s for s in transport.samples if s.record is not None)
    by_rec = {id(s.record): s for s in transport.samples if s.record is not None}
    rows = []
    for r in records:
        s = by_rec.get(id(r))
        first = None if r.first_token_at_s is None else t0 + r.first_token_at_s
        itl = r.itl_s
        rows.append(
            {
                "i": int(r.request_id.split("-")[1]),
                "rid": None if s is None else s.x_request_id,
                "ok": r.status.value == "ok",
                "status": r.status.value,
                "http_status": r.http_status,
                "warmup": bool(r.warmup),
                "scheduled": t0 + r.scheduled_at_s,
                "sent": t0 + r.sent_at_s,
                "wire": None if s is None else s.wire,
                "headers": None if s is None else s.headers,
                "first_byte": None if s is None else s.first_byte,
                "first_token": first,
                "done": None if r.finished_at_s is None else t0 + r.finished_at_s,
                "new_conn": None if s is None else s.new_conn,
                "min_rtt_ms": (
                    None if s is None or s.min_rtt_s is None else round(s.min_rtt_s * 1000, 4)
                ),
                "tokens": r.completion_tokens,
                "tpot_ms": round(sum(itl) / len(itl) * 1000, 4) if itl else None,
                "itl_max_ms": round(max(itl) * 1000, 3) if itl else None,
            }
        )
    return rows, t0


def load_seen(
    records: list[Any], rows: list[dict[str, Any]], t0: float, window: tuple[float, float]
) -> dict[str, Any]:
    """Tokens a second at the client (1 s bins) and open streams (every 100 ms, wire to
    done), over the measured window."""
    lo, hi = window
    stamps = [
        r.first_token_at_s + np.concatenate([[0.0], np.cumsum(r.itl_s)])
        for r in records
        if r.first_token_at_s is not None
    ]
    at = np.concatenate(stamps) if stamps else np.empty(0)
    bins = np.histogram(at, bins=np.arange(lo, hi + 1e-9, 1.0))[0]
    grid = np.arange(lo, hi, OPEN_SAMPLE_S)
    open_now = np.zeros(len(grid), dtype=int)
    for r in rows:
        if r["wire"] is not None and r["done"] is not None:
            open_now += (grid >= r["wire"] - t0) & (grid < r["done"] - t0)
    return {
        "tokens_per_s": float(np.count_nonzero((at >= lo) & (at < hi)) / (hi - lo)),
        "tokens_per_s_bins": [int(b) for b in bins],
        "open_streams": {
            "min": int(open_now.min()),
            "mean": float(open_now.mean()),
            "p95": float(np.percentile(open_now, 95)),
            "max": int(open_now.max()),
        },
    }


async def run(args: argparse.Namespace) -> dict[str, Any]:
    items = load_items(args)
    requests = prepare(args, items)
    data, ctx = transport_data(args)
    transport = m4_c10_direct.build_transport(data, MAX_INFLIGHT, ctx)
    print("ready", flush=True)
    line = await asyncio.get_running_loop().run_in_executor(None, sys.stdin.readline)
    start_at = float(line)
    await asyncio.sleep(max(0.0, start_at - time.monotonic()))
    clock_gap = time.perf_counter() - time.monotonic()
    result = await run_open_loop(
        m4_c10_direct.base_url(data),
        requests,
        [x["at"] for x in items],
        duration_s=args.duration,
        warmup_s=args.warmup,
        max_inflight=MAX_INFLIGHT,
        drain_timeout_s=args.drain,
        request_timeout_s=REQUEST_TIMEOUT_S,
        model=MODEL,
        transport=transport,
        keepalive_expiry_s=KEEPALIVE_S,
        loop_lag=True,
    )
    rows, t0 = request_docs(transport, result.records)
    sizes = [
        len(json.dumps({**r.payload, "model": MODEL}, separators=(",", ":")).encode())
        for r in requests
    ]
    window = (args.warmup, args.duration)
    out = {
        "arm": args.arm,
        "t0": t0,
        "t0_after_start_ms": round((t0 - start_at) * 1000, 3),
        "perf_minus_monotonic_ms": round(clock_gap * 1000, 6),
        "window": [t0 + window[0], t0 + window[1]],
        "body_bytes": {"min": min(sizes), "mean": sum(sizes) / len(sizes), "max": max(sizes)},
        "meta": result.meta,
        "client_saturated_count": result.client_saturated_count,
        "errors": Counter(
            r.error or r.status.value for r in result.records if r.status.value != "ok"
        ),
        **load_seen(result.records, rows, t0, window),
        "requests": rows,
    }
    await transport.aclose()
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--arm", choices=("direct", "bare"), required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--shape")
    p.add_argument("--rep", type=int, default=0)
    p.add_argument("--idle", type=int, default=0, help="N single requests, none overlapping")
    p.add_argument("--idle-every-s", type=float, default=0.4)
    p.add_argument("--endpoint", choices=("chat", "completions"), required=True)
    p.add_argument("--body-fixed", type=float, required=True)
    p.add_argument("--body-per-token", type=float, required=True)
    p.add_argument("--duration", type=float, required=True)
    p.add_argument("--warmup", type=float, required=True)
    p.add_argument("--drain", type=float, required=True)
    p.add_argument("--certs", type=Path, required=True)
    p.add_argument("--pod", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.write_text(json.dumps(asyncio.run(run(args))))


if __name__ == "__main__":
    main()
