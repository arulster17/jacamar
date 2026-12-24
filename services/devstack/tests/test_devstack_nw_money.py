"""The new work's money in `loom-m4-acceptance` (the owner's decisions of 2026-12-20 and
2026-12-22; spec §3, §6, §9 items 32 and 35): the 8B track's $11 cap for the trial pod and
the 8B sessions, the 8B serving file's $50.00 guard in any month (no month check, no
earlier-months ceiling), the 70B track refused until the owner sets it, the new work's own
money start point (`new-work-start.json`, never M4's), and the recorded deposits in the
money identity. Offline, a fake clock (`devstack_m4_driver_kit.T0`, January 2027, unless a
test sets another month), integer micro-dollars.
"""

from __future__ import annotations

import datetime as dt
import json
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml
from devstack_m4_c18_kit import FakeBilling, record
from devstack_m4_driver_kit import T0, answer_manual, make_ctx
from test_devstack_m4_driver_preflight import BALANCE, CONFIRM, EIP, box_ready, serving

from loom_bench.prices import load_prices
from loom_bench.registry import load_registry
from loom_devstack import deploy, m4_session
from loom_devstack import m4_acceptance as m4
from loom_devstack import m4_c18 as c18m
from loom_devstack import m4_probe as probe
from loom_devstack.acceptance import AcceptanceError, ItemResult
from loom_devstack.m4_session import (
    DEPOSITS_MAX_USD,
    M4_CAP_USD,
    M4_START_FILE,
    PRICE_CEILING_USD_PER_H,
    REAPER_TAIL_S,
    SERVING_BALANCE_MAX_USD,
    SERVING_GUARD_USD,
    START_FILE,
    START_FORMAT,
    TIME_BOX_S,
    TRACK_70B_NOT_SET,
    TRACK_CAP_USD,
    TRACK_GUARD_USD,
    Deposit,
    M4Start,
    PodRow,
    SessionStop,
    usd_micros,
)
from loom_platform.serving import load_serving
from loom_poolmgr.manager import build_deployments

REPO = Path(__file__).resolve().parents[3]
HOUR = dt.timedelta(hours=1)
D = Decimal
# The serving balance at M4's late re-read (2026-12-16), the figure the form shown to the owner
# used (the option's description, the operator's wording).
M4_LAST_BALANCE = D("29.2778498836")
# M4's serving spend in December 2026 as the pool manager counts it (its "spend this month"
# line), a figure read on 2026-12-22, not a constant of the code: the manager's guard counts
# every priced `serving_pods` row of the UTC month, so December's guard already holds it.
M4_DECEMBER_COUNTED = D("20.84")


def ended_row(pod: str, usd_per_h: int, created: dt.datetime, hours: float = 1.0) -> PodRow:
    return PodRow(
        id=f"row-{pod}",
        model_id="qwen3-8b",
        state="terminated",
        created_at=created,
        pod_id=pod,
        pod_name=f"loom-serve-{pod}",
        cost_per_hr_micros=usd_per_h,
        terminated_at=created + dt.timedelta(hours=hours),
        terminated_by="manager",
    )


# ---------------------------------------------------------------------------- 1. the 8B cap


def test_the_8b_track_cap_is_11_from_the_owners_arithmetic() -> None:
    """The owner's answer of 2026-12-20, "$11 (Recommended)": the trial pod at its cap 2.50
    + one 8B session at full plan + one retry at full plan, rounded up, at that day's plan
    (12810 s). Since 2026-12-24 (C10's shared windows; the owner's yes to the new time box
    and plan) a plan is 19140 s, $6.167334; the cap did not move."""
    assert {"8b": D("11")} == TRACK_CAP_USD
    price = D(PRICE_CEILING_USD_PER_H["8b"])
    then = probe.PROBE_CAP_USD + 2 * price * 12_810 / 3600
    assert then.quantize(D("0.01"), rounding=ROUND_CEILING) == D("10.76")
    assert then.to_integral_value(rounding=ROUND_CEILING) == TRACK_CAP_USD["8b"]
    plan_s = TIME_BOX_S["8b"] + 1200  # the box and a lease
    assert plan_s == 19_140
    # The plan the driver prices is that session's.
    v = m4.plan_verdict("8b", m4.run_order("8b"), [], M4Start(), T0, lease_ttl_s=1200)
    assert v.estimate_micros == usd_micros(price * D(plan_s) / 3600) == usd_micros("6.167334")
    assert v.to_json()["cap_usd"] == "11.0000" and v.smoke_runs_left == 0


