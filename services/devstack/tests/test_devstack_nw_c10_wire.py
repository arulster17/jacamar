"""C10's bare arm B timed from the wire (the owner's decision by name, 2026-12-20, question 5;
`m4_c10_judge.BARE_TTFT_FROM`): B's TTFT is each request's first token less the moment it
went on the wire, not its send stamp; D', G, D and every other arm unchanged; the noise
rule reads the same B_i; a B whose rows lack a usable wire time is a test-client fault,
never a pass. At least as strict: B can only drop. Offline, the bare-arm builders.
"""

from __future__ import annotations

from typing import Any

import devstack_m4_c10_bare_cases as cases
import pytest
from test_devstack_m4_c10_bare_rule import judged

from loom_devstack import m4_c10_judge as judge

WIRE_MS = cases.WIRE_S * 1000  # 0.5 ms after the send in the builder's B rows


def test_the_decision_is_recorded_with_its_date() -> None:
    assert judge.BARE_TTFT_FROM == "wire" and judge.BARE_TTFT_FROM_DECIDED_ON == "2026-12-20"
    a = judged(bare=cases.arm())
    rec = a["gates"]["bare"]["ttft_timed_from"]
    assert rec["from"] == "wire" and rec["decided_on"] == "2026-12-20"
    assert rec["rounding_taken_ms"] == judge.BARE_ROW_ROUNDING_MS
    # Each repetition's figure from the send and from the wire: the wire's is lower by the
    # request's time before the wire and the rows' rounding.
    for r in rec["reps"].values():
        assert r["send_p95_ms"] - r["wire_p95_ms"] == pytest.approx(WIRE_MS + 0.001, abs=1e-6)


def test_b_is_timed_from_the_wire_and_every_other_arm_is_not() -> None:
    a = judged(bare=cases.arm())
    assert a["gates"]["bare"]["figures"]["ttft_p95_ms"] == pytest.approx(290.0, abs=1e-6)
    # D and G keep their summaries' own figures (from their send), as before.
    assert a["estimates"]["direct"]["ttft_p95_ms"]["mean"] == pytest.approx(295.0)
    assert a["estimates"]["gateway"]["ttft_p95_ms"]["mean"] == pytest.approx(300.0)
    # B's TPOT and tok/s are not moved.
    assert a["gates"]["bare"]["figures"]["tpot_p95_ms"] == pytest.approx(30.0)


def test_a_direct_path_that_passed_against_b_from_the_send_misses_from_the_wire() -> None:
    """At least as strict, and stricter here: B from the send would be 290.501 ms, so (a)'s
    bound 331.501 ms; from the wire it is 290.000 ms, bound 331.000 ms. D at 331.4 ms passed
    the old bound and misses the new one."""
    old_bound = 290.0 + WIRE_MS + 0.001 + judge.BARE_TTFT_ALLOWANCE_MS + 21.0
    assert old_bound >= 331.4
    a = judged(g_ms=315.0, d_ms=331.4, bare=cases.arm())
    assert a["rules"]["a"] == "miss" and a["verdict"] == "miss"
    assert a["misses"] == ["(a) direct TTFT p95 331.4 > 331.000"]


def test_the_noise_rule_reads_the_same_wire_timed_b_i() -> None:
    """The noise rule's d_i for (a) and (c) read B_i from the same wire-timed figures: with
    B at 290 ms from the wire (290.501 from the send) and D at 295 ms, each d_i is 5 ms."""
    a = judged(bare=cases.arm())
    term = a["gates"]["noise"]["terms"]["a.ttft_p95_ms"]
    assert term["b_figure"] == "as read"
    assert term["d_ms"] == pytest.approx([5.0, 5.0, 5.0], abs=1e-6)
    c = a["gates"]["noise"]["terms"]["c.ttft_p95_ms"]
    assert c["d_ms"] == pytest.approx([10.0, 10.0, 10.0], abs=1e-6)


@pytest.mark.parametrize(
    ("value", "why"),
    [
        (None, "have no wire time"),
        (-1.0, "have no wire time"),  # before its send
        ("x", "have no wire time"),
    ],
)
def test_a_b_row_without_a_usable_wire_time_is_a_test_client_fault_never_a_pass(
    value: Any, why: str
) -> None:
    """One measured B request without a usable wire time: that repetition keeps its
    send-timed figure and gets a class (1) fault (`BARE_NO_WIRE`), so (a) and (c) can be
    invalid, never pass."""
    sent = 1000.0  # r4's send in the builder's rows (0.25 s x 4), ms
    wire = None if value is None else (sent + value if isinstance(value, float) else value)
    b = cases.arm(results={0: {"row_edits": [("r4", "wire_ms", wire)]}})
    a = judged(bare=b)
    faults = a["gates"]["bare"]["client_faults"]
    assert any(judge.BARE_NO_WIRE in f and why in f for f in faults), faults
    assert a["rules"]["a"] == a["rules"]["c"] == "invalid" and a["verdict"] == "invalid"
    rec = a["gates"]["bare"]["ttft_timed_from"]["reps"]["0"]
    assert rec.get("wire_p95_ms") is None and why in rec["problem"]


def test_a_miss_against_a_b_without_wire_times_stays_a_miss() -> None:
    """The send-timed B kept for such a repetition is the larger: a miss against it is a
    miss against the wire-timed B too, so it stands (as a miss on the path's valid inputs
    did before, whatever B's faults)."""
    b = cases.arm(results={0: {"row_edits": [("r4", "wire_ms", None)]}})
    a = judged(g_ms=315.0, d_ms=340.0, bare=b)
    assert a["rules"]["a"] == "miss" and a["verdict"] == "miss"


def test_rows_that_do_not_hold_the_summarys_population_are_a_fault() -> None:
    summary, table = cases.rep_summary_and_table(ttft_s=0.290, bare=True)
    table = {**table, "rows": table["rows"][:-1]}  # one measured row gone
    got, rec = judge.bare_wire_summary(summary, table)
    assert got is None and "the summary's 36" in rec["problem"]
    got, rec = judge.bare_wire_summary(summary, None)
    assert got is None and rec["problem"] == "no per-request rows"


def test_wire_timing_never_raises_b() -> None:
    """For any rows whose wire time is at or after the send, B from the wire is at most B
    from the send (the bound only tightens)."""
    for wire_s in (0.0, 0.0001, 0.0013, 0.5):
        cases_kw: dict[str, Any] = {"ttft_s": 0.290, "spread_s": 0.001}
        summary, table = cases.rep_summary_and_table(**cases_kw)
        fields = table["fields"]
        i_sent, i_wire = fields.index("sent_ms"), fields.index("wire_ms")
        rows = [list(r) for r in table["rows"]]
        for r in rows:
            r[i_wire] = None if r[i_sent] is None else round(r[i_sent] + wire_s * 1000, 3)
        got, _ = judge.bare_wire_summary(summary, {**table, "rows": rows})
        assert got is not None and summary.ttft_ms.p95 is not None
        assert got.ttft_ms.p95 is not None and got.ttft_ms.p95 <= summary.ttft_ms.p95
        assert got.tpot_ms == summary.tpot_ms and got.throughput == summary.throughput
