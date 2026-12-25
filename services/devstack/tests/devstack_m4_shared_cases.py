"""Builders of the shared windows as C10's judge reads them (`m4_items_load.shared_rep`'s
records and each path's bench summary), for the verdict's tests: rule (b) reads these and
nothing else since the owner's decision of 2026-12-24.

Not a test module (no `test_` prefix).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any

from loom_bench.metrics.summary import RunSummary


def own_handshakes(path: str, *faults: str) -> dict[str, Any]:
    """The part of a c2 record (`m4_c10_judge.out_of_pod`) that says the direct client's own
    handshakes are known (or, with `faults`, are not); nothing on the gateway path."""
    return {"own_handshakes": {"client_faults": list(faults)}} if path == "direct" else {}


def b_ttft(p95_ms: float | None, *, whole: float | None = None) -> dict[str, Any]:
    """Rule (b)'s direct figure (`m4_c10_judge.direct_b_ttft`): `p95_ms`, by default of a
    window where no measured request had to open its own connection (`whole`: the p95 as
    measured, when some had)."""
    return {
        "p95_ms": p95_ms,
        "as_measured_ms": p95_ms if whole is None else whole,
        "source": "as measured" if whole is None else "rows",
        "client_faults": [],
    }


def _path(path: str, lag: Any) -> dict[str, Any]:
    parts = {p: {"n": 18, "sha256": f"{path}-{p}"} for p in ("warmup", "pass1", "pass2")}
    conns: dict[str, Any] = {"requests_in_window": 36}
    conns.update(
        {"upstream_new_in_window": 2} if path == "gateway" else {"new_in_window": 2, "new_total": 3}
    )
    return {
        "counts": {"ok": 36, "error": 0, "timeout": 0, "aborted": 0},
        "failed_by_status": {},
        "not_ok_by_status": {},
        "client_saturated_count": 0,
        "send_lag_p99_ms": 1.0,
        "cached_prompt_fraction": 0.0,
        "loop_lag_ms": {"p99": lag},
        "pass_ttft_p95_ms": [300.0, 301.0],
        "connections": conns,
        "sends": {"planned": parts, "sent": copy.deepcopy(parts)},
        "out_of_pod": {
            "path": path,
            "ms": {"n": 36, "p95": 4.0 if path == "gateway" else 3.0},
            **own_handshakes(path),
        },
    }


def window(index: int, *, after_rep: int | None = None, lag: Any = 2.0) -> dict[str, Any]:
    """One valid shared window's record: every check V1 to V12 holds, with the client's loop
    lag p99 `lag` on both paths."""
    return {
        "index": index,
        "after_rep": index if after_rep is None else after_rep,
        "rep": 3 + index,
        "pod": "pod1",
        "ran": True,
        "t0_gap_ms": 0.07,
        "gateway_idle_before_s": 65.0,
        "generator": {"cpu_pct": [20.0] * 4, "cpu_t": [5.0, 10.0, 15.0, 20.0], "missing": []},
        "observer": {"stats_missing": [], "product_events": [], "connections_not_counted": []},
        "gateway": _path("gateway", lag),
        "direct": _path("direct", lag),
    }


def mirrored(
    a: dict[str, Any], g: Sequence[RunSummary], d: Sequence[RunSummary], *, rehearsal: bool = False
) -> list[Mapping[str, RunSummary]]:
    """Give the attempt `a` valid shared windows (3, or the rehearsal's one) and return their
    summaries: window i's figures are `g[i]` and `d[i]`, by default a test's own separate
    windows', so (b) reads the figures it read before 2026-12-24 (no measured request of
    these windows opened its own connection: D_S' is D_S). Each follows a repetition
    of `a` and has its direct window's loop lag."""
    direct = {r["rep"]: r for r in a["reps"] if r["path"] == "direct"}
    docs = []
    for i in range(1 if rehearsal else 3):
        after = i if i in direct or not direct else max(direct)
        lag = ((direct.get(after) or {}).get("loop_lag_ms") or {}).get("p99", 2.0)
        docs.append(window(i, after_rep=after, lag=lag))
        docs[-1]["direct"]["b_ttft"] = b_ttft(d[i].ttft_ms.p95)
    a["shared"] = docs
    return [{"gateway": g[i], "direct": d[i]} for i in range(len(docs))]