def test_the_8b_plan_is_refused_when_to_date_plus_plan_is_over_11() -> None:
    start = M4Start(started_at=T0 - 5 * HOUR)
    edge = usd_micros("11") - usd_micros("6.167334")  # 4.832666 already spent: just fits
    for spent, ok in ((edge, True), (edge + 1, False)):
        rows = [ended_row("p", spent, T0 - 5 * HOUR)]
        v = m4.plan_verdict("8b", m4.run_order("8b"), rows, start, T0, lease_ttl_s=1200)
        assert v.ok is ok, spent
    # After a trial pod at its cap one full-plan session fits (2.50 + 6.167334 <= 11) and
    # after that session a second does not (14.834668 > 11). Until 2026-12-24 a first retry
    # always fitted; the owner's yes of that day changed this test. A later start is admitted
    # only while the money counted so far plus the plan is at most the cap: the trial pod and
    # a session that cost 2.332666 leave room, a micro-dollar more does not.
    trial = usd_micros("2.50")
    for session, ok in (
        (0, True),
        (usd_micros("6.167334"), False),
        (usd_micros("2.332666"), True),
        (usd_micros("2.332667"), False),
    ):
        rows = [ended_row("p", trial + session, T0 - 5 * HOUR)]
        v = m4.plan_verdict("8b", m4.run_order("8b"), rows, start, T0, lease_ttl_s=1200)
        assert v.ok is ok, session


def test_the_budget_before_each_step_uses_the_8b_track_cap(tmp_path: Path) -> None:
    ctx, k = make_ctx(tmp_path, phase="8b", start=M4Start(started_at=T0 - 5 * HOUR))
    k.platform.rows.append(ended_row("old", 10_000_000, T0 - 5 * HOUR))  # $10 spent
    k.platform.add_row("pod8", ready=True)
    ctx.require_budget("c10", 1800)  # 1.16 x 3000 s = $0.9667: 10.9667 <= 11
    assert ctx.report.budget[-1]["ok"] is True and ctx.report.budget[-1]["cap_usd"] == "11.0000"
    assert ctx.report.budget[-1]["new_work_to_date_usd"] == "10.0000"
    assert "m4_to_date_usd" not in ctx.report.budget[-1]
    with pytest.raises(SessionStop) as e:
        ctx.require_budget("long", 3600)  # $1.5467 > $1.00 left
    assert e.value.reason == "budget" and "8b track's cap $11.0000" in e.value.detail


def test_the_trial_pod_spends_under_the_8b_track_cap() -> None:
    plan = probe.ProbePlan()
    rows = [ended_row("p", usd_micros("9.00"), T0 - 5 * HOUR)]  # $9 spent: $2 left
    record_, problems = probe.money_check(plan, rows, M4Start(started_at=T0 - 5 * HOUR), T0, 1200)
    assert record_["cap_usd"] == "11.0000" and record_["open_cap_usd"] == "2.0000"
    assert any("> the new work's open cap $2.0000" in p for p in problems), problems


# ---------------------------------------------------------------------------- 2. the guard


