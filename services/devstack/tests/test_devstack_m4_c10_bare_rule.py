"""C10's rules (a) and (c) against the same-pod bare arm B (`m4_c10_judge`; the owner's
decision of 2026-12-12T18:42Z, by name; the allowances, B's validity numbers and classes
and the bounding rule are the package of 2026-12-12, approved 2026-12-13, but for the TTFT
allowance, 20 ms by the owner's decision A of 2026-12-14T00:44:10.460Z): each
comparison on its bound, the allowances read from their one place, the Lab row read by no
rule, B's validity in its three classes, the bounding rule for an incomplete B, the verdict
order, "no bare arm" giving NOT RUN and never a pass, the rehearsal's labels, a paid report
without B never passing its check, and the three stored sessions under the rule.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import devstack_m4_c10_bare_cases as cases
import devstack_m4_shared_cases as shared
import numpy as np
import pytest
from devstack_m4_c10_kit import REPO, run_c10, setup

from loom_bench.metrics.summary import RunSummary
from loom_devstack import m4_acceptance
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load
from loom_devstack.m4_session import expected_items

LAB = load.lab_figures("8b", [REPO])


def summary(ttft_s: float, **kw: Any) -> RunSummary:
    return cases.rep_summary_and_table(ttft_s=ttft_s, **kw)[0]


def path_rep(path: str, n: int, **over: Any) -> dict[str, Any]:
    """A gateway or direct repetition's record, like-for-like and valid (as the gates
    file's `rep`): 2 new connections for 36 requests, loop lag 2 ms, no cache hits, vLLM's
    TTFT mean 180 ms, c2's record (gateway 5 ms, direct 3 ms outside the pod at p95)."""
    conns: dict[str, Any] = {"requests_in_window": 36}
    if path == "gateway":
        conns.update(upstream_new_in_window=2, client={"new_in_window": 2})
    else:
        conns["new_in_window"] = 2
    oop = 5.0 if path == "gateway" else 3.0
    doc: dict[str, Any] = {
        "rep": n, "path": path, "connections": conns, "loop_lag_ms": {"p99": 2.0},
        "cached_prompt_fraction": 0.0, "invalid": [], "invalid_new": [], "product": [],
        "engine": {"ttft": {"p95_ms": 500.0, "mean_ms": 180.0}}, "longest_chunk_gap_ms": 40.0,
        "out_of_pod": {"path": path, "population": 36, "joined": 36, "missing": 0,
                       "ms": {"n": 36, "p50": oop / 2, "p95": oop, "p99": oop},
                       **shared.own_handshakes(path)},
    }  # fmt: skip
    doc.update(over)
    return doc


def judged(
    g_ms: float = 300.0, d_ms: float = 295.0, *, bare: Any, rehearsal: bool = False,
    r_hist: float = 10.0, r_raw: float | None = 21.0, g: dict[str, Any] | None = None,
    d: dict[str, Any] | None = None, reps: list[dict[str, Any]] | None = None, lab: Any = LAB,
) -> dict[str, Any]:  # fmt: skip
    """One paid attempt (3 repetitions) judged with `bare` (a `BareArm`, or None: no bare
    arm): the gateway path at `g_ms`, the direct path at `d_ms` (TTFT p95), `g` and `d`
    more summary keywords; (c)'s RTT term `r_hist`, (a)'s `r_raw`."""
    a: dict[str, Any] = {
        "reps": reps
        if reps is not None
        else [path_rep(p, n) for n in range(3) for p in ("direct", "gateway")]
    }
    raw = judge.rtt_raw([] if r_raw is None else [r_raw] * 5, [])
    g_sum = [summary(g_ms / 1000, **(g or {}))] * 3
    d_sum = [summary(d_ms / 1000, **(d or {}))] * 3
    judge.judge_attempt(
        a,
        g_sum,
        d_sum,
        rtt_hist_p95_ms=r_hist,
        raw_rtt=raw,
        lab=lab,
        rehearsal=rehearsal,
        bare=bare,
        shared_summaries=shared.mirrored(a, g_sum, d_sum, rehearsal=rehearsal),
    )
    return a


# ---------------------------------------------------------------------------- the rules


@pytest.mark.parametrize(
    ("d_kw", "miss"),
    [
        # B 290 + 20 (the owner's decision A, 2026-12-14; 10 until then) + R_raw 21 = 331:
        # on its bound.
        ({"d_ms": 331.0}, None),
        ({"d_ms": 331.5}, "(a) direct TTFT p95 331.5 > 331.000"),
        ({"d": {"tpot_s": 0.031}}, None),  # B 30 + 1.0
        ({"d": {"tpot_s": 0.0315}}, "(a) direct TPOT p95 31.5 > 31.000"),
        ({"d": {"tokens": 396}}, None),  # 36 x 396 / 9 = 1584 = 0.99 x B's 1600
        ({"d": {"tokens": 395}}, "(a) direct output tok/s 1580.0 < 1584.000"),
    ],
)
def test_a_is_the_direct_path_against_b_plus_the_allowances(
    d_kw: dict[str, Any], miss: str | None
) -> None:
    """(a): D TTFT p95 <= B's + 20 ms (the owner's decision A) + the raw RTT term; D TPOT
    p95 <= B's + 1.0 ms; D tok/s >= 0.99 x B's; on the 3 repetitions' geometric means (B:
    290 ms, 30 ms, 1600 tok/s). The gateway path stays inside (b) and (c) (315 ms)."""
    kw = {"g_ms": 315.0, "d_ms": 312.0, **d_kw}
    a = judged(bare=cases.arm(), **kw)
    if miss is None:
        assert a["verdict"] == "pass" and a["rules"]["a"] == "pass", a["misses"]
    else:
        assert a["verdict"] == "miss" and a["rules"]["a"] == "miss"
        assert a["misses"] == [miss]
    assert a["gates"]["a"]["against"] == "bare"
    assert a["bounds"]["a"]["ttft_p95_ms_max"] == pytest.approx(331.0)


