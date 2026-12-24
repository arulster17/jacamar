"""The new work's money in `loom-m4-acceptance` (the owner's decisions of 2026-12-20,
2026-12-22 and 2026-12-24; spec §3, §6, §9 items 32, 35, 39 and 41): the 8B track's $11 cap
for the trial pod and the 8B sessions, the 8B serving file's $50.00 guard in any month (no
month check, no earlier-months ceiling), the 70B track's $43.00 cap and $50.00 guard and
exactly which starts that cap admits, each cap counting its own track's money only, a track
with no cap refused, the new work's own
money start point (`new-work-start.json`, never M4's), and the recorded deposits in the
money identity. Offline, a fake clock (`devstack_m4_driver_kit.T0`, January 2027, unless a
test sets another month), integer micro-dollars.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import replace
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml
from devstack_m4_c18_kit import FakeBilling, record
from devstack_m4_driver_kit import T0, answer_manual, make_ctx
from test_devstack_m4_driver_preflight import (
    BALANCE,
    CONFIRM,
    EIP,
    RELEASE,
    box_ready,
    serving,
    smoke_record,
)

from loom_bench.prices import load_prices
from loom_bench.registry import load_registry
from loom_devstack import deploy, m4_session
from loom_devstack import m4_acceptance as m4
from loom_devstack import m4_c18 as c18m
from loom_devstack import m4_probe as probe
from loom_devstack.acceptance import AcceptanceError, ItemResult
from loom_devstack.m4_session import (
    DEPOSITS_MAX_USD,
    FP8_SMOKE_CAP_USD,
    M4_CAP_USD,
    M4_START_FILE,
    MAX_SMOKE_RUNS,
    PRICE_CEILING_USD_PER_H,
    REAPER_TAIL_S,
    SERVING_BALANCE_MAX_USD,
    START_FILE,
    START_FORMAT,
    TIME_BOX_S,
    TRACK_CAP_USD,
    TRACK_GUARD_USD,
    TRACK_NOT_SET,
    Deposit,
    M4Start,
    PodRow,
    SessionStop,
    SmokeRun,
    SmokeStart,
    usd_micros,
)
from loom_platform.serving import load_serving
from loom_poolmgr import store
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
    assert TRACK_CAP_USD["8b"] == D("11")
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
    assert ctx.report.budget[-1]["track_to_date_usd"] == "10.0000"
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
    assert any("> the 8B track's open cap $2.0000" in p for p in problems), problems


# ---------------------------------------------------------------------------- 2. the guard


def test_the_8b_serving_file_holds_the_owners_50_guard() -> None:
    """The owner's decision of 2026-12-22 (spec §9 item 35): "$50, as I proposed", and no
    month check. The guard no longer equals the $11 cap; the cap is unchanged."""
    doc = yaml.safe_load((REPO / "deploy" / "serving.m4-8b.yaml").read_text())
    assert doc["spend"]["monthly_cap_usd"] == float(TRACK_GUARD_USD["8b"]) == 50.0
    assert TRACK_CAP_USD["8b"] == D("11")
    assert not hasattr(m4_session, "TRACK_GUARD_MONTH")  # no month pin left to read


def _reserves(tmp_path: Path, phase: str = "8b") -> tuple[D, D, D]:
    """(lease_ttl_s, the listed $/h the manager reserves at, the price ceiling), from the
    committed serving file and the price book, as the manager reads them
    (`build_deployments`)."""
    text = (REPO / "deploy" / f"serving.m4-{phase}.yaml").read_text()
    lease = D(yaml.safe_load(text)["lifecycle"]["lease_ttl_s"])
    path = tmp_path / "serving.yaml"
    path.write_text(text.replace("__LOOM_ELASTIC_IP__", EIP))
    registry = load_registry()
    dep = build_deployments(load_serving(path, registry=registry), registry, load_prices())
    listed = D(dep[m4.MODEL_OF[phase]].listed_price_per_hr_micros or 0) / 1_000_000
    ceiling = PRICE_CEILING_USD_PER_H[phase]
    want = {"8b": (D("1.09"), D("1.16")), "70b": (D("8.78"), D("9.24"))}[phase]
    assert (lease, listed, ceiling) == (D(1200), *want)
    return lease, listed, ceiling


def test_the_drivers_cap_counts_from_the_start_not_the_month() -> None:
    """(a) The driver's own arithmetic is unchanged by the $50 guard: a step is admitted
    only while the 8B track's to-date + its plan <= $11, counted from the new work's start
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
        return m4.check_serving(serving(phase, monthly_cap_usd=cap), phase, elastic_ip=EIP)

    assert check(50.0) == []
    for other in (11.0, 31.85, 29.5, 49.99, 50.01):
        assert any("not the new work's 8b guard $50.00" in p for p in check(other)), other
    assert check(50.0, "70b") == []
    for other in (29.5, 43.0, 49.99, 50.01):
        problems = check(other, "70b")
        assert any("not the new work's 70b guard $50.00" in p for p in problems), other
        assert any("the owner's answer of 2026-12-24" in p for p in problems), other
    # The probe checks the 8B file the same way (its PROBE_SET is the 8B's).
    assert probe.PROBE_SET == "8b"