def test_the_8b_serving_file_holds_the_owners_50_guard() -> None:
    """The owner's decision of 2026-12-22 (spec §9 item 35): "$50, as I proposed", and no
    month check. The guard no longer equals the $11 cap; the cap is unchanged."""
    doc = yaml.safe_load((REPO / "deploy" / "serving.m4-8b.yaml").read_text())
    assert doc["spend"]["monthly_cap_usd"] == float(TRACK_GUARD_USD["8b"]) == 50.0
    assert {"8b": D("50.00")} == TRACK_GUARD_USD
    assert {"8b": D("11")} == TRACK_CAP_USD
    assert not hasattr(m4_session, "TRACK_GUARD_MONTH")  # no month pin left to read
    # The 70B file keeps M4's old value, which no C0 admits (the 70B track is not set).
    doc70 = yaml.safe_load((REPO / "deploy" / "serving.m4-70b.yaml").read_text())
    assert doc70["spend"]["monthly_cap_usd"] == float(SERVING_GUARD_USD) == 29.5


def _reserves(tmp_path: Path) -> tuple[D, D, D]:
    """(lease_ttl_s, the listed $/h the manager reserves at, the price ceiling), from the
    committed 8B file and the price book, as the manager reads them (`build_deployments`)."""
    cfg = yaml.safe_load((REPO / "deploy" / "serving.m4-8b.yaml").read_text())
    lease = D(cfg["lifecycle"]["lease_ttl_s"])
    path = tmp_path / "serving.yaml"
    path.write_text(
        (REPO / "deploy" / "serving.m4-8b.yaml").read_text().replace("__LOOM_ELASTIC_IP__", EIP)
    )
    registry = load_registry()
    dep = build_deployments(load_serving(path, registry=registry), registry, load_prices())
    listed = D(dep["qwen3-8b"].listed_price_per_hr_micros or 0) / 1_000_000
    ceiling = PRICE_CEILING_USD_PER_H["8b"]
    assert (lease, listed, ceiling) == (D(1200), D("1.09"), D("1.16"))
    return lease, listed, ceiling


def test_the_drivers_cap_counts_from_the_start_not_the_month() -> None:
    """(a) The driver's own arithmetic is unchanged by the $50 guard: a step is admitted
    only while new-work-to-date + its plan <= $11, counted from the new work's start
    (`new-work-start.json`), not from the 1st of the month. M4's December spend before the
    start never counts; the new work's December spend still counts in January."""
    start_at = dt.datetime(2026, 12, 22, 12, tzinfo=dt.UTC)
    start = M4Start(started_at=start_at)
    plan = m4.plan_verdict("8b", m4.run_order("8b"), [], start, T0, lease_ttl_s=1200)
    edge = usd_micros(TRACK_CAP_USD["8b"]) - plan.estimate_micros  # 4.832666 may be spent
    m4_pod = ended_row("m4pod", 20_840_000, dt.datetime(2026, 12, 15, tzinfo=dt.UTC))
    for spent, ok in ((edge, True), (edge + 1, False)):
        new_pod = ended_row("trial", spent, start_at + HOUR)  # December, after the start
        v = m4.plan_verdict(
            "8b", m4.run_order("8b"), [m4_pod, new_pod], start, T0, lease_ttl_s=1200
        )
        assert v.ok is ok, (spent, v.to_json())
        assert v.cap_micros == usd_micros("11")


def test_the_december_wake_is_admitted_under_the_guard(tmp_path: Path) -> None:
    """(b) The manager admits the wake after a passed C0 in December 2026, where M4's spend
    (`M4_DECEMBER_COUNTED`, $20.84, read on 2026-12-22) is already counted: the month-to-date
    before the wake is at most 20.84 + (11 - the 8B plan), and the create's reserve (the
    listed price x `lease_ttl_s`, at most the price ceiling's) fits under the guard. The old
    $11 guard would refuse even the first December wake."""
    guard = TRACK_GUARD_USD["8b"]
    lease, listed, ceiling = _reserves(tmp_path)
    v = m4.plan_verdict("8b", m4.run_order("8b"), [], M4Start(), T0, lease_ttl_s=1200)
    plan = D(v.estimate_micros) / 1_000_000
    worst_before_wake = M4_DECEMBER_COUNTED + TRACK_CAP_USD["8b"] - plan
    assert worst_before_wake == D("25.672666")
    for price in (listed, ceiling):
        assert worst_before_wake + price * lease / 3600 <= guard  # 26.059 at most <= 50
    at_ceiling = worst_before_wake + ceiling * lease / 3600
    assert at_ceiling.quantize(D("0.001")) == D("26.059")
    assert M4_DECEMBER_COUNTED + listed * lease / 3600 > D("11")  # $11 refuses the wake