@pytest.mark.parametrize(
    ("g_kw", "miss"),
    [
        # B 290 + 20 (decision A) + R_c 10 + §9 Q3's 10 = 330 (the direct path at 322 ms,
        # so (b) holds G <= 332).
        ({"g_ms": 330.0}, None),
        ({"g_ms": 330.5}, "TTFT p95 330.5 > 330.000"),
        ({"g": {"tpot_s": 0.031}}, None),
        ({"g": {"tpot_s": 0.0315}}, "TPOT p95 31.5 > 31.000"),
        ({"g": {"tokens": 396}}, None),
        ({"g": {"tokens": 395}}, "output tok/s 1580.0 < 1584.000"),
    ],
)
def test_c_is_the_gateway_path_against_b_plus_the_allowances_its_rtt_and_its_own_10_ms(
    g_kw: dict[str, Any], miss: str | None
) -> None:
    kw = {"d_ms": 322.0, **g_kw}
    a = judged(bare=cases.arm(), **kw)
    if miss is None:
        assert a["verdict"] == "pass" and a["rules"]["c"] == "pass", a["misses"]
    else:
        assert a["rules"]["c"] == "miss" and miss in a["misses"]
    assert a["bounds"]["c"]["ttft_p95_ms_max"] == pytest.approx(330.0)


