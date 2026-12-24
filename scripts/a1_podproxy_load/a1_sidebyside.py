"""The released pod proxy beside a candidate one, on one runner (SIDEBYSIDE.md; measurement only).

    python a1_sidebyside.py run --released-python <venv>/bin/python --released-tree DIR \
        --candidate-python <venv>/bin/python --candidate-tree DIR --work DIR --out DIR --replica 1
    python a1_sidebyside.py report <job 1's summary.json> <job 2's> <job 3's>

`run`: one job. Every repetition is A1's direct arm at the 70B shape with fresh processes
(`a1_run.Job.repetition`), the wrapper's stamps off for both proxies. `report`: the jobs
together, the pooled intervals and the verdict. Only the modes of `MODES` run here; A1's own
matrix is not started by anything on this branch.
"""

from __future__ import annotations

import argparse
import calendar
import gzip
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np

import a1_analyze as an
import a1_run
from loom_devstack.devcerts import ensure_dev_certs

Json = dict[str, Any]
MODES = ("sidebyside_smoke", "sidebyside")
SHAPE, REP = "70b", 0
MODULE = "services/podproxy/src/loom_podproxy/proxy.py"
STATE = re.compile(
    r"^(\S+ \S+),(\d{3}) INFO \S+ proxy state: window_s=(\S+) cpu_s=(\S+) tick_late_max_ms=(\S+) "
    r"tick_late_mean_ms=(\S+) open=(\d+) chunks=(\d+) bytes=(\d+)$"
)
MOMENTS = ("read_ms", "sent_ms", "head_ms", "head_out_ms", "chunk_ms", "chunk_out_ms")
# t's 97.5% point by degrees of freedom.
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306,
        9: 2.262, 10: 2.228, 11: 2.201}  # fmt: skip
# The figures of a pair: (name, unit, decides)
FIGURES = (
    ("cpu_us", "proxy CPU per chunk, us", True),
    ("cpu_rel", "proxy CPU per chunk, %", True),
    ("ttft_mean", "direct TTFT mean, ms", True),
    ("ttft_p95", "direct TTFT p95, ms", False),
    ("cpu_pct", "proxy CPU, points of one CPU", False),
)
MIN_VALID_PAIRS = 3  # of 4, per job and stub mode (SIDEBYSIDE.md, "The verdict")


def tree_identity(python: str, tree: Path, want: str) -> Json:
    """The tree is at the planned SHA and the venv holds exactly that tree's proxy."""
    sha = subprocess.check_output(["git", "-C", str(tree), "rev-parse", "HEAD"], text=True).strip()
    if sha != want:
        raise SystemExit(f"{tree} is at {sha}, plan.json says {want}")
    code = "import loom_podproxy.proxy as p; print(p.__file__)"
    installed = Path(subprocess.check_output([python, "-c", code], text=True).strip())
    ours = hashlib.sha256((tree / MODULE).read_bytes()).hexdigest()
    if hashlib.sha256(installed.read_bytes()).hexdigest() != ours:
        raise SystemExit(f"the installed proxy.py is not the one of {sha}")
    return {"sha": sha, "proxy_py_sha256": ours, **a1_run.proxy_identity(python)}


# ------------------------------------------------------------------------ the candidate's log