def test_a_lost_manager_at_guard_50_is_bounded_by_the_balance_not_the_guard(
    tmp_path: Path,
) -> None:
    """(c) The documented worst case, not a bound the code keeps. Until 2026-12-22 a test
    here asserted that one lost-manager case stays inside the serving balance under the
    $11.00 guard. With the guard at $50.00 that is not true: the manager's own create
    passes at a month-to-date of at most 50 - the listed reserve, and the reaper's tail
    (`REAPER_TAIL_S` at the price ceiling) follows, so the month can end above the most the
    serving account may hold at C0 (`SERVING_BALANCE_MAX_USD`, $50). In such a case the
    prepaid balance, not the guard, is the ceiling: the owner's decision of 2026-12-22
    (spec §9 item 35; "the prepaid balance stays the hard ceiling, as I accepted for a lost
    manager on 2026-12-04"). That RunPod stops pods at a $0 balance is not measured. Do not
    read the guard as keeping the worst case inside the balance. The operator's estimates
    told to the owner (one orphaned pod $13.97; December's repeated creates $31.86) are
    recomputed here from the constants."""
    guard = TRACK_GUARD_USD["8b"]
    lease, listed, ceiling = _reserves(tmp_path)
    tail = ceiling * D(REAPER_TAIL_S) / 3600
    assert tail == D("2.90")
    worst_month = guard - listed * lease / 3600 + tail
    assert worst_month.quantize(D("0.000001")) == D("52.536667")
    billed = worst_month * D("1.005")  # RunPod up to 0.5% above the count (C18's limit)
    assert billed.quantize(D("0.01")) == D("52.80")
    assert billed > SERVING_BALANCE_MAX_USD  # above any balance C0 admits
    assert billed > M4_LAST_BALANCE + DEPOSITS_MAX_USD  # above $29.28 + the $20 deposit
    # In December 2026 the guard still stops the manager's creates first: the new work's
    # share of that month is then about $31.86, inside $49.28 but not inside $29.28.
    december = (worst_month - M4_DECEMBER_COUNTED) * D("1.005")
    assert december.quantize(D("0.01")) == D("31.86")
    assert M4_LAST_BALANCE < december < M4_LAST_BALANCE + DEPOSITS_MAX_USD
    # One orphaned pod after the driver's cap is used: the cap and one reaper tail.
    one_pod = (TRACK_CAP_USD["8b"] + tail) * D("1.005")
    assert one_pod.quantize(D("0.01")) == D("13.97")


def test_c0_and_the_probe_check_the_guard_exactly() -> None:
    def check(cap: float, phase: str = "8b") -> list[str]:
        return m4.check_serving(serving("8b", monthly_cap_usd=cap), phase, elastic_ip=EIP)

    assert check(50.0) == []
    for other in (11.0, 31.85, 29.5, 49.99, 50.01):
        assert any("not the new work's 8b guard $50.00" in p for p in check(other)), other
    # The probe checks the 8B file the same way (its PROBE_SET is the 8B's).
    assert probe.PROBE_SET == "8b"


# ---------------------------------------------------------------------------- 3. the 70B track


def test_the_70b_plan_is_refused_with_the_owners_words() -> None:
    v = m4.plan_verdict("70b", m4.run_order("70b"), [], M4Start(), T0, lease_ttl_s=1200)
    assert not v.ok and v.cap_micros is None
    doc = v.to_json()
    assert doc["refused"] == TRACK_70B_NOT_SET and doc["cap_usd"] is None
    assert "decided later, when its hold lifts" in TRACK_70B_NOT_SET
    assert "52.50" not in json.dumps(doc["cap_usd"])


