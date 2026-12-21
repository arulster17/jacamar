"""A session's report as the driver judges it before a later step (docs/phase1-m4-spec.md
§3 step 4, §4 C0): `check_session_report` (a report passes only when it is the driver's
report of that phase, model and release, not stopped, every item PASS recomputed from its
items, C15 on the 70B the one planned N/A, and its C5b cut under 6 MB from the gateway's
log), `check_rehearsal`, `check_before_70b`, and the driver's own list of FP8 smoke runs
(`M4Start.release_pass`, `start_problems`, `order_problems`). Pure: JSON documents.

There is no `verdict` command any more (the owner's answer of 2026-12-21, "Delete it
(Recommended)", spec §9 item 33): M4's verdict ran on 2026-12-16 and only release
ac675c6's code reproduces it. The tests of the deleted `m4_verdict` that read these
checks through it now call the checks themselves; the teardown-order and mode-m3 checks
that only the verdict made were deleted with it, and so was `m4_c18.late_problems` (the
verdict's read of the teardown's late re-read) with its test.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

import pytest

from loom_devstack import m4_acceptance as m4
from loom_devstack.m4_session import M4Start, SmokeRun, SmokeStart

RELEASE = "a" * 40
DOMAIN = "example.test"
PUBLIC = f"https://api.{DOMAIN}/v1"
NOW = dt.datetime(2026, 12, 6, 12, 0, tzinfo=dt.UTC)
CUT = {"cut_fired": True, "bytes_at_cut": 700_000, "bytes_source": "gateway_log"}
BASELINE_AT = NOW - dt.timedelta(days=1)  # the work's start, the first paid C0's balance
# Each report's C18 time: the 8B's, then the 70B's, then the last teardown's. Only the
# deleted verdict's teardown-order check read them; kept because
# test_devstack_m4_driver_cgroup.py builds its stop times from C18_AT.
C18_AT = {
    "rehearse": NOW - dt.timedelta(days=2),
    "8b": NOW - dt.timedelta(hours=20),
    "70b": NOW - dt.timedelta(hours=2),
    "teardown": NOW - dt.timedelta(hours=1),
}


def report(phase: str, **status: str) -> dict[str, Any]:
    items = [
        {"item": i, "title": i, "status": status.get(i, "PASS"), "numbers": {}, "notes": []}
        for i in sorted(m4.expected_items(phase))
    ]
    for i in items:
        if i["item"] == "c18":
            i["numbers"] = {"checked_at": C18_AT[phase].isoformat()}
    if phase == "70b":
        items.append({"item": "c15", "title": "c15", "status": "N/A", "numbers": {}, "notes": []})
    passed = all(i["status"] in ("PASS", "N/A") for i in items)
    return {
        "driver": "loom-m4-acceptance",
        "phase": phase,
        "model": m4.MODEL_OF[phase],
        "release": RELEASE,
        "passed": passed,
        "stop": None,
        "items": items,
        "session": {"c5b": dict(CUT), "gateway_url": PUBLIC},
    }


def smoke_start() -> M4Start:
    """The bench's record shows the smoke passed on the release's commit (§9 answer 21),
    and it began a minute after the start the check allowed on that release."""
    return M4Start(
        started_at=BASELINE_AT,
        fp8_smoke_runs=[
            SmokeRun(
                "smoke-1",
                Decimal("0.93"),
                commit=RELEASE,
                passed=True,
                started_at=BASELINE_AT + dt.timedelta(minutes=1),
            )
        ],
        fp8_smoke_starts=[SmokeStart(RELEASE, BASELINE_AT)],
        balance_baseline_usd=Decimal("50.00"),
        balance_baseline_at=BASELINE_AT,
    )


def smoke_problems(start: M4Start) -> list[str]:
    return start.start_problems() + start.order_problems()


def test_a_full_set_of_reports_passes() -> None:
    assert m4.check_rehearsal(report("rehearse"), RELEASE, DOMAIN) == []
    for phase in ("8b", "70b"):
        assert m4.check_session_report(report(phase), phase, RELEASE) == [], phase
    start = smoke_start()
    assert start.release_pass(RELEASE) is not None and smoke_problems(start) == []


def test_the_70bs_own_report_is_rechecked() -> None:
    """The old driver re-read only the 8B's report (before the 70B): a 70B whose C19 was
    NOT RUN exited 0 and nothing read it again."""
    problems = m4.check_session_report(report("70b", c19="NOT RUN"), "70b", RELEASE)
    assert any("m4-70b.json" in p and "c19 NOT RUN" in p for p in problems), problems
    assert not any("did not pass" in p for p in problems), problems


def test_a_failed_item_fails() -> None:
    problems = m4.check_session_report(report("70b", c10="FAIL"), "70b", RELEASE)
    assert any("did not pass" in p and "c10 FAIL" in p for p in problems), problems


def test_an_inconclusive_c10_is_never_a_pass() -> None:
    """C10's noise rule (the owner's decision B, item 1, 2026-12-14T00:44:10.460Z; its
    formula the operator's proposal until the owner's yes): a report whose C10 is
    INCONCLUSIVE is not a pass and not a FAIL."""
    for phase in ("8b", "70b"):
        problems = m4.check_session_report(report(phase, c10="INCONCLUSIVE"), phase, RELEASE)
        assert any(f"m4-{phase}.json" in p and "c10 INCONCLUSIVE" in p for p in problems)
        assert not any("did not pass" in p for p in problems), problems


def test_a_d_stopped_report_is_incomplete_whatever_its_items_hold() -> None:
    """A session stopped by D right after the wake is NOT RUN whatever its items hold
    (reading 1): an INCONCLUSIVE item in it is not counted as one."""
    stopped = report("8b", c10="INCONCLUSIVE")
    stopped["stop"] = {"reason": "no_cgroup_counter", "detail": "no counter"}
    problems = m4.check_session_report(stopped, "8b", RELEASE)
    assert len(problems) == 1 and "stopped right after the wake" in problems[0], problems
    assert "rerun the session" in problems[0] and "c10 INCONCLUSIVE" not in problems[0]


def test_a_stored_pass_beside_an_inconclusive_c10_does_not_pass() -> None:
    """The check recomputes from the items, never the stored `passed`."""
    doc8 = report("8b", c10="INCONCLUSIVE")
    doc8["passed"] = True
    problems = m4.check_session_report(doc8, "8b", RELEASE)
    assert any("c10 INCONCLUSIVE" in p for p in problems), problems


def test_an_inconclusive_c10_beside_a_fail_asks_for_no_rerun_on_the_same_release() -> None:
    """The approved bullet (6): a session with any FAIL follows "Re-runs after a FAIL", so
    the report check does not say "rerun the session" for it."""
    problems = m4.check_session_report(report("8b", c10="INCONCLUSIVE", c11="FAIL"), "8b", RELEASE)
    assert any("c11 FAIL" in p for p in problems), problems
    assert any("Re-runs after a FAIL" in p for p in problems), problems
    assert not any("rerun the session" in p for p in problems), problems
    alone = m4.check_session_report(report("8b", c10="INCONCLUSIVE"), "8b", RELEASE)
    assert any("rerun the session" in p for p in alone), alone


def test_the_70b_refuses_after_an_inconclusive_8b() -> None:
    problems = m4.check_before_70b(
        report("8b", c10="INCONCLUSIVE"), RELEASE, M4Start(started_at=BASELINE_AT)
    )
    assert any("c10 INCONCLUSIVE" in p and "§3 step 4" in p for p in problems), problems


def test_a_missing_report_is_incomplete() -> None:
    assert m4.check_session_report(None, "70b", RELEASE) == [
        "no m4-70b.json: the 70b session has no report"
    ]


def test_a_report_of_another_release_is_refused() -> None:
    other = {**report("70b"), "release": "b" * 40}
    problems = m4.check_session_report(other, "70b", RELEASE)
    assert any("is for release bbbbbbbbbbbb" in p for p in problems), problems


def test_a_70b_c15_na_is_planned_but_another_na_is_not() -> None:
    assert m4.check_session_report(report("70b"), "70b", RELEASE) == []  # C15 N/A
    problems = m4.check_session_report(report("70b", c3="N/A"), "70b", RELEASE)
    assert any("c3 N/A" in p for p in problems), problems


@pytest.mark.parametrize(
    "cut",
    [
        {**CUT, "bytes_source": "estimate"},
        {**CUT, "bytes_at_cut": None},
        {"cut_fired": True},
        {**CUT, "bytes_at_cut": 6_000_000},
    ],
)
def test_a_c5b_cut_not_measured_under_6_mb_fails(cut: dict[str, Any]) -> None:
    doc8 = report("8b")
    doc8["session"]["c5b"] = cut
    problems = m4.check_session_report(doc8, "8b", RELEASE)
    assert any("m4-8b.json's C5b" in p for p in problems), problems


def test_no_passed_smoke_is_found() -> None:
    assert M4Start(started_at=NOW).release_pass(RELEASE) is None


@pytest.mark.parametrize(
    "runs",
    [
        # A pass on another release's commit is not this release's smoke (§9 answer 21).
        [SmokeRun("smoke-1", Decimal("0.93"), commit="b" * 40, passed=True)],
        # A run whose result and commit are not recorded (given by id and cost alone).
        [SmokeRun("smoke-1", Decimal("0.93"))],
        # A failed run on the release's commit.
        [SmokeRun("smoke-1", Decimal("0.93"), commit=RELEASE, passed=False)],
    ],
)
def test_only_a_recorded_pass_on_the_release_counts(runs: list[SmokeRun]) -> None:
    # The old flag alone (a pass with no run or commit named) no longer counts either.
    start = M4Start(started_at=BASELINE_AT, fp8_smoke_runs=runs, fp8_smoke_passed=True)
    assert start.release_pass(RELEASE) is None


def test_an_unanswered_smoke_start_or_a_run_after_a_pass_is_found() -> None:
    # The driver's own list of smoke runs (§9 answer 21): a start the check allowed with no
    # run record after it, or a counted run on a passed run's commit after that pass.
    start = smoke_start()
    problems = smoke_problems(start.with_start(SmokeStart(RELEASE, NOW)))
    assert any("no run record that began" in p for p in problems), problems
    # smoke-2 began after smoke-1 passed on the same commit, with no check of its own.
    later = SmokeRun(
        "smoke-2",
        Decimal("0.93"),
        commit=RELEASE,
        passed=False,
        started_at=BASELINE_AT + dt.timedelta(hours=2),
    )
    problems = smoke_problems(start.with_runs([later]))
    assert any("after run smoke-1 passed" in p for p in problems), problems
    assert any("each run, counted or not, needs its own check" in p for p in problems), problems


def test_a_smoke_run_on_another_commit_than_its_allowed_start_is_found() -> None:
    # The review of 9d6cca0: the check allowed a start on the box's release, and the run
    # that answered it ran on another commit. A later pass on the release does not help.
    other = SmokeRun("smoke-c", Decimal("0.93"), commit="c" * 40, passed=True, started_at=NOW)
    start = (
        smoke_start()
        .with_runs([other])
        .with_start(SmokeStart(RELEASE, NOW - dt.timedelta(minutes=1)))
    )
    problems = smoke_problems(start)
    assert any("smoke-c ran on commit cccccccccccc" in p for p in problems), problems


def test_two_counted_runs_on_one_allowed_start_are_found_in_any_order() -> None:
    # The review of d884ea4: one start allowed on the release; run s1 from another commit
    # passed, then run s2 on the release passed with no check of its own. Whatever order
    # the runs are in the file, the checks read the same problems.
    s1 = SmokeRun(
        "s1",
        Decimal("0.93"),
        commit="c" * 40,
        passed=True,
        started_at=BASELINE_AT + dt.timedelta(minutes=1),
    )
    s2 = SmokeRun(
        "s2",
        Decimal("0.93"),
        commit=RELEASE,
        passed=True,
        started_at=BASELINE_AT + dt.timedelta(hours=3),
    )
    seen = []
    for runs in ([s1, s2], [s2, s1]):
        start = M4Start(
            started_at=BASELINE_AT,
            fp8_smoke_runs=runs,
            balance_baseline_usd=Decimal("50.00"),
            balance_baseline_at=BASELINE_AT,
            fp8_smoke_starts=[SmokeStart(RELEASE, BASELINE_AT)],
        )
        problems = smoke_problems(start)
        assert any("s1 ran on commit cccccccccccc" in p for p in problems), problems
        assert any("s1, s2 all began after the one start" in p for p in problems), problems
        seen.append(sorted(problems))
    assert seen[0] == seen[1]
