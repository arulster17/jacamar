"""The bare client's own load records (`m4_c10_bare.load_records`, M4 spec §9 item 44):
time-stamped loop-lag samples, the chunks' bursts, chunks per loop turn, the client's CPU.
What they hold, how big they are, where they go (C10's records file, never the report), and
that nothing depends on them. No figure here is compared with a wall-clock tolerance.
"""

from __future__ import annotations

import ast
import asyncio
import gzip
import inspect
import json
import random
import time
from array import array
from itertools import accumulate, pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import devstack_m4_c10_kit as kit
import pytest
from devstack_m4_c10_bare_stub import MODEL, Engine, Plan, request

from loom_devstack import m4_c10_bare as bare
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load

KEYS = {"window_s", "lag", "bursts", "chunks_per_turn", "cpu"}


def record(first: float, gaps: list[float]) -> bare.Record:
    r = bare.Record("r", 0.0)
    r.first_token_at_s, r.itl_s = first, gaps
    return r


def log_of(lag_at: list[float], turns: list[float]) -> bare.LoadLog:
    log = bare.LoadLog()
    log.t0 = 100.0
    log.lag_at, log.turns = array("d", lag_at), array("d", [100.0 + t for t in turns])
    return log


def test_what_the_records_hold() -> None:
    """Two streams, steps at 1.000, 1.030 and 1.060 s, the window from 1.0 to 1.05 s: the
    third step is outside. The first step's two chunks came in two turns, the second's in
    one."""
    streams = [record(1.0, [0.0301, 0.03]), record(1.0004, [0.0299, 0.03]),
               record(0.5, []), bare.Record("no token", 0.0)]  # fmt: skip
    log = log_of([1.01, 1.0204, 1.031], [0.4999, 0.9999, 1.0003, 1.02, 1.0299, 1.0599])
    got = bare.load_records(log, streams, [0.0, 0.0004, 0.0012], (1.0, 1.05))
    assert got == {
        "window_s": [1.0, 1.05],
        "lag": {"at_us": [1010000, 10400, 10600], "late_us": [0, 400, 1200]},
        "bursts": {"gap_us": 5000, "at_us": [1000000, 30100], "long_us": [400, 200],
                   "chunks": [2, 2]},
        "chunks_per_turn": {"turns": {"1": 2, "2": 1}, "max": 2},
        "cpu": [],
    }  # fmt: skip
    assert list(accumulate(got["lag"]["at_us"])) == [1010000, 1020400, 1031000]
    # No turns noted (a loop without a selector), no chunk, no sample: still whole.
    empty = bare.load_records(log_of([], []), [], [], (0.0, 1.0))
    assert empty["chunks_per_turn"] is None and empty["bursts"]["chunks"] == []
    assert empty["lag"] == {"at_us": [], "late_us": []}


def rep_data(port: int, **over: Any) -> dict[str, Any]:
    return {"engine_port": port, "model": MODEL, "requests": [request(i) for i in range(6)],
            "arrivals": [0.2 * i for i in range(6)], "duration_s": 1.5, "warmup_s": 0.1,
            "drain_timeout_s": 5.0, "request_timeout_s": 10.0, "max_inflight": 16,
            "rate_req_s": 20.0, "gpus": 1, "start_at_unix": time.time(), **over}  # fmt: skip


def test_a_repetition_records_its_load() -> None:
    """The samples are the ones behind the judged figure: as many, and the same p99."""
    with Engine(lambda b, i: Plan(first_s=0.02, gaps=[0.02] * 8)) as eng:
        out = bare.run_mode("c10-bare", rep_data(eng.port))
    got = out["client_load"]
    assert set(got) == KEYS
    late, lag = got["lag"]["late_us"], out["loop_lag_ms"]
    assert len(late) == len(got["lag"]["at_us"]) == lag["n"] > 0
    assert bare.percentile(late, 99) / 1000 == pytest.approx(lag["p99"], abs=0.0015)
    at = list(accumulate(got["lag"]["at_us"]))
    assert at == sorted(at) and at[0] >= 100_000 and at[-1] <= 1_500_000
    turns = got["chunks_per_turn"]
    in_turns = sum(int(n) * k for n, k in turns["turns"].items())
    assert in_turns == sum(got["bursts"]["chunks"]) > 0
    assert turns["max"] == max(int(n) for n in turns["turns"])
    a, b = got["cpu"]
    assert 0.099 <= a["at_s"] < b["at_s"] and a["cpu_s"] <= b["cpu_s"]
    json.dumps(got)


def test_the_window_s_last_cpu_mark_is_taken_when_the_load_ends_first() -> None:
    with Engine() as eng:
        out = bare.run_mode("c10-bare", rep_data(eng.port, duration_s=30.0, warmup_s=0.0))
    a, b = out["client_load"]["cpu"]
    assert a["at_s"] < b["at_s"] < 30.0