# ---------------------------------------------------------------------------- 3. the 70B track


# The FP8 smoke of 2026-12-14's cost as the bench recorded it, and what M4's two 70B attempts
# of 2026-12-15 cost (attempt 1 stopped before the verdict, attempt 2 reached C10): the
# figures the first cap, $33.50, was sized with, not constants of the code.
SMOKE_LAST = "0.362317"
STOP_LAST, STOP_MOST, REACHED_C10 = "2.35", "3.08", "8.278"
# An ESTIMATE of a session whose C10 fails at a preflight, before any load: attempt 2 without
# its C10 item, by the budget lines of its report (8.278 - (20.2425 - 14.8739) = 2.9094).
C10_FAILED_EARLY = "2.91"


MODEL_70B = m4.MODEL_OF["70b"]


def pod_70b(pod: str, usd: str, created: dt.datetime) -> PodRow:
    """A finished 70B pod that cost `usd`."""
    return replace(ended_row(pod, usd_micros(usd), created), model_id=MODEL_70B)


def money_70b(
    *smokes: str, spent_70b: str = "0", spent_8b: str = "0"
) -> tuple[list[PodRow], M4Start]:
    """The rows and the start file after those counted FP8 smoke runs and that much spent
    on 70B and on 8B pods since the new work's start."""
    start = M4Start(
        started_at=T0 - 9 * HOUR,
        fp8_smoke_runs=[SmokeRun(f"smoke-{i}", D(c)) for i, c in enumerate(smokes)],
    )
    rows = [
        pod_70b("p70", spent_70b, T0 - 5 * HOUR),
        ended_row("p8", usd_micros(spent_8b), T0 - 8 * HOUR),
    ]
    return rows, start


def plan_70b(
    *smokes: str, spent_70b: str = "0", spent_8b: str = "0"
) -> tuple[m4.PlanVerdict, Decimal]:
    """The driver's own plan for a full 70B session after that money; and what is left over
    the plan (negative: refused by that much)."""
    rows, start = money_70b(*smokes, spent_70b=spent_70b, spent_8b=spent_8b)
    v = m4.plan_verdict("70b", m4.run_order("70b"), rows, start, T0, lease_ttl_s=1200)
    room = D(v.open_cap_micros - v.estimate_micros) / 1_000_000
    assert v.ok is (room >= 0)
    return v, room


def test_the_70b_track_cap_is_43_00_from_the_owners_arithmetic() -> None:
    """The owner's answer of 2026-12-24, "cap $43.00" (spec §9 item 41): one 70B session's
    plan + the FP8 smoke's cap + the same held out for the second run + one stop before the
    verdict at its most, up to the next $0.50. It replaces $33.50 (item 39), set at the plan
    before C10's shared windows."""
    assert {"8b": D("11"), "70b": D("43.00")} == TRACK_CAP_USD
    assert set(TRACK_GUARD_USD) == set(TRACK_CAP_USD)
    v, _ = plan_70b()
    plan_s = D(TIME_BOX_S["70b"]) + 1200
    assert plan_s == 14_400 and v.session_s == TIME_BOX_S["70b"]
    assert v.estimate_micros == usd_micros(PRICE_CEILING_USD_PER_H["70b"] * plan_s / 3600)
    assert v.estimate_micros == usd_micros("36.96")
    # One stop at its most: a lease (the bootstrap's limit) at the price ceiling.
    assert PRICE_CEILING_USD_PER_H["70b"] * 1200 / 3600 == D(STOP_MOST)
    total = D("36.96") + MAX_SMOKE_RUNS * FP8_SMOKE_CAP_USD + D(STOP_MOST)
    assert total == D("42.54")
    assert (total * 2).to_integral_value(rounding=ROUND_CEILING) / 2 == TRACK_CAP_USD["70b"]
    doc = v.to_json()
    assert doc["cap_usd"] == "43.0000" and doc["refused"] is None and doc["track"] == "70b"
    assert "2026-12-24" in doc["cap_reason"] and "cap $43.00" in doc["cap_reason"]
    assert "on hold" not in doc["cap_reason"].lower()


