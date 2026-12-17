"""The probe's bare-arm trial (`loom-m4-acceptance probe --bare-trial`; the owner's yes of
2026-12-12T18:42Z to one trial pod, cap 2.50): its plan and money inside the probe's own
(the cap, the time box, M4's rule unchanged), its steps (every arm's preflight, paired
direct and bare repetitions, the pod-log copy), readings only and no item verdict. On
fakes: the probe's step fakes for the run, and C10's kit (`devstack_m4_c10_kit`) for the
two real steps.
"""

from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from devstack_m4_c10_kit import setup
from devstack_m4_driver_kit import T0, make_ctx

from loom_devstack import m4_acceptance as m4
from loom_devstack import m4_items_load as load
from loom_devstack import m4_probe as probe
from loom_devstack.m4_session import M4Start, SessionCtx, usd_micros

STARTED = T0 - dt.timedelta(days=5)


def test_the_trial_s_plan_is_its_own_steps_inside_the_probes_box_and_cap() -> None:
    p = m4.parser()
    assert p.parse_args(["probe"]).bare_trial is False
    args = p.parse_args(["probe", "--bare-trial"])
    plan = probe.plan_of(args)
    assert plan.bare_trial and not (plan.gateway_rep or plan.sweep or plan.sampler_ab)
    assert [s.name for s in plan.steps()] == ["wake", "paths_preflight", "bare_pairs", "pod_logs"]
    planned = {s.name: s.planned_s for s in plan.steps()}
    assert planned["paths_preflight"] == probe.PATHS_PREFLIGHT_S + probe.BARE_PREFLIGHT_S
    # Two pairs, D B | B D, each repetition planned as C10 plans it: 315 + 30 + 20 s.
    assert probe.BARE_TRIAL_ORDER == ("direct", "bare", "bare", "direct")
    assert probe.BARE_TRIAL_REP_S == 255 + 60 + 30 + 20
    assert planned["bare_pairs"] == 4 * 365
    assert plan.planned_s == 420 + 180 + 1460 + probe.POD_LOGS_PLANNED_S <= plan.time_box_s
    # The probe's money is unchanged: the owner's $2.50 and the 90 min box.
    assert plan.cap_micros == usd_micros("2.50") and plan.time_box_s == 5400
    record, problems = probe.money_check(plan, [], M4Start(STARTED), T0, 1200)
    assert problems == [] and record["probe_estimate_usd"] == "2.1267"
    assert record["m4_rule_estimate_usd"] == "2.9000"
    assert plan.to_json()["bare_trial"] is True
    assert plan.to_json()["bare_trial_order"] == list(probe.BARE_TRIAL_ORDER)
    no_logs = probe.plan_of(p.parse_args(["probe", "--bare-trial", "--skip-pod-logs"]))
    assert [s.name for s in no_logs.steps()] == ["wake", "paths_preflight", "bare_pairs"]
    # A cap above the owner's is refused for the trial as for the probe.
    with pytest.raises(SystemExit):
        p.parse_args(["probe", "--bare-trial", "--cap-usd", "2.51"])
    assert probe.ProbePlan().bare_trial is False  # the default probe is unchanged
    assert "bare_pairs" not in probe.STEPS and "bare_pairs" in probe.ProbeTable().steps


def test_the_trials_pairs_are_one_direct_and_one_bare() -> None:
    assert probe.pairs_of_trial(probe.BARE_TRIAL_ORDER) == [(0, 1), (2, 3)]
    with pytest.raises(ValueError, match="not one direct and one bare"):
        probe.pairs_of_trial(("direct", "direct"))


