"""Figures of A1 from one repetition's raw files, and of a direct/bare pair (README.md says
what each field means; PLAN.md the formulas and the validity limits)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

Json = dict[str, Any]
BIG_TURN_MS = 5.0
HERE = Path(__file__).resolve().parent
# Cuts whose two stamps are in causal order, so a wrong join shows as a large negative value.
# Not seg2d (the stub may read before the proxy's own stamp after the send) and not the
# differences of spans (`p_proxy`, `h_proxy`).
CAUSAL = (
    "stub", "stub_head", "seg1_wire_to_started", "seg2_started_to_stub", "seg2a_body_read",
    "seg2b_read_to_send", "seg2c_send", "seg3a_stub_head_to_proxy_read", "seg3_head_relay",
    "seg4_first_chunk_relay", "seg5_proxy_to_client", "seg6_first_token_after_first_chunk",
    "wire_to_stub", "stub_first_to_client", "stub_head_to_client",
)  # fmt: skip


def spread(values: Any, scale: float = 1000.0) -> Json:
    """n, mean, p50, p95, p99, max (seconds in, ms out; numpy's linear percentiles, as the
    bench's)."""
    v = np.asarray(values, dtype=float) * scale
    if not v.size:
        return {"n": 0, "mean": None, "p50": None, "p95": None, "p99": None, "max": None}
    p50, p95, p99 = np.percentile(v, [50, 95, 99])
    figures = {"mean": v.mean(), "p50": p50, "p95": p95, "p99": p99, "max": v.max()}
    return {"n": int(v.size), **{k: round(float(x), 4) for k, x in figures.items()}}


# ------------------------------------------------------------------------ one repetition


def join(client: Json, stub: Json, proxy: Json | None) -> list[Json]:
    """The measured requests (not warm-up, ended ok) with the stamps of all processes. The
    stub's by the marker's index, the proxy's by the request id."""
    engine = {
        r[0]: dict(zip(stub["request_fields"], r, strict=True)) for r in stub["requests"]
    }
    proxied = {r["rid"]: r for r in (proxy or {}).get("rows", []) if r.get("rid")}
    out = []
    for r in client["requests"]:
        if r["warmup"] or not r["ok"] or r["first_token"] is None or r["wire"] is None:
            continue
        out.append({**r, "stub": engine.get(r["i"]), "proxy": proxied.get(r["rid"])})
    return out


def ttft_rule_a(r: Json) -> float:
    """C10 rule (a)'s direct figure (D'): first token - sent, and for a request that opened
    its own connection less 2 x min_rtt, never more than its time before the wire."""
    ttft = float(r["first_token"] - r["sent"])
    if r["new_conn"] and r["min_rtt_ms"] is not None:
        ttft -= min(2 * r["min_rtt_ms"] / 1000, r["wire"] - r["sent"])
    return ttft


def pieces(r: Json) -> Json:
    """One request's time from the wire to the first token, cut at the stamps (s)."""
    s, p = r["stub"], r["proxy"]
    out = {
        "stub": s["first_out"] - s["recv"],
        "stub_head": s["head_out"] - s["recv"],
        "seg6_first_token_after_first_chunk": r["first_token"] - r["first_byte"],
    }
    if p is None:
        out["wire_to_stub"] = s["recv"] - r["wire"]
        out["stub_first_to_client"] = r["first_byte"] - s["first_out"]
        out["stub_head_to_client"] = r["headers"] - s["head_out"]
        return out
    out |= {
        "seg1_wire_to_started": p["started"] - r["wire"],
        "seg2_started_to_stub": s["recv"] - p["started"],
        "seg2a_body_read": p["read"] - p["started"],
        "seg2b_read_to_send": p["up_start"] - p["read"],
        "seg2c_send": p["up_sent"] - p["up_start"],
        "seg2d_sent_to_stub_recv": s["recv"] - p["up_sent"],
        "seg3_head_relay": p["head_out"] - s["head_out"],
        "seg3a_stub_head_to_proxy_read": p["up_head"] - s["head_out"],
        "seg4_first_chunk_relay": p["chunk_out"] - s["first_out"],
        "seg5_proxy_to_client": r["first_byte"] - p["chunk_out"],
        "proxy_only_seg2_seg4": (s["recv"] - p["started"]) + (p["chunk_out"] - s["first_out"]),
        # As the split on the pod, but against the stub's own stamps: no other run in it.
        "p_proxy": (p["up_head"] - p["started"]) - (s["head_out"] - s["recv"]),
        "h_proxy": (r["first_byte"] - s["first_out"]) - (r["headers"] - s["head_out"]),
    }
    if "up_connect" in p and "up_connected" in p:
        out["seg2_upstream_connect"] = p["up_connected"] - p["up_connect"]
    return out


def transport(r: Json) -> float:
    """Wire to first token without the stub engine's own time (read -> first chunk)."""
    return float(r["first_token"] - r["wire"] - (r["stub"]["first_out"] - r["stub"]["recv"]))


def expected_load(shape: Json, rep: int, step_ms: float, lo: float, hi: float) -> Json:
    """The load the shape itself gives in the window, by arithmetic: a request is open from
    its arrival to its first token (arrival + head + first-token time) plus one step for
    each further token. What the repetition achieved is compared with this."""
    grid = np.arange(lo, hi, 0.1)
    open_now = np.zeros(len(grid), dtype=int)
    tokens = 0
    step = step_ms / 1000
    for row in shape["reps"][str(rep)]:
        r = dict(zip(shape["fields"], row, strict=True))
        at = r["arrival_ms"] / 1000
        if at >= hi:
            continue
        first = at + (r["engine_head_ms"] + r["head_to_first_token_ms"]) / 1000
        times = first + step * np.arange(int(r["completion_tokens"]))
        tokens += int(np.count_nonzero((times >= lo) & (times < hi)))
        open_now += (grid >= at) & (grid < times[-1])
    return {
        "tokens_per_s": tokens / (hi - lo),
        "open_streams": {
            "min": int(open_now.min()), "mean": float(open_now.mean()), "max": int(open_now.max()),
        },
    }  # fmt: skip


def cpu_of(samples: list[Json], name: str, lo: float, hi: float) -> Json | None:
    inside = [s for s in samples if lo <= s["t"] <= hi and name in s["procs"]]
    if len(inside) < 2:
        return None
    a, b = inside[0], inside[-1]
    wall = b["t"] - a["t"]
    pa, pb = a["procs"][name], b["procs"][name]
    per_s = [
        100 * (y["procs"][name]["run_ns"] - x["procs"][name]["run_ns"]) / 1e9 / (y["t"] - x["t"])
        for x, y in zip(inside, inside[1:], strict=False)
    ]
    ticks = (pb["utime"] + pb["stime"]) - (pa["utime"] + pa["stime"])
    return {
        "from": a["t"],
        "to": b["t"],
        "cpu_s": (pb["run_ns"] - pa["run_ns"]) / 1e9,
        "cpu_pct": 100 * (pb["run_ns"] - pa["run_ns"]) / 1e9 / wall,
        "cpu_pct_max_1s": max(per_s),
        "cpu_pct_from_stat": 100 * ticks / b["hz"] / wall,
        "user_share": (pb["utime"] - pa["utime"]) / ticks if ticks else None,
        "wait_ms_per_s": (pb["wait_ns"] - pa["wait_ns"]) / 1e6 / wall,
        "wait_pct": 100 * (pb["wait_ns"] - pa["wait_ns"]) / 1e9 / wall,
    }


def host_of(samples: list[Json], lo: float, hi: float) -> Json:
    """Steal and busy time per CPU and over all (from /proc/stat, 10 ms ticks)."""
    inside = [s for s in samples if lo <= s["t"] <= hi]
    a, b = inside[0]["cpus"], inside[-1]["cpus"]
    out: Json = {"per_cpu": {}}
    steal = total = 0
    for cpu in b:
        d = [y - x for x, y in zip(a[cpu], b[cpu], strict=True)]
        whole = sum(d) or 1
        steal += d[7]
        total += whole
        out["per_cpu"][cpu] = {
            "busy_pct": round(100 * (whole - d[3] - d[4]) / whole, 2),
            "irq_softirq_pct": round(100 * (d[5] + d[6]) / whole, 2),
            "steal_pct": round(100 * d[7] / whole, 3),
        }
    out["steal_pct"] = round(100 * steal / (total or 1), 4)
    return out


def loop_figures(raw: Path, lo: float, hi: float) -> Json:
    def read(name: str) -> Any:
        return np.fromfile(raw / f"proxy-{name}.f64", dtype=np.float64)

    at, wall, cpu = read("turn_at"), read("turn_wall"), read("turn_cpu")
    inside = (at >= lo) & (at < hi)
    wall, cpu = wall[inside], cpu[inside]
    lag_at, lag = read("lag_at"), read("lag_late")
    lag = lag[(lag_at >= lo) & (lag_at < hi)]
    big = wall * 1000 >= BIG_TURN_MS
    return {
        "lag_ms": spread(lag),
        "turn_wall_ms": spread(wall),
        "turn_cpu_ms": spread(cpu),
        "turns_per_s": len(wall) / (hi - lo),
        "busy_wall_pct": 100 * float(wall.sum()) / (hi - lo),
        "busy_cpu_pct": 100 * float(cpu.sum()) / (hi - lo),
        "time_in_turns_over_5ms_pct": 100 * float(wall[big].sum()) / (hi - lo),
    }


def stub_figures(stub: Json, lo: float, hi: float) -> Json:
    steps = {k: np.asarray(v, dtype=float) for k, v in stub["steps"].items()}
    due = steps["due"]
    m = (due >= lo) & (due < hi)
    lag_at, lag = np.asarray(stub["lag_at"]), np.asarray(stub["lag_late"])
    late = steps["first"][m] - due[m]
    return {
        "step_late_ms": spread(late),
        "last_write_late_ms": spread(steps["last"][m] - steps["last_due"][m]),
        "step_write_span_ms": spread(steps["last"][m] - steps["first"][m]),
        "steps_per_s": float(m.sum()) / (hi - lo),
        "streams_per_step": spread(steps["streams"][m], 1.0),
        "chunks_per_s": float(steps["chunks"][m].sum()) / (hi - lo),
        "lag_ms": spread(lag[(lag_at >= lo) & (lag_at < hi)]),
    }


def chunks_between(stub: Json, lo: float, hi: float) -> float:
    first = np.asarray(stub["steps"]["first"])
    return float(np.asarray(stub["steps"]["chunks"])[(first >= lo) & (first < hi)].sum())


def analyze_run(raw: Path, client: Json, stub: Json, proxy: Json, samples: list[Json]) -> Json:
    lo, hi = client["window"]
    direct = client["arm"] == "direct"
    stamps = bool(proxy["stamps"])
    reqs = join(client, stub, proxy if direct and stamps else None)
    if any(r["stub"] is None or (direct and stamps and r["proxy"] is None) for r in reqs):
        raise RuntimeError("a measured request without its stub or proxy stamps")
    cut = [pieces(r) for r in reqs] if (stamps or not direct) else []
    names = sorted({k for c in cut for k in c})
    old = [r for r in reqs if not r["new_conn"]]
    measured = [r for r in client["requests"] if not r["warmup"]]
    out: Json = {
        "arm": client["arm"],
        "stamps": stamps,
        "requests_measured": len(measured),
        "requests_ok": len(reqs),
        "errors_all": sum(1 for r in client["requests"] if not r["ok"]),
        "error_texts": client["errors"],
        "ttft_from_wire_ms": spread([r["first_token"] - r["wire"] for r in reqs]),
        "ttft_from_wire_reused_ms": spread([r["first_token"] - r["wire"] for r in old]),
        "ttft_rule_a_ms": spread([ttft_rule_a(r) for r in reqs]),
        "transport_ms": spread([transport(r) for r in reqs]),
        "ttft_from_sent_ms": spread([r["first_token"] - r["sent"] for r in reqs]),
        "sent_to_wire_ms": spread([r["wire"] - r["sent"] for r in reqs]),
        "tpot_ms": spread([r["tpot_ms"] for r in reqs if r["tpot_ms"] is not None], 1.0),
        "min_rtt_ms": spread([r["min_rtt_ms"] for r in reqs if r["min_rtt_ms"]], 1.0),
        "new_client_connections": sum(1 for r in reqs if r["new_conn"]),
        "pieces_ms": {k: spread([c[k] for c in cut if k in c]) for k in names},
        "pieces_min_ms": {
            k: round(1000 * min(c[k] for c in cut if k in c), 4) for k in names
        },
        "pieces_below_minus_0_1_ms": {
            k: sum(1 for c in cut if k in c and c[k] < -0.0001) for k in names
        },
        "client": {
            "cpu": cpu_of(samples, "client", lo, hi),
            "loop_lag_ms": client["meta"].get("loop_lag_ms"),
            "send_late_ms": spread([r["sent"] - r["scheduled"] for r in measured]),
            "tokens_per_s": client["tokens_per_s"],
            "tokens_per_s_1s_min_max": [
                min(client["tokens_per_s_bins"]), max(client["tokens_per_s_bins"]),
            ],
            "open_streams": client["open_streams"],
            "body_bytes": client["body_bytes"],
        },
        "stub": {"cpu": cpu_of(samples, "stub", lo, hi), **stub_figures(stub, lo, hi)},
        "proxy": {"cpu": cpu_of(samples, "proxy", lo, hi)},
        "host": host_of(samples, lo, hi),
    }  # fmt: skip
    cpu = out["proxy"]["cpu"]
    if direct and cpu:
        chunks = chunks_between(stub, cpu["from"], cpu["to"])
        out["proxy"]["cpu_us_per_chunk"] = 1e6 * cpu["cpu_s"] / chunks if chunks else None
    if stamps:
        out["proxy"] |= loop_figures(raw, lo, hi)
    if direct and stamps:
        out["proxy"]["new_upstream_connections"] = sum(
            1 for r in reqs if "up_connect" in r["proxy"]
        )
        # The cut must add up to the whole, request by request.
        whole = [r["first_token"] - r["wire"] for r in reqs]
        parts = [
            c["seg1_wire_to_started"] + c["seg2_started_to_stub"] + c["stub"]
            + c["seg4_first_chunk_relay"] + c["seg5_proxy_to_client"]
            + c["seg6_first_token_after_first_chunk"]
            for c in cut
        ]  # fmt: skip
        out["cut_residual_ms_max"] = max(
            (abs(a - b) * 1000 for a, b in zip(whole, parts, strict=True)), default=None
        )
    return out


def check(run: Json, limits: Json | None) -> list[str] | None:
    """The reasons this repetition is INVALID by PLAN.md's limits (`plan.json`); None when
    no limits are set yet."""
    if limits is None:
        return None
    bad: list[str] = []

    def over(what: str, value: Any, limit: float) -> None:
        if value is None:
            bad.append(f"{what}: not measured")
        elif value > limit:
            bad.append(f"{what}: {value:.4g} over {limit:g}")

    def outside(what: str, value: Any, band: list[float]) -> None:
        if value is None:
            bad.append(f"{what}: not measured")
        elif not band[0] <= value <= band[1]:
            bad.append(f"{what}: {value:.4g} outside {band[0]:g}-{band[1]:g}")

    over("requests not ok", run["errors_all"], limits["errors_max"])
    over("host steal %", run["host"]["steal_pct"], limits["steal_pct_max"])
    over("stub step late p99 ms", run["stub"]["step_late_ms"]["p99"],
         limits["stub_step_late_p99_ms_max"])  # fmt: skip
    over("stub last write late p99 ms", run["stub"]["last_write_late_ms"]["p99"],
         limits["stub_last_write_late_p99_ms_max"][run["stub_mode"]])  # fmt: skip
    lag = run["client"]["loop_lag_ms"] or {}
    lag_max = limits["client_loop_lag_p99_ms_max"]
    key = f"{run['shape']}-{run['stub_mode']}-{run['arm']}"
    over("client loop lag p99 ms", lag.get("p99"), lag_max.get(key, lag_max["default"]))
    for piece in CAUSAL:
        low = run["pieces_min_ms"].get(piece)
        if low is not None and low < limits["segment_below_ms_max"]:
            bad.append(f"{piece} min ms: {low:.4g} (stamps joined wrongly?)")
    for name, limit in limits["wait_pct_max"].items():
        over(f"{name} waiting for a CPU %", (run[name]["cpu"] or {}).get("wait_pct"), limit)
    if run["expected_load"] is not None:
        want, load = run["expected_load"], limits["load"]
        streams, open_ = run["client"]["open_streams"], want["open_streams"]

        def near(value: float, part: float) -> list[float]:
            return [value * (1 - part), value * (1 + part)]

        outside("tokens/s at the client", run["client"]["tokens_per_s"],
                near(want["tokens_per_s"], load["tokens_per_s_part"]))  # fmt: skip
        outside("open streams mean", streams["mean"], near(open_["mean"], load["open_mean_part"]))
        outside("open streams max", streams["max"],
                [open_["max"] - load["open_max_abs"], open_["max"] + load["open_max_abs"]])  # fmt: skip
    return bad


# ------------------------------------------------------------------------ a pair


def diff(a: Json, b: Json) -> Json:
    return {
        k: None if a[k] is None or b[k] is None else round(a[k] - b[k], 4)
        for k in ("mean", "p50", "p95")
    }


def analyze_pair(d: Json, b: Json, dr: list[Json], br: list[Json]) -> Json:
    """The hop (direct - bare) of two repetitions of one condition, and the split the
    session's diagnosis used on the pod (A, P, H), from the same request in both arms.
    `dr`, `br`: the joined measured requests."""
    bare = {r["i"]: r for r in br}
    both = [(r, bare[r["i"]]) for r in dr if r["i"] in bare]
    a_, p_, h_ = [], [], []
    # Each direct request with the engine time its bare twin got: the same engine in both.
    same = spread([transport(x) + (y["first_token"] - y["wire"]) - transport(y) for x, y in both])
    twin = spread([y["first_token"] - y["wire"] for _, y in both])
    for x, y in both:
        c_head = x["headers"] - x["wire"]
        p_head = x["proxy"]["up_head"] - x["proxy"]["started"]
        b_head = y["headers"] - y["wire"]
        a_.append(c_head - p_head - (x["min_rtt_ms"] or 0.0) / 1000)
        p_.append(p_head - b_head)
        h_.append((x["first_byte"] - x["headers"]) - (y["first_byte"] - y["headers"]))
    stub_mean = d["pieces_ms"]["stub"]["mean"] - b["pieces_ms"]["stub"]["mean"]
    hop = diff(d["ttft_from_wire_ms"], b["ttft_from_wire_ms"])
    return {
        "paired_requests": len(both),
        "hop_ms": hop,
        "hop_reused_ms": diff(d["ttft_from_wire_reused_ms"], b["ttft_from_wire_reused_ms"]),
        "hop_rule_a_ms": diff(d["ttft_rule_a_ms"], b["ttft_from_wire_ms"]),
        "hop_same_engine_ms": diff(same, twin),
        "transport_diff_ms": diff(d["transport_ms"], b["transport_ms"]),
        "stub_time_mean_diff_ms": round(stub_mean, 4),
        "pod_split_ms": {"A": spread(a_), "P": spread(p_), "H": spread(h_)},
        "valid": None
        if d["invalid"] is None or b["invalid"] is None
        else not (d["invalid"] or b["invalid"]),
    }


# ------------------------------------------------------------------------ text


def num(v: Any, digits: int = 2) -> str:
    return "-" if v is None else f"{v:.{digits}f}"


def table(head: list[str], rows: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(head) + " |",
        "|" + "---|" * len(head),
        *("| " + " | ".join(r) + " |" for r in rows),
        "",
    ]


def mean_p95(s: Json | None) -> str:
    return "-" if not s else f"{num(s['mean'])} / {num(s['p95'])}"


def verdict(invalid: list[str] | None) -> str:
    return "no limits yet" if invalid is None else ("INVALID" if invalid else "valid")


def markdown(doc: Json) -> str:
    m = doc["meta"]
    lines = [
        f"## A1 pod proxy load, mode {doc['mode']}, job {doc['replica']}",
        "",
        *(["**SMOKE: debugging the harness, short windows, not a result.**", ""]
          if doc["mode"] == "smoke" else []),
        f"CPU {m['cpu_model']}, {m['nproc']} CPUs, siblings {m['siblings']}, "
        f"pinning {m['pinning']}, kernel {m['kernel']}, proxy {m['proxy']['python']}, "
        f"{m['proxy']['versions']}",
        "",
        "Direct minus bare, one job, same schedule (ms). Mean / p95 where two are given.",
        "",
    ]  # fmt: skip
    rows = []
    for p in doc["pairs"]:
        d, b = doc["runs"][p["direct"]], doc["runs"][p["bare"]]
        c = d["pieces_ms"]
        rows.append([
            p["condition"], str(d["ttft_from_wire_ms"]["n"]),
            mean_p95(d["ttft_from_wire_ms"]), mean_p95(b["ttft_from_wire_ms"]),
            mean_p95(p["hop_ms"]), mean_p95(p["hop_reused_ms"]), mean_p95(p["hop_rule_a_ms"]),
            mean_p95(p["hop_same_engine_ms"]),
            mean_p95(c["seg1_wire_to_started"]), mean_p95(c["seg2_started_to_stub"]),
            mean_p95(c["seg4_first_chunk_relay"]), mean_p95(c["seg5_proxy_to_client"]),
            mean_p95(b["pieces_ms"]["wire_to_stub"]),
            mean_p95(b["pieces_ms"]["stub_first_to_client"]),
            " ; ".join(mean_p95(p["pod_split_ms"][k]) for k in "APH"),
            {None: "no limits yet", True: "valid", False: "INVALID"}[p["valid"]],
        ])  # fmt: skip
    lines += table(
        ["condition", "n", "TTFT direct", "TTFT bare", "hop", "hop, reused conns",
         "hop, rule (a) form", "hop, same engine time", "seg1 wire->started",
         "seg2 started->stub", "seg4 first chunk relay", "seg5 proxy->client",
         "bare wire->stub", "bare stub->client", "A ; P ; H", "validity"], rows)  # fmt: skip
    rows = []
    for name, r in doc["runs"].items():
        if "failed" in r:
            rows.append([name, "FAILED: " + r["failed"].splitlines()[-1][:120]] + [""] * 14)
            continue
        px, st, cl = r["proxy"], r["stub"], r["client"]
        lag, turn = px.get("lag_ms"), px.get("turn_wall_ms")
        cl_lag = cl["loop_lag_ms"] or {}
        want = r["expected_load"]
        rows.append([
            name, num((px["cpu"] or {}).get("cpu_pct"), 1), num(px.get("cpu_us_per_chunk"), 1),
            num((px["cpu"] or {}).get("wait_pct"), 3),
            "-" if not lag else " / ".join(num(lag[k]) for k in ("mean", "p50", "p95", "p99", "max")),
            "-" if not turn else " / ".join(num(turn[k]) for k in ("p50", "p95", "p99", "max")),
            num(px.get("turns_per_s"), 0),
            num((st["cpu"] or {}).get("cpu_pct"), 1),
            " / ".join(num(st["step_late_ms"][k]) for k in ("p95", "p99", "max")),
            mean_p95(st["step_write_span_ms"]),
            num((cl["cpu"] or {}).get("cpu_pct"), 1),
            " / ".join(num(cl_lag.get(k)) for k in ("p99", "max")),
            f"{num(cl['tokens_per_s'], 0)} ({num((want or {}).get('tokens_per_s'), 0)})",
            " / ".join(num(cl["open_streams"][k], 0) for k in ("min", "mean", "max"))
            + (" (" + " / ".join(num(want["open_streams"][k], 0) for k in ("min", "mean", "max"))
               + ")" if want else ""),
            num(r["host"]["steal_pct"], 3), f"{r['errors_all']}; {verdict(r['invalid'])}",
        ])  # fmt: skip
    lines += table(
        ["repetition", "proxy CPU %", "proxy us/chunk", "proxy wait %",
         "proxy lag mean/p50/p95/p99/max", "turn p50/p95/p99/max", "turns/s", "stub CPU %",
         "step late p95/p99/max", "step write span", "client CPU %", "client lag p99/max",
         "tokens/s (expected)", "open min/mean/max (expected)", "steal %", "errors; validity"], rows)  # fmt: skip
    for name, r in doc["runs"].items():
        if r.get("invalid"):
            lines.append(f"- INVALID {name}: " + "; ".join(r["invalid"]))
    lines += [f"- PAIR FAILED {c}" for c in doc.get("pairs_failed", {})]
    if doc.get("stamps_control"):
        lines += ["", "Stamps on against off, proxy CPU per chunk (us):", ""]
        lines += [f"- {c}" for c in doc["stamps_control"]]
    return "\n".join(lines) + "\n"


def planned_conditions(plan: Json) -> list[tuple[str, str, str]]:
    """(condition, shape, stub mode) of every pair the mode plans, in run order."""
    out = [("idle", "idle", "burst")]
    for shape in plan["shapes"]:
        for rep in plan[plan["mode"]]["reps"]:
            out += [(f"{shape}-{m}-r{rep}", shape, m) for m in plan["stub_gap_us"]]
    return out


def side_by_side(files: list[Path]) -> tuple[str, bool]:
    """The jobs' tables, and whether everything planned is in them."""
    plan: Json = json.loads((HERE / "plan.json").read_text())
    docs = {d["replica"]: d for d in (json.loads(f.read_text()) for f in files)}
    replicas = plan[plan["mode"]]["replicas"]
    lines = [f"## A1: {len(docs)} of {len(replicas)} job(s) side by side, mode {plan['mode']}", ""]
    for n in replicas:
        lines.append(f"- job {n}: {docs[n]['meta']['cpu_model'] if n in docs else 'MISSING'}")
    lines.append("")
    whole = len(docs) == len(replicas)
    hops, own, reps = [], [], []
    seen: dict[tuple[str, int], tuple[float | None, float]] = {}
    for c, shape, mode in planned_conditions(plan):
        for n in replicas:
            doc = docs.get(n, {"pairs": [], "runs": {}})
            p = next((x for x in doc["pairs"] if x["condition"] == c), None)
            if p is None:
                whole = False
                word = "MISSING" if f"{c}-direct" not in doc["runs"] else "FAILED"
                hops.append([c, str(n), word] + [""] * 7)
                own.append([c, str(n), word] + [""] * 9)
                continue
            r = doc["runs"][p["direct"]]
            segs, px = r["pieces_ms"], r["proxy"]
            valid = {None: "no limits yet", True: "valid", False: "INVALID"}[p["valid"]]
            split = [p["pod_split_ms"][k]["mean"] for k in "APH"]
            hops.append([
                c, str(n), num(p["hop_rule_a_ms"]["p95"]), mean_p95(p["hop_ms"]),
                mean_p95(p["hop_reused_ms"]), mean_p95(p["hop_same_engine_ms"]),
                " ; ".join(num(v) for v in split), num(sum(split)),
                mean_p95(doc["runs"][p["bare"]]["pieces_ms"]["stub_first_to_client"]), valid,
            ])  # fmt: skip
            us = px.get("cpu_us_per_chunk")
            off = doc["runs"].get(f"{c}-direct-nostamps", {}).get("proxy", {})
            both = segs["proxy_only_seg2_seg4"]
            scaled = "-"
            if mode == "burst" and us and shape in plan["pod"]:
                low, high = plan["pod"][shape]["us_per_chunk"]
                scaled = " ; ".join(
                    f"{num(both[k] * low / us)} to {num(both[k] * high / us)}"
                    for k in ("mean", "p95")
                )
            own.append([
                c, str(n), mean_p95(both), scaled, mean_p95(segs["seg2_started_to_stub"]),
                mean_p95(segs["seg4_first_chunk_relay"]), mean_p95(segs["seg1_wire_to_started"]),
                mean_p95(segs["seg5_proxy_to_client"]),
                f"{num(px['cpu']['cpu_pct'], 1)}",
                f"{num(us, 1)} ({num(off.get('cpu_us_per_chunk'), 1)})",
                num(px["lag_ms"]["p95"]), valid,
            ])  # fmt: skip
            seen[c, n] = (us, segs["seg4_first_chunk_relay"]["mean"])
    for shape in plan["shapes"]:
        for mode in plan["stub_gap_us"]:
            for n in replicas:
                a, b = (seen.get((f"{shape}-{mode}-r{k}", n)) for k in (0, 1))
                if a and b:
                    reps.append([
                        f"{shape}-{mode}", str(n),
                        *(f"{num(x)} ; {num(y)} ; {num(None if x is None or y is None else y - x)}"
                          for x, y in zip(a, b, strict=True)),
                    ])  # fmt: skip
    lines += ["Like for like with the pod's hop (direct minus bare, the client's part in it), ms:", ""]
    lines += [
        f"- pod, {k}: hop mean rep 0 / 1 {' / '.join(map(str, v['hop_mean_ms']))}, p95 (rule (a), "
        f"3 repetitions) {v['hop_p95_ms']}" for k, v in plan["pod"].items()
    ]  # fmt: skip
    lines += ["", *table(
        ["condition", "job", "hop p95, rule (a) form", "hop mean / p95", "hop reused",
         "hop, same engine time", "A ; P ; H means", "A+P+H", "bare stub->client", "validity"],
        hops,
    )]  # fmt: skip
    lines += ["The proxy's own part (seg2 + seg4; seg1 and seg5 are mixed, proxy and client), ms.",
              "Scaled (INFERRED, burst only): x the pod's 141 to 226 us / this repetition's us.", ""]  # fmt: skip
    lines += table(
        ["condition", "job", "seg2 + seg4", "scaled to a pod: mean ; p95", "seg2", "seg4", "seg1",
         "seg5", "proxy CPU %", "us/chunk (stamps off)", "lag p95", "validity"], own)  # fmt: skip
    lines += ["Repetition 0 ; 1 ; difference in one job (steal of 0 proves no quiet host):", ""]
    lines += table(["condition", "job", "proxy us/chunk", "seg4 mean ms"], reps)
    for n, doc in docs.items():
        lines += [f"- job {n}, stamps: {t}" for t in doc.get("stamps_control", [])]
        for name, run in doc["runs"].items():
            if "failed" in run:
                whole = False
                lines.append(f"- job {n}, FAILED {name}")
            elif run["invalid"]:
                lines.append(f"- job {n}, INVALID {name}: " + "; ".join(run["invalid"]))
    return "\n".join(lines) + "\n", whole


def main() -> None:
    p = argparse.ArgumentParser(description="the jobs of one workflow run, side by side")
    p.add_argument("files", type=Path, nargs="*", help="each job's summary.json")
    text, whole = side_by_side(p.parse_args().files)
    print(text)
    raise SystemExit(0 if whole else 1)


if __name__ == "__main__":
    main()