# What the 70B track's cap admits, by the driver's own arithmetic: (counted smoke runs, 70B
# spend before, what is left over a full plan; negative: refused by that much).
CASES_70B: list[tuple[list[str], str, str]] = [
    # (i) smoke run 1 passed, then the first 70B start.
    ([SMOKE_LAST], "0", "4.427683"),
    (["1.25"], "0", "3.54"),
    # (ii) then one stop before the verdict, and a second start: admitted at every smoke cost
    # and up to the dearest stop. This is the case the cap was sized for.
    ([SMOKE_LAST], STOP_LAST, "2.077683"),
    ([SMOKE_LAST], STOP_MOST, "1.347683"),
    (["1.25"], STOP_LAST, "1.19"),
    (["1.25"], STOP_MOST, "0.46"),
    # (iii) after a session that reached C10, at what the last one cost, no further full plan
    # fits. After one whose C10 failed early, before any load, one still does: the cap does not
    # stop it (`test_the_70b_spend_above_which_a_further_full_start_is_refused`).
    ([SMOKE_LAST], REACHED_C10, "-3.850317"),
    (["1.25"], REACHED_C10, "-4.738"),
    ([SMOKE_LAST, SMOKE_LAST], REACHED_C10, "-2.962634"),
    ([SMOKE_LAST], C10_FAILED_EARLY, "1.517683"),
    (["1.25"], C10_FAILED_EARLY, "0.63"),
    (["1.25", "1.25"], C10_FAILED_EARLY, "0.63"),
    ([SMOKE_LAST, SMOKE_LAST], C10_FAILED_EARLY, "2.405366"),
    # Two counted smoke runs (none held out any more): the same.
    (["1.25", "1.25"], "0", "3.54"),
    ([SMOKE_LAST, SMOKE_LAST], STOP_MOST, "2.235366"),
    ([SMOKE_LAST, "1.25"], STOP_MOST, "1.347683"),
    (["1.25", "1.25"], STOP_LAST, "1.19"),
    (["1.25", "1.25"], STOP_MOST, "0.46"),
    # Two stops before the verdict: not at their most, whatever the smokes cost (6.16 > 6.04);
    # at the last stop's cost only when both smoke runs are used and were cheap.
    ([SMOKE_LAST], "6.16", "-1.732317"),
    ([SMOKE_LAST, SMOKE_LAST], "6.16", "-0.844634"),
    ([SMOKE_LAST], "4.70", "-0.272317"),
    ([SMOKE_LAST, SMOKE_LAST], "4.70", "0.615366"),
]


@pytest.mark.parametrize(("smokes", "spent_70b", "room"), CASES_70B)
def test_what_the_70b_cap_admits(smokes: list[str], spent_70b: str, room: str) -> None:
    v, left = plan_70b(*smokes, spent_70b=spent_70b)
    assert left == D(room)
    assert v.smoke_runs_left == MAX_SMOKE_RUNS - len(smokes)


