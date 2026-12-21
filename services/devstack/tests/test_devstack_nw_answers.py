"""The owner's answers of 2026-12-21 to PR #177's review (spec §9 item 33), on fakes:

- "Refuse near month end (Recommended)": an 8B C0 and the trial pod's preflight refuse a
  start whose session (its time box + `lease_ttl_s`) + the reaper's tail could pass the end
  of the guard's month, checked at the start and again right before the start is recorded;
- a baseline read by C0 or the trial pod is dated at the balance read, so a deposit
  credited before the read cannot be recorded again (review finding 6);
- "Yes, refuse it (Recommended)": `loom-deploy apply` refuses the serving mode m4-70b;
- the guard's worst case with a lost manager: $2.60 over the guard (the form said "about
  $2.58").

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
    PRICE_CEILING_USD_PER_H,
    REAPER_TAIL_S,
    START_FILE,
    TIME_BOX_S,
    TRACK_CAP_USD,
    TRACK_GUARD_USD,
    Deposit,
    M4Start,
)

REPO = Path(__file__).resolve().parents[3]
D = Decimal
END = dt.datetime(2027, 2, 1, tzinfo=dt.UTC)  # the end of the 8B guard's month (2027-01)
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


def test_the_guards_month_ends_on_february_first() -> None:
    assert m4.guard_month_end("8b") == END
    assert m4.guard_month_end("probe") == END
    assert m4.guard_month_end("70b") is None  # no guard month: the 70B refuses elsewhere


def test_an_8b_start_just_inside_is_admitted_and_just_past_is_refused() -> None:
    """The session's plan (12,810 s) + the reaper's tail (9000 s) = 21,810 s: the last
    start admitted is 2027-01-31T17:56:30Z."""
    span = TIME_BOX_S["8b"] + LEASE + REAPER_TAIL_S
    assert span == 21_810
    last = END - dt.timedelta(seconds=span)
    assert last == dt.datetime(2027, 1, 31, 17, 56, 30, tzinfo=dt.UTC)

    def problems(now: dt.datetime) -> list[str]:
        return m4.guard_month_problems("8b", now, time_box_s=TIME_BOX_S["8b"], lease_ttl_s=LEASE)

    assert problems(last) == []  # exactly at the end: no pod time in February
    assert problems(last - SECOND) == []
    past = problems(last + SECOND)
    assert len(past) == 1 and "2027-02-01T00:00:00+00:00" in past[0], past
    assert "Refuse near month end (Recommended)" in past[0]
    assert problems(dt.datetime(2027, 1, 31, 23, 0, tzinfo=dt.UTC))  # the last hours
    assert problems(T0) == []  # early January


def test_the_trial_pod_uses_its_own_time_box() -> None:
    box = probe.PROBE_TIME_BOX_S
    last = END - dt.timedelta(seconds=box + LEASE + REAPER_TAIL_S)
    assert m4.guard_month_problems("probe", last, time_box_s=box, lease_ttl_s=LEASE) == []
    assert m4.guard_month_problems("probe", last + SECOND, time_box_s=box, lease_ttl_s=LEASE)


def test_the_70b_has_no_month_rule_of_its_own() -> None:
    late = END - SECOND
    assert m4.guard_month_problems("70b", late, time_box_s=10_020, lease_ttl_s=LEASE) == []


def test_c0_refuses_a_start_past_the_edge_before_its_manual_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = make_ctx(tmp_path, phase="8b")
    k.clock.start = END - dt.timedelta(hours=4)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL"
    assert any("the end of the guard's month" in n for n in res.notes), res.notes
    assert not ctx.report.manual  # refused before the operator is asked
    assert not (ctx.acceptance_dir / START_FILE).exists()


def test_c0_checks_the_edge_again_after_the_balance_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Inside at C0's start, past it once the MANUAL answer came 10 s later: the second
    check refuses, and no start is recorded."""
    ctx, k = make_ctx(tmp_path, phase="8b")
    span = TIME_BOX_S["8b"] + LEASE + REAPER_TAIL_S
    k.clock.start = END - dt.timedelta(seconds=span + 5)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL"
    assert ctx.report.manual  # the first check passed: the operator was asked
    assert any("the end of the guard's month" in n for n in res.notes), res.notes
    assert not (ctx.acceptance_dir / START_FILE).exists()


