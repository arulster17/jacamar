"""C10's TTFT allowance of 20 ms (the owner's decision A, 2026-12-14T00:44:10.460Z, by name)
and the noise rule (the owner's decision B, item 1, same message; its formula the
operator's proposal, approved by the owner's yes of 2026-12-14T04:28:36.556Z,
`m4_c10_judge.NOISE_RULE_APPROVED_ON`): the pure
functions (`noise_ms`, `term_inconclusive`, `noise_cap`, `noise_state`, `verdict`), the
judge's record of every term's inputs, the verdict order with an inconclusive miss, and the
driver's INCONCLUSIVE status and exit code 6. The stored f6ed82b run is never re-judged:
its figures are used here as numbers only.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

import devstack_m4_c10_bare_cases as cases
import pytest
from devstack_m4_c10_kit import run_c10, setup

from loom_bench.metrics.summary import RunSummary
from loom_devstack import m4_acceptance
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load
from loom_devstack.m4_session import (
    EXIT_INCONCLUSIVE,
    INCONCLUSIVE,
    PENDING,
    Inconclusive,
    M4Report,
    expected_items,
)

# The counting 8B of 2026-12-13/14 on release f6ed82b, its report's per-repetition figures
# (MEASURED, the operator's kit `m4ops/m4-f6ed82b/evidence/8b-1/m4-8b.json`): rule (a)'s D'
# (each direct repetition's `a_ttft` p95), B's TTFT p95, and the run's one RTT term of (a).
F6_D_PRIME = (451.341, 460.489, 456.272)
F6_BARE = (421.266, 407.661, 412.474)
F6_RTT = 32.124


# ---------------------------------------------------------------------------- decision A


def test_the_ttft_allowance_is_the_owner_s_test_on_the_f6ed82b_figures() -> None:
    """Decision A: "15 ms if the pod-hop figure (direct D' minus bare minus the RTT term) is
    at most 12 ms in each of today's three repetitions, otherwise 20 ms." The figures are
    -2.049, 20.704 and 11.674 ms; the second is over 12 ms, so 20 ms. One constant serves
    (a) and (c), and (c) keeps its own 10 ms gateway budget on top."""
    hop = [d - b - F6_RTT for d, b in zip(F6_D_PRIME, F6_BARE, strict=True)]
    assert [round(h, 3) for h in hop] == [-2.049, 20.704, 11.674]
    owner = 15.0 if all(h <= 12.0 for h in hop) else 20.0
    assert judge.BARE_TTFT_ALLOWANCE_MS == owner == 20.0
    assert judge.GATEWAY_BUDGET_MS == 10.0
    assert judge.TTFT_ALLOWANCE_DECIDED_ON == "2026-12-14T00:44:10.460Z"
    assert judge.APPROVED_ON == "2026-12-13T03:39:01Z"  # the package's own yes, unchanged
    assert judge.noise_cap("a", "ttft_p95_ms") == 20.0
    assert judge.noise_cap("c", "ttft_p95_ms") == 30.0


# ---------------------------------------------------------------------------- pure functions


def test_the_noise_is_the_standard_error_of_the_three_differences() -> None:
    """The f6ed82b run's (a) TTFT: d = D'_i - B_i = 30.075, 52.828, 43.798 ms; their sample
    standard deviation (n - 1) is 11.457 ms, over sqrt(3): 6.615 ms."""
    d = [x - b for x, b in zip(F6_D_PRIME, F6_BARE, strict=True)]
    noise = judge.noise_ms(d)
    assert noise == pytest.approx(6.615, abs=5e-4)
    mean = sum(d) / 3
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / 2)
    assert sd == pytest.approx(11.457, abs=5e-4) and noise == pytest.approx(sd / math.sqrt(3))
    assert judge.noise_ms([5.0, 5.0, 5.0]) == 0.0
    assert judge.NOISE_REPETITIONS == 3 == len(load.C10_ORDER)


@pytest.mark.parametrize(
    "d",
    [[1.0, None, 2.0], [1.0, 2.0], [1.0, 2.0, 3.0, 4.0], [], [1.0, float("nan"), 2.0]],
)
def test_a_missing_repetition_figure_gives_no_noise_and_the_miss_is_a_fail(
    d: list[float | None],
) -> None:
    assert judge.noise_ms(d) is None
    assert judge.term_inconclusive(0.1, judge.noise_ms(d), 20.0) is False
    rec = judge.noise_term("a", "ttft_p95_ms", d, 466.0, 465.9, missed=True)
    assert rec["noise_ms"] is None and rec["inconclusive"] is False and rec["no_noise"]


def test_a_miss_inside_its_noise_but_over_its_allowance_is_a_fail() -> None:
    """As on 2026-12-10 (a0f7154): rule (b) missed by 308.969 ms with a noise of 632.113 ms
    (one repetition at 2306 ms); its cap, (b)'s 10 ms, keeps it a miss."""
    assert judge.term_inconclusive(308.969, 632.113, judge.noise_cap("b", "ttft_p95_ms")) is False