@pytest.mark.parametrize(
    ("smokes", "most"),
    [
        ([SMOKE_LAST], "4.427683"),
        (["1.25"], "3.54"),
        (["1.25", "1.25"], "3.54"),
        ([SMOKE_LAST, SMOKE_LAST], "5.315366"),
    ],
)
def test_the_70b_spend_above_which_a_further_full_start_is_refused(
    smokes: list[str], most: str
) -> None:
    """By smoke cost, whatever the 70B's pods did: at `most` a full start is admitted, a
    micro-dollar over it is refused. A session whose C10 failed early costs less than each."""
    at, _ = plan_70b(*smokes, spent_70b=most)
    over, _ = plan_70b(*smokes, spent_70b=str(D(most) + D("0.000001")))
    assert at.ok and not over.ok
    assert D(C10_FAILED_EARLY) < D(most) < D(REACHED_C10)


# ---------------------------------------------------------------------------- each track apart


# 8B spend from nothing to the 8B track's whole cap: a micro-dollar, the trial pod at its cap,
# the new work's spend by the balance on 2026-12-24 (29.28 - 25.98), a full plan, the cap.
SPENDS_8B = ("0", "0.000001", "2.50", "3.30", "6.167334", "10.999999", "11")


@pytest.mark.parametrize("spent_8b", SPENDS_8B)
def test_8b_money_changes_none_of_the_70bs_cases(spent_8b: str) -> None:
    """The owner's answer of 2026-12-24, "3: yes, build the per-track money counting into PR
    2": the 8B's pods never count against the 70B's cap, in the plan or in the smoke check."""
    for smokes, spent_70b, room in CASES_70B:
        v, left = plan_70b(*smokes, spent_70b=spent_70b, spent_8b=spent_8b)
        assert left == D(room), (smokes, spent_70b)
        # The report shows the track's money and, beside it, the whole new work's.
        track = sum(map(D, smokes)) + D(spent_70b)
        assert v.to_date_micros == usd_micros(track)
        assert v.new_work_micros == usd_micros(track + D(spent_8b))
        rows, start = money_70b(*smokes, spent_70b=spent_70b, spent_8b=spent_8b)
        smoke_room = m4.smoke_room_verdict(rows, start, T0, release=RELEASE)
        assert smoke_room.to_date_micros == usd_micros(track)


@pytest.mark.parametrize("spent_70b", ["0", "0.000001", STOP_MOST, REACHED_C10, "36.96", "40.50"])
def test_70b_money_changes_none_of_the_8bs_cases(spent_70b: str) -> None:
    """The reverse, up to the 70B track's whole cap (40.50 + two smokes at 1.25 = 43.00): the
    8B's edges stay where its own money puts them, in the plan and in the trial pod's check."""
    start = M4Start(
        started_at=T0 - 9 * HOUR,
        fp8_smoke_runs=[SmokeRun("s0", D("1.25")), SmokeRun("s1", D("1.25"))],
    )
    p70 = pod_70b("p70", spent_70b, T0 - 8 * HOUR)
    for spent_8b, ok in (("0", True), ("4.832666", True), ("4.832667", False)):
        rows = [p70, ended_row("p8", usd_micros(spent_8b), T0 - 5 * HOUR)]
        v = m4.plan_verdict("8b", m4.run_order("8b"), rows, start, T0, lease_ttl_s=1200)
        assert v.ok is ok and v.to_date_micros == usd_micros(spent_8b)
        assert v.open_cap_micros == usd_micros(D("11") - D(spent_8b))
    for spent_8b, ok in (("8.10", True), ("8.100001", False)):  # 11 - the reaper's tail 2.90
        rows = [p70, ended_row("p8", usd_micros(spent_8b), T0 - 5 * HOUR)]
        _, problems = probe.money_check(probe.ProbePlan(), rows, start, T0, 1200)
        assert (problems == []) is ok, problems


def test_the_budget_before_a_step_counts_its_own_track_only(tmp_path: Path) -> None:
    p70, p8 = pod_70b("p70", "20", T0 - 5 * HOUR), ended_row("p8", 10_000_000, T0 - 5 * HOUR)
    for phase, own in (("8b", "10.0000"), ("70b", "20.0000")):
        ctx, k = make_ctx(tmp_path / phase, phase=phase, start=M4Start(started_at=T0 - 9 * HOUR))
        k.platform.rows += [p70, p8]
        ctx.require_budget("c13", 0)
        assert ctx.report.budget[-1]["track_to_date_usd"] == own
        assert ctx.report.budget[-1]["new_work_to_date_usd"] == "30.0000"