def test_the_70b_c0_refuses_before_any_read_or_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = make_ctx(tmp_path, phase="70b")
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL" and any(TRACK_70B_NOT_SET in n for n in res.notes)
    assert k.runner.calls == [] and not ctx.report.manual
    assert not (ctx.acceptance_dir / START_FILE).exists()


def test_the_70b_budget_and_the_smoke_check_refuse(tmp_path: Path) -> None:
    ctx, _ = make_ctx(tmp_path, phase="70b", start=M4Start(started_at=T0))
    with pytest.raises(SessionStop) as e:
        ctx.require_budget("c13", 0)
    assert e.value.reason == "budget" and TRACK_70B_NOT_SET in e.value.detail
    room = m4.smoke_room_verdict([], M4Start(started_at=T0), T0, release="a" * 40)
    assert not room.ok and room.to_json()["refused"] == TRACK_70B_NOT_SET
    doc, code = m4.before_smoke_check(ctx, ctx.args)
    assert code == 3 and doc["refused"] == TRACK_70B_NOT_SET
    assert not (ctx.acceptance_dir / START_FILE).exists()  # nothing written


@pytest.mark.parametrize("command", [["run", "--phase", "70b"], ["plan", "--phase", "70b"]])
def test_the_70b_commands_exit_3_and_never_open_the_box(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: list[str]
) -> None:
    monkeypatch.setattr(m4, "box_ctx", lambda *a: pytest.fail("the box was opened"))
    args = m4.parser().parse_args([*command, "--acceptance-dir", str(tmp_path)])
    args.selected = ()
    code = m4._session(args, "70b", None) if command[0] == "run" else m4.cmd_plan(args)
    assert code == 3


# ---------------------------------------------------------------------------- 4. the start point