@pytest.mark.parametrize(
    ("miss", "noise", "cap", "inconclusive"),
    [
        (0.132, 6.615, 20.0, True),  # smaller than both
        (6.615, 6.615, 20.0, False),  # equal to the noise is not smaller
        (5.0, 6.0, 5.0, False),  # equal to the cap is not smaller
        (5.0, 4.999, 20.0, False),  # over the noise
        (0.0, 6.0, 20.0, False),  # on the bound: no miss
        (-1.0, 6.0, 20.0, False),  # a margin: no miss
        (0.5, None, 20.0, False),  # no noise figure
        (None, 6.0, 20.0, False),  # no figure
    ],
)
def test_a_term_is_inconclusive_only_under_both_its_noise_and_its_allowance(
    miss: float | None, noise: float | None, cap: float, inconclusive: bool
) -> None:
    assert judge.term_inconclusive(miss, noise, cap) is inconclusive


def test_the_terms_and_their_caps_are_the_rules_own_allowances() -> None:
    caps = {(r, k): judge.noise_cap(r, k) for r, k in judge.NOISE_TERMS}
    assert caps == {
        ("a", "ttft_p95_ms"): judge.BARE_TTFT_ALLOWANCE_MS,
        ("a", "tpot_p95_ms"): judge.BARE_TPOT_ALLOWANCE_MS,
        ("c", "ttft_p95_ms"): judge.BARE_TTFT_ALLOWANCE_MS + judge.GATEWAY_BUDGET_MS,
        ("c", "tpot_p95_ms"): judge.BARE_TPOT_ALLOWANCE_MS,
        ("b", "ttft_p95_ms"): judge.GATEWAY_BUDGET_MS,
        ("c2", "out_of_pod_p95_ms"): judge.GATEWAY_BUDGET_MS,
    }
    # Never tok/s, an error limit or (r).
    for rule, key in (("a", "output_tok_s"), ("c", "output_tok_s"), ("r", "new"), ("a", "errors")):
        with pytest.raises(ValueError):
            judge.noise_cap(rule, key)


def test_a_rule_is_inconclusive_only_when_each_of_its_misses_is() -> None:
    assert judge.noise_state("miss", ["t"], ["t"]) == judge.INCONCLUSIVE
    assert judge.noise_state("miss", ["t", "p"], ["t"]) == "miss"  # one inconclusive, one not
    assert judge.noise_state("miss", ["error rate 0.02 > 0.01"], []) == "miss"
    assert judge.noise_state("invalid", ["t"], ["t"]) == "invalid"  # a miss on invalid inputs
    assert judge.noise_state("pass", [], []) == "pass"


@pytest.mark.parametrize(
    ("product", "rules", "want"),
    [
        (["gateway CPU-bound"], {"a": judge.INCONCLUSIVE}, "miss"),  # a product event first
        ([], {"a": judge.INCONCLUSIVE, "b": "miss"}, "miss"),  # a miss that is not
        ([], {"a": judge.INCONCLUSIVE, "c": "invalid"}, judge.INCONCLUSIVE),
        ([], {"a": judge.INCONCLUSIVE, "c2": judge.NOT_RUN}, judge.INCONCLUSIVE),
        ([], {"a": judge.INCONCLUSIVE, "r": "pass"}, judge.INCONCLUSIVE),
        ([], {"a": "invalid", "c2": judge.NOT_RUN}, "invalid"),
        ([], {"a": "pass", "c2": judge.NOT_RUN}, judge.NOT_RUN),
        ([], {"a": "pass"}, "pass"),
    ],
)
def test_the_verdict_order_with_an_inconclusive_miss(
    product: list[str], rules: dict[str, str], want: str
) -> None:
    """Product event FAIL; else a miss that is not inconclusive FAIL; else an inconclusive
    miss; else invalid; else not run; else pass."""
    assert judge.verdict(product=product, rules=rules) == want