def test_a_row_of_no_known_model_counts_against_every_track(tmp_path: Path) -> None:
    """A row that names neither track's model is counted twice rather than hidden: in both
    plans, the smoke check, the trial pod's check and the budget before each step."""
    start = M4Start(started_at=T0 - 9 * HOUR, fp8_smoke_runs=[SmokeRun("s0", D(SMOKE_LAST))])
    for model in ("", "some-other-model", "llama-3.3-70b-instruct", "QWEN3-8B"):
        odd = replace(ended_row("odd", usd_micros("5"), T0 - 5 * HOUR), model_id=model)
        assert m4_session.track_of_row(odd) == m4_session.UNKNOWN_TRACK
        v8 = m4.plan_verdict("8b", m4.run_order("8b"), [odd], start, T0, lease_ttl_s=1200)
        assert v8.to_date_micros == usd_micros("5")
        v70 = m4.plan_verdict("70b", m4.run_order("70b"), [odd], start, T0, lease_ttl_s=1200)
        assert v70.to_date_micros == usd_micros(D("5") + D(SMOKE_LAST)) and not v70.ok
        # The whole new work's figure holds it once.
        assert v8.new_work_micros == v70.new_work_micros == v70.to_date_micros
        smoke_room = m4.smoke_room_verdict([odd], start, T0, release=RELEASE)
        assert smoke_room.to_date_micros == v70.to_date_micros
        money, _ = probe.money_check(probe.ProbePlan(), [odd], start, T0, 1200)
        assert money["track_to_date_usd"] == "5.0000"
    for phase, want in (("8b", "5.0000"), ("70b", "5.3623")):
        ctx, k = make_ctx(tmp_path / phase, phase=phase, start=start)
        k.platform.rows.append(odd)
        ctx.require_budget("c13", 0)
        assert ctx.report.budget[-1]["track_to_date_usd"] == want


def test_a_rows_model_names_its_track() -> None:
    """Why `model_id` is a sound way to tell a row's track: each M4 serving file holds one
    model, its track's; the two differ; the manager writes `model_id` with the row, before
    the pod exists (so a pod that failed before it had an id, a GPU type or a price still
    has it), and never updates it."""
    assert m4_session.TRACK_OF_MODEL == {"qwen3-8b": "8b", MODEL_70B: "70b"}
    for phase in m4_session.PAID_PHASES:
        doc = yaml.safe_load((REPO / "deploy" / f"serving.m4-{phase}.yaml").read_text())
        assert list(doc["models"]) == [m4.MODEL_OF[phase]]
    # The trial pod runs the 8B's file and model, and spends under the 8B track.
    assert probe.PROBE_SET == "8b" and m4_session.track_of(probe.PROBE_PHASE) == "8b"
    creating = PodRow(id="r", model_id=MODEL_70B, state="creating", created_at=T0)
    assert m4_session.track_of_row(creating) == "70b"
    assert "model_id" in store.COLUMNS and "model_id" not in store._UPDATABLE


def test_the_whole_account_money_stays_one_account() -> None:
    """C18's accrual and the money identity still count every pod of both tracks."""
    rows = [pod_70b("p70", "8.278", T0 - 5 * HOUR), ended_row("p8", 3_300_000, T0 - 8 * HOUR)]
    assert c18m.spend_micros(rows, T0 - 9 * HOUR, T0) == usd_micros("11.578")


@pytest.mark.parametrize(("over", "status"), [(0, "PASS"), (1, "FAIL")])
def test_the_70b_c0_runs_under_the_track_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, over: int, status: str
) -> None:
    """A whole 70B C0 with the committed numbers: it asks for $43.00, takes the committed
    serving file ($50.00), and passes at the edge of the open cap, not a micro-dollar over."""
    start = M4Start(
        started_at=T0 - 9 * HOUR,
        balance_baseline_usd=D(BALANCE),
        balance_baseline_at=T0 - 9 * HOUR,
    )
    ctx, k = make_ctx(tmp_path, phase="70b", start=start)
    box_ready(tmp_path, ctx, k, "70b", monkeypatch)
    ctx.args.fp8_smoke_record = [str(smoke_record(tmp_path, usd=SMOKE_LAST))]
    edge = D("4.427683") + D(over) / 1_000_000
    k.platform.rows.append(pod_70b("p70", str(edge), T0 - 8 * HOUR))
    k.platform.rows.append(ended_row("p8", usd_micros("11"), T0 - 8 * HOUR))  # never counted
    confirm = {**CONFIRM, "cap_usd": 43.0, "p11_reaper_live": True, "fp8_smoke_passed": True}
    answer_manual(ctx, k.clock, "c0", confirm, at=5)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == status, res.notes
    assert res.numbers["plan"]["open_cap_usd"] == "36.9600"
    if over:
        assert any("the plan does not fit" in n for n in res.notes), res.notes
        assert not ctx.report.manual
    else:
        prompt = ctx.report.manual[-1]["prompt"]
        assert "2026-12-24: answer 43.00" in prompt


