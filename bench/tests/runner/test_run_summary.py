"""The summary after `bench run` uses the report's analysis, so trust never disagrees."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from report.factories import SLO, TTFT_SGLANG, make_runs, review_details
from rich.console import Console

from loom_bench import cli
from loom_bench.cost import CostAllocation
from loom_bench.experiment import load_experiment
from loom_bench.prices import load_prices
from loom_bench.provenance import GitInfo
from loom_bench.records import Market
from loom_bench.registry import REPO_ROOT
from loom_bench.report import analyze_runs, default_price_resolver
from loom_bench.store.db import session_scope, upgrade
from loom_bench.store.repo import (
    create_experiment,
    record_cold_start,
    record_eval_run,
    record_gate_decision,
    record_run,
    update_experiment_status,
)

SPEC = {"name": "qwen3-8b-chat", "slo": SLO.model_dump(mode="json")}


@dataclass(frozen=True)
class Store:
    url: str
    experiment_id: uuid.UUID


def new_db(path: Path) -> str:
    url = f"sqlite:///{path}"
    upgrade(url)
    return url


def store_runs(session, experiment_id, runs) -> dict[str, str]:
    hashes = {}
    for run in runs:
        hashes[run.cell_key] = run.config_hash
        record_run(
            session,
            experiment_id=experiment_id,
            config_hash=run.config_hash,
            provenance=run.provenance,
            status=run.status,
            summary=run.summary,
            cell_key=run.cell_key,
            workload=run.workload,
            load_mode=run.load_mode,
            load_value=run.load_value,
            repetition=run.repetition,
        )
    return hashes


@pytest.fixture(scope="module")
def populated(tmp_path_factory) -> Store:
    """One completed experiment: three Qwen3-8B configs on chat, evals, gates (sglang-bf16
    needs review, vllm-awq fails), a cold start."""
    url = new_db(tmp_path_factory.mktemp("db") / "loom.db")
    runs = [
        *make_runs("vllm-bf16"),
        *make_runs("sglang-bf16", engine="sglang", ttft=TTFT_SGLANG),
        *make_runs("vllm-awq", quantization="awq", ttft=TTFT_SGLANG, market=Market.SPOT),
    ]
    with session_scope(url) as s:
        exp = create_experiment(
            s,
            name="qwen3-8b-chat",
            spec=SPEC,
            git=GitInfo(sha="0123456789abcdef0123456789abcdef01234567", dirty=False),
            budget_micros=50_000_000,
            created_at=datetime(2026, 10, 1, tzinfo=UTC),
        )
        hashes = store_runs(s, exp.id, runs)
        record_cold_start(
            s,
            experiment_id=exp.id,
            kind="cold",
            stages={"image_pull": 61.0, "weights": 39.0},
            total_s=100.0,
            config_hash=hashes["vllm-bf16"],
        )
        for cell, score in (("vllm-bf16", 0.71), ("sglang-bf16", 0.70), ("vllm-awq", 0.60)):
            record_eval_run(
                s,
                experiment_id=exp.id,
                config_hash=hashes[cell],
                task="gsm8k",
                task_version="1",
                n=500,
                score=score,
                ci_low=score - 0.02,
                ci_high=score + 0.02,
                provenance={},
            )
        # Tool calling both ways on the baseline: plain (the headline) and strict.
        for task, version, score in (
            ("tool_calling_strict", "strict.1+data.1", 0.95),
            ("tool_calling", "1+data.1", 0.45),
        ):
            record_eval_run(
                s,
                experiment_id=exp.id,
                config_hash=hashes["vllm-bf16"],
                task=task,
                task_version=version,
                n=60,
                score=score,
                ci_low=None,
                ci_high=None,
                provenance={},
            )
        for cell, decision, details in (
            ("sglang-bf16", "review", review_details()),
            ("vllm-awq", "fail", {}),
        ):
            record_gate_decision(
                s,
                experiment_id=exp.id,
                baseline_config_hash=hashes["vllm-bf16"],
                candidate_config_hash=hashes[cell],
                decision=decision,
                details=details,
            )
        update_experiment_status(s, exp.id, "completed")
        exp_id = exp.id
    return Store(url=url, experiment_id=exp_id)


def _render(monkeypatch, results) -> str:
    recorded = Console(record=True, width=240)
    monkeypatch.setattr(cli, "console", recorded)
    cli.render_goodput(results)
    return recorded.export_text()


def test_run_summary_is_the_report_analysis(populated):
    exp = load_experiment(REPO_ROOT / "bench/experiments/mock-smoke.yaml").model_copy(
        update={"slo": SLO}
    )
    ctx = SimpleNamespace(db_url=populated.url, prices=load_prices())
    outcome = SimpleNamespace(experiment_id=populated.experiment_id, run_ids=["any"])
    results = cli._run_results(exp, ctx, outcome)  # type: ignore[arg-type]

    # `bench report` analyses through the same function
    with session_scope(populated.url) as s:
        report_results = cli._analyze_experiments(
            s, [populated.experiment_id], SLO, CostAllocation.all_output(), load_prices()
        )

    def verdicts(rs):
        return sorted((r.name, r.trusted, [w.message for w in r.warnings]) for r in rs)

    assert verdicts(results) == verdicts(report_results)
    # every stored run is analysed: 3 configs x 4 loads x 3 repetitions
    assert sum(len(r.run_ids) for r in results) == 36
    assert {r.quality.gate for r in results if r.quality} == {"baseline", "review", "fail"}


def test_summary_shows_trust_and_main_warning(monkeypatch):
    runs = [
        *make_runs("steady"),
        *make_runs("one-shot", reps=(1,), loads=(2.0, 4.0)),
    ]
    results = analyze_runs(
        runs,
        slo=SLO,
        allocation=CostAllocation.all_output(),
        price_resolver=default_price_resolver(load_prices()),
    )
    steady, one_shot = sorted(results, key=lambda r: r.name != "steady")
    assert steady.trusted and steady.main_warning is None
    assert not one_shot.trusted
    assert one_shot.main_warning.kind == "single_repetition"

    text = _render(monkeypatch, results)
    lines = {line.split("│")[1].strip(): line for line in text.splitlines() if "│" in line}
    assert "yes" in lines["steady"]
    assert "no" in lines["one-shot"]
    assert "single repetition" in lines["one-shot"]
    # goodput not bracketed: "≥" on the load, explained once in the caption
    assert "≥4 req/s" in lines["one-shot"]
    assert text.count("≥ before a goodput load") == 1