# ---------------------------------------------------------------------------- the judge


def summary(ttft_ms: float, tpot_s: float = 0.030) -> RunSummary:
    return cases.rep_summary_and_table(ttft_s=ttft_ms / 1000, tpot_s=tpot_s)[0]


def path_rep(path: str, n: int, **over: Any) -> dict[str, Any]:
    """A valid, like-for-like gateway or direct repetition record (as the bare-rule file's)."""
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
                       "ms": {"n": 36, "p50": oop / 2, "p95": oop, "p99": oop}},
    }  # fmt: skip
    doc.update(over)
    return doc


# A run like f6ed82b's with every D' 10 ms higher: B as measured, D' = f6ed82b's + 10, D one
# ms above D' (so (a) reads D'), G 3 ms above D. Under 20 ms (a)'s bound is 413.762 + 20 +
# 32.124 = 465.886; D' 466.0xx misses it by about 0.14 ms, inside its noise (6.615 ms).
SHIFT = 10.0


def judged(
    *, d_prime: tuple[float, ...] = tuple(x + SHIFT for x in F6_D_PRIME), g_over_d: float = 3.0,
    d_tpot_s: float = 0.030, bare: judge.BareArm | None = None, gw_invalid: bool = False,
    direct_summaries: int = 3, with_a_ttft: bool = True, r_hist: float = 50.0,
) -> dict[str, Any]:  # fmt: skip
    """One paid attempt judged against B (by default f6ed82b's three B figures)."""
    d = [x + 1.0 for x in d_prime]
    reps: list[dict[str, Any]] = []
    for n in range(3):
        over: dict[str, Any] = {"a_ttft": {"p95_ms": d_prime[n]}} if with_a_ttft else {}
        reps.append(path_rep("direct", n, **over))
        inv = ["client_saturated_count 1 > 0"] if gw_invalid else []
        reps.append(path_rep("gateway", n, invalid=inv))
    if bare is None:
        bare = cases.arm(results={n: {"ttft_s": F6_BARE[n] / 1000} for n in range(3)})
    a: dict[str, Any] = {"reps": reps}
    judge.judge_attempt(
        a,
        [summary(x + g_over_d) for x in d],
        [summary(x, tpot_s=d_tpot_s) for x in d][:direct_summaries],
        rtt_hist_p95_ms=r_hist,
        raw_rtt=judge.rtt_raw([F6_RTT] * 5, []),
        lab=None,
        rehearsal=False,
        bare=bare,
    )
    return a


def test_a_miss_inside_the_run_s_noise_is_inconclusive_and_never_a_pass() -> None:
    a = judged()
    term = a["gates"]["noise"]["terms"]["a.ttft_p95_ms"]
    assert term["d_ms"] == pytest.approx(
        [x + SHIFT - b for x, b in zip(F6_D_PRIME, F6_BARE, strict=True)]
    )
    assert term["noise_ms"] == pytest.approx(6.615, abs=5e-4)
    assert term["bound"] == pytest.approx(judge.estimate(F6_BARE)["mean"] + 20 + F6_RTT, abs=2e-3)
    assert 0 < term["miss_ms"] < term["noise_ms"] and term["cap_ms"] == 20.0
    assert term["inconclusive"] is True and term["b_figure"] == "as read"
    assert a["rules"]["a"] == judge.INCONCLUSIVE and a["verdict"] == judge.INCONCLUSIVE
    assert a["verdict"] != "pass" and a["misses"] == []
    (line,) = a["inconclusive"]
    assert line.startswith(f"(a) direct {judge.A_TTFT_LABEL} ") and "inconclusive" in line
    assert line in a["observations"]
    assert {k: v for k, v in a["rules"].items() if k != "a"} == dict.fromkeys(
        ["c", "r", "b", "c2"], "pass"
    )
    assert load.c10_outcome([a["verdict"]]) == judge.INCONCLUSIVE  # never re-run