def read_log(text: str, docs: Json, samples: list[Json], wall_minus_mono: float) -> Json:
    """The log's own lines in the measured window, `proxy state:` against /proc and the stub."""
    lo, hi = docs["client"]["window"]
    states = []
    for line in text.splitlines():
        if m := STATE.match(line):
            at = calendar.timegm(time.strptime(m[1], "%Y-%m-%d %H:%M:%S")) + int(m[2]) / 1000
            keys = ("window_s", "cpu_s", "late_max", "late_mean", "open", "chunks", "bytes")
            vals = dict(zip(keys, map(float, m.groups()[2:]), strict=True))
            states.append({"at": at - wall_minus_mono, **vals})
    inside = [s for s in states if lo <= s["at"] <= hi]
    out: Json = {"bytes": len(text), "lines": text.count("\n"), "state_lines": len(states),
                 "state_lines_in_window": len(inside)}  # fmt: skip
    if len(inside) >= 2:
        a, b = inside[0], inside[-1]
        with_proxy = [s for s in samples if "proxy" in s["procs"]]
        t = [s["t"] for s in with_proxy]
        run = [s["procs"]["proxy"]["run_ns"] / 1e9 for s in with_proxy]
        out["state"] = {
            "span_s": round(b["at"] - a["at"], 3),
            "cpu_s_delta": round(b["cpu_s"] - a["cpu_s"], 3),
            "schedstat_s_delta": round(float(np.diff(np.interp([a["at"], b["at"]], t, run))[0]), 3),
            "chunks": int(sum(s["chunks"] for s in inside[1:])),
            "stub_chunks": int(an.chunks_between(docs["stub"], a["at"], b["at"])),
            "tick_late_max_ms": max(s["late_max"] for s in inside),
            "tick_late_mean_ms": round(float(np.mean([s["late_mean"] for s in inside])), 3),
            "open_min_max": [min(s["open"] for s in inside), max(s["open"] for s in inside)],
        }
    measured = {r["rid"] for r in docs["client"]["requests"] if not r["warmup"] and r["ok"]}
    lines, ordered, conns = [], 0, {"new": 0, "reused": 0, "-": 0}
    for line in text.splitlines():
        found = dict(re.findall(r" (\w+)=(\S+)", line))
        if found.get("id") not in measured:
            continue
        lines.append(line)
        conns[found["conn"]] += 1
        values = [found[k] for k in MOMENTS]
        if "-" not in values:
            nums = [float(v) for v in values]
            ordered += nums == sorted(nums)
    out["request_lines"] = {
        "measured_requests": len(measured), "with_a_line": len(lines),
        "all_moments_in_order": ordered, "conn": conns,
        "samples": [lines[len(lines) * k // 4] for k in (1, 2, 3)] if len(lines) >= 4 else lines,
    }  # fmt: skip
    return out


# ------------------------------------------------------------------------ one job


class SideBySide(a1_run.Job):
    def __init__(self, args: argparse.Namespace) -> None:
        self.plan: Json = json.loads((a1_run.HERE / "plan.json").read_text())
        self.mode = self.plan["mode"]
        if self.mode not in MODES:
            raise SystemExit(f"plan.json mode {self.mode!r}: only {MODES} run here")
        self.m: Json = self.plan[self.mode]
        self.args = args
        self.out: Path = args.out
        self.certs: Path = args.work / "certs"
        self.joined: dict[str, list[Json]] = {}
        self.logs: dict[str, Json] = {}
        self.pythons = {"R": args.released_python, "C": args.candidate_python}
        proxies = {
            "R": tree_identity(args.released_python, args.released_tree, self.plan["released_sha"]),
            "C": tree_identity(
                args.candidate_python, args.candidate_tree, self.plan["candidate_sha"]
            ),
        }
        if proxies["R"]["proxy_py_sha256"] == proxies["C"]["proxy_py_sha256"]:
            raise SystemExit("both venvs hold the same proxy")
        ensure_dev_certs(self.certs, (a1_run.POD,))
        (self.certs / "allow").write_text("127.0.0.1/32\n")
        cores = a1_run.siblings()
        self.pins = a1_run.pinning(cores)
        self.doc: Json = {
            "mode": self.mode, "replica": args.replica, "plan": self.plan,
            "meta": {**a1_run.meta(args.released_python, cores, self.pins), "proxies": proxies},
            "runs": {}, "pairs": [],
        }  # fmt: skip
        os.sched_setaffinity(0, {self.pins["harness"]})

    def keep(self, name: str, raw: Path, docs: Json, samples: list[Json]) -> None:
        super().keep(name, raw, docs, samples)
        text = (raw / "proxy.log").read_text(errors="replace")
        with gzip.open(self.out / "raw" / name / "proxy.log.gz", "wt") as f:
            f.write(text)
        self.logs[name] = read_log(text, docs, samples, time.time() - time.monotonic())

    def save(self) -> None:
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "summary.json").write_text(json.dumps(self.doc, indent=1))
        (self.out / "summary.md").write_text(job_text(self.doc))

    def run(self) -> int:
        order = self.m["order"]
        for stub_mode in self.plan["stub_gap_us"]:
            names = []
            for k, which in enumerate(order):
                name = f"{stub_mode}-{k + 1}-{which}"
                names.append(name)
                self.args.proxy_python = self.pythons[which]
                self.one(name, SHAPE, stub_mode, "direct", REP, stamps=False)
                self.doc["runs"][name] |= {"proxy_kind": which, "log": self.logs.get(name)}
                if k % 2:
                    pair = {n[-1]: n for n in names[-2:]}
                    self.doc["pairs"].append(
                        {"stub_mode": stub_mode, "pair": k // 2 + 1, "order": order[k - 1 : k + 1],
                         **compare(self.doc["runs"], pair["R"], pair["C"])}
                    )  # fmt: skip
                self.save()
        failed = [name for name, r in self.doc["runs"].items() if "failed" in r]
        print((self.out / "summary.md").read_text())
        if failed:
            print(f"FAILED repetitions: {failed}")
        return 1 if failed else 0


def compare(runs: Json, released: str, candidate: str) -> Json:
    r, c = runs[released], runs[candidate]
    out: Json = {"R": released, "C": candidate, "valid": False, "diff": None}
    if "failed" in r or "failed" in c:
        return out
    a, b = r["proxy"]["cpu_us_per_chunk"], c["proxy"]["cpu_us_per_chunk"]
    x, y = r["ttft_from_wire_ms"], c["ttft_from_wire_ms"]
    out["valid"] = not (r["invalid"] or c["invalid"])
    out["diff"] = {
        "cpu_us": b - a, "cpu_rel": 100 * (b / a - 1), "ttft_mean": y["mean"] - x["mean"],
        "ttft_p95": y["p95"] - x["p95"],
        "cpu_pct": c["proxy"]["cpu"]["cpu_pct"] - r["proxy"]["cpu"]["cpu_pct"],
    }  # fmt: skip
    return out


# ------------------------------------------------------------------------ text


def interval(values: list[float]) -> Json:
    n = len(values)
    if n < 2:
        return {"n": n, "mean": values[0] if values else None, "low": None, "high": None}
    mean = float(np.mean(values))
    half = T975[n - 1] * float(np.std(values, ddof=1)) / n**0.5
    return {"n": n, "mean": mean, "low": mean - half, "high": mean + half}


def show(i: Json) -> str:
    if i["mean"] is None:
        return "-"
    band = "no interval" if i["low"] is None else f"{i['low']:+.3f} to {i['high']:+.3f}"
    return f"{i['mean']:+.3f} ({band}), n {i['n']}"


def figure_rows(label: list[str], pairs: list[Json]) -> list[str]:
    return [*label, *(show(interval([p["diff"][k] for p in pairs])) for k, _, _ in FIGURES)]


def job_text(doc: Json) -> str:
    m = doc["meta"]
    lines = [
        f"## Released beside candidate, mode {doc['mode']}, job {doc['replica']}", "",
        *(["**SMOKE: debugging, short windows, not a result.**", ""]
          if doc["mode"] != "sidebyside" else []),
        f"CPU {m['cpu_model']}, siblings {m['siblings']}, pinning {m['pinning']}; released "
        f"{m['proxies']['R']['sha']}, candidate {m['proxies']['C']['sha']}", "",
    ]  # fmt: skip
    rows = []
    for name, r in doc["runs"].items():
        if "failed" in r:
            rows.append([name, "FAILED: " + r["failed"].splitlines()[-1][:120], *[""] * 9])
            continue
        lag = r["client"]["loop_lag_ms"] or {}
        rows.append([
            name, an.num(r["proxy"]["cpu_us_per_chunk"], 2), an.num(r["proxy"]["cpu"]["cpu_pct"]),
            an.num(r["proxy"]["cpu"]["wait_pct"], 3), an.mean_p95(r["ttft_from_wire_ms"]),
            str(r["ttft_from_wire_ms"]["n"]),
            f"{an.num(r['stub']['step_late_ms']['p99'])} / "
            f"{an.num(r['stub']['last_write_late_ms']['p99'])}",
            an.num(lag.get("p99")),
            f"{an.num(r['client']['tokens_per_s'], 0)}; "
            f"{an.num(r['client']['open_streams']['mean'], 1)}",
            an.num(r["host"]["steal_pct"], 3), f"{r['errors_all']}; {an.verdict(r['invalid'])}",
        ])  # fmt: skip
    lines += an.table(
        ["repetition", "proxy us/chunk", "proxy CPU %", "proxy wait %", "direct TTFT mean / p95 ms",
         "n", "stub step / last write late p99 ms", "client lag p99 ms", "tokens/s; open mean",
         "steal %", "errors; validity"], rows)  # fmt: skip
    lines += [f"- INVALID {n}: " + "; ".join(r["invalid"])
              for n, r in doc["runs"].items() if r.get("invalid")]  # fmt: skip
    lines += ["", "Candidate minus released, pair by pair:", ""]
    lines += an.table(
        ["stub mode", "pair (order)", *(text for _, text, _ in FIGURES), "valid"],
        [[p["stub_mode"], f"{p['pair']} ({p['order']})",
          *(f"{p['diff'][k]:+.3f}" if p["diff"] else "FAILED" for k, _, _ in FIGURES),
          "yes" if p["valid"] else "NO"] for p in doc["pairs"]],
    )  # fmt: skip
    lines += ["The candidate's own log, measured window (information):", ""]
    rows = []
    for name, r in doc["runs"].items():
        if (log := r.get("log")) and r["proxy_kind"] == "C":
            s, q = log.get("state") or {}, log["request_lines"]
            rows.append([
                name, str(log["state_lines_in_window"]), str(s.get("span_s")),
                f"{s.get('cpu_s_delta')} / {s.get('schedstat_s_delta')}",
                f"{s.get('chunks')} / {s.get('stub_chunks')}",
                f"{s.get('tick_late_max_ms')} / {s.get('tick_late_mean_ms')}",
                f"{q['with_a_line']} of {q['measured_requests']}; {q['all_moments_in_order']}",
                str(q["conn"]),
            ])  # fmt: skip
    lines += an.table(
        ["repetition", "state lines", "span s", "cpu_s / schedstat s", "chunks: line / stub",
         "tick late max / mean ms", "request lines; moments in order", "conn"], rows)  # fmt: skip
    for r in doc["runs"].values():
        if (log := r.get("log")) and r["proxy_kind"] == "C":
            lines += ["```", *log["request_lines"]["samples"], "```"]
            break
    return "\n".join(lines) + "\n"


def report(files: list[Path]) -> tuple[str, str]:
    plan: Json = json.loads((a1_run.HERE / "plan.json").read_text())
    docs = {d["replica"]: d for d in (json.loads(f.read_text()) for f in files)}
    m = plan[plan["mode"]]
    want_pairs = len(m["order"]) // 2
    reasons: list[str] = []
    slower: list[str] = []
    per_job, pooled, every = [], [], []
    for mode in plan["stub_gap_us"]:
        good_all, any_all, job_means = [], [], []
        for n in m["replicas"]:
            pairs = [p for p in docs.get(n, {"pairs": []})["pairs"] if p["stub_mode"] == mode]
            good = [p for p in pairs if p["valid"]]
            good_all += good
            any_all += [p for p in pairs if p["diff"]]
            job_means.append(good)
            if len(good) < min(MIN_VALID_PAIRS, want_pairs):
                reasons.append(f"job {n}, {mode}: {len(good)} valid pairs of {want_pairs}")
            per_job.append(figure_rows([mode, str(n)], good))
        pooled.append(figure_rows([mode], good_all))
        every.append(figure_rows([mode, "all pairs, invalid ones too"], any_all))
        if all(job_means):
            means = [
                {"diff": {k: float(np.mean([p["diff"][k] for p in g])) for k, _, _ in FIGURES}}
                for g in job_means
            ]
            every.append(figure_rows([mode, "the jobs' means, n = jobs"], means))
        for key, text, decides in FIGURES:
            low = interval([p["diff"][key] for p in good_all])["low"]
            if decides and low is not None and low > 0:
                slower.append(f"{mode}, {text}")
    for n, doc in docs.items():
        for name, r in doc["runs"].items():
            if r.get("proxy_kind") == "C" and ("failed" in r or r["errors_all"]):
                reasons.append(f"job {n}, {name}: the candidate failed or lost requests")
    verdict = "yes" if slower else ("cannot_tell" if reasons else "no")
    heads = [text for _, text, _ in FIGURES]
    lines = [
        f"## Candidate minus released: {len(docs)} of {len(m['replicas'])} job(s), "
        f"mode {plan['mode']}", "",
        *(["**SMOKE: debugging, not a result.**", ""] if plan["mode"] != "sidebyside" else []),
        f"Released {plan['released_sha']}, candidate {plan['candidate_sha']}. Each cell: mean of "
        "the paired differences (95% interval, t). Valid pairs only unless said.", "",
        *(f"- job {n}: {docs[n]['meta']['cpu_model'] if n in docs else 'MISSING'}"
          for n in m["replicas"]), "",
        "Pooled over the jobs (this decides):", "", *an.table(["stub mode", *heads], pooled),
        "Per job:", "", *an.table(["stub mode", "job", *heads], per_job),
        "Information, decides nothing:", "", *an.table(["stub mode", "what", *heads], every),
        f"**slower_beyond_noise: {verdict}**", "",
        *(f"- interval wholly above zero: {s}" for s in slower), *(f"- {r}" for r in reasons),
    ]  # fmt: skip
    return "\n".join(lines) + "\n", verdict


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="what", required=True)
    run = sub.add_parser("run")
    for which in ("released", "candidate"):
        run.add_argument(f"--{which}-python", required=True)
        run.add_argument(f"--{which}-tree", type=Path, required=True)
    run.add_argument("--work", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--replica", type=int, required=True)
    rep = sub.add_parser("report")
    rep.add_argument("files", type=Path, nargs="*")
    args = p.parse_args()
    if args.what == "run":
        raise SystemExit(SideBySide(args).run())
    text, _ = report(args.files)
    print(text)


if __name__ == "__main__":
    main()