def test_c0_records_the_new_works_own_start_and_never_reads_m4s(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M4's m4-start.json (started 2026-12-05, its $50 baseline) is history: the first C0
    of the new work leaves it as it is, counts nothing from it, and records the new work's
    own start and baseline (the balance read now) in new-work-start.json."""
    ctx, k = make_ctx(tmp_path, phase="8b")
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    m4_start = ctx.acceptance_dir / M4_START_FILE
    m4_doc = {
        "started_at": "2026-12-05T08:00:00+00:00",
        "balance_baseline": {"usd": "50", "at": "2026-12-05T08:00:00+00:00"},
        "fp8_smoke": [{"run_id": "ae83710e", "usd": "0.3621"}],
    }
    m4_start.write_text(json.dumps(m4_doc))
    # M4's pods, in December: never in the new work's to-date.
    k.platform.rows.append(ended_row("m4pod", 9_240_000, dt.datetime(2026, 12, 15, tzinfo=dt.UTC)))
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "PASS", res.notes
    assert res.numbers["new_work_to_date_usd"] == "0.0000" and "m4_to_date_usd" not in res.numbers
    assert res.numbers["new_work_started_at"] == T0.isoformat()
    assert json.loads(m4_start.read_text()) == m4_doc  # untouched
    doc = json.loads((ctx.acceptance_dir / START_FILE).read_text())
    assert doc["format"] == START_FORMAT and doc["work"] == "new-work"
    # The baseline is dated at the balance read (after the MANUAL answer at +10 s), not at
    # C0's start (review finding 6; spec §4 C0).
    read_at = res.numbers["balance_read"]["reads"][-1]["at"]
    assert read_at == (T0 + dt.timedelta(seconds=10)).isoformat()
    assert doc["balance_baseline"] == {"usd": BALANCE, "at": read_at}
    assert doc["fp8_smoke"] == [] and doc["deposits"] == []
    report = ctx.report.to_json()
    assert report["work"] == "new-work" and report["cap_usd"] == "11"


def test_an_m4_start_file_in_the_new_works_place_is_refused(tmp_path: Path) -> None:
    path = tmp_path / START_FILE
    path.write_text(json.dumps({"started_at": "2026-12-05T08:00:00+00:00"}))
    with pytest.raises(ValueError, match="never counts from M4's start"):
        M4Start.load(path)


def test_c0_settles_from_the_new_works_baseline_not_m4s(tmp_path: Path) -> None:
    """A later C0: the drop from the new work's baseline (its trial pod billed $0.51)
    settles, whatever RunPod billed M4 before it (M4's December pods are outside the
    window, so the bill need not reach back to 2026-12-05)."""
    base_at = T0 - 3 * HOUR
    start = M4Start(
        started_at=base_at, balance_baseline_usd=D("29.28"), balance_baseline_at=base_at
    )
    ctx, k = make_ctx(tmp_path, phase="8b", start=start)
    k.platform.rows.append(ended_row("trial", 1_160_000, base_at + HOUR, hours=0.5))
    k.platform.rows.append(ended_row("m4pod", 9_240_000, dt.datetime(2026, 12, 15, tzinfo=dt.UTC)))
    bill = FakeBilling(k, balance="28.77")
    bill.records = [record("trial", base_at + HOUR, gpu="0.50", disk="0.01")]
    res = ItemResult("c0", "c0")
    assert c18m.c0_balance(ctx, res, (D("29.28"), base_at)) == D("28.77")
    assert res.numbers["balance_read"]["settled"] is True
    assert res.numbers["balance_read"]["window_from"] == base_at.isoformat()


def test_the_probe_may_be_the_new_works_first_paid_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The trial pod before a counting session (the owner's Q8 of 2026-12-20): with no
    start recorded, its preflight reads the balance once and, after every check passed,
    records the new work's start and baseline."""
    ctx, k = make_ctx(tmp_path, phase=probe.PROBE_PHASE)
    ctx.time_box_s = probe.PROBE_TIME_BOX_S
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    answer_manual(
        ctx,
        k.clock,
        "c0",
        {"probe_cap_usd": 2.5, "auto_pay_off": True, "auto_reload_off": True,
         "no_unrecorded_top_up": True},
        at=4,
    )  # fmt: skip
    report = probe.new_report(ctx, probe.ProbePlan())
    probe.probe_preflight(ctx, probe.ProbePlan(), report)
    start = M4Start.load(ctx.acceptance_dir / START_FILE)
    assert start.started_at == T0 and start.balance_baseline_usd == D(BALANCE)
    assert report["preflight"]["new_work_start"]["from"].startswith("this probe's preflight")
    assert report["money"]["new_work_to_date_usd"] == "0.0000"


# ---------------------------------------------------------------------------- 5. any month


@pytest.mark.parametrize(
    "when",
    [
        dt.datetime(2026, 12, 23, 12, tzinfo=dt.UTC),  # refused until 2026-12-22: not January
        T0,  # January 2027
        dt.datetime(2027, 2, 10, 12, tzinfo=dt.UTC),  # refused until 2026-12-22: a PR per month
    ],
)
def test_c0_passes_in_any_month_with_the_50_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, when: dt.datetime
) -> None:
    """The owner's decision of 2026-12-22 (spec §9 item 35): no month check. A C0 well
    inside December, January or February passes with the committed $50 file, and M4's
    December spend on the box counts against neither the guard check nor the driver's
    cap."""
    ctx, k = make_ctx(tmp_path, phase="8b")
    k.clock.start = when
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    k.platform.rows.append(ended_row("m4pod", 20_840_000, dt.datetime(2026, 12, 15, tzinfo=dt.UTC)))
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "PASS", res.notes
    assert res.numbers["new_work_to_date_usd"] == "0.0000"
    assert res.numbers["new_work_started_at"] == when.isoformat()