def test_the_cpu_wait_is_linux_s_schedstat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stat = tmp_path / "schedstat"
    monkeypatch.setattr(bare, "SCHEDSTAT", str(stat))
    got = bare.cpu_used()
    assert got["run_ns"] is None and got["wait_ns"] is None and got["cpu_s"] > 0
    stat.write_text("123 45 6\n")
    got = bare.cpu_used()
    assert (got["run_ns"], got["wait_ns"]) == (123, 45)


def test_a_loop_without_a_selector_notes_no_turns() -> None:
    log = bare.LoadLog()
    assert log.watch_turns(SimpleNamespace()) is False  # type: ignore[arg-type]
    assert len(log.turns) == 0


def test_a_fault_in_the_records_costs_no_repetition(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: Any) -> dict[str, Any]:
        raise RuntimeError("a prompt")

    monkeypatch.setattr(bare, "load_records", broken)
    with Engine() as eng:
        out = bare.run_mode("c10-bare", rep_data(eng.port))
    assert out["client_load"] == {"failed": "RuntimeError"}
    assert out["summary"]["counts"]["error"] == 0 and out["loop_lag_ms"]["n"] > 0


def test_the_size_of_a_70b_window() -> None:
    """A window of the 70B's shape (150 s, a step every 27 ms, 55 streams): at most 100 kB
    packed. The stored CI runs of 2026-12-25 gave 0.36 to 0.45 kB a second, so 54 to 67 kB;
    the driver reads at most 64 MB of a repetition's output (`BARE_STDOUT_MAX`)."""
    rnd = random.Random(1)
    window, step = 150.0, 0.027
    steps = int(window / step)
    streams = []
    for i in range(55):
        at = [n * step + i * 70e-6 + rnd.uniform(0, 5e-4) for n in range(steps)]
        streams.append(record(at[0], [b - a for a, b in pairwise(at)]))
    lags = [rnd.expovariate(1 / 7e-4) for _ in range(int(window / 0.0102))]
    lag_at = [0.0102 * (n + 1) + rnd.uniform(0, 1e-3) for n in range(len(lags))]
    turns = [n * 1e-3 for n in range(int(window / 1e-3))]
    got = bare.load_records(log_of(sorted(lag_at), turns), streams, lags, (0.0, window))
    assert len(got["bursts"]["chunks"]) == steps  # each step one burst, all 55 in it
    assert set(got["bursts"]["chunks"]) == {55}
    packed = gzip.compress(json.dumps(got, separators=(",", ":")).encode())
    assert len(packed) <= 100_000, len(packed)


def test_they_go_to_the_records_file_and_not_into_the_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through the driver: each B repetition's records entry holds them, no other entry has
    the field, the report does not hold them, and the verdict is the one without them (the
    kit's client prints none: a repetition without them has no fault)."""
    without, _, _, _ = kit.setup(tmp_path / "a", monkeypatch)
    plain = kit.run_c10(without)
    entries = without.shared["c10_requests"]
    assert plain.status == "PASS", plain.notes
    assert [e["client_load"] for e in entries if e["path"] == "bare"] == [None] * 3
    assert not any("client_load" in e for e in entries if e["path"] != "bare")

    real = kit.bare_output
    monkeypatch.setattr(
        kit, "bare_output", lambda *a: {**real(*a), "client_load": {"marker": "in-the-file"}}
    )
    ctx, _, _, _ = kit.setup(tmp_path / "b", monkeypatch)
    res = kit.run_c10(ctx)
    assert res.status == "PASS", res.notes
    kept = [e["client_load"] for e in ctx.shared["c10_requests"] if e["path"] == "bare"]
    assert kept == [{"marker": "in-the-file"}] * 3
    assert "in-the-file" not in json.dumps(res.numbers, default=str)
    (path,) = (tmp_path / "b").rglob("c10-*.json.gz")
    with gzip.open(path, "rt") as f:
        assert f.read().count("in-the-file") == 3


def test_no_rule_reads_them() -> None:
    """The name is in no string of the judge's code (its comments may name it)."""
    tree = ast.parse(inspect.getsource(judge))
    words = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)}
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert "client_load" not in words | names
    assert "client_load" not in load.BARE_REQUIRED


def test_the_lag_sampler_is_the_bench_s(monkeypatch: pytest.MonkeyPatch) -> None:
    """The judged samples are what they were: a tick's lateness against its due time, in the
    window only; the new list only adds when each was taken. The clock is scripted."""
    times = iter([10.0, 10.0125, 11.0, 11.0104, 12.0, 12.5])  # now, woke; now, woke; ...
    monkeypatch.setattr(time, "perf_counter", lambda: next(times))

    async def main() -> tuple[list[float], list[float]]:
        out: list[float] = []
        at = array("d")
        with pytest.raises(RuntimeError):  # the script's end
            await bare._loop_lag(10.0, (0.0, 2.0), out, at)
        return out, list(at)

    out, at = asyncio.run(main())
    assert out == pytest.approx([0.0025, 0.0004]) and at == pytest.approx([0.0125, 1.0104])