def test_the_trial_runs_its_steps_and_says_it_is_no_verdict(tmp_path: Path) -> None:
    start = M4Start(
        started_at=STARTED, balance_baseline_usd=Decimal("50"), balance_baseline_at=STARTED
    )
    ctx, k = make_ctx(tmp_path, phase=probe.PROBE_PHASE, start=start)
    ctx.time_box_s = probe.PROBE_TIME_BOX_S
    calls: list[str] = []

    def step(name: str) -> Any:
        def fn(c: SessionCtx, plan: Any, out: dict[str, Any], report: Any) -> None:
            calls.append(name)
            if name == "wake":
                k.platform.add_row("pod1", ready=True)
                c.note_first_create(c.rows())

        return fn

    plan = probe.ProbePlan(bare_trial=True, gateway_rep=False, sweep=False, sampler_ab=False)
    table = probe.ProbeTable(
        preflight=lambda c, p, r: calls.append("preflight"),
        setup=lambda c: None,
        finish=lambda c: None,
        steps={n: step(n) for n in (*probe.STEPS, *probe.TRIAL_STEPS)},
        cgroup_check=lambda c: {"outcome": "counter_found", "why": "fake"},
    )
    path = tmp_path / "acceptance" / "m4-probe-20261212T000000Z.json"
    report = probe.new_report(ctx, plan)
    reason = probe.run_probe(
        ctx, plan, table, report, save=lambda: probe.write_report(report, path)
    )
    assert reason == "end"
    assert calls == ["preflight", "wake", "paths_preflight", "bare_pairs", "pod_logs"]
    doc = json.loads(path.read_text())
    assert doc["bare_trial"] == probe.BARE_TRIAL_NOTE and doc["verdict_fields_withheld"] == []
    assert (
        "Never a C10 run" in doc["bare_trial"]
        and "never set or move any value" in doc["bare_trial"]
    )
    assert all(b["ok"] for b in doc["probe_budget"])


def test_the_trials_preflight_step_runs_every_arms_preflight(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, fake, box = setup(tmp_path, monkeypatch)
    out: dict[str, Any] = {}
    probe.step_paths_preflight(ctx, probe.ProbePlan(bare_trial=True, rep=0), out, {})
    assert set(out) == {"direct", "gateway", "bare"}
    assert out["bare"]["sha256"] == load.bare_sha256() and out["bare"]["python"] == "3.12.3"
    assert [c["mode"] for c in box.bare_calls] == ["c10-bare-preflight"]
    # The default probe's preflight is the two paths' only.
    ctx2, _, _, box2 = setup(tmp_path / "default", monkeypatch)
    out2: dict[str, Any] = {}
    probe.step_paths_preflight(ctx2, probe.ProbePlan(rep=0), out2, {})
    assert set(out2) == {"direct", "gateway"} and box2.bare_calls == []
    assert fake.calls == []


def test_the_trials_pairs_record_readings_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, fake, box = setup(tmp_path, monkeypatch)
    box.bare_profiles = [{}, {"session": "eof"}]
    out: dict[str, Any] = {}
    plan = probe.ProbePlan(bare_trial=True, rep=0)
    probe.step_bare_pairs(ctx, plan, out, {})
    assert out["note"] == probe.BARE_TRIAL_NOTE and out["order"] == list(probe.BARE_TRIAL_ORDER)
    assert [r["arm"] for r in out["reps"]] == list(probe.BARE_TRIAL_ORDER)
    assert fake.calls == [] and len(box.direct_calls) == 2
    assert [c["mode"] for c in box.bare_calls] == ["c10-bare", "c10-bare"]
    first_b, lost_b = out["reps"][1], out["reps"][2]
    assert first_b["faults"] == [] and first_b["client"]["sha256_matches"] is True
    assert first_b["client"]["python"] == "3.12.3" and first_b["window_clock"] == "pod"
    assert any("ended before its result (eof" in f for f in lost_b["faults"])
    pairs = out["pairs"]
    assert len(pairs) == 2
    assert pairs[0]["request_ids"]["same"] is True and pairs[0]["faults"] == []
    assert pairs[1]["request_ids"]["bare"] == 0 and pairs[1]["faults"]
    # The same repetition on both arms: the direct path's TTFT p95 less B's, information.
    beside = out["combined"]["beside"]["ttft_p95_ms"]
    # The trial judges no rule (a), so it has no D': `direct_a` and its difference are None
    # (an exact equality on the full dict, the keys `bare_beside_rules` always writes).
    assert beside == {
        "direct": 295.0, "bare": 290.0, "direct_minus_bare": 5.0,
        "direct_a": None, "direct_a_minus_bare": None,
    }  # fmt: skip
    # Every repetition's rows are kept for the records file, B's as path `bare`.
    paths = [r["path"] for r in ctx.shared["c10_requests"]]
    assert paths == ["direct", "bare", "direct"]  # the lost B printed no rows
    _, found = probe.withhold_verdicts(json.loads(json.dumps(out, default=str)))
    assert found == []