def test_the_allowances_are_read_from_their_one_place(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every bound moves with the judge's named constant and with nothing else."""
    monkeypatch.setattr(judge, "BARE_TTFT_ALLOWANCE_MS", 5.0)
    monkeypatch.setattr(judge, "BARE_TPOT_ALLOWANCE_MS", 0.5)
    monkeypatch.setattr(judge, "BARE_TOK_S_FRACTION", 0.95)
    a = judged(bare=cases.arm())
    assert a["bounds"]["a"] == {
        "ttft_p95_ms_max": 290.0 + 5.0 + 21.0, "tpot_p95_ms_max": 30.5,
        "output_tok_s_min": pytest.approx(0.95 * 1600.0),
    }  # fmt: skip
    assert a["bounds"]["c"]["ttft_p95_ms_max"] == 290.0 + 5.0 + 10.0 + 10.0
    assert a["gates"]["bare"]["allowances"] == {
        "ttft_ms": 5.0, "tpot_ms": 0.5, "tok_s_fraction": 0.95, "approved": True,
        "approved_on": "2026-12-13T03:39:01Z", "ttft_decided_on": "2026-12-14T00:44:10.460Z",
    }  # fmt: skip


def test_the_lab_row_is_read_by_no_rule() -> None:
    """With the Lab row, without it, or with an absurd one, the verdict, rules, gates and
    bounds are the same: the Lab row is information only (beside the rules,
    `m4_items_load.bare_beside_rules`)."""
    absurd = SimpleNamespace(
        ttft_p95_ms=SimpleNamespace(hi=1.0, lo=0.5, mean=0.7),
        tpot_p95_ms=SimpleNamespace(hi=1.0, lo=0.5, mean=0.7),
        output_tok_s=SimpleNamespace(hi=1e9, lo=1e8, mean=5e8),
    )
    keys = ("verdict", "rules", "gates", "bounds", "misses", "invalid_reasons")
    for g_ms, d_ms in ((300.0, 295.0), (500.0, 495.0), (440.0, 436.0)):
        views = [
            {k: judged(g_ms, d_ms, bare=cases.arm(), lab=lab).get(k) for k in keys}
            for lab in (LAB, None, absurd)
        ]
        assert views[0] == views[1] == views[2], (g_ms, d_ms)


# ---------------------------------------------------------------------------- B's validity

CLASS_1 = {
    "a fault the driver recorded": {"docs": {1: {"faults": ["send lag p99 80.0 ms > 50 ms"]}}},
    "the session lost, no result": {
        "docs": {2: {"faults": ["the bare arm's SSH session ended before its result (eof)"]}},
        "no_result": [2],
    },
    "loop lag over the direct one's + 1 ms": {"docs": {0: {"loop_lag_ms": {"p99": 3.5}}}},
    "no loop-lag figure": {"docs": {0: {"loop_lag_ms": {}}}},
    "did not run": {"no_result": [1], "docs": {1: {"faults": []}}},
    "no chunk-gap figure from B's client": {"docs": {0: {"longest_chunk_gap_ms": None}}},
    "its preflight failed for a test-client cause": {
        "preflight": {
            "client": ["B's preflight: the bare arm's SSH session ended (eof)"],
            "other": [],
        },
    },
}


@pytest.mark.parametrize("name", sorted(CLASS_1))
def test_b_s_test_client_makes_a_would_be_pass_invalid_and_never_a_miss_anything_else(
    name: str,
) -> None:
    """Class (1): an invalid input of (a) and (c), so a would-be pass is invalid (the one
    re-run); a miss elsewhere stays a miss."""
    b = cases.arm(**CLASS_1[name])
    a = judged(bare=b)
    assert a["verdict"] == "invalid", a["invalid_reasons"]
    assert a["rules"]["a"] == a["rules"]["c"] == "invalid"
    assert any("(bare)" in r or r.startswith("B's preflight") for r in a["invalid_reasons"])
    assert a["gates"]["bare"]["client_faults"]
    assert judged(500.0, 295.0, bare=b)["verdict"] == "miss"  # (b) and (c) miss
    assert judged(340.0, 335.0, bare=b)["verdict"] == "miss" or name in (
        "the session lost, no result",
        "did not run",
    )  # (a) against B: a miss stands; without B2's result its bound is open


WIDE = cases.window_read(window=[0.0, 120.0], sampler={"s_lines": 120},
                         guard={"summaries_in_window": 2, "max_gap_s": 60.0})  # fmt: skip
FEW_SUMMARIES = {**WIDE, "guard": {**WIDE["guard"], "summaries_in_window": 1}}
CLASS_2 = {
    "nr_throttled rose": {"docs": {1: {"cgroup": {"nr_throttled_rise": 1}}}},
    "nr_throttled not read": {"docs": {1: {"cgroup": {"nr_throttled_rise": None}}}},
    # The counter fell: not one continuous counter, so its rise is not known (never 0).
    "nr_throttled fell": {"docs": {1: {"cgroup": {"nr_throttled_rise": -5}}}},
    # B 0.0 against the direct path's 0.011 (`direct_cached` in the test).
    "cached share below the direct one's": {"docs": {0: {"cached_prompt_fraction": 0.0}}},
    "no cached share": {"docs": {0: {"cached_prompt_fraction": None}}},
    "vLLM's TTFT mean 5.1 ms above": {"docs": {2: {"engine": {"ttft": {"mean_ms": 185.1}}}}},
    "no vLLM TTFT mean": {"docs": {2: {"engine": {}}}},
    "request ids not the direct one's": {"direct_results": {1: {"drop": ["r20"]}}},
    "a measured request failed": {"results": {0: {"fail": 5}}},
    "a measured request missing": {"results": {0: {"drop": ["r30"]}}},
    "a measured request short": {"results": {0: {"short": ["r31"]}}, "want": 400},
    "the window not read": {"docs": {0: {"guard_sampler": {"read": False, "error": "ssh 255"}}}},
    "a problem in the read": {
        "docs": {0: {"guard_sampler": cases.window_read(problems=["no pod sampler file"])}}
    },
    "too few sampler lines": {
        "docs": {0: {"guard_sampler": cases.window_read(sampler={"s_lines": 8})}}
    },
    # Enough lines, but one hole longer than 2 s between them: a stall could hide in it.
    "a hole in the sampler's lines": {
        "docs": {0: {"guard_sampler": cases.window_read(sampler={"max_gap_s": 2.001})}}
    },
    "the sampler's longest gap not read": {
        "docs": {0: {"guard_sampler": cases.window_read(sampler={"max_gap_s": None})}}
    },
    "the guard not started before": {
        "docs": {0: {"guard_sampler": cases.window_read(guard={"started_before": None})}}
    },
    "the guard stopped in the window": {
        "docs": {0: {"guard_sampler": cases.window_read(guard={"stopped_in_window": True})}}
    },
    "too few guard summaries": {"docs": {0: {"guard_sampler": FEW_SUMMARIES}}},
    # Enough summaries, but a hole longer than 120 s between them: its own signs could hide.
    "a hole in the guard's summaries": {
        "docs": {0: {"guard_sampler": cases.window_read(guard={"max_gap_s": 120.001})}}
    },
    "the guard's longest gap not read": {
        "docs": {0: {"guard_sampler": cases.window_read(guard={"max_gap_s": None})}}
    },
    # The paired direct repetitions' chunk gap is 40 ms (`path_rep`).
    "chunk gap above the direct one's + 50 ms": {"docs": {1: {"longest_chunk_gap_ms": 90.001}}},
    "no chunk gap for the paired direct one": {"direct": {"longest_chunk_gap_ms": None}},
    "a scheduled time not the direct row's": {
        "results": {1: {"row_edits": (("r20", "scheduled_ms", 5000.5),)}}
    },
    "prompt tokens not the direct row's": {
        "results": {2: {"row_edits": (("r9", "prompt_tokens", 51),)}}
    },
    "completion tokens not the direct row's": {
        "results": {0: {"row_edits": (("r33", "completion_tokens", 401),)}}
    },
    "its preflight failed for another cause": {
        "preflight": {"client": [], "other": ["B's preflight: HTTP [200, 502, 200] (2 of 3 ok)"]}
    },
}


@pytest.mark.parametrize("name", sorted(CLASS_2))
def test_b_slower_or_different_makes_a_would_be_pass_not_run_and_never_a_miss_anything_else(
    name: str,
) -> None:
    """Class (2): (a) and (c) not measured where they would pass: C10 NOT RUN, never a
    pass, never re-run; a miss elsewhere stays a miss."""
    reps = None
    kw = dict(CLASS_2[name])
    direct = kw.pop("direct", {})
    if name == "cached share below the direct one's":  # direct_cached: 0.011 > B's 0 + 0.01
        direct = {"cached_prompt_fraction": 0.011}
    if direct:
        reps = [path_rep(p, n, **(direct if p == "direct" else {}))
                for n in range(3) for p in ("direct", "gateway")]  # fmt: skip
    b = cases.arm(**kw)
    a = judged(bare=b, reps=reps)
    assert a["verdict"] == judge.NOT_RUN, (a["verdict"], a["invalid_reasons"], a["misses"])
    assert a["rules"]["a"] == a["rules"]["c"] == judge.BARE_NOT_MEASURED
    assert a["gates"]["bare"]["not_measured"] and a["gates"]["bare"]["client_faults"] == []
    assert load.c10_outcome([a["verdict"]]) == judge.NOT_RUN  # never re-run
    assert judge.not_run_reasons(a)
    assert judged(500.0, 295.0, bare=b, reps=reps)["verdict"] == "miss"


def test_the_window_s_guard_summaries_cover_it_at_one_a_minute() -> None:
    """The coverage limits: 2 summaries in a 120 s window cover it, 1 does not; 108 of
    120 sampler lines (0.9 a second) cover it, 107 do not."""
    assert judged(bare=cases.arm(docs={0: {"guard_sampler": WIDE}}))["verdict"] == "pass"
    few = cases.window_read(window=[0.0, 120.0], sampler={"s_lines": 107},
                            guard={"summaries_in_window": 2})  # fmt: skip
    enough = cases.window_read(window=[0.0, 120.0], sampler={"s_lines": 108},
                               guard={"summaries_in_window": 2})  # fmt: skip
    assert judged(bare=cases.arm(docs={0: {"guard_sampler": enough}}))["verdict"] == "pass"
    assert judged(bare=cases.arm(docs={0: {"guard_sampler": few}}))["verdict"] == judge.NOT_RUN


def test_the_sampler_covers_the_window_only_without_a_hole_over_2_s() -> None:
    """The sampler's longest gap between lines, the window's edges included: 2.0 s (one
    missed line) covers it, 2.001 s does not, even with every other line there (120 lines
    in a 120 s window)."""
    assert judge.BARE_SAMPLER_MAX_GAP_S == 2.0

    def read(gap: float) -> dict[str, Any]:
        return {**WIDE, "sampler": {**WIDE["sampler"], "max_gap_s": gap}}

    on = judged(bare=cases.arm(docs={0: {"guard_sampler": read(2.0)}}))
    assert on["verdict"] == "pass", on["gates"]["bare"]
    over = judged(bare=cases.arm(docs={0: {"guard_sampler": read(2.001)}}))
    assert over["verdict"] == judge.NOT_RUN
    assert any("longest gap" in r for r in over["gates"]["bare"]["not_measured"])


def test_the_guard_covers_the_window_only_without_a_hole_over_120_s() -> None:
    """The guard's longest gap between summary lines, the window's edges included: 120 s
    (twice its 60 s period) covers it, 120.001 s does not, even with enough summaries."""
    assert judge.BARE_GUARD_MAX_GAP_S == 2 * judge.BARE_GUARD_SUMMARY_EVERY_S == 120.0

    def read(gap: float) -> dict[str, Any]:
        return {**WIDE, "guard": {**WIDE["guard"], "max_gap_s": gap}}

    on = judged(bare=cases.arm(docs={0: {"guard_sampler": read(120.0)}}))
    assert on["verdict"] == "pass", on["gates"]["bare"]
    over = judged(bare=cases.arm(docs={0: {"guard_sampler": read(120.001)}}))
    assert over["verdict"] == judge.NOT_RUN
    assert any("compile guard's longest gap" in r for r in over["gates"]["bare"]["not_measured"])


def test_the_vllm_gap_the_chunk_gap_and_the_loop_lag_limits_hold_on_their_bound() -> None:
    doc = {"engine": {"ttft": {"mean_ms": 185.0}}, "loop_lag_ms": {"p99": 3.0},
           "longest_chunk_gap_ms": 90.0}  # fmt: skip
    on = cases.arm(docs={0: doc})
    assert judged(bare=on)["verdict"] == "pass"


def test_the_same_load_check_compares_each_measured_id_exactly() -> None:
    """For every measured request id, B's scheduled time, prompt tokens and completion
    tokens against the paired direct row's: an identity, no tolerance."""
    _, d = cases.rep_summary_and_table(ttft_s=0.295)
    _, b = cases.rep_summary_and_table(ttft_s=0.290)
    same = judge.same_load(b, d)
    zero = dict.fromkeys(judge.SAME_LOAD_FIELDS, 0)
    assert same == {"readable": True, "compared": 36, "differ": 0, "by_field": zero,
                    "examples": []}  # fmt: skip
    _, off = cases.rep_summary_and_table(
        ttft_s=0.290, row_edits=(("r12", "scheduled_ms", 3000.001),)
    )
    got = judge.same_load(off, d)
    assert got["differ"] == 1 and got["examples"] == ["r12"]
    assert got["by_field"]["scheduled_ms"] == 1
    assert judge.same_load(None, d)["readable"] is False


def test_a_direct_request_that_failed_still_has_its_tokens_compared() -> None:
    """One measured direct request failed (502, 1 of 108: under the unchanged 1% error
    limit) while B answered it: its prompt and completion tokens are compared too, as the
    package words the identity (every measured request id; P1), so they differ from B's
    and (a) and (c) are not measured (C10 NOT RUN, never a pass): a pass of them needs
    every paired direct request answered as B's was. The build's earlier reading (token
    counts only where both rows are ok) is gone."""
    _, d_failed = cases.rep_summary_and_table(ttft_s=0.295, fail=5)  # r4 failed on the direct path
    _, b = cases.rep_summary_and_table(ttft_s=0.290)
    got = judge.same_load(b, d_failed)
    assert got["compared"] == 36 and got["differ"] == 1 and got["examples"] == ["r4"]
    assert got["by_field"]["completion_tokens"] == 1 and "tokens_not_compared" not in got
    # In the verdict: D's repetition 0 with r4 failed (its error rate 1 of 108 < 1%).
    one_failed = cases.arm(direct_results={0: {"fail": 5}})
    reps = [path_rep(p, n) for n in range(3) for p in ("direct", "gateway")]
    a = judged(bare=one_failed, reps=reps)
    assert a["verdict"] == judge.NOT_RUN, (a["invalid_reasons"], judge.not_run_reasons(a))
    assert a["rules"]["a"] == a["rules"]["c"] == judge.BARE_NOT_MEASURED
    assert any("differ from the paired direct rows" in w
               for w in a["gates"]["bare"]["not_measured"])  # fmt: skip
    assert judged(500.0, 295.0, bare=one_failed, reps=reps)["verdict"] == "miss"


def test_a_missing_b_figure_with_b_complete_is_never_a_pass() -> None:
    """B complete ("measured") with one request token each: its TPOT p95 is None, so the
    TPOT comparisons of (a) and (c) are not made: "a figure missing", class (1), never a
    pass (review of 2026-12-12); a miss elsewhere stays a miss."""
    one_token = cases.arm(tokens=1)
    a = judged(bare=one_token)
    assert a["gates"]["bare"]["source"] == "measured"
    assert a["gates"]["a"]["tpot_p95_ms"]["pass"] is None
    assert a["verdict"] == "invalid" and a["rules"]["a"] == a["rules"]["c"] == "invalid"
    assert any("tpot_p95_ms figure missing" in r for r in a["invalid_reasons"])
    assert judged(500.0, 295.0, bare=one_token)["verdict"] == "miss"


def test_no_chunk_gap_when_no_measured_b_stream_had_a_first_token_is_class_2() -> None:
    """Every measured B request failed: B's client has no chunk gap to measure (None), which
    is B's other reason (with its failed requests), not its client failing: NOT RUN."""
    all_failed = cases.arm(results={0: {"fail": 40}}, docs={0: {"longest_chunk_gap_ms": None}})
    a = judged(bare=all_failed)
    assert a["verdict"] == judge.NOT_RUN, a["invalid_reasons"]
    assert any("no measured B stream had a first token" in w
               for w in a["gates"]["bare"]["not_measured"])  # fmt: skip
    assert a["gates"]["bare"]["client_faults"] == []


@pytest.mark.parametrize(
    "signs",
    [
        {"total": 1, "stall_seconds": [104.0]},
        {"total": 1, "guard_signs": 1, "guard_sign_kinds": ["autotune"]},
        {"total": 2, "compiler_seconds": 2},
        {"total": 1, "files": 1},
    ],
)
def test_a_stall_or_compile_sign_in_b_s_window_is_a_product_event(signs: dict[str, Any]) -> None:
    """Class (3): a miss whatever else B did (its client failing too)."""
    gs = cases.window_read(signs=signs)
    client = {"faults": ["client_saturated_count 1 > 0"]}
    for docs in ({1: {"guard_sampler": gs}}, {1: {"guard_sampler": gs, **client}}):
        a = judged(bare=cases.arm(docs=docs))
        assert a["verdict"] == "miss"
        assert any("a stall or compile sign in B's window" in p for p in a["product"])


@pytest.mark.parametrize(
    "signs",
    [
        {"total": 1, "stall_seconds": [104.0]},
        {"total": 1, "guard_signs": 1, "guard_sign_kinds": ["autotune"]},
    ],
)
def test_a_sign_in_a_b_window_without_a_result_is_still_a_product_event(
    signs: dict[str, Any],
) -> None:
    """P3 (i): the signs are read in every B window, whether or not that repetition
    printed a result (the window then from the driver's planned start), and a sign there
    is a product event, judged before any invalid-input reason: a miss, never the invalid
    attempt (with a re-run that could pass) that B's lost result alone gives."""
    lost = {"faults": ["no bare result: no result block"]}
    gs = cases.window_read(signs=signs, window_from="planned")
    a = judged(bare=cases.arm(no_result=[1], docs={1: {**lost, "guard_sampler": gs}}))
    assert a["verdict"] == "miss", (a["invalid_reasons"], a["product"])
    assert any("rep 1 (bare): a stall or compile sign in B's window" in p for p in a["product"])
    quiet = judged(bare=cases.arm(no_result=[1], docs={1: lost}))
    assert quiet["verdict"] == "invalid" and quiet["product"] == []


def test_a_gateway_or_direct_repetition_without_a_planned_b_one_is_never_a_pass() -> None:
    """B planned for repetitions 0 and 1 only, G and D clean in 3: repetition 2 of B did
    not run (class (1)), so B's mean never stands on fewer repetitions than G's and D's;
    a miss elsewhere stays a miss."""
    two = cases.arm(reps=2)
    a = judged(bare=two)
    assert a["verdict"] == "invalid" and a["rules"]["a"] == a["rules"]["c"] == "invalid"
    assert any("rep 2 (bare): no B repetition planned" in r for r in a["invalid_reasons"])
    assert judged(500.0, 295.0, bare=two)["verdict"] == "miss"


def test_no_replica_for_b_is_the_pod_missing_a_product_event() -> None:
    b = cases.arm(docs={2: {"faults": [judge.BARE_NO_REPLICA]}}, no_result=[2])
    a = judged(bare=b)
    assert a["verdict"] == "miss" and any("pod changed or missing" in p for p in a["product"])


# ---------------------------------------------------------------------------- the bounding rule


def test_the_p95_with_the_slowest_is_numpys_and_opens_when_it_reaches_them() -> None:
    vals = [float(v) for v in range(1, 101)]
    assert judge._p95_with_slowest(vals, 0) == pytest.approx(float(np.percentile(vals, 95)))
    with_big = [*vals, *[1e9] * 3]
    assert judge._p95_with_slowest(vals, 3) == pytest.approx(float(np.percentile(with_big, 95)))
    assert judge._p95_with_slowest(vals, 6) is None  # the p95 reaches a slowest one
    assert judge._p95_with_slowest([], 1) is None and judge._p95_with_slowest([], 0) is None


def test_a_complete_b_repetition_is_its_summary_and_an_incomplete_one_favours_the_platform() -> (
    None
):
    s, t = cases.rep_summary_and_table(ttft_s=0.290, spread_s=0.001)
    planned = dict.fromkeys(cases.MEASURED, 400)
    full = judge.bare_rep_bound(s, t, planned)
    assert full["incomplete"] == 0
    assert (full["ttft_p95_ms"], full["tpot_p95_ms"], full["output_tok_s"]) == (
        s.ttft_ms.p95, s.tpot_ms.p95, s.throughput.output_tok_s,
    )  # fmt: skip
    s1, t1 = cases.rep_summary_and_table(ttft_s=0.290, spread_s=0.001, fail=5)  # r4 failed
    one = judge.bare_rep_bound(s1, t1, planned)
    assert one["incomplete"] == 1 and one["complete"] == 35
    assert s1.ttft_ms.p95 is not None
    assert one["ttft_p95_ms"] > s1.ttft_ms.p95  # the failed one counted as never answered
    # r5..r39 ok (TTFT 295..329 ms), and one slowest: rank 33.25 of 36 values.
    assert one["ttft_p95_ms"] == pytest.approx(290.0 + 5 + 33.25 + 0.001, abs=1e-6)
    assert one["output_tok_s"] == pytest.approx(35 * 400 / cases.WINDOW_S)
    # A short request (ok, 200 of its 400 tokens) is answered: never counted as never
    # answered (P3 (ii)); with none lost, the summary's own figures, which count it.
    s2, t2 = cases.rep_summary_and_table(ttft_s=0.290, short=["r12"])
    short = judge.bare_rep_bound(s2, t2, planned)
    assert (short["incomplete"], short["short"], short["complete"]) == (0, 1, 35)
    assert (short["ttft_p95_ms"], short["tpot_p95_ms"], short["output_tok_s"]) == (
        s2.ttft_ms.p95, s2.tpot_ms.p95, s2.throughput.output_tok_s,
    )  # fmt: skip
    assert short["output_tok_s"] == pytest.approx((35 * 400 + 200) / cases.WINDOW_S)
    # A short one beside a failed one: its measured TTFT and its 200 tokens count.
    s3, t3 = cases.rep_summary_and_table(ttft_s=0.290, spread_s=0.001, fail=5, short=["r12"])
    both = judge.bare_rep_bound(s3, t3, planned)
    assert (both["incomplete"], both["short"], both["complete"]) == (1, 1, 34)
    assert both["output_tok_s"] == pytest.approx((34 * 400 + 200) / cases.WINDOW_S)
    assert both["ttft_p95_ms"] == pytest.approx(290.0 + 5 + 33.25 + 0.001, abs=1e-6)
    gone = judge.bare_rep_bound(None, None, planned)
    assert gone["ttft_p95_ms"] is None and gone["output_tok_s"] == 0.0


def test_with_b_incomplete_a_miss_stands_only_if_it_holds_in_the_platform_s_favour() -> None:
    """B with one failed measured request in every repetition: its measured TTFT p95 is
    327.3 ms, counted with the failed one the slowest 328.252 ms (from the wire: the rows'
    first token less wire, 328.251, plus the rows' rounding; the owner's decision of
    2026-12-20). D 369.0 ms misses the measured bound (327.3 + 20 + 21 = 368.3; 20 ms the
    owner's decision A) but not the favourable one (369.252): not a miss, and (a) not
    measured (class (2)). D 370.0 misses both: the miss stands."""
    b = cases.arm(results={r: {"fail": 5, "spread_s": 0.001} for r in range(3)})
    a = judged(355.0, 369.0, bare=b)
    assert a["gates"]["bare"]["source"] == "bounded"
    assert a["gates"]["bare"]["figures"]["ttft_p95_ms"] == pytest.approx(328.252, abs=1e-6)
    assert a["rules"]["a"] == judge.BARE_NOT_MEASURED and a["verdict"] == judge.NOT_RUN
    gate = a["gates"]["a"]["ttft_p95_ms"]
    assert gate["pass"] is None and gate["misses_on_one_only"] is True
    assert gate["bound_as_read"] == pytest.approx(327.3 + 20 + 21, abs=1e-3)
    missed = judged(355.0, 370.0, bare=b)
    assert missed["rules"]["a"] == "miss" and missed["verdict"] == "miss"
    assert "(a) direct TTFT p95 370.0 > 369.252" in missed["misses"]


def test_a_miss_against_b_needs_both_b_s_figure_as_read_and_its_bound() -> None:
    """`_bare_check`: a miss only when the path misses against both; against one only, no
    miss and no pass."""
    kw: dict[str, Any] = {"plus": 10.0, "op": "<="}
    e = {"mean": 315.0}
    assert judge._bare_check("x", e, 300.0, 300.0, **kw)[1] == "x 315.0 > 310.000"
    gate, miss = judge._bare_check("x", e, 306.0, 300.0, **kw)
    assert miss is None and gate["pass"] is None and gate["misses_on_one_only"] is True
    gate, miss = judge._bare_check("x", e, 300.0, 306.0, **kw)
    assert miss is None and gate["pass"] is None
    assert judge._bare_check("x", e, 306.0, 306.0, **kw)[0]["pass"] is True
    tok = {"op": ">=", "times": 0.99}
    assert judge._bare_check("t", {"mean": 98.0}, 100.0, 100.0, **tok)[1] == "t 98.0 < 99.000"
    assert judge._bare_check("t", {"mean": 98.0}, 0.0, 100.0, **tok)[1] is None  # no bound


def test_a_b_repetition_without_a_result_bounds_nothing() -> None:
    """No result in one repetition: B's TTFT and TPOT bounds open (no miss against them)
    and its tok/s bound 0; the gates say so and never pass; the attempt is invalid (B's
    test client), a miss elsewhere stays a miss."""
    b = cases.arm(no_result=[1], docs={1: {"faults": ["no bare result: no result block"]}})
    a = judged(600.0, 590.0, bare=b)  # far over any closed bound against B
    gate = a["gates"]["a"]["ttft_p95_ms"]
    assert gate == {"value": 590.0, "bound": None, "bound_as_read": None, "pass": None,
                    "bounded": False}  # fmt: skip
    assert a["gates"]["a"]["output_tok_s"]["bound"] is None
    assert a["rules"]["a"] == "invalid"
    assert judged(300.0, 295.0, bare=b)["verdict"] == "invalid"


def test_short_b_requests_never_open_the_bound_so_a_miss_on_b_s_figures_stands() -> None:
    """P3 (ii): two short requests in every B repetition (ok, half their tokens). Counted as
    never answered they would open B's TTFT bound (2 of 36 reach the p95) and turn the
    miss below into NOT RUN; counted with their measured times, as the package's "each
    failed or missing B request" says, the miss on B's figures stands. With no miss, the
    short requests are B's class (2) reason on their own: NOT RUN."""
    b = cases.arm(results={r: {"short": ["r12", "r20"]} for r in range(3)}, want=400)
    a = judged(d_ms=331.5, bare=b)  # D 331.5 > B 290 + 20 + R_raw 21
    assert a["gates"]["bare"]["source"] == "measured"
    assert a["verdict"] == "miss" and a["rules"]["a"] == "miss"
    assert "(a) direct TTFT p95 331.5 > 331.000" in a["misses"]
    on = judged(bare=b)
    assert on["verdict"] == judge.NOT_RUN
    assert any("2 of 36 measured requests short of their tokens" in w
               for w in on["gates"]["bare"]["not_measured"])  # fmt: skip


# ---------------------------------------------------------------------------- verdict order


def test_the_verdict_order_product_then_miss_then_invalid_then_not_run_then_pass() -> None:
    stall = cases.window_read(signs={"total": 1, "stall_seconds": [101.0]})
    client = {"faults": ["client_saturated_count 2 > 0"]}
    other = {"cgroup": {"nr_throttled_rise": 4}}
    # A product event wins over a miss, B's client and B's other faults.
    b = cases.arm(docs={0: {"guard_sampler": stall, **client}, 1: other})
    assert judged(500.0, 295.0, bare=b)["verdict"] == "miss"
    # A miss on valid inputs wins over B's client and other faults.
    b = cases.arm(docs={0: client, 1: other})
    a = judged(330.0, 300.0, bare=b)  # (b) misses: 330 > 300 + 10
    assert a["verdict"] == "miss" and a["rules"]["b"] == "miss"
    # B's client wins over B's other faults (invalid before not run).
    assert judged(bare=b)["verdict"] == "invalid"
    # B's other faults alone: not run; with c2's data missing too, still not run.
    b = cases.arm(docs={1: other})
    reps = [path_rep(p, n) for n in range(3) for p in ("direct", "gateway")]
    reps[1]["out_of_pod"] = {**reps[1]["out_of_pod"], "not_measured": "1 of 36 have no value"}
    a = judged(bare=b, reps=reps)
    assert a["verdict"] == judge.NOT_RUN and a["rules"]["c2"] == judge.C2_NOT_RUN
    assert {w.split(":")[0] for w in judge.not_run_reasons(a)} == {"c2", "(a) and (c)"}
    # Everything valid: pass.
    assert judged(bare=cases.arm())["verdict"] == "pass"


# ---------------------------------------------------------------------------- no bare arm


@pytest.mark.parametrize(
    ("g_ms", "d_ms", "verdict"),
    [(300.0, 295.0, judge.NOT_RUN), (290.0, 289.0, judge.NOT_RUN), (500.0, 295.0, "miss")],
)
def test_a_paid_attempt_without_a_bare_arm_is_not_run_never_a_pass(
    g_ms: float, d_ms: float, verdict: str
) -> None:
    a = judged(g_ms, d_ms, bare=None)
    assert a["verdict"] == verdict
    if verdict == judge.NOT_RUN:
        assert a["rules"]["a"] == a["rules"]["c"] == judge.NO_BARE_ARM_NOT_RUN
        assert any("no bare arm" in w for w in judge.not_run_reasons(a))
    assert "a" not in a["gates"] and "c" not in a["gates"] and "bounds" not in a
    for key in ("a", "c"):
        assert a["rules"][key] != "pass"


def test_the_rehearsal_with_no_bare_arm_checks_errors_only_and_never_says_pass() -> None:
    reps = [path_rep(p, 0) for p in ("direct", "gateway")]
    a = judged(300.0, 100.0, bare=None, rehearsal=True, reps=reps, lab=None)
    assert a["verdict"] == "pass"
    assert a["rules"]["a"] == a["rules"]["c"] == judge.NO_BARE_ARM_REHEARSAL
    assert "pass" not in a["rules"]["a"] and "pass" not in a["rules"]["c"]
    errors = judged(300.0, 100.0, bare=None, rehearsal=True, reps=reps, lab=None,
                    g={"fail": 10})  # fmt: skip
    assert errors["verdict"] == "miss" and errors["rules"]["c"] == "miss"


def _report(phase: str, c10_status: str) -> dict[str, Any]:
    items = [{"item": i, "status": "PASS"} for i in sorted(expected_items(phase))]
    for i in items:
        if i["item"] == "c10":
            i["status"] = c10_status
    return {"items": items}


def test_a_paid_8b_c10_without_b_is_not_run_and_its_report_never_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, _, _ = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(load, "bare_arm", lambda ctx: False)
    res = run_c10(ctx)
    assert res.status == "NOT RUN", res.notes
    assert any("no bare arm" in n for n in res.notes)
    _, incomplete = m4_acceptance.report_items_problems(_report("8b", res.status), "8b")
    assert "c10 NOT RUN" in incomplete


def test_the_rehearsal_s_c10_still_passes_its_check_with_no_bare_arm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, _, _ = setup(tmp_path, monkeypatch, phase="rehearse", lab_root=str(tmp_path / "no"))
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    rules = res.numbers["attempts"][0]["rules"]
    assert rules["a"] == rules["c"] == judge.NO_BARE_ARM_REHEARSAL
    fails, incomplete = m4_acceptance.report_items_problems(
        _report("rehearse", res.status), "rehearse"
    )
    assert not any("c10" in x for x in fails + incomplete)


# ---------------------------------------------------------------------------- stored sessions


@pytest.fixture(scope="module")
def stored() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / "m4_c10_c2_stored_data.py"
    spec = importlib.util.spec_from_file_location("m4_c10_c2_stored_data", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _stored_report(rules: dict[str, str], *, errors: dict[str, float] | None = None,
                   product: list[str] | None = None, invalid: list[str] | None = None,
                   verdict: str = "miss") -> dict[str, Any]:  # fmt: skip
    attempt = {
        "verdict": verdict, "rules": rules, "product": product or [],
        "invalid_reasons": invalid or [],
        "gates": {"errors": {"gateway": 0.0, "direct": 0.0, **(errors or {})}},
    }  # fmt: skip
    return {"items": [{"item": "c10", "numbers": {"attempts": [attempt]}}]}


@pytest.mark.parametrize(
    "rules",
    [
        # 2026-12-09 (24324b4, no c2 then), 2026-12-10 (a0f7154), 2026-12-12 (e231259), as
        # their reports store them (rules-now/recompute.txt).
        {"c": "miss", "r": "pass", "a": "pass", "b": "miss"},
        {"c": "miss", "r": "pass", "a": "miss", "b": "miss", "c2": "pass"},
        {"c": "miss", "r": "pass", "a": "miss", "b": "miss", "c2": "pass"},
    ],
)
def test_the_stored_sessions_keep_their_fails_and_read_a_and_c_not_measured(
    stored: ModuleType, rules: dict[str, str]
) -> None:
    (row,) = stored.new_rule_reading(_stored_report(rules))
    assert row["stored_verdict"] == "miss" and row["verdict"] == "miss"
    assert row["c10_outcome_so_far"] == "miss"
    assert row["rules"]["a"] == row["rules"]["c"] == judge.NO_BARE_ARM_NOT_RUN
    assert row["rules"]["b"] == "miss"


def test_a_stored_pass_without_a_bare_arm_reads_not_run_never_a_pass(stored: ModuleType) -> None:
    every = {"c": "pass", "r": "pass", "a": "pass", "b": "pass", "c2": "pass"}
    (row,) = stored.new_rule_reading(_stored_report(every, verdict="pass"))
    assert row["verdict"] == judge.NOT_RUN and row["c10_outcome_so_far"] == judge.NOT_RUN
    (row,) = stored.new_rule_reading(_stored_report(every, errors={"direct": 0.02}))
    assert row["verdict"] == "miss" and row["rules"]["a"] == "miss"  # its error limit
    failed = _stored_report({**every, "a": "invalid"}, invalid=["the direct path failed"])
    (row,) = stored.new_rule_reading(failed)
    assert row["verdict"] == "invalid" and row["rules"]["a"] == "invalid"
    c2_gone = {**every, "c2": judge.C2_NOT_RUN}
    (row,) = stored.new_rule_reading(_stored_report(c2_gone, verdict=judge.NOT_RUN))
    assert row["verdict"] == judge.NOT_RUN and row["rules"]["c2"] == judge.C2_NOT_RUN


def _stored_records(*, with_rtt: bool) -> dict[str, Any]:
    """A records file (`m4_items_load.write_records`) of one attempt: 3 direct
    repetitions of 21 measured requests; in each, request 19 opened its own connection
    while the others' connection (opened by a warm-up request) was carrying."""
    from loom_devstack import m4_c10_direct as direct

    fields = list(direct.REQUEST_FIELDS)
    if not with_rtt:
        fields.remove("min_rtt_ms")  # the stored 12-10 and probe rows have no min_rtt
    reps = []
    for n in range(3):
        rows = []
        for i in range(-1, 21):
            new = i in (-1, 19)
            sent = 10.0 * (i + 1) + (10_000.0 if i == 19 else 0.0)
            ttft = 400.0 if i == 19 else (500.0 if i == 20 else 200.0 + i)
            doc = {
                "request_id": f"r{i}", "x_request_id": None, "status": "ok", "http_status": 200,
                "warmup": i == -1, "scheduled_ms": sent, "sent_ms": sent,
                "wire_ms": sent + (65.0 if new else 0.7), "headers_ms": sent + ttft,
                "first_byte_ms": sent + ttft, "first_token_ms": sent + ttft,
                "last_token_ms": sent + ttft, "done_ms": 1e9 if i == -1 else sent + ttft + 9,
                "prompt_tokens": 10, "completion_tokens": 5, "cached_tokens": 0,
                "new_conn": new, "conn": 1 if i == 19 else 0, "min_rtt_ms": 30.0,
            }  # fmt: skip
            rows.append([doc[f] for f in fields])
        reps.append({"attempt": 0, "path": "direct", "rep": n, "run_id": f"d{n}",
                     "table": {"fields": fields, "rows": rows}})  # fmt: skip
        reps.append({"attempt": 0, "path": "gateway", "rep": n, "run_id": f"g{n}",
                     "table": {"fields": fields, "rows": []}})  # fmt: skip
    return {"format": "loom-m4-c10-records/1", "repetitions": reps}


def test_the_stored_rows_read_by_rule_a_s_new_connection_term(stored: ModuleType) -> None:
    """The script's optional records file: per direct repetition the counts, D's TTFT p95
    from the rows as measured and as (a) reads it (`direct_a_ttft` with the rows' own p95
    and count), and both geometric means. Rows without min_rtt: nothing taken off.
    Information only: (a) stays not measured without a bare arm."""
    (att,) = stored.newconn_reading(_stored_records(with_rtt=True))
    assert att["attempt"] == 0 and len(att["reps"]) == 3
    for r in att["reps"]:
        assert (r["measured"], r["new"], r["qualified"], r["with_min_rtt"]) == (21, 1, 1, 21)
        assert r["as_measured_ms"] == pytest.approx(400.0)
        assert r["rule_a_ms"] == pytest.approx(340.001)
    assert att["geomean"]["as_measured_ms"] == pytest.approx(400.0)
    assert att["geomean"]["rule_a_ms"] == pytest.approx(340.001)
    (none,) = stored.newconn_reading(_stored_records(with_rtt=False))
    for r in none["reps"]:
        assert r["rule_a_ms"] == r["as_measured_ms"] and r["note"] == "rule takes nothing off"
    lines = stored.newconn_lines(stored.newconn_reading(_stored_records(with_rtt=False)))
    assert any("rule takes nothing off" in x for x in lines)
    assert any("not measured: no bare arm" in x for x in lines)