def test_the_70b_budget_before_a_step_uses_the_70b_track_cap(tmp_path: Path) -> None:
    start = M4Start(started_at=T0 - 9 * HOUR, fp8_smoke_runs=[SmokeRun("s", D(SMOKE_LAST))])
    ctx, _ = make_ctx(tmp_path, phase="70b", start=start)
    ctx.require_budget("wake", 810, creates=True)  # the reaper's tail, $23.10 <= 41.387683
    assert ctx.report.budget[-1]["open_cap_usd"] == "41.3877"
    with pytest.raises(SessionStop) as e:
        ctx.require_budget("long", 14_950, creates=True)  # 16,150 s: $41.4517
    assert e.value.reason == "budget" and "70b track's cap $43.0000" in e.value.detail


# ---------------------------------------------------------------------------- the smoke's two runs


def test_the_new_work_has_its_own_two_smoke_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The owner's answer of 2026-12-24, "3: the new work gets its own two FP8 smoke runs.":
    the count starts at 0 in the new work's start file. M4's m4-start.json, with its run of
    2026-12-14, is never read."""
    ctx, k = make_ctx(tmp_path, phase="70b", start=M4Start(started_at=T0 - 9 * HOUR))
    box_ready(tmp_path, ctx, k, "70b", monkeypatch)
    ctx.start = M4Start(started_at=T0 - 9 * HOUR)  # no start allowed yet
    (ctx.acceptance_dir / M4_START_FILE).write_text(
        json.dumps({"fp8_smoke_runs": [{"run_id": "m4-run", "usd": SMOKE_LAST}]})
    )
    doc, code = m4.before_smoke_check(ctx, ctx.args)
    assert code == 0, doc
    assert doc["fp8_smoke_runs_left"] == MAX_SMOKE_RUNS == 2 and doc["fp8_smoke_runs"] == []
    assert doc["cap_usd"] == "43.0000" and doc["held_out_usd"] == "2.5000"
    kept = M4Start.load(ctx.acceptance_dir / START_FILE)
    assert kept.fp8_smoke_starts == [SmokeStart(RELEASE, T0)]


def test_m4s_smoke_run_given_by_hand_is_refused(tmp_path: Path) -> None:
    """M4's run answered no start the new work's check allowed, so its record is refused
    (`M4Start.start_problems`), never read as the new work's smoke."""
    m4_run = m4.smoke_record_run(
        str(
            smoke_record(tmp_path, usd=SMOKE_LAST, started=dt.datetime(2026, 12, 14, tzinfo=dt.UTC))
        )
    )
    start = M4Start(started_at=T0, fp8_smoke_runs=[m4_run])
    assert any("before any start" in p for p in start.start_problems())


def test_a_smoke_run_starts_only_while_the_held_runs_fit() -> None:
    start = M4Start(started_at=T0 - 9 * HOUR)
    edge = usd_micros("40.50")  # 43.00 - 2 x 1.25
    for spent, ok in ((edge, True), (edge + 1, False)):
        rows = [replace(ended_row("p70", spent, T0 - 8 * HOUR), model_id=MODEL_70B)]
        room = m4.smoke_room_verdict(rows, start, T0, release=RELEASE)
        assert room.ok is ok, spent


# ---------------------------------------------------------------------------- the 70B's guard


