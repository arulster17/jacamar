"""Apply C10's rule c2 (docs/phase1-m4-spec.md §9 Q14, the user's decision D3 of 2026-12-09) to
what a stored session report can give: free, read-only, on the operator's copy of a report.
Also how a stored C10 reads under the same-pod bare-arm rule (`new_rule_reading`).

    uv run python scripts/m4_c10_c2_stored_data.py <m4-8b.json> [<c10-8b.json.gz>]

c2 is per request: client TTFT minus the pod round trip's first byte, its exact p95 per
repetition, gateway <= direct + 10 ms. A report from before rule c2 (release 24324b4 and
earlier) holds no per-request client records, so the p95 form cannot be computed from it.
What it holds per repetition is each path's mean client TTFT (`ttft_mean_ms`) and mean
pod first byte (the gateway log's `upstream_first_byte_ms` mean; the direct client's
`first_byte_ms` mean), so this prints the mean form only, per pair: gateway mean minus
direct mean, against the same 10 ms. The mean form is not c2: it is printed as what the
stored data shows, never as a c2 verdict. A missing field prints "not available".

Under the bare-arm rule (the owner's decision of 2026-12-12T18:42Z: rules (a) and (c)
against a bare-engine arm on the same pod; "The FAILs of 12-09, 12-10 and 12-12 stand.
Sessions without a bare arm are NOT RUN under the new rule, never a pass."; its
allowances approved 2026-12-13, §9 item 28): a stored session has no bare arm, so its (a)
and (c) read "not measured: no bare arm" (their error limits still judged, as stored),
and every other rule, product event and invalid reason as stored; the attempt's verdict
then follows `m4_c10_judge.verdict`. Information only, never a verdict of record: a stored
FAIL stands whatever this prints.

With the session's C10 records file as a second argument (`c10-*.json.gz`,
`m4_items_load.write_records`), it also prints how rule (a)'s new-connection term (the
owner's answer of 2026-12-12T23:41:01Z, §9 item 28; approved 2026-12-13) reads the stored
direct rows (`newconn_reading`): per direct repetition the measured requests, those on a
new connection, those that qualified, those kept whole by reason, the rows with min_rtt,
D's TTFT p95 as measured (from the rows; the report's beside it, when given) and as (a)
reads it (`m4_c10_judge.direct_a_ttft` with the rows' own p95 and count), and both
geometric means. Rows without min_rtt (before PR #151) print "rule takes nothing off".
Information only: without a bare arm (a) stays "not measured: no bare arm".
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from pathlib import Path
from typing import Any

from loom_bench.stats import percentile
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load

BUDGET_MS = 10.0
# A stored rule label read back as the judge's state.
_STATES = {judge.C2_NOT_RUN: judge.NOT_RUN}


def _mean(value: Any) -> float | None:
    if isinstance(value, dict) and isinstance(value.get("mean"), int | float):
        return float(value["mean"])
    return None


def outside_pod_means(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Per C10 attempt and repetition: each path's mean client TTFT minus its mean pod
    first byte (ms), and the gateway's minus the direct path's."""
    out: list[dict[str, Any]] = []
    for item in report.get("items") or []:
        if item.get("item") != "c10":
            continue
        for n, attempt in enumerate((item.get("numbers") or {}).get("attempts") or []):
            by: dict[tuple[str, int], dict[str, Any]] = {
                (r.get("path"), r.get("rep")): r for r in attempt.get("reps") or []
            }
            for rep in sorted({k[1] for k in by}):
                row: dict[str, Any] = {"attempt": n, "rep": rep}
                for path in ("gateway", "direct"):
                    r = by.get((path, rep)) or {}
                    ttft = r.get("ttft_mean_ms")
                    if path == "gateway":
                        log = (r.get("upstream_timing") or {}).get("log")
                        fb = (
                            _mean(log.get("upstream_first_byte_ms"))
                            if isinstance(log, dict)
                            else None
                        )
                    else:
                        fb = _mean(r.get("first_byte_ms"))
                    row[path] = (
                        round(float(ttft) - fb, 3)
                        if isinstance(ttft, int | float) and fb is not None
                        else None
                    )
                g, d = row["gateway"], row["direct"]
                row["difference"] = None if g is None or d is None else round(g - d, 3)
                out.append(row)
    return out