def test_c0_well_inside_the_month_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx, k = make_ctx(tmp_path, phase="8b")
    span = TIME_BOX_S["8b"] + LEASE + REAPER_TAIL_S
    k.clock.start = END - dt.timedelta(seconds=span + 60)  # its 10 s MANUAL step fits
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "PASS", res.notes


def test_the_trial_pods_preflight_refuses_past_the_edge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = make_ctx(tmp_path, phase=probe.PROBE_PHASE)
    ctx.time_box_s = probe.PROBE_TIME_BOX_S
    k.clock.start = END - dt.timedelta(hours=3)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(ctx, k.clock, "c0", PROBE_CONFIRM, at=4)
    report = probe.new_report(ctx, probe.ProbePlan())
    with pytest.raises(probe.ProbeRefused, match="the end of the guard's month"):
        probe.probe_preflight(ctx, probe.ProbePlan(), report)
    assert not ctx.report.manual
    assert not (ctx.acceptance_dir / START_FILE).exists()


def test_the_trial_pods_preflight_checks_the_edge_again_after_the_balance_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Inside at the preflight's start, past it once the MANUAL answer came 4 s later: the
    second check refuses, and no start is recorded."""
    ctx, k = make_ctx(tmp_path, phase=probe.PROBE_PHASE)
    ctx.time_box_s = probe.PROBE_TIME_BOX_S
    span = probe.PROBE_TIME_BOX_S + LEASE + REAPER_TAIL_S
    k.clock.start = END - dt.timedelta(seconds=span + 2)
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


def test_loom_deploy_refuses_the_mode_m4_70b() -> None:
    """The owner's answer of 2026-12-21, "Yes, refuse it (Recommended)": the 70B serving
    file still holds M4's 29.5, never chosen for the new work."""
    with pytest.raises(deploy.Refused, match="m4-70b is refused"):
        deploy.choose_serving("m4-70b", None, None)
    # A box whose release.json records m4-70b is refused too, unless switched elsewhere.
    recorded = {"release": "a" * 40, "serving": "m4-70b"}
    with pytest.raises(deploy.Refused, match="m4-70b is refused"):
        deploy.choose_serving(None, recorded, None)
    assert deploy.choose_serving("m3", recorded, None) == "m3"
    assert deploy.choose_serving("m4-8b", None, None) == "m4-8b"
    assert deploy.choose_serving(None, None, None) == "m3"
    assert set(deploy.SERVING_REFUSED) == {"m4-70b"}
    # The hint for `run --phase 70b` in another mode names the refusal of the mode it asks for.
    hint = deploy.m4_mode_refusal("run", "70b", "m4-8b")
    assert hint is not None and "apply --serving m4-70b first (refused until" in hint
    hint8 = deploy.m4_mode_refusal("run", "8b", "m3")
    assert hint8 is not None and "refused until" not in hint8


# ---------------------------------------------------------------------------- 2.58 against 2.60


def test_the_lost_manager_worst_case_is_2_60_over_the_guard() -> None:
    """The manager reserves the listed $1.09/h x 1200 s = 0.363333 (`spend.guard_allows`);
    the form shown to the owner (the option's description, the operator's wording) took the
    ceiling-priced reserve rounded to 0.39 and said "about $2.58 over the guard". The
    smaller reserve lets the last create pass later: 2.60."""
    guard, lease = TRACK_GUARD_USD["8b"], D(int(LEASE))
    tail = PRICE_CEILING_USD_PER_H["8b"] * D(REAPER_TAIL_S) / 3600
    listed_reserve = D("1.09") * lease / 3600
    assert listed_reserve.quantize(D("0.000001")) == D("0.363333")
    built = (guard - listed_reserve + tail) * D("1.005") - guard
    form = (guard - D("0.39") + tail) * D("1.005") - guard
    assert built.quantize(D("0.01")) == D("2.60") and form.quantize(D("0.01")) == D("2.58")
    assert guard == TRACK_CAP_USD["8b"]