def test_every_term_of_a_judged_attempt_is_recorded_with_its_inputs() -> None:
    """Missed or not: the three d_i, the noise, the value, the bound, the miss (or margin),
    the cap, whether it is inconclusive; and the rule's approval state."""
    a = judged()
    noise = a["gates"]["noise"]
    assert noise["approved_on"] == judge.NOISE_RULE_APPROVED_ON
    assert noise["rule"] == (
        "the owner's rule" if judge.noise_rule_approved() else "the operator's proposal"
    )
    assert set(noise["terms"]) == {f"{r}.{k}" for r, k in judge.NOISE_TERMS}
    for name, rec in noise["terms"].items():
        assert set(rec) >= {"d_ms", "noise_ms", "value", "bound", "miss_ms", "cap_ms",
                            "inconclusive"}, name  # fmt: skip
        assert len(rec["d_ms"]) == 3 and rec["noise_ms"] is not None, name
        if name != "a.ttft_p95_ms":
            assert rec["inconclusive"] is False and rec["miss_ms"] <= 0, name
    # (b) reads D as measured (D' + 1), not D': G - D = 3 ms in every repetition.
    assert noise["terms"]["b.ttft_p95_ms"]["d_ms"] == pytest.approx([3.0] * 3)
    assert noise["terms"]["b.ttft_p95_ms"]["noise_ms"] == pytest.approx(0.0, abs=1e-9)
    assert noise["terms"]["c2.out_of_pod_p95_ms"]["d_ms"] == [2.0, 2.0, 2.0]


def test_an_inconclusive_miss_with_an_invalid_input_elsewhere_is_inconclusive() -> None:
    """The gateway path's client fell behind ((c), (b) and c2 invalid): the inconclusive
    miss of (a) decides; no re-run (the same as a miss today)."""
    a = judged(gw_invalid=True)
    assert a["rules"]["a"] == judge.INCONCLUSIVE and a["rules"]["c"] == "invalid"
    assert a["invalid_reasons"] and a["verdict"] == judge.INCONCLUSIVE


def test_an_inconclusive_miss_beside_a_miss_that_is_not_is_a_fail() -> None:
    """(a)'s TTFT inconclusive, (b) missed by 5 ms with no noise (the same 15 ms in each
    repetition): a FAIL; and within one rule, (a)'s TTFT inconclusive beside its TPOT
    missed with no noise: a FAIL."""
    a = judged(g_over_d=15.0)
    assert a["rules"]["b"] == "miss" and a["rules"]["a"] == judge.INCONCLUSIVE
    assert a["verdict"] == "miss" and any(m.startswith("(b) gateway TTFT p95") for m in a["misses"])
    one_rule = judged(d_tpot_s=0.0315)
    assert one_rule["rules"]["a"] == "miss" and one_rule["verdict"] == "miss"
    assert one_rule["gates"]["noise"]["terms"]["a.ttft_p95_ms"]["inconclusive"] is True
    assert one_rule["gates"]["noise"]["terms"]["a.tpot_p95_ms"]["inconclusive"] is False
    assert any("TPOT p95 31.5 > 31.000" in m for m in one_rule["misses"])
    assert one_rule["inconclusive"] == []


def test_a_repetition_without_its_figure_leaves_the_miss_a_fail() -> None:
    """(a) reading D as measured (no `a_ttft` records) with one direct repetition's summary
    missing: its D_i is not known, so there is no noise figure and the miss stands."""
    a = judged(with_a_ttft=False, direct_summaries=2)
    term = a["gates"]["noise"]["terms"]["a.ttft_p95_ms"]
    assert term["noise_ms"] is None and term["no_noise"]
    assert term["miss_ms"] > 0 and term["inconclusive"] is False
    assert a["rules"]["a"] == "miss" and a["verdict"] == "miss"


def test_without_d_prime_records_a_s_ttft_term_reads_d_as_measured() -> None:
    """(a) without `a_ttft` records reads D as measured, and so does its noise: d_i = D_i -
    B_i (each D_i is D'_i + 1 here)."""
    a = judged(with_a_ttft=False)
    term = a["gates"]["noise"]["terms"]["a.ttft_p95_ms"]
    want = [x + SHIFT + 1.0 - b for x, b in zip(F6_D_PRIME, F6_BARE, strict=True)]
    assert term["d_ms"] == pytest.approx(want)