def _state(label: Any) -> str:
    text = str(label)
    return _STATES.get(text, text)


def new_rule_reading(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Per stored C10 attempt: its stored verdict and rules, and how it reads under the
    bare-arm rule with no bare arm: (a) and (c) not measured (a miss of their error limit
    stays a miss, a direct or gateway path's invalid input stays invalid), the other
    rules, product events and invalid reasons as stored. Plus C10's outcome over the
    attempts (`m4_items_load.c10_outcome`)."""
    out: list[dict[str, Any]] = []
    for item in report.get("items") or []:
        if item.get("item") != "c10":
            continue
        verdicts: list[str] = []
        for n, attempt in enumerate((item.get("numbers") or {}).get("attempts") or []):
            stored = {k: _state(v) for k, v in (attempt.get("rules") or {}).items()}
            errors = (attempt.get("gates") or {}).get("errors") or {}
            rules = dict(stored)
            for key, path in (("a", "direct"), ("c", "gateway")):
                rate = errors.get(path)
                over = isinstance(rate, int | float) and rate > judge.MAX_ERROR_RATE
                was = stored.get(key)
                if over:
                    rules[key] = "invalid" if was == "invalid" else "miss"
                else:
                    rules[key] = "invalid" if was == "invalid" else judge.NOT_RUN
            product = list(attempt.get("product") or [])
            verdict = judge.verdict(product=product, rules=rules)
            if verdict in ("pass", judge.NOT_RUN) and attempt.get("invalid_reasons"):
                verdict = "invalid"
            verdicts.append(verdict)
            out.append(
                {
                    "attempt": n,
                    "stored_verdict": attempt.get("verdict"),
                    "stored_rules": attempt.get("rules"),
                    "verdict": verdict,
                    "rules": judge.rule_labels(
                        rules,
                        bare_gated=True,
                        bare_present=False,
                        b_gated=True,
                        b_recorded=True,
                    ),
                    "c10_outcome_so_far": load.c10_outcome(verdicts),
                }
            )
    return out


def _report_p95s(report: dict[str, Any] | None) -> dict[Any, float]:
    """The report's per-repetition direct TTFT p95 (to print beside the rows'), by run id
    and by (attempt, repetition)."""
    out: dict[Any, float] = {}
    for item in (report or {}).get("items") or []:
        if item.get("item") != "c10":
            continue
        for n, attempt in enumerate((item.get("numbers") or {}).get("attempts") or []):
            for r in attempt.get("reps") or []:
                v = r.get("ttft_p95_ms")
                if r.get("path") != "direct" or not isinstance(v, int | float):
                    continue
                if r.get("run_id"):
                    out[str(r["run_id"])] = float(v)
                out[(n, r.get("rep"))] = float(v)
    return out


def _geomean(values: list[float]) -> float | None:
    if not values or any(v <= 0 for v in values):
        return None
    return round(math.exp(sum(math.log(v) for v in values) / len(values)), 3)


def newconn_reading(
    records: dict[str, Any], report: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Per C10 attempt in a records file: each direct repetition read by rule (a)'s
    new-connection term (`m4_c10_judge.direct_a_ttft`, with the rows' own TTFT p95 and
    measured count, so the rows decide alone), and both geometric means."""
    by_report = _report_p95s(report)
    attempts: dict[int, list[dict[str, Any]]] = {}
    for rep in records.get("repetitions") or []:
        if rep.get("path") != "direct":
            continue
        table = rep.get("table")
        rows = judge.measured_rows(table) or []
        ttfts = [
            float(r["first_token_ms"]) - float(r["sent_ms"])
            for r in rows
            if r.get("status") == "ok"
            and isinstance(r.get("first_token_ms"), int | float)
            and isinstance(r.get("sent_ms"), int | float)
        ]
        p95 = percentile(ttfts, 95.0) if ttfts else None
        a = judge.direct_a_ttft(table, p95, len(ttfts))
        with_rtt = sum(1 for r in rows if isinstance(r.get("min_rtt_ms"), int | float))
        att = int(rep.get("attempt") or 0)
        report_ms = by_report.get(str(rep.get("run_id")), by_report.get((att, rep.get("rep"))))
        attempts.setdefault(att, []).append(
            {
                "rep": rep.get("rep"),
                "run_id": rep.get("run_id"),
                "measured": a.get("measured", len(ttfts)),
                "new": a.get("new"),
                "qualified": a.get("qualified"),
                "kept": a.get("kept"),
                "with_min_rtt": with_rtt,
                "as_measured_ms": None if p95 is None else round(p95, 3),
                "report_ms": report_ms,
                "rule_a_ms": None if a["p95_ms"] is None else round(float(a["p95_ms"]), 3),
                "source": a["source"],
                "reason": a.get("reason"),
                "note": "rule takes nothing off" if with_rtt == 0 else None,
            }
        )
    out = []
    for n in sorted(attempts):
        reps = attempts[n]
        out.append(
            {
                "attempt": n,
                "reps": reps,
                "geomean": {
                    k: _geomean([r[k] for r in reps if r[k] is not None])
                    if all(r[k] is not None for r in reps)
                    else None
                    for k in ("as_measured_ms", "rule_a_ms")
                },
            }
        )
    return out


def newconn_lines(reading: list[dict[str, Any]]) -> list[str]:
    lines = [
        "rule (a)'s new-connection term on the stored direct rows (information only; (a)"
        f" stays {judge.NO_BARE_ARM_NOT_RUN!r} without a bare arm):"
    ]
    for att in reading:
        for r in att["reps"]:
            lines.append(
                f"attempt {att['attempt']} direct rep {r['rep']}: measured {r['measured']},"
                f" new connection {r['new']}, qualified {r['qualified']}, kept {r['kept']},"
                f" rows with min_rtt {r['with_min_rtt']}; D TTFT p95 as measured"
                f" {r['as_measured_ms']} (report {r['report_ms']}), as (a) reads it"
                f" {r['rule_a_ms']} ({r['source']}"
                + (f": {r['reason']}" if r["reason"] else "")
                + ")"
                + (f"; {r['note']}" if r["note"] else "")
            )
        g = att["geomean"]
        lines.append(
            f"attempt {att['attempt']} geometric means: D as measured {g['as_measured_ms']},"
            f" D' as (a) reads it {g['rule_a_ms']}"
        )
    return lines


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 2):
        sys.stderr.write(
            "usage: python scripts/m4_c10_c2_stored_data.py <report.json> [<c10-records.json.gz>]\n"
        )
        return 2
    report = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    print("c2's p95 form: not computable (the report holds no per-request client records)")
    print("mean form (not c2): client TTFT mean - pod first-byte mean, ms")
    for row in outside_pod_means(report):
        diff = row["difference"]
        verdict = "not available" if diff is None else ("over" if diff > BUDGET_MS else "within")
        print(
            f"attempt {row['attempt']} rep {row['rep']}: gateway {row['gateway']},"
            f" direct {row['direct']}, difference {diff} ({verdict} {BUDGET_MS:g} ms)"
        )
    print("under the bare-arm rule (information only; a stored FAIL stands):")
    for row in new_rule_reading(report):
        print(
            f"attempt {row['attempt']}: stored {row['stored_verdict']}, now {row['verdict']}"
            f" (C10 so far: {row['c10_outcome_so_far']}); rules {json.dumps(row['rules'])}"
        )
    if len(argv) == 2:
        records = json.loads(gzip.decompress(Path(argv[1]).read_bytes()))
        for line in newconn_lines(newconn_reading(records, report)):
            print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
