"""Builders of the bare arm B as C10's judge reads it (`m4_c10_judge.BareArm`), for the
verdict's tests: B's repetition records, its bench summaries and per-request rows from a
profile (the kit's `records`), the paired direct repetitions' rows and the plan.

Not a test module (no `test_` prefix); `test_devstack_m4_load_c10_gates.py` and
`test_devstack_m4_c10_bare_rule.py` use it. Every repetition plans the same 40 requests,
`r0` to `r39`, sent 0.25 s apart; the first second is warm-up, so 36 are measured, in a
9 s window (the gates file's `summary`).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from devstack_m4_c10_kit import PROFILE, records

from loom_bench.metrics.summary import RunSummary, summarize_run
from loom_devstack import m4_c10_direct
from loom_devstack import m4_c10_judge as judge

REQUESTS = [{"request_id": f"r{i}"} for i in range(40)]
ARRIVALS = [0.25 * i for i in range(40)]
WARMUP_S = 1.0
WINDOW_S = 9.0
MEASURED = [q["request_id"] for q, a in zip(REQUESTS, ARRIVALS, strict=True) if a >= WARMUP_S]
# Each request on the wire this long after its send (the bare client's body encoding and
# loopback connect; the diagnosis of 2026-12-15 measured 1.1-1.3 ms, 0.5 ms here as the
# C10 kit's rows), and the judge's rounding taken off a wire-timed value, in seconds.
WIRE_S = 0.0005
ROUNDING_S = judge.BARE_ROW_ROUNDING_MS / 1000


def rep_summary_and_table(
    *, ttft_s: float, tpot_s: float = 0.030, tokens: int = 400, fail: int = 0,
    drop: Sequence[str] = (), short: Sequence[str] = (), spread_s: float = 0.0,
    row_edits: Sequence[tuple[str, str, Any]] = (), bare: bool = False,
) -> tuple[RunSummary, dict[str, Any]]:  # fmt: skip
    """One repetition's bench summary and its per-request rows (`REQUEST_FIELDS`): every
    request ok at `ttft_s` (plus `spread_s` x its index: request i's TTFT is ttft_s + i x
    spread_s) and `tpot_s` with `tokens` tokens, but the first `fail` (502), the requests
    in `drop` (no row: never sent) and those in `short` (half the tokens). `row_edits`:
    (request id, field, value) set in the rows only, after the summary. `bare`: a B
    repetition, whose requests go on the wire `WIRE_S` after their send (`wire_ms`; any
    other repetition's at its send). B's TTFT is timed from the wire since the owner's
    decision of 2026-12-20 (`m4_c10_judge.BARE_TTFT_FROM`), each value less
    `BARE_ROW_ROUNDING_MS`: so a B request's first token is placed `WIRE_S` + that rounding
    after `ttft_s`, and the judge reads B's TTFT as `ttft_s` (+ the spread) exactly, while
    the summary's own TTFT (from the send) is larger by `WIRE_S` + 0.001 ms."""
    wire_s, shift_s = (WIRE_S, WIRE_S + ROUNDING_S) if bare else (0.0, 0.0)
    p = {**PROFILE, "ttft": ttft_s, "tpot": tpot_s, "tokens": tokens, "fail": fail}
    recs = [r for r in records(REQUESTS, ARRIVALS, WARMUP_S, p) if r.request_id not in drop]
    for r in recs:
        if r.first_token_at_s is None:
            continue
        i = int(r.request_id[1:])
        n = tokens // 2 if r.request_id in short else tokens
        r.first_token_at_s = r.sent_at_s + shift_s + ttft_s + spread_s * i
        r.completion_tokens = n
        r.finished_at_s = r.first_token_at_s + tpot_s * (n - 1)
    summary = summarize_run(recs, window_s=WINDOW_S, gpus=1)
    fields = list(m4_c10_direct.REQUEST_FIELDS)

    def ms(v: float | None) -> float | None:
        return None if v is None else round(v * 1000, 3)

    rows = []
    for r in recs:
        row = dict.fromkeys(fields)
        row.update(
            request_id=r.request_id, status=r.status.value, http_status=r.http_status,
            warmup=r.warmup, scheduled_ms=ms(r.scheduled_at_s), sent_ms=ms(r.sent_at_s),
            wire_ms=ms(r.sent_at_s + wire_s) if r.sent_at_s is not None else None,
            first_token_ms=ms(r.first_token_at_s), done_ms=ms(r.finished_at_s),
            prompt_tokens=r.prompt_tokens, completion_tokens=r.completion_tokens,
            new_conn=True,
        )  # fmt: skip
        for rid, field, value in row_edits:
            if rid == r.request_id:
                row[field] = value
        rows.append([row[f] for f in fields])
    return summary, {"fields": fields, "rows": rows}


def window_read(**over: Any) -> dict[str, Any]:
    """`m4_items_load.bare_window`'s read of a 9 s window both records cover, no sign. A
    stall could be seen on every sampler line unless `sampler` gives those counts."""
    doc: dict[str, Any] = {
        "read": True, "window": [100.0, 100.0 + WINDOW_S], "clock": "pod",
        "sampler": {"files": 1, "s_lines": 9, "max_gap_s": 1.0, "next_after_end_t": 110.0},
        "guard": {"files": 1, "started_before": 50.0, "stopped_in_window": False,
                  "summaries_in_window": 0, "max_gap_s": WINDOW_S,
                  "next_summary_after_end_t": 150.0},
        "signs": {"total": 0, "guard_signs": 0, "guard_sign_kinds": [], "stall_seconds": [],
                  "compiler_seconds": 0, "files": 0, "files_not_listed": 0},
        "problems": [],
    }  # fmt: skip
    for k, v in over.items():
        doc[k] = {**doc[k], **v} if isinstance(v, dict) and isinstance(doc.get(k), dict) else v
    s = doc["sampler"]
    for key in ("gpu_util_lines", "vllm_lines", "stall_readable_lines"):
        s.setdefault(key, s["s_lines"])
    return doc


def rep_doc(rep: int, **over: Any) -> dict[str, Any]:
    """B's repetition record (`m4_items_load.bare_rep`) like-for-like with the gates file's
    direct repetitions (loop lag 2 ms, no cache hits, vLLM's TTFT mean 180 ms), no fault,
    no throttling, its longest chunk gap 40 ms (the gates file's direct one's), its window
    covered and without a sign."""
    doc: dict[str, Any] = {
        "rep": rep, "path": "bare", "run_id": f"c10-bare-{rep:08d}", "faults": [],
        "loop_lag_ms": {"p99": 2.0}, "cached_prompt_fraction": 0.0,
        "engine": {"ttft": {"mean_ms": 180.0}}, "cgroup": {"nr_throttled_rise": 0},
        "longest_chunk_gap_ms": 40.0, "guard_sampler": window_read(),
    }  # fmt: skip
    doc.update(over)
    return doc


def _key(kw: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(sorted((k, tuple(v) if isinstance(v, list | tuple) else v) for k, v in kw.items()))


def arm(
    *, reps: int = 3, ttft_s: float = 0.290, tpot_s: float = 0.030, tokens: int = 400,
    docs: dict[int, dict[str, Any]] | None = None, results: dict[int, dict[str, Any]] | None = None,
    no_result: Sequence[int] = (), want: int | None = None,
    direct_results: dict[int, dict[str, Any]] | None = None,
    preflight: dict[str, list[str]] | None = None,
) -> judge.BareArm:  # fmt: skip
    """A bare arm of `reps` repetitions at `ttft_s` and `tpot_s` (the gates file's direct
    path: 295 ms, 30 ms), each like-for-like with its paired direct repetition. `docs`
    overrides a repetition's record fields; `results` its rows (`rep_summary_and_table`'s
    keywords); `no_result` repetitions printed none; `want`: every planned request asks
    for exactly that many tokens; `direct_results` the paired direct repetitions' rows;
    `preflight` B's preflight faults by cause (None: the preflight belongs to another
    attempt)."""
    docs = docs or {}
    results = results or {}
    direct_results = direct_results or {}
    summaries: dict[int, RunSummary] = {}
    tables: dict[int, Any] = {}
    direct_tables: dict[int, Any] = {}
    # Built once per keyword set inside this call only: nothing is kept across tests (the
    # heap gate), and no table is shared with another arm a test may change.
    built: dict[tuple[Any, ...], tuple[RunSummary, dict[str, Any]]] = {}

    def rep(**kw: Any) -> tuple[RunSummary, dict[str, Any]]:
        key = _key(kw)
        if key not in built:
            built[key] = rep_summary_and_table(**kw)
        return built[key]

    for r in range(reps):
        if r not in no_result:
            kw = {
                "ttft_s": ttft_s, "tpot_s": tpot_s, "tokens": tokens, "bare": True,
                **results.get(r, {}),
            }  # fmt: skip
            summaries[r], tables[r] = rep(**kw)
        direct_tables[r] = rep(**{"ttft_s": 0.295, **direct_results.get(r, {})})[1]
    return judge.BareArm(
        docs={r: rep_doc(r, **docs.get(r, {})) for r in range(reps)},
        summaries=summaries,
        tables=tables,
        direct_tables=direct_tables,
        planned={r: dict.fromkeys(MEASURED, want) for r in range(reps)},
        preflight=preflight,
    )