def test_new_work_spend_in_an_earlier_month_no_longer_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The earlier-months ceiling is removed (the owner's answer of 2026-12-22, "Yes, remove
    it (Recommended)"): a trial pod's spend in December no longer makes a January C0 refuse
    the $50 file (until then: the file had to be at most the guard less that spend, and
    exactly the guard, so no file passed). The driver's cap still counts it."""
    base_at = dt.datetime(2026, 12, 22, 12, tzinfo=dt.UTC)
    start = M4Start(started_at=base_at, balance_baseline_usd=D("29.5"), balance_baseline_at=base_at)
    ctx, k = make_ctx(tmp_path, phase="8b", start=start)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    trial_at = base_at + HOUR
    k.platform.rows.append(ended_row("trial", 1_160_000, trial_at, hours=0.5))
    bill = FakeBilling(k, balance="28.92")
    bill.records = [record("trial", trial_at, gpu="0.57", disk="0.01")]
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "PASS", res.notes
    assert not any("earlier UTC months" in n for n in res.notes)
    assert res.numbers["new_work_to_date_usd"] == "0.5800"
    assert not hasattr(m4, "earlier_months_micros")


# ---------------------------------------------------------------------------- 6. deposits


def deposit(usd: str, at: dt.datetime, who: str = "the owner") -> Deposit:
    return Deposit(D(usd), at, who, T0 + HOUR)


def test_a_deposit_is_recorded_with_amount_time_and_who(tmp_path: Path) -> None:
    path = tmp_path / START_FILE
    base_at = T0 - 3 * HOUR
    M4Start(started_at=base_at, balance_baseline_usd=D("29.28"), balance_baseline_at=base_at).save(
        path
    )
    args = m4.parser().parse_args(
        ["record-deposit", "--usd", "20", "--at", (T0 - HOUR).isoformat(), "--stated-by",
         "the owner", "--words", "i added 20", "--acceptance-dir", str(tmp_path)]
    )  # fmt: skip

    class Clock:
        def now(self) -> dt.datetime:
            return T0

    assert m4.cmd_record_deposit(args, Clock()) == 0
    start = M4Start.load(path)
    assert start.deposits == [Deposit(D("20"), T0 - HOUR, "the owner", T0, "i added 20")]
    assert start.deposits_after(base_at) == D("20")
    assert start.deposits_after(T0) == D("0")  # a later window's start holds it already
    # The same deposit typed twice is refused, and nothing is written.
    assert m4.cmd_record_deposit(args, Clock()) == 3
    assert len(M4Start.load(path).deposits) == 1
    assert "record-deposit" in deploy.M4_COMMANDS


@pytest.mark.parametrize(
    ("dep", "why"),
    [
        (deposit("20", T0 + 2 * HOUR), "later than now"),
        (deposit("20", T0 - 4 * HOUR), "not after the new work's baseline"),
        (deposit("20.01", T0 - HOUR), "above $20"),
    ],
)
def test_a_deposit_that_cannot_be_right_is_refused(dep: Deposit, why: str) -> None:
    base_at = T0 - 3 * HOUR
    start = M4Start(
        started_at=base_at, balance_baseline_usd=D("29.28"), balance_baseline_at=base_at
    )
    problem = start.deposit_problem(dep, T0)
    assert problem is not None and why in problem, problem
    assert D("20") == DEPOSITS_MAX_USD
    # Two deposits that together pass $20 are refused too.
    half = start.with_deposit(deposit("10", T0 - 2 * HOUR))
    problem = half.deposit_problem(deposit("10.01", T0 - HOUR), T0)
    assert problem is not None and "above $20" in problem


def test_the_identity_holds_with_a_recorded_deposit(tmp_path: Path) -> None:
    """Baseline 29.28 + the recorded $20 − the trial pod's $0.51 = 48.77: settled. The
    balance stays under the $50 backstop."""
    base_at = T0 - 3 * HOUR
    start = M4Start(
        started_at=base_at, balance_baseline_usd=D("29.28"), balance_baseline_at=base_at
    ).with_deposit(deposit("20", base_at + 2 * HOUR))
    ctx, k = make_ctx(tmp_path, phase="8b", start=start)
    k.platform.rows.append(ended_row("trial", 1_160_000, base_at + HOUR, hours=0.5))
    bill = FakeBilling(k, balance="48.77")
    bill.records = [record("trial", base_at + HOUR, gpu="0.50", disk="0.01")]
    res = ItemResult("c0", "c0")
    assert c18m.c0_balance(ctx, res, (D("29.28"), base_at)) == D("48.77")
    read = res.numbers["balance_read"]
    assert read["settled"] is True and read["deposits_in_window_usd"] == "20"
    assert D("48.77") <= SERVING_BALANCE_MAX_USD


def test_a_deposit_that_is_not_recorded_makes_c0_refuse(tmp_path: Path) -> None:
    base_at = T0 - 3 * HOUR
    start = M4Start(
        started_at=base_at, balance_baseline_usd=D("29.28"), balance_baseline_at=base_at
    )
    ctx, k = make_ctx(tmp_path, phase="8b", start=start)
    k.platform.rows.append(ended_row("trial", 1_160_000, base_at + HOUR, hours=0.5))
    bill = FakeBilling(k, balance="48.77")  # $20 more than the identity expects
    bill.records = [record("trial", base_at + HOUR, gpu="0.50", disk="0.01")]
    with pytest.raises(AcceptanceError) as e:
        c18m.c0_balance(ctx, ItemResult("c0", "c0"), (D("29.28"), base_at))
    assert "not settled" in str(e.value) and "a deposit that is not recorded" in str(e.value)


def test_a_balance_over_50_is_still_refused_with_a_deposit() -> None:
    plan = m4.plan_verdict("8b", m4.run_order("8b"), [], M4Start(), T0, lease_ttl_s=1200)
    with pytest.raises(AcceptanceError, match="backstop"):
        m4.check_balance(D("50.01"), plan, at_start=None)
    assert D("50") == SERVING_BALANCE_MAX_USD


def test_c18s_money_window_counts_a_recorded_deposit(tmp_path: Path) -> None:
    """The teardown's money step reconciles from the new work's baseline: base + the
    recorded deposit − RunPod's bill = the balance."""
    base_at = T0 - 3 * HOUR
    start = M4Start(
        started_at=base_at, balance_baseline_usd=D("29.28"), balance_baseline_at=base_at
    ).with_deposit(deposit("20", base_at + 2 * HOUR))
    ctx, k = make_ctx(tmp_path, phase=c18m.MONEY_PHASE, start=start)
    k.platform.rows.append(ended_row("trial", 1_160_000, base_at + HOUR, hours=0.5))
    bill = FakeBilling(k, balance="48.70")
    bill.records = [record("trial", base_at + HOUR, gpu="0.57", disk="0.01")]
    res = ItemResult("c18", "c18")
    rows = ctx.rows()
    c18m.money_half(ctx, res, rows, c18m.spend_micros(rows, base_at, ctx.clock.now()))
    money = res.numbers["money"]
    assert money["settled"] is True and money["deposits_in_window_usd"] == "20"
    assert money["balance_drop_usd"] == "0.58"


def test_c0_asks_for_the_new_account_statement_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M4's `no_top_up` answer never counts: C0 needs `no_unrecorded_top_up`, and its
    prompt names the recorded deposits."""
    ctx, k = make_ctx(tmp_path, phase="8b")
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    old = {k_: v for k_, v in CONFIRM.items() if k_ != "no_unrecorded_top_up"}
    answer_manual(ctx, k.clock, "c0", {**old, "no_top_up": True}, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL" and any("no_unrecorded_top_up" in n for n in res.notes)
    prompt = ctx.report.manual[0]["prompt"]
    assert "other than the deposits the driver recorded (none)" in prompt
    assert "answer 11" in prompt and str(M4_CAP_USD) not in prompt


def test_the_reports_never_say_m4_to_date(tmp_path: Path) -> None:
    ctx, _ = make_ctx(tmp_path, phase="8b")
    doc: dict[str, Any] = ctx.report.to_json()
    assert doc["work"] == "new-work" and doc["track"] == "8b"
    assert "m4_to_date_usd" not in json.dumps(doc)