def test_with_b_incomplete_the_noise_reads_the_b_figure_the_miss_stands_on() -> None:
    """B with one failed measured request in every repetition: its bounded figures (each
    failed request counted as never answered, the larger bound) are the ones the miss
    stands on, so d_i = D'_i - B_i(bounded)."""
    base = (0.290, 0.280, 0.300)
    b = cases.arm(results={n: {"ttft_s": base[n], "fail": 5, "spread_s": 0.001}
                           for n in range(3)})  # fmt: skip
    _, per = judge.bare_figures(b)
    bounded = [float(p["ttft_p95_ms"]) for p in per]
    fig, _ = judge.bare_figures(b)
    assert fig["source"] == "bounded" and fig["ttft_p95_ms"] > fig["as_read"]["ttft_p95_ms"]
    # D' about the bound + (-10, +12, 0) ms around a small miss.
    target = fig["ttft_p95_ms"] + 20 + F6_RTT
    d_prime = tuple(x - fig["ttft_p95_ms"] + target + off + 0.7
                    for x, off in zip(bounded, (-10.0, 12.0, 0.0), strict=True))  # fmt: skip
    a = judged(d_prime=d_prime, bare=b, r_hist=80.0)
    term = a["gates"]["noise"]["terms"]["a.ttft_p95_ms"]
    assert term["b_figure"] == "bounded"
    assert term["d_ms"] == pytest.approx([x - y for x, y in zip(d_prime, bounded, strict=True)])
    assert term["bound"] == pytest.approx(target, abs=1e-6)
    assert 0 < term["miss_ms"] < min(term["noise_ms"], 20.0) and term["inconclusive"] is True
    # B's own reasons (failed requests: class (2)) never turn the miss into anything else,
    # and the inconclusive miss decides before "not run".
    assert a["gates"]["bare"]["not_measured"]
    assert a["rules"]["a"] == judge.INCONCLUSIVE and a["verdict"] == judge.INCONCLUSIVE


def test_never_for_an_error_limit_tok_s_or_a_product_event() -> None:
    """The same inconclusive TTFT miss beside a product event (the ready pod changed) is a
    miss; tok/s, the error limits and (r) have no noise term."""
    reps = judged()["reps"]
    a: dict[str, Any] = {"reps": reps, "product_events": ["the ready pod changed"]}
    d = [x + SHIFT + 1.0 for x in F6_D_PRIME]
    judge.judge_attempt(
        a, [summary(x + 3.0) for x in d], [summary(x) for x in d], rtt_hist_p95_ms=50.0,
        raw_rtt=judge.rtt_raw([F6_RTT] * 5, []), lab=None, rehearsal=False,
        bare=cases.arm(results={n: {"ttft_s": F6_BARE[n] / 1000} for n in range(3)}),
    )  # fmt: skip
    assert a["verdict"] == "miss" and a["product"]
    names = set(a["gates"]["noise"]["terms"])
    assert not any("tok_s" in n or "error" in n or n.startswith("r.") for n in names)