def test_the_70b_serving_file_holds_the_owners_50_guard(tmp_path: Path) -> None:
    """The owner's answer of 2026-12-24, "2: yes, $50 in any month." (spec §9 item 39),
    copied from the 8B's. The wake after a passed C0 is admitted, in December too; a lost
    manager is bounded by the prepaid balance, not by the guard."""
    doc = yaml.safe_load((REPO / "deploy" / "serving.m4-70b.yaml").read_text())
    guard = TRACK_GUARD_USD["70b"]
    assert doc["spend"]["monthly_cap_usd"] == float(guard) == 50.0
    assert guard == TRACK_GUARD_USD["8b"]
    lease, listed, ceiling = _reserves(tmp_path, "70b")
    reserve = listed * lease / 3600
    assert reserve.quantize(D("0.0001")) == D("2.9267")
    # The guard counts the month, not a track: the 8B track's whole $11 may be in it.
    before_wake = M4_DECEMBER_COUNTED + TRACK_CAP_USD["8b"] + TRACK_CAP_USD["70b"] - D("36.96")
    assert before_wake == D("37.88")
    assert (before_wake + reserve).quantize(D("0.001")) == D("40.807")
    assert before_wake + ceiling * lease / 3600 == D("40.96") <= guard
    # The other order: an 8B wake at its own open cap's edge, after 70B pods. A fresh month
    # holds both; in December 2026 the manager refuses the create (no pod, no money) once
    # the 70B's pods of that month cost more than about $23.96.
    lease8, listed8, ceiling8 = _reserves(tmp_path, "8b")
    edge8 = TRACK_CAP_USD["8b"] - D("6.167334")
    fresh = TRACK_CAP_USD["70b"] + edge8 + ceiling8 * lease8 / 3600
    assert fresh.quantize(D("0.001")) == D("48.219") and fresh <= guard
    most_70b = guard - M4_DECEMBER_COUNTED - edge8 - listed8 * lease8 / 3600
    assert most_70b.quantize(D("0.001")) == D("23.964")
    tail = ceiling * D(REAPER_TAIL_S) / 3600
    assert tail == D("23.10")
    assert guard - reserve + tail > SERVING_BALANCE_MAX_USD  # the balance is the bound


# ---------------------------------------------------------------------------- a track with no cap


def test_a_track_with_no_cap_refuses_everywhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The refusal the 70B had until 2026-12-24 stays for any track with no cap: C0 before
    any read or write, the budget, the smoke check, `plan` and `run`."""
    monkeypatch.delitem(TRACK_CAP_USD, "70b")
    monkeypatch.delitem(TRACK_GUARD_USD, "70b")
    v = m4.plan_verdict("70b", m4.run_order("70b"), [], M4Start(), T0, lease_ttl_s=1200)
    assert not v.ok and v.cap_micros is None and v.to_json()["refused"] == TRACK_NOT_SET
    assert m4.check_guard(50.0, "70b") == [TRACK_NOT_SET]
    ctx, k = make_ctx(tmp_path, phase="70b", start=M4Start(started_at=T0))
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL" and any(TRACK_NOT_SET in n for n in res.notes)
    assert k.runner.calls == [] and not ctx.report.manual
    with pytest.raises(SessionStop) as e:
        ctx.require_budget("c13", 0)
    assert e.value.reason == "budget" and TRACK_NOT_SET in e.value.detail
    doc, code = m4.before_smoke_check(ctx, ctx.args)
    assert code == 3 and doc["refused"] == TRACK_NOT_SET
    assert not (ctx.acceptance_dir / START_FILE).exists()  # nothing written
    monkeypatch.setattr(m4, "box_ctx", lambda *a: pytest.fail("the box was opened"))
    for command in (["run", "--phase", "70b"], ["plan", "--phase", "70b"]):
        args = m4.parser().parse_args([*command, "--acceptance-dir", str(tmp_path)])
        args.selected = ()
        assert (m4._session(args, "70b", None) if command[0] == "run" else m4.cmd_plan(args)) == 3


def test_an_unknown_phase_has_no_cap_and_no_guard() -> None:
    assert m4_session.track_of("405b") == m4_session.UNKNOWN_TRACK
    assert m4_session.track_cap_micros("405b") is None
    assert m4_session.track_cap_text("405b") is None
    assert m4.check_guard(50.0, "405b") == [TRACK_NOT_SET]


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
