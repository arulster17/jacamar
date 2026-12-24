"""The owner's answers of 2026-12-21 to PR #177's review (spec §9 item 33), and of
2026-12-22 (item 35), on fakes:

- "Refuse near month end (Recommended)", kept by "Keep, for the current month
  (Recommended)" (2026-12-22): an 8B C0 and the trial pod's preflight refuse a start whose
  session (its time box + `lease_ttl_s`) + the reaper's tail could pass the end of the
  current UTC month, in every month, checked at the start and again right before the
  start is recorded (here in December 2026 and February 2027);
- a baseline read by C0 or the trial pod is dated at the balance read, so a deposit
  credited before the read cannot be recorded again (review finding 6);
- "Yes, refuse it (Recommended)": `loom-deploy apply` refused the serving mode m4-70b until
  the 70B track had its numbers (set 2026-12-24, spec §9 item 39): it no longer does.

The test of the guard's worst case at $11.00 ("$2.60 over the guard") is gone with that
guard (the owner's decision of 2026-12-22, "$50, as I proposed"); the worst case at $50.00
is tested in test_devstack_nw_money.py.

`verdict`'s deletion is tested in test_devstack_m4_driver_deploy_args.py.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from pathlib import Path

import pytest
import yaml
from devstack_m4_driver_kit import T0, answer_manual, make_ctx
from test_devstack_m4_driver_preflight import CONFIRM, box_ready

from loom_devstack import deploy
from loom_devstack import m4_acceptance as m4
from loom_devstack import m4_probe as probe
from loom_devstack.m4_session import (
    REAPER_TAIL_S,
    START_FILE,
    TIME_BOX_S,
    Deposit,
    M4Start,
)

REPO = Path(__file__).resolve().parents[3]
D = Decimal
# The ends of two UTC months the month-end rule is tested in: December 2026 (the month the
# owner wants the paid 8B in) and February 2027 (refused by the month pin until 2026-12-22).
ENDS = [dt.datetime(2027, 1, 1, tzinfo=dt.UTC), dt.datetime(2027, 3, 1, tzinfo=dt.UTC)]
LEASE = 1200.0  # deploy/serving.m4-8b.yaml's lease_ttl_s
SECOND = dt.timedelta(seconds=1)
PROBE_CONFIRM = {
    "probe_cap_usd": 2.5,
    "auto_pay_off": True,
    "auto_reload_off": True,
    "no_unrecorded_top_up": True,
}


def test_the_lease_the_tests_use_is_the_8b_files() -> None:
    doc = yaml.safe_load((REPO / "deploy" / "serving.m4-8b.yaml").read_text())
    assert doc["lifecycle"]["lease_ttl_s"] == LEASE


# ---------------------------------------------------------------------------- month end


def test_the_guards_month_is_the_current_utc_month() -> None:
    """Since 2026-12-22 the month is the one that holds `now`, in every month; no month is
    pinned. The 70B track has a guard since 2026-12-24, so the same month; a phase of no
    known track has none (it refuses elsewhere)."""
    cases = [
        (dt.datetime(2026, 12, 22, 17, tzinfo=dt.UTC), ENDS[0]),
        (ENDS[0] - SECOND, ENDS[0]),
        (ENDS[0], dt.datetime(2027, 2, 1, tzinfo=dt.UTC)),  # midnight: the new month
        (T0, dt.datetime(2027, 2, 1, tzinfo=dt.UTC)),
        (dt.datetime(2027, 2, 10, tzinfo=dt.UTC), ENDS[1]),
        (dt.datetime(2027, 11, 30, 23, tzinfo=dt.UTC), dt.datetime(2027, 12, 1, tzinfo=dt.UTC)),
    ]
    for now, end in cases:
        assert m4.guard_month_end("8b", now) == end, now
        assert m4.guard_month_end("probe", now) == end, now
        # Another time zone names the same instant: the UTC month decides.
        ist = now.astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30)))
        assert m4.guard_month_end("8b", ist) == end, ist
        assert m4.guard_month_end("70b", now) == end, now
        assert m4.guard_month_end("405b", now) is None  # no guard: refused elsewhere


def test_the_last_december_8b_start_is_computed_from_the_constants() -> None:
    """The session's plan (19,140 s) + the reaper's tail (9000 s) = 28,140 s before the end
    of December 2026: the last admitted December start, from the constants."""
    span = TIME_BOX_S["8b"] + LEASE + REAPER_TAIL_S
    assert span == 28_140
    last = ENDS[0] - dt.timedelta(seconds=span)
    assert last == dt.datetime(2026, 12, 31, 16, 11, tzinfo=dt.UTC)
    assert m4.guard_month_problems("8b", last, time_box_s=TIME_BOX_S["8b"], lease_ttl_s=LEASE) == []
    assert m4.guard_month_problems(
        "8b", last + SECOND, time_box_s=TIME_BOX_S["8b"], lease_ttl_s=LEASE
    )


@pytest.mark.parametrize("end", ENDS)
def test_an_8b_start_just_inside_is_admitted_and_just_past_is_refused(end: dt.datetime) -> None:
    span = TIME_BOX_S["8b"] + LEASE + REAPER_TAIL_S
    last = end - dt.timedelta(seconds=span)

    def problems(now: dt.datetime) -> list[str]:
        return m4.guard_month_problems("8b", now, time_box_s=TIME_BOX_S["8b"], lease_ttl_s=LEASE)

    assert problems(last) == []  # exactly at the end: no pod time in the next month
    assert problems(last - SECOND) == []
    past = problems(last + SECOND)
    assert len(past) == 1 and end.isoformat() in past[0], past
    assert "Refuse near month end (Recommended)" in past[0]
    assert "Keep, for the current month (Recommended)" in past[0]
    assert problems(end - dt.timedelta(hours=1))  # the last hours
    assert problems(end - SECOND)
    assert problems(end - dt.timedelta(days=20)) == []  # early in the month
    assert problems(end) == []  # the next month's first second: its own end is far


@pytest.mark.parametrize("end", ENDS)
def test_the_trial_pod_uses_its_own_time_box(end: dt.datetime) -> None:
    box = probe.PROBE_TIME_BOX_S
    last = end - dt.timedelta(seconds=box + LEASE + REAPER_TAIL_S)
    assert m4.guard_month_problems("probe", last, time_box_s=box, lease_ttl_s=LEASE) == []
    assert m4.guard_month_problems("probe", last + SECOND, time_box_s=box, lease_ttl_s=LEASE)
    # The trial pod's box is shorter than the 8B's, so it may start later than an 8B.
    assert box < TIME_BOX_S["8b"]
    assert m4.guard_month_problems("8b", last, time_box_s=TIME_BOX_S["8b"], lease_ttl_s=LEASE)


@pytest.mark.parametrize("end", ENDS)
def test_the_month_end_rule_applies_to_the_70b_with_its_own_time_box(end: dt.datetime) -> None:
    """Since the 70B track has a guard (2026-12-24, spec §9 item 39), at its box with C10's
    shared windows (item 41): 13,200 + 1,200 + 9,000 s = 6 h 30 min before the month's end
    (2026-12-31T17:30:00Z in December 2026)."""

    def problems(now: dt.datetime) -> list[str]:
        return m4.guard_month_problems("70b", now, time_box_s=TIME_BOX_S["70b"], lease_ttl_s=LEASE)

    last = end - dt.timedelta(hours=6, minutes=30)
    assert problems(last) == []
    assert problems(last + SECOND)
    if end == ENDS[0]:
        assert last == dt.datetime(2026, 12, 31, 17, 30, tzinfo=dt.UTC)


@pytest.mark.parametrize("end", ENDS)
def test_c0_refuses_a_start_past_the_edge_before_its_manual_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end: dt.datetime
) -> None:
    ctx, k = make_ctx(tmp_path, phase="8b")
    k.clock.start = end - dt.timedelta(hours=4)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL"
    assert any("the end of the guard's month" in n for n in res.notes), res.notes
    assert any(end.isoformat() in n for n in res.notes), res.notes
    assert not ctx.report.manual  # refused before the operator is asked
    assert not (ctx.acceptance_dir / START_FILE).exists()


@pytest.mark.parametrize("end", ENDS)
def test_c0_checks_the_edge_again_after_the_balance_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end: dt.datetime
) -> None:
    """Inside at C0's start, past it once the MANUAL answer came 10 s later: the second
    check refuses, and no start is recorded."""
    ctx, k = make_ctx(tmp_path, phase="8b")
    span = TIME_BOX_S["8b"] + LEASE + REAPER_TAIL_S
    k.clock.start = end - dt.timedelta(seconds=span + 5)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL"
    assert ctx.report.manual  # the first check passed: the operator was asked
    assert any("the end of the guard's month" in n for n in res.notes), res.notes
    assert not (ctx.acceptance_dir / START_FILE).exists()


@pytest.mark.parametrize("end", ENDS)
def test_c0_well_inside_the_month_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end: dt.datetime
) -> None:
    ctx, k = make_ctx(tmp_path, phase="8b")
    span = TIME_BOX_S["8b"] + LEASE + REAPER_TAIL_S
    k.clock.start = end - dt.timedelta(seconds=span + 60)  # its 10 s MANUAL step fits
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "PASS", res.notes


@pytest.mark.parametrize("end", ENDS)
def test_the_trial_pods_preflight_refuses_past_the_edge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end: dt.datetime
) -> None:
    ctx, k = make_ctx(tmp_path, phase=probe.PROBE_PHASE)
    ctx.time_box_s = probe.PROBE_TIME_BOX_S
    k.clock.start = end - dt.timedelta(hours=3)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", PROBE_CONFIRM, at=4)
    report = probe.new_report(ctx, probe.ProbePlan())
    with pytest.raises(probe.ProbeRefused, match="the end of the guard's month"):
        probe.probe_preflight(ctx, probe.ProbePlan(), report)
    assert not ctx.report.manual
    assert not (ctx.acceptance_dir / START_FILE).exists()


@pytest.mark.parametrize("end", ENDS)
def test_the_trial_pods_preflight_checks_the_edge_again_after_the_balance_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end: dt.datetime
) -> None:
    """Inside at the preflight's start, past it once the MANUAL answer came 4 s later: the
    second check refuses, and no start is recorded."""
    ctx, k = make_ctx(tmp_path, phase=probe.PROBE_PHASE)
    ctx.time_box_s = probe.PROBE_TIME_BOX_S
    span = probe.PROBE_TIME_BOX_S + LEASE + REAPER_TAIL_S
    k.clock.start = end - dt.timedelta(seconds=span + 2)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", PROBE_CONFIRM, at=4)
    report = probe.new_report(ctx, probe.ProbePlan())
    with pytest.raises(probe.ProbeRefused, match="the end of the guard's month"):
        probe.probe_preflight(ctx, probe.ProbePlan(), report)
    assert ctx.report.manual  # the first check passed: the operator was asked
    assert not (ctx.acceptance_dir / START_FILE).exists()


# ---------------------------------------------------------------------------- baseline time


def test_c0s_baseline_is_dated_at_the_read_so_an_earlier_deposit_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review finding 6: C0 starts at T0, the operator answers at +10 s, the balance is read
    then. A deposit credited at +5 s is already in that balance: it cannot be recorded
    again. One credited after the read can."""
    ctx, k = make_ctx(tmp_path, phase="8b")
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "PASS", res.notes
    start = M4Start.load(ctx.acceptance_dir / START_FILE)
    read_at = T0 + dt.timedelta(seconds=10)
    assert start.started_at == T0 and start.balance_baseline_at == read_at
    now = T0 + dt.timedelta(hours=1)
    between = Deposit(D("20"), T0 + dt.timedelta(seconds=5), "the owner", now)
    why = start.deposit_problem(between, now)
    assert why is not None and "not after the new work's baseline" in why
    after = Deposit(D("20"), read_at + SECOND, "the owner", now)
    assert start.deposit_problem(after, now) is None