def test_under_the_old_10_ms_the_f6ed82b_figures_would_read_inconclusive_for_information(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """For information only (the FAIL of f6ed82b stands; nothing re-judges a stored report):
    the f6ed82b figures at 10 ms miss (a) by 0.132 ms against a noise of 6.615 ms, under
    10; at 20 ms they pass (a)."""
    monkeypatch.setattr(judge, "BARE_TTFT_ALLOWANCE_MS", 10.0)
    a = judged(d_prime=F6_D_PRIME)
    term = a["gates"]["noise"]["terms"]["a.ttft_p95_ms"]
    assert term["miss_ms"] == pytest.approx(0.132, abs=2e-3) and term["cap_ms"] == 10.0
    assert term["inconclusive"] is True and a["verdict"] == judge.INCONCLUSIVE
    monkeypatch.setattr(judge, "BARE_TTFT_ALLOWANCE_MS", 20.0)
    assert judged(d_prime=F6_D_PRIME)["verdict"] == "pass"


# ---------------------------------------------------------------------------- the driver


def test_an_inconclusive_c10_is_its_own_status_with_no_re_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole item with the attempt's verdict inconclusive: C10 INCONCLUSIVE (not PASS,
    not FAIL), one attempt; after an invalid attempt, its one re-run's inconclusive
    verdict decides."""
    real = load.run_attempt
    verdicts: list[str] = []

    def run_attempt(*args: Any, **kw: Any) -> dict[str, Any]:
        att = real(*args, **kw)
        att["verdict"] = verdicts.pop(0)
        att["inconclusive"] = ["(a) direct TTFT p95 300.1 > 300.000: inconclusive (...)"]
        return att

    monkeypatch.setattr(load, "run_attempt", run_attempt)
    ctx, _, _, _ = setup(tmp_path, monkeypatch)
    verdicts[:] = [judge.INCONCLUSIVE, "miss"]
    res = run_c10(ctx)
    assert res.status == INCONCLUSIVE and len(res.numbers["attempts"]) == 1, res.notes
    assert res.numbers["verdict"] == judge.INCONCLUSIVE
    assert any(n.startswith("C10 INCONCLUSIVE:") for n in res.notes)
    ctx, _, _, _ = setup(tmp_path / "rerun", monkeypatch)
    verdicts[:] = ["invalid", judge.INCONCLUSIVE, "pass"]
    res = run_c10(ctx)
    assert res.status == INCONCLUSIVE and len(res.numbers["attempts"]) == 2, res.notes


def test_the_session_s_item_runner_records_inconclusive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, _, _ = setup(tmp_path, monkeypatch)

    def item(ctx: Any, res: Any) -> None:
        raise Inconclusive("C10 INCONCLUSIVE: test")

    res = m4_acceptance.run_item(ctx, "c10", item)
    assert res.status == INCONCLUSIVE and res.notes == ["C10 INCONCLUSIVE: test"]
    assert ctx.report.items[-1] is res


def _session(phase: str = "8b", stop: Any = None, **status: str) -> dict[str, Any]:
    items = [{"item": i, "title": i, "status": status.get(i, "PASS"), "notes": []}
             for i in sorted(expected_items(phase))]  # fmt: skip
    return {"phase": phase, "model": "m", "items": items, "stop": stop, "session": {}}


@pytest.mark.parametrize(
    ("status", "stop", "code"),
    [
        ({"c10": INCONCLUSIVE}, None, EXIT_INCONCLUSIVE),
        ({"c10": INCONCLUSIVE, "c18": PENDING}, None, EXIT_INCONCLUSIVE),  # 6 before 4
        ({"c10": INCONCLUSIVE, "c19": "NOT RUN"}, None, EXIT_INCONCLUSIVE),
        ({"c10": INCONCLUSIVE, "c11": "FAIL"}, None, 1),  # any FAIL still exits 1
        ({"c10": INCONCLUSIVE}, {"reason": "time_box", "detail": "x"}, 1),  # any stop too
        ({"c18": PENDING}, None, 4),
        ({}, None, 0),
    ],
)
def test_the_session_exits_6_for_an_inconclusive_c10_when_nothing_failed(
    status: dict[str, str], stop: Any, code: int
) -> None:
    r = M4Report.judged(_session(stop=stop, **status))
    assert r.exit_code == code
    if "c10" in status:
        assert not r.passed and r.inconclusive == ["c10"]
        assert r.failed is (code == 1)


def test_exit_code_6_was_free_in_the_driver_and_the_verdict_script() -> None:
    """Before the noise rule the driver's session and verdict exits were 0, 1 and 4 (and
    2 and 3 for refusals); 6 is new and only for INCONCLUSIVE."""
    assert EXIT_INCONCLUSIVE == 6
    src = Path(m4_acceptance.__file__).read_text(encoding="utf-8")
    src += Path(load.__file__).with_name("m4_session.py").read_text(encoding="utf-8")
    assert not re.search(r"\breturn 6\b|exit\(6\)|code = 6\b", src)


def test_report_items_problems_reads_inconclusive_as_neither_pass_nor_fail() -> None:
    fails, incomplete = m4_acceptance.report_items_problems(_session(c10=INCONCLUSIVE), "8b")
    assert fails == [] and any(x.startswith("c10 INCONCLUSIVE") for x in incomplete)


# ---------------------------------------------------------------------------- the owner's yes


def test_the_noise_rule_waits_for_the_owner_s_yes() -> None:
    """The owner said yes to the noise rule's wording (the CLAUDE.md bullet "M4 C10 noise")
    at 2026-12-14T04:28:36.556Z: `NOISE_RULE_APPROVED_ON` holds the time of that yes, as the
    record of the owner's words gives it (YYYY-MM-DDTHH:MM:SS, optional fraction, Z). This
    test pins that form (it failed on purpose while the placeholder stood, before the yes)."""
    assert re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z", judge.NOISE_RULE_APPROVED_ON
    ), (
        "NOISE_RULE_APPROVED_ON is still"
        f" {judge.NOISE_RULE_APPROVED_ON!r}: the noise rule is the operator's proposal, not yet"
        " the owner's rule. Write the UTC time of the owner's yes there (from the record of"
        " the owner's words) once the owner has said yes; until then this test fails on"
        " purpose so the branch cannot merge."
    )
    assert judge.noise_rule_approved()
