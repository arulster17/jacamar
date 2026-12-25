"""Read the jobs' artifacts and print every run's figures and the verdict by PLAN.md's rule:

python3 lag_analyze.py DIR   (DIR holds the unpacked artifacts, at any depth)
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from bisect import bisect_left, bisect_right
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
Json = dict[str, Any]


def pct(values: list[float], q: float) -> float | None:
    xs = sorted(values)
    if not xs:
        return None
    at = (len(xs) - 1) * q / 100
    lo = math.floor(at)
    return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (at - lo)


def mean(values: list[float]) -> float | None:
    return math.fsum(values) / len(values) if values else None


def client_figures(c: Json, doc: Json) -> Json:
    """One client process."""
    ll = c["lag_look"]
    lo, hi = doc["warmup_s"] * 1e6, (doc["warmup_s"] + doc["window_s"]) * 1e6  # us from t0
    stamps: list[int] = []
    for _, _, first, gaps in ll["chunks"]:
        t = first
        stamps.append(t)
        for g in gaps:
            t += g
            stamps.append(t)
    stamps = sorted(t for t in stamps if lo <= t < hi)
    # Chunks per loop turn: the chunk stamps between a turn's begin and end (1 us: rounding).
    per_turn, turn_us = [], []
    for b, d in zip(ll["turn_begin_us"], ll["turn_us"], strict=True):
        if lo <= b < hi:
            turn_us.append(d)
            n = bisect_right(stamps, b + d) - bisect_left(stamps, b)
            if n:
                per_turn.append(n)
    # The late ticks over the stub's steps: a step's burst, for this client, is from the
    # stub's first write to the client's last chunk stamp before the next step.
    shift = ll["t0_monotonic"] * 1e6
    steps = doc["stub"]["steps"]
    firsts = [t * 1e6 - shift for t in steps["first"]]
    ends = []
    for i, f in enumerate(firsts):
        nxt = firsts[i + 1] if i + 1 < len(firsts) else f + doc["step_ms"] * 1000
        k = bisect_left(stamps, nxt) - 1
        ends.append(stamps[k] if k >= 0 and stamps[k] > f else f)
    width = [(e - f) / 1000 for f, e in zip(firsts, ends, strict=True) if lo <= f < hi and e > f]
    ticks = []  # (late ms, did a step's burst overlap the time from the tick's due to its wake)
    for at, late in zip(ll["lag_at_us"], ll["lag_late_us"], strict=True):
        due = at - late
        k = bisect_right(firsts, at) - 1
        ticks.append((late / 1000, k >= 0 and ends[k] >= due))
    ticks.sort(reverse=True)
    top = ticks[: max(1, len(ticks) // 100)]
    # The first token: the client's stamp less the stub's stamp just before that write.
    out_at = {r[0]: r for r in doc["stub"]["requests"]}
    bias, added = [], []
    for rid, sent, first, _ in ll["chunks"]:
        if not lo <= first < hi:
            continue
        r = out_at[int(rid.split("-")[1])]
        b = (first - (r[3] * 1e6 - shift)) / 1000
        bias.append(b)
        added.append((first - sent) / 1000 - (r[3] - r[1]) * 1000)
    (w0, c0, s0), (w1, c1, s1) = ll["marks"][:2]
    return {
        "lag": c["loop_lag_ms"],  # the client's own summary: the figure the judge reads
        "send_lag_p99_ms": c["send_lag_p99_ms"],
        "chunks": len(stamps),
        "cpu_s": c1 - c0,
        "cpu_pct": 100 * (c1 - c0) / (w1 - w0),
        "cpu_wait_ms": None if s0 is None or s1 is None else (s1 - s0) / 1e6,
        "per_turn": per_turn,
        "turns": len(turn_us),
        "turn_p99_ms": (pct(turn_us, 99) or 0) / 1000,
        "burst_width_ms": mean(width),
        "late_in_burst": sum(b for _, b in top) / len(top),
        "all_in_burst": sum(b for _, b in ticks) / len(ticks),
        "bias": bias,
        "added": added,
        "errors": c["errors"],
        "failed": c["summary"]["counts"]["error"] + c["summary"]["counts"]["timeout"],
        "unsent": c["unsent"],
        "saturated": c["client_saturated_count"],
        "start_late_s": c["start_late_s"],
        "python": c["python"],
    }


def figures(doc: Json, plan: Json) -> Json:
    head = {k: doc[k] for k in ("name", "job", "slot", "position", "shape", "rep", "arm")}
    if "failed" in doc:
        return {**head, "invalid": ["failed: " + doc["failed"].strip().splitlines()[-1]]}
    parts = [client_figures(c, doc) for c in doc["clients"]]
    worst = max(parts, key=lambda p: p["lag"]["p99"] if p["lag"]["p99"] is not None else math.inf)
    t0 = doc["clients"][0]["lag_look"]["t0_monotonic"]
    lo, hi = t0 + doc["warmup_s"], t0 + doc["warmup_s"] + doc["window_s"]
    s = doc["stub"]["steps"]
    inside = [i for i, d in enumerate(s["due"]) if lo <= d < hi]
    tokens = sum(s["streams"][i] for i in inside)
    chunks = sum(p["chunks"] for p in parts)
    bias = [v for p in parts for v in p["bias"]]
    added = [v for p in parts for v in p["added"]]
    turns = [v for p in parts for v in p["per_turn"]]
    first_late = pct([(s["first"][i] - s["due"][i]) * 1000 for i in inside], 99)
    last_late = pct([(s["last"][i] - s["last_due"][i]) * 1000 for i in inside], 99)
    gaps = [(s["last"][i] - s["first"][i]) / s["streams"][i] * 1e6 for i in inside]
    steal = None
    a, b = doc["cpu_times"]
    if a and b:
        total = sum(b) - sum(a)
        steal = 100 * (b[7] - a[7]) / total if total else None
    lim, bad = plan["limits"], []
    if any(p["failed"] for p in parts):
        bad.append("a request failed")
    if any(p["unsent"] or p["saturated"] for p in parts):
        bad.append("requests not sent or held back")
    if any(p["start_late_s"] > lim["start_late_s_max"] for p in parts):
        bad.append("a client started late")
    if worst["lag"]["p99"] is None:
        bad.append("no lag sample")
    if steal is not None and steal > lim["steal_pct_max"]:
        bad.append(f"steal {steal:.2f}%")
    if first_late is None or first_late > lim["stub_first_write_late_p99_ms_max"]:
        bad.append(f"the stub's steps late ({first_late} ms)")
    if last_late is None or last_late > lim["stub_last_write_late_p99_ms_max"][doc["stub_mode"]]:
        bad.append(f"the stub's last writes late ({last_late} ms)")
    if not tokens or abs(chunks / tokens - 1) > lim["chunks_client_vs_stub_part_max"]:
        bad.append(f"chunks at the client {chunks}, at the stub {tokens}")
    return {
        **head,
        "invalid": bad,
        "p50": worst["lag"]["p50"], "p99": worst["lag"]["p99"], "max": worst["lag"]["max"],
        "n": worst["lag"]["n"], "p99_each": [p["lag"]["p99"] for p in parts],
        "streams": tokens / max(1, len(inside)), "chunks": chunks,
        "bias_mean": mean(bias), "bias_p50": pct(bias, 50), "bias_p95": pct(bias, 95),
        "bias_n": len(bias), "added_mean": mean(added), "added_p95": pct(added, 95),
        "cpu_us_chunk": sum(p["cpu_s"] for p in parts) / max(1, chunks) * 1e6,
        "cpu_pct": [p["cpu_pct"] for p in parts], "cpu_wait_ms": [p["cpu_wait_ms"] for p in parts],
        "per_turn_mean": mean(turns), "per_turn_p95": pct(turns, 95),
        "per_turn_max": max(turns, default=0), "turn_p99_ms": max(p["turn_p99_ms"] for p in parts),
        "burst_width_ms": worst["burst_width_ms"], "late_in_burst": worst["late_in_burst"],
        "all_in_burst": worst["all_in_burst"], "stub_gap_us": pct(gaps, 50),
        "stub_first_late_p99": first_late, "stub_last_late_p99": last_late, "steal": steal,
        "python": parts[0]["python"],
    }  # fmt: skip


COLUMNS = (
    ("run", "name"), ("pos", "position"), ("lag p50", "p50"), ("p99", "p99"), ("max", "max"),
    ("ticks", "n"), ("p99 per process", "p99_each"), ("streams/step", "streams"),
    ("first-token bias mean", "bias_mean"), ("p50", "bias_p50"), ("p95", "bias_p95"),
    ("bias n", "bias_n"), ("TTFT outside the stub, mean", "added_mean"), ("p95", "added_p95"),
    ("CPU us/chunk", "cpu_us_chunk"), ("CPU % per process", "cpu_pct"),
    ("CPU wait ms", "cpu_wait_ms"), ("chunks/turn mean", "per_turn_mean"),
    ("p95", "per_turn_p95"), ("max", "per_turn_max"), ("turn p99 ms", "turn_p99_ms"),
    ("burst width ms", "burst_width_ms"), ("latest 1% of ticks that met a burst", "late_in_burst"),
    ("of all ticks", "all_in_burst"), ("stub gap us", "stub_gap_us"),
    ("stub first write late p99", "stub_first_late_p99"),
    ("last", "stub_last_late_p99"), ("steal %", "steal"), ("invalid", "invalid"),
)  # fmt: skip


def show(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.3f}" if abs(v) < 10 else f"{v:.1f}"
    if isinstance(v, list):
        return ", ".join(show(x) for x in v) or "-"
    return "-" if v is None else str(v)


def line(f: Json) -> str:
    keys = ("p50", "p99", "max", "bias_mean", "cpu_us_chunk", "per_turn_mean", "stub_gap_us")
    return f"{f['name']}: " + " ".join(f"{k}={show(f.get(k))}" for k in keys) + (
        f" INVALID {f['invalid']}" if f["invalid"] else ""
    )


def verdict(name: str, excess: dict[tuple[int, int], float | None], limit: float) -> Json:
    """PLAN.md, "The reading rule". `excess`: (job, slot) -> ms; None: invalid or missing."""
    over = [k for k, v in excess.items() if v is not None and v > limit]
    whole = bool(excess) and all(v is not None for v in excess.values())
    n = len(excess)
    if 3 * len(over) >= 2 * n and len({job for job, _ in over}) >= 2:
        word = "over"
    elif whole and not over:
        word = "under"
    else:
        word = "not settled"
    return {"arm": name, "over": len(over), "of": n, "word": word}


def report(runs: list[Json], plan: Json, jobs: list[Json]) -> str:
    out = ["# The in-pod client's loop lag against a stub engine", ""]
    for j in jobs:
        out.append(f"- job {j['replica']}: {j['cpu']}, python {j['python'].split()[0]},"
                   f" pins {j['pins']}, commit {j['sha']}, run {j['run_id']}")  # fmt: skip
    by = {(r["job"], r["slot"], r["arm"]): r for r in runs}
    limit = plan["excess_limit_ms"]
    for shape in plan["shapes"]:
        slots = [
            (int(j), k, rep)
            for j, rows in plan["schedule"].items()
            for k, (s, rep) in enumerate(rows)
            if s == shape
        ]
        out += ["", f"## {shape}", "", "| " + " | ".join(h for h, _ in COLUMNS) + " |",
                "|" + "---|" * len(COLUMNS)]  # fmt: skip
        for r in sorted((r for r in runs if r["shape"] == shape), key=lambda r: r["name"]):
            out.append("| " + " | ".join(show(r.get(k)) for _, k in COLUMNS) + " |")
        arms = [a for a in plan["arms"] if a != "direct_like"]
        out += ["", "p99 minus the direct-like arm's (ms) / first-token bias mean minus arm"
                " `today`'s (ms)", "", "| job, repetition | " + " | ".join(arms) + " |",
                "|" + "---|" * (len(arms) + 1)]  # fmt: skip
        excess: dict[str, dict[tuple[int, int], float | None]] = {a: {} for a in arms}
        for j, k, rep in slots:
            ref, today = by.get((j, k, "direct_like")), by.get((j, k, "today"))
            cells = []
            for a in arms:
                r = by.get((j, k, a))
                ok = r is not None and ref is not None and not r["invalid"] and not ref["invalid"]
                e = round(r["p99"] - ref["p99"], 3) if ok and r and ref else None
                excess[a][j, k] = e
                same = r and today and not r["invalid"] and not today["invalid"]
                d = r["bias_mean"] - today["bias_mean"] if same and r and today else None
                cells.append(f"{show(e)} / {show(d)}")
            out.append(f"| {j}, r{rep} | " + " | ".join(cells) + " |")
        v = {a: verdict(a, excess[a], limit) for a in arms}
        shown = {"over": "EXCESS SHOWN", "under": "NO EXCESS", "not settled": "NOT SETTLED"}
        t = v["today"]
        out += ["", f"**{shape}, today's client: {shown[t['word']]}** (over {limit} ms in"
                f" {t['over']} of {t['of']} repetitions)"]  # fmt: skip
        for a in ("lean", "two"):
            said = {"over": "NOT REMOVED", "under": "REMOVED", "not settled": "NOT SETTLED"}
            word = said[v[a]["word"]] if t["word"] == "over" else "NOTHING TO REMOVE SHOWN"
            out.append(f"**{shape}, {a}: {word}** (over {limit} ms in {v[a]['over']} of"
                       f" {v[a]['of']})")  # fmt: skip
    return "\n".join(out) + "\n"


def main() -> None:
    plan = json.loads((HERE / "plan.json").read_text())
    root = Path(sys.argv[1])
    jobs = sorted((json.loads(p.read_text()) for p in root.rglob("job.json")),
                  key=lambda j: j["replica"])  # fmt: skip
    runs = []
    for p in sorted(root.rglob("j*-*.json.gz")):
        with gzip.open(p, "rt") as f:
            runs.append(figures(json.load(f), plan))
    print(report(runs, plan, jobs))


if __name__ == "__main__":
    main()