def test_the_trial_pods_baseline_is_dated_at_its_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = make_ctx(tmp_path, phase=probe.PROBE_PHASE)
    ctx.time_box_s = probe.PROBE_TIME_BOX_S
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", PROBE_CONFIRM, at=4)
    report = probe.new_report(ctx, probe.ProbePlan())
    probe.probe_preflight(ctx, probe.ProbePlan(), report)
    start = M4Start.load(ctx.acceptance_dir / START_FILE)
    read_at = report["preflight"]["balance_read"]["reads"][-1]["at"]
    assert start.started_at == T0
    assert start.balance_baseline_at is not None
    assert start.balance_baseline_at.isoformat() == read_at
    assert start.balance_baseline_at == T0 + dt.timedelta(seconds=4)


# ---------------------------------------------------------------------------- loom-deploy m4-70b


def test_loom_deploy_takes_the_mode_m4_70b() -> None:
    """Refused from 2026-12-21 ("Yes, refuse it (Recommended)", because the file still held
    M4's 29.5) until the 70B track had its own numbers (2026-12-24, spec §9 item 39)."""
    assert deploy.choose_serving("m4-70b", None, None) == "m4-70b"
    recorded = {"release": "a" * 40, "serving": "m4-70b"}
    assert deploy.choose_serving(None, recorded, None) == "m4-70b"
    assert deploy.choose_serving("m3", recorded, None) == "m3"
    assert deploy.choose_serving(None, None, None) == "m3"
    with pytest.raises(deploy.Refused, match="does not know"):
        deploy.choose_serving("m4-405b", None, None)
    # `run --phase 70b` in another mode is still refused, and names the mode it needs.
    hint = deploy.m4_mode_refusal("run", "70b", "m4-8b")
    assert hint is not None and "apply --serving m4-70b first" in hint
    assert "refused until" not in hint
