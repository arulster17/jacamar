"""C10's shared windows in the driver (the owner's decision of 2026-12-24), on fakes
(`devstack_m4_c10_kit`: the shared client, `m4_c10_direct` mode `c10-shared`, answers from a
profile per path): one after each repetition's three windows, never less than 65 s after the
last gateway load request; what the client is given (each secret on its own path only); a
client that failed, printed no figure or started late fails C10 and buys no re-run; its
preflight; its stop; the two records entries; the report's facts. How rule (b) reads them:
`test_devstack_m4_c10_shared_rule.py`.
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from devstack_m4_c10_kit import (
    KEY,
    MOCK_CLOCK,
    RATE_8B,
    SHORT_SHARED,
    TOKEN,
    _data,
    run_c10,
    setup,
    stats_lines,
    write_set,
)
from test_devstack_m4_c10_shared_client import Fake, use_fakes

from loom_devstack import m4_c10_direct as client
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load
from loom_devstack import m4_requests as mr
from loom_devstack.acceptance import AcceptanceError, ItemResult
from loom_devstack.m4_session import SessionStop, Trickle
from loom_gateway.routing import UPSTREAM_KEEPALIVE_S


def sset_of(ctx: Any) -> mr.SharedSet:
    got = mr.load_shared_set(Path(ctx.args.requests_dir), "8b")
    assert got is not None
    return got


def rows_of(entry: dict[str, Any]) -> list[dict[str, Any]]:
    t = entry["table"]
    return [dict(zip(t["fields"], r, strict=True)) for r in t["rows"]]


def load_end(entry: dict[str, Any]) -> float:
    """When the last request of a records entry ended (s, the box's clock)."""
    return float(entry["t0_unix"]) + max(r["done_ms"] for r in rows_of(entry)) / 1000


def without_shared_set(monkeypatch: pytest.MonkeyPatch) -> None:
    """A phase with no entry in `SHARED_TARGETS` (no paid phase since 2026-12-24)."""
    monkeypatch.delitem(mr.SHARED_TARGETS, "8b")


# ---------------------------------------------------------------------------- when they run


def test_a_shared_window_follows_each_repetition_on_the_sets_traces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, fake, box = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    (attempt,) = res.numbers["attempts"]
    # The nine windows in their order, and one shared window after each three.
    arms = {"G": "gateway", "D": "direct", "B": "bare", "S": "shared"}
    plan = "G0 D0 B0 S3 B1 D1 G1 S4 B2 D2 G2 S5".split()
    assert attempt["order"] == [f"{arms[x[0]]} {x[1]}" for x in plan]
    assert [(s["index"], s["after_rep"], s["rep"], s["seed"]) for s in attempt["shared"]] == [
        (0, 0, 3, 1125582137), (1, 1, 4, 26932932), (2, 2, 5, 883457933),
    ]  # fmt: skip
    assert all(s["ran"] and s["pod"] == "pod1" for s in attempt["shared"])
    assert len(box.shared_calls) == 3 and len(fake.calls) == len(box.direct_calls) == 3


def test_no_shared_window_starts_within_65_s_of_gateway_load(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every shared window, and the re-run's first gateway repetition (which follows one),
    starts 65 s or more after the last gateway load request ended; each window's record
    holds the time measured. The trickle, one request a minute all through, does not count:
    the starts are the same with it."""
    starts: list[list[float]] = []
    for trickling in (False, True):
        ctx, k, _, box = setup(tmp_path / str(trickling), monkeypatch, {"saturated": 1}, {})
        if trickling:
            ctx.trickle = Trickle(lambda: None, k.clock)
            k.clock.on_sleep.append(lambda _t, tr=ctx.trickle: tr.tick())
        res = run_c10(ctx)
        assert res.status == "PASS", res.notes
        assert [a["verdict"] for a in res.numbers["attempts"]] == ["invalid", "pass"]
        gateway = [
            e for e in ctx.shared["c10_requests"] if e["path"] in ("gateway", "shared-gateway")
        ]
        assert [e["path"] for e in gateway] == ["gateway", "shared-gateway"] * 6
        shared = [s for a in res.numbers["attempts"] for s in a["shared"]]
        for before, after, record in zip(gateway[::2], gateway[1::2], shared, strict=True):
            idle = after["t0_unix"] - load_end(before)
            assert idle >= 65.0 - 1e-6
            assert record["gateway_idle_before_s"] == pytest.approx(idle, abs=1e-3)
        g0_again, last_shared = gateway[6], gateway[5]
        assert g0_again["attempt"] == 1 and g0_again["rep"] == 0
        assert g0_again["t0_unix"] - load_end(last_shared) >= 65.0 - 1e-6
        # The start lead is the direct path's: the client is started 20 s before its t0.
        assert load.DIRECT_START_LEAD_S == 20.0
        starts.append([c["data"]["start_at_unix"] for c in box.shared_calls])
        if trickling:
            assert ctx.trickle is not None and ctx.trickle.sent > 3
    assert starts[0] == starts[1]


def test_the_wait_is_the_gateways_idle_expiry_and_5_s_less_the_time_gone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert load.GATEWAY_IDLE_S == UPSTREAM_KEEPALIVE_S + 5 == 65.0
    ctx, k, _, _ = setup(tmp_path, monkeypatch)
    now = ctx.clock.now().timestamp()
    load.wait_gateway_idle(ctx, 20.0)  # no gateway load yet
    assert k.clock.t == 0
    ctx.shared["c10_gateway_load_end"] = now - 45.0  # its load would start 65 s after it
    load.wait_gateway_idle(ctx, 20.0)
    assert k.clock.t == 0
    ctx.shared["c10_gateway_load_end"] = now
    load.wait_gateway_idle(ctx, 20.0)
    assert k.clock.t == pytest.approx(45.0, abs=1e-3)
    assert k.clock.slept >= 45  # in slices: a stop is seen within one
    # A last request whose end the rows do not say: the client's own end, never earlier.
    for rows in ([[10.0], [None]], [[10.0], [float("nan")]], []):
        load.note_gateway_load_end(ctx, {"fields": ["done_ms"], "rows": rows}, now)
        assert ctx.shared["c10_gateway_load_end"] == ctx.clock.now().timestamp()
    load.note_gateway_load_end(ctx, {"fields": ["done_ms"], "rows": [[2500.0], [10.0]]}, now)
    assert ctx.shared["c10_gateway_load_end"] == now + 2.5


def test_a_phase_without_a_shared_set_keeps_its_nine_windows_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    without_shared_set(monkeypatch)
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    assert res.status == "NOT RUN", res.notes  # rule (b) has no window to read
    (attempt,) = res.numbers["attempts"]
    assert len(attempt["order"]) == 9 and not any("shared" in o for o in attempt["order"])
    assert attempt["shared"] == [] and attempt["shared_note"] == load.NO_SHARED_WINDOW
    assert res.numbers["shared_windows"] == {"run": False, "why": load.NO_SHARED_WINDOW}
    assert load.NO_SHARED_WINDOW in res.notes
    assert box.shared_calls == box.shared_preflight_calls == []
    assert "shared" not in res.numbers["preflight"]
    assert res.numbers["records_file"]["repetitions"] == 9


def test_the_rehearsal_runs_one_after_its_pair_on_the_first_trace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`rehearse --local`: the driver is on the host, where the gateway is a published port;
    the shared client is in the poolmgr container, where only the internal address is it."""
    ctx, _, fake, box = setup(
        tmp_path, monkeypatch, phase="rehearse", lab_root=str(tmp_path / "no")
    )
    ctx.args.local = True
    ctx.stack = SimpleNamespace(gateway="http://localhost:18080/v1")
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    (attempt,) = res.numbers["attempts"]
    assert attempt["order"] == ["gateway 2", "direct 2", "shared 3"]
    (s,) = attempt["shared"]
    assert (s["index"], s["after_rep"], s["rep"]) == (0, 2, 3) and s["ran"] is True
    assert s["mock_clock"] == {"shape_held": True, "clock": MOCK_CLOCK}
    assert s["observer"]["stats_missing"] == []
    assert attempt["shared_note"] == load.SHARED_NOT_GATED
    assert res.numbers["shared_windows"]["judged"] is False
    assert fake.calls[0]["base_url"] == "http://localhost:18080/v1"
    for call in (*box.shared_calls, *box.shared_preflight_calls):
        assert call["data"]["gateway"]["base_url"] == "http://gateway:8080/v1"
    # A mock engine that lost its shape in the window: the attempt is invalid, run again.
    ctx, _, _, box = setup(
        tmp_path / "b", monkeypatch, phase="rehearse", lab_root=str(tmp_path / "no")
    )
    box.mock.lose_on_reads = {3}
    res = run_c10(ctx)
    attempt, again = res.numbers["attempts"]
    assert attempt["shared"][0]["mock_clock"]["shape_held"] is False
    assert attempt["verdict"] == "invalid" and again["verdict"] == "pass"
    (why,) = attempt["invalid_reasons"]
    assert why.startswith("shared window 0: the mock engine's 8B C10 shape was not confirmed")
    assert attempt["forms"]["invalid_reasons"] == [why]
    assert attempt["forms"]["like_for_like"]["pairs"][1]["b_invalid"] == [why]


def test_the_rehearsals_memory_figures_cover_the_shared_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The box's lowest free memory and the `acceptance` container's peak, both in the shared
    window: the rehearsal's summary says them, not the pair's."""
    ctx, _, _, box = setup(tmp_path, monkeypatch, phase="rehearse", lab_root=str(tmp_path / "no"))
    # Two docker stats in each of the pair's repetitions, then the window's four; the observer
    # reads the free memory right after each, in the same thread. So the low is tied to the
    # window's second sample, not to the client's thread, which may run after all four.
    box.stats.extend([stats_lines()] * 4 + [stats_lines().replace("300MiB", "900MiB")])

    def meminfo() -> dict[str, int]:
        return {"MemAvailable": 900_000 if len(box.docker_calls) == 6 else 1_500_000}

    monkeypatch.setattr(load.DEPS, "meminfo", meminfo)
    res = run_c10(ctx)
    assert len(box.docker_calls) == 8
    (attempt,) = res.numbers["attempts"]
    assert [r["box_mem_available_min_kb"] for r in attempt["reps"]] == [1_500_000] * 2
    (s,) = attempt["shared"]
    assert s["observer"]["box_mem_available_min_kb"] == 900_000
    reh = res.numbers["rehearsal"]
    got = (reh["box_mem_available_min_kb"], reh["acceptance_peak_mem_bytes"])
    assert got == (900_000, 900 * 2**20)


# ---------------------------------------------------------------------------- what is sent


def test_the_client_gets_the_traces_sends_and_each_secret_on_its_own_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k, _, box = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    traces = sset_of(ctx).traces
    for call, trace in zip(box.shared_calls, traces, strict=True):
        assert call["args"][0] == "c10-shared" and client.RUN_ID.match(call["args"][1])
        d = call["data"]
        client.shared_blocks(d, client.SHARED_FIELDS)  # the client's own check of its data
        assert {k: v for k, v in d.items() if k not in ("gateway", "direct", "start_at_unix")} == {
            "duration_s": 18.0, "warmup_s": 2.0, "drain_timeout_s": 2.0,
            "request_timeout_s": 30.0, "gpus": 1, "pass_split_s": 10.0,
        }  # fmt: skip
        sends = mr.shared_sends(trace)
        for path in ("gateway", "direct"):
            block = d[path]
            assert block["arrivals"] == [s.arrival_s for s in sends[path]]
            assert [(r["request_id"], r["payload"]) for r in block["requests"]] == [
                (s.request.request_id, s.request.payload) for s in sends[path]
            ]
            assert block["model"] == ctx.model and block["max_inflight"] == 64
            assert block["rate_req_s"] == pytest.approx(RATE_8B)
        g, p = d["gateway"], d["direct"]
        assert g["base_url"] == load.GATEWAY_INTERNAL == mr.GATEWAY_BASE_URL
        assert g["api_key"] == KEY
        assert (p["url"], p["server_name"]) == ("https://198.51.100.7:40001", "pod1")
        assert p["token"] == TOKEN
        assert KEY not in json.dumps(p)
        assert TOKEN not in json.dumps(g) and p["cache_salt"] not in json.dumps(g)
    salts = [c["data"]["direct"]["cache_salt"] for c in box.shared_calls]
    salts += [c["data"]["cache_salt"] for c in box.direct_calls]
    assert len(set(salts)) == 6 and all(salts)  # a fresh one per window
    text = json.dumps(res.numbers, default=str)
    assert not [s for s in (KEY, TOKEN, *salts) if s in text]
    assert all(KEY not in a and TOKEN not in a for argv in k.runner.calls for a in argv)


# ---------------------------------------------------------------------------- the hard side


def _drop(path: str | None, field: str) -> Callable[[dict[str, Any]], Any]:
    return lambda out: (out if path is None else out[path]).pop(field)


def _put(path: str | None, field: str, value: Any) -> Callable[[dict[str, Any]], Any]:
    return lambda out: (out if path is None else out[path]).update({field: value})


HARD = [
    *[(_drop(None, f), f) for f in load.SHARED_WINDOW_REQUIRED],
    *[(_drop("gateway", f), f"gateway {f}") for f in load.SHARED_REQUIRED],
    *[(_drop("direct", f), f"direct {f}") for f in load.SHARED_REQUIRED],
    (_drop(None, "direct"), "direct summary"),
    (_put("direct", "requests", None), "direct requests"),
    (_put(None, "t0_unix", None), "t0_unix"),
]


@pytest.mark.parametrize(("change", "names"), HARD, ids=[n for _, n in HARD])
def test_a_shared_client_that_prints_no_figure_fails_c10(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: Any, names: str
) -> None:
    ctx, _, fake, box = setup(tmp_path, monkeypatch)
    box.shared_edit = change
    res = run_c10(ctx)
    assert res.status == "FAIL"
    assert any("shared-window client printed no" in n and names in n for n in res.notes), res.notes
    # At the first shared window: nothing after it, and no re-run.
    assert len(box.shared_calls) == len(fake.calls) == 1 and ctx.report.budget == []


def test_a_late_shared_client_fails_c10(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    box.shared_edit = _put(None, "start_late_s", load.GATEWAY_START_LATE_MAX_S)
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    assert [s["start_late_s"] for s in res.numbers["attempts"][0]["shared"]] == [0.5] * 3
    for late in (0.501, float("nan")):
        ctx, _, fake, box = setup(tmp_path / str(late), monkeypatch)
        box.shared_edit = _put(None, "start_late_s", late)
        res = run_c10(ctx)
        assert res.status == "FAIL" and "after its planned start" in res.notes[-1]
        assert len(fake.calls) == 1 and ctx.report.budget == []


@pytest.mark.parametrize("how", ["crash", "silent", "stopped"])
def test_a_shared_client_that_does_not_finish_fails_c10(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """A client that exits non-zero (or is killed), prints nothing, or was stopped. It is
    never an invalid attempt, which would be run again; a failed exec's client is stopped by
    its run id."""
    ctx, k, fake, box = setup(tmp_path, monkeypatch)
    ids: list[str] = []

    def bad(args: list[str], stdin: str) -> str:
        ids.append(args[1])
        if how == "crash":
            raise AcceptanceError("docker exec: exit 137: failed: MemoryError")
        return "\n" if how == "silent" else '{"stopped": true}\n'

    k.runner.scripts["c10-shared"] = bad
    res = run_c10(ctx)
    assert res.status == "FAIL"
    assert any("C10's shared-window client failed" in n for n in res.notes), res.notes
    assert len(ids) == 1 and len(fake.calls) == 1 and ctx.report.budget == []
    assert box.stops == (ids if how == "crash" else [])


def test_a_figure_the_client_could_not_measure_is_recorded_as_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """None where the client had no sample is what it measured, for the judge to read; it is
    not a client that failed."""
    ctx, _, _, box = setup(tmp_path, monkeypatch)

    def edit(out: dict[str, Any]) -> None:
        out["t0_gap_ms"] = None
        out["direct"].update(send_lag_p99_ms=None, loop_lag_ms=None, cached_prompt_fraction=None)

    box.shared_edit = edit
    res = run_c10(ctx)
    assert not any("shared-window client" in n for n in res.notes), res.notes
    # The judge reads each as a missing input: both attempts invalid, never a pass.
    assert [a["verdict"] for a in res.numbers["attempts"]] == ["invalid", "invalid"]
    s = res.numbers["attempts"][0]["shared"][0]
    assert s["t0_gap_ms"] is None
    assert s["direct"]["send_lag_p99_ms"] is None and s["direct"]["loop_lag_ms"] is None


@pytest.mark.parametrize(
    "cpu",
    [
        {"cpu_t": []},
        {"cpu_pct": [], "cpu_t": []},
        {"cpu_pct": [20.0], "cpu_t": [5.0]},  # not to the end of the window
    ],
    ids=["no times", "none", "short"],
)
def test_a_shared_client_whose_cpu_slices_do_not_cover_its_window_is_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cpu: dict[str, Any]
) -> None:
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    box.shared_edit = lambda out: out.update(cpu)
    res = run_c10(ctx)
    attempts = res.numbers["attempts"]
    assert [a["verdict"] for a in attempts] == ["invalid", "invalid"], res.notes
    for a in attempts:
        assert a["rules"]["b"] == "invalid"
        for s in a["shared"]:
            (why,) = s["generator"]["missing"]
            assert "missing generator CPU slices" in why
            assert f"shared window {s['index']}: {why}" in a["invalid_reasons"]


def test_a_signal_in_a_shared_window_stops_its_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, _, box = setup(tmp_path, monkeypatch)

    def hang(data: dict[str, Any]) -> None:
        ctx.stop_signal = "SIGTERM"
        ctx.stop_event.set()
        assert box.released.wait(10), "the shared client was never stopped"

    box.shared_hook = hang
    with pytest.raises(SessionStop, match="SIGTERM"):
        load.c10(ctx, ItemResult("c10", ""))
    assert box.stops == [box.shared_calls[0]["args"][1]]


# ---------------------------------------------------------------------------- the preflight


def test_the_shared_preflight_runs_once_before_any_load(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k, _, box = setup(tmp_path, monkeypatch, {"saturated": 1}, {})
    res = run_c10(ctx)
    assert res.status == "PASS" and len(res.numbers["attempts"]) == 2, res.notes
    (call,) = box.shared_preflight_calls
    names = [a[0] for a in k.runner.script_calls]
    assert names.index("c10-shared-preflight") < min(
        names.index(n) for n in ("c10-direct", "c10-shared")
    )
    d = call["data"]
    client.shared_blocks(d)
    texts = [
        d[p]["requests"][0]["payload"]["messages"][0]["content"] for p in ("gateway", "direct")
    ]
    assert [len(d[p]["requests"]) for p in ("gateway", "direct")] == [1, 1]
    assert texts[0] != texts[1] and all("m4canary" in t for t in texts)
    assert d["gateway"]["base_url"] == "http://gateway:8080/v1" and d["gateway"]["api_key"] == KEY
    assert d["direct"]["token"] == TOKEN and d["direct"]["cache_salt"]
    assert res.numbers["preflight"]["shared"]["shared"] is True


@pytest.mark.parametrize("how", ["gateway", "direct", "program", "no block"])
def test_a_failed_shared_preflight_fails_c10_before_any_load(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    ctx, k, fake, box = setup(tmp_path, monkeypatch)
    if how in ("gateway", "direct"):
        box.shared_preflight[how].update(ok=0, statuses=[502])
    elif how == "no block":
        del box.shared_preflight["direct"]
    else:
        k.runner.scripts["c10-shared-preflight"] = lambda args, stdin: "\n"
    res = run_c10(ctx)
    assert res.status == "FAIL"
    assert any("shared-window preflight failed" in n for n in res.notes), res.notes
    assert fake.calls == box.direct_calls == box.shared_calls == []
    assert not [c for c in box.bare_calls if c["mode"] == "c10-bare"]


def test_the_trial_pods_preflight_does_not_run_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`m4_probe` calls `c10_preflight`, as here: both paths, no shared form."""
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    rset = mr.load_set(Path(ctx.args.requests_dir), "8b")
    out = load.c10_preflight(ctx, load.plan_reps(rset, rehearsal=False)[0], KEY, bare=False)
    assert set(out) == {"direct", "gateway"} and box.shared_preflight_calls == []


# ---------------------------------------------------------------------------- the records file


def _records(ctx: Any, res: ItemResult) -> dict[str, Any]:
    raw = (ctx.acceptance_dir / res.numbers["records_file"]["file"]).read_bytes()
    doc: dict[str, Any] = json.loads(gzip.decompress(raw))
    return doc


def test_the_nine_entries_are_as_without_shared_windows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def entries(where: Path, status: str) -> tuple[str, dict[str, Any]]:
        ctx, _, _, _ = setup(where, monkeypatch)
        res = run_c10(ctx)
        assert res.status == status, res.notes
        doc = _records(ctx, res)
        nine = [e for e in doc["repetitions"] if e["path"] in ("gateway", "direct", "bare")]
        for e in nine:  # random, and the fake clock (the waits before the shared windows)
            assert e.pop("run_id") and e.pop("t0_unix")
        return json.dumps(nine), doc

    with_them, doc = entries(tmp_path / "a", "PASS")
    assert len(doc["repetitions"]) == 15
    without_shared_set(monkeypatch)
    alone, old = entries(tmp_path / "b", "NOT RUN")
    assert with_them == alone and len(old["repetitions"]) == 9
    assert doc["format"] == old["format"] == "loom-m4-c10-records/1"


def test_each_shared_window_has_two_entries_whose_rows_say_their_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    shared = [e for e in _records(ctx, res)["repetitions"] if e["path"].startswith("shared-")]
    assert [(e["path"], e["rep"], e["window"]) for e in shared] == [
        (p, 3 + i, i) for i in range(3) for p in ("shared-gateway", "shared-direct")
    ]
    traces = sset_of(ctx).traces
    for e in shared:
        assert set(e) == {
            "attempt", "path", "rep", "window", "run_id", "t0_unix", "t0_ms",
            "longest_chunk_gap_ms", "table",
        }  # fmt: skip
        assert e["run_id"] == box.shared_calls[e["window"]]["args"][1]
        assert e["t0_ms"] == (0.01 if e["path"] == "shared-gateway" else 0.08)
        assert e["table"]["fields"] == [*client.REQUEST_FIELDS, "pass"]
        path = e["path"].removeprefix("shared-")
        want = [
            (s.request.request_id, {"warmup": 0, "pass1": 1, "pass2": 2}[s.part])
            for s in mr.shared_sends(traces[e["window"]])[path]  # type: ignore[index]
        ]
        assert [(r["request_id"], r["pass"]) for r in rows_of(e)] == want
        assert {p for _, p in want} == {0, 1, 2}
    # A reader by run id gets a repetition's rows, never a shared window's.
    tables = load.tables_by_run(ctx)
    assert len(tables) == 9 and not {e["run_id"] for e in shared} & set(tables)


def test_a_rows_pass_is_read_from_the_row_not_the_plan() -> None:
    fields = ["request_id", "warmup", "scheduled_ms"]
    rows = [["w", True, 5.0], ["a", False, 9999.999], ["b", False, 10000.0], ["c", False, None],
            ["d", None, 1.0]]  # fmt: skip
    got = load.with_pass({"fields": fields, "rows": rows, "joined": 5}, 10.0)
    assert [r[-1] for r in got["rows"]] == [0, 1, 2, None, None]
    assert got["joined"] == 5 and rows[0] == ["w", True, 5.0]  # the client's table is kept
    assert {p: v["n"] for p, v in load.sent_parts(got).items()} == {
        "warmup": 1, "pass1": 1, "pass2": 1,
    }  # fmt: skip


# ---------------------------------------------------------------------------- the report


def test_the_report_holds_each_windows_facts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    box.shared_profiles = [{"gateway": {"ttft": 0.4, "fail": 5}, "direct": {"ttft": 0.2}}]
    res = run_c10(ctx)
    # 200 ms between the paths in the shared windows, and failed requests: rule (b) alone.
    assert res.status == "FAIL", res.notes
    (attempt,) = res.numbers["attempts"]
    assert attempt["rules"] == {**dict.fromkeys(["c", "r", "a", "c2"], "pass"), "b": "miss"}
    assert attempt["gates"]["b"]["value"] == pytest.approx(400.0)  # the shared windows'
    assert attempt["gates"]["b_separate_windows"]["gateway"] == pytest.approx(300.0)
    assert attempt["shared_note"] == load.SHARED_JUDGED
    assert any(load.SHARED_JUDGED in n for n in res.notes)
    assert res.numbers["shared_windows"] == {
        "run": True, "judged": True, "note": load.SHARED_JUDGED,
        "request_set_sha256": sset_of(ctx).info["sha256"], "assignment": "loom-m4-c10-shared/1",
        "traces": [3, 4, 5], "duration_s": 18.0, "warmup_s": 2.0, "pass_s": 8.0,
        "drain_timeout_s": 2.0, "rate_req_s": SHORT_SHARED.rate_req_s,
    }  # fmt: skip
    traces = sset_of(ctx).traces
    s = attempt["shared"][0]
    assert s["assignment"] == mr.ASSIGNMENT and s["path_list_sha256"] == traces[0].path_list_sha256
    assert (s["duration_s"], s["warmup_s"], s["pass_s"]) == (18.0, 2.0, 8.0)
    assert (s["t0_ms"], s["t0_gap_ms"]) == ({"gateway": 0.01, "direct": 0.08}, 0.07)
    start, end = (dt.datetime.fromisoformat(x) for x in s["window"])
    assert end - start == dt.timedelta(seconds=16)
    assert start.timestamp() == pytest.approx(s["t0_unix"] + 2.0)
    g, d = s["gateway"], s["direct"]
    assert g["ttft_p95_ms"] == pytest.approx(400.0) and d["ttft_p95_ms"] == pytest.approx(200.0)
    assert d["pass_ttft_p95_ms"] == pytest.approx([200.0, 200.0])
    assert d["not_ok_by_status"] == {} and d["salted"] is True
    n_failed = sum(g["not_ok_by_status"].values())
    assert n_failed > 0 and g["failed_by_status"] == {"error 502": n_failed}
    # `m4_c10_judge.gateway_5xx_rate` reads a path's record as it reads a repetition's.
    assert judge.gateway_5xx_rate([g]) == pytest.approx(g["error_rate"]) and g["error_rate"] > 0
    for path in (g, d):
        assert path["connections"]["requests_in_window"] == 5
        assert path["client_saturated_count"] == 0 and path["send_lag_p99_ms"] == 0.0
        assert path["loop_lag_ms"]["p99"] == 2.0 and path["cached_prompt_fraction"] == 0.0
    assert g["connections"]["upstream_new_in_window"] == 2
    assert g["connections"]["client"]["new_in_window"] == 2
    assert d["connections"]["new_in_window"] == 1
    # The gateway log's own timing, joined by request id, beside.
    assert g["out_of_pod"]["missing"] == 0 and g["out_of_pod"]["ms"]["p95"] == 5.0
    assert d["out_of_pod"]["ms"]["p95"] == 3.5
    assert g["upstream_timing"]["log"]["requests"] > 0
    assert s["generator"]["cpu_pct"] == [20.0] * 4 and s["generator"]["missing"] == []
    obs = s["observer"]
    assert obs["cpu"]["loom-gateway-1"]["max_pct"] == 20.0
    assert obs["engine"]["ttft"]["mean_ms"] == pytest.approx(250.0)
    assert obs["stats_missing"] == obs["product_events"] == obs["connections_not_counted"] == []
    # C8's lists hold the gateway and direct repetitions only.
    assert len(ctx.shared["c10_rtt"]) == len(ctx.shared["c10_direct_rtt"]) == 3
    assert len(ctx.shared["c10_gateway_rtt_raw"]) == 3
    assert {p: len(v) for p, v in ctx.shared["c10_oop_values"].items()} == {
        "gateway": 3, "direct": 3,
    }  # fmt: skip


def test_the_sends_show_a_request_missing_moved_or_sent_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Planned and sent agree, part by part, exactly when each path sent the requests the
    assignment gave it in that pass; pass 2 is pass 1 with the paths swapped."""
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    for s in res.numbers["attempts"][0]["shared"]:
        g, d = s["gateway"]["sends"], s["direct"]["sends"]
        assert g["planned"] == g["sent"] and d["planned"] == d["sent"]
        assert g["planned"]["pass1"] == d["planned"]["pass2"]
        assert g["planned"]["pass2"] == d["planned"]["pass1"]
        assert g["planned"]["pass1"]["n"] + g["planned"]["pass2"]["n"] == 5
        assert g["planned"]["warmup"]["n"] + d["planned"]["warmup"]["n"] == 3
    at = client.REQUEST_FIELDS.index
    edits: list[Callable[[list[list[Any]]], Any]] = [
        lambda rows: rows.pop(),
        lambda rows: rows.append(rows[-1]),
        lambda rows: rows[-1].__setitem__(at("scheduled_ms"), 2100.0),
        lambda rows: rows[-1].__setitem__(at("request_id"), "other"),
    ]
    for i, change in enumerate(edits):
        ctx, _, _, box = setup(tmp_path / str(i), monkeypatch)
        box.shared_edit = lambda out, f=change: f(out["direct"]["requests"]["rows"])
        res = run_c10(ctx)
        s = res.numbers["attempts"][0]["shared"][0]
        assert s["direct"]["sends"]["planned"] != s["direct"]["sends"]["sent"], i
        assert s["gateway"]["sends"]["planned"] == s["gateway"]["sends"]["sent"]


def test_the_observer_sees_the_gateway_in_a_shared_window_as_in_a_repetition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The gateway at its CPU limit, reloading its certificate, not answering its metrics
    page, or a missing stats sample, in the first shared window only: listed in that
    window's record, and read by the verdict (a miss; the missing sample, an invalid
    attempt)."""
    cool, hot = stats_lines(), stats_lines("99%")

    def first_window(name: str, change: Callable[[Any], Any]) -> dict[str, Any]:
        ctx, _, _, box = setup(tmp_path / name, monkeypatch)
        change(box)
        res = run_c10(ctx)
        verdict = res.numbers["attempts"][0]["verdict"]
        assert verdict == ("invalid" if name == "stats" else "miss"), (name, res.notes)
        first, *rest = res.numbers["attempts"][0]["shared"]
        assert all(r["observer"]["product_events"] == [] for r in rest), name
        assert all(r["observer"]["stats_missing"] == [] for r in rest), name
        obs: dict[str, Any] = first["observer"]
        return obs

    # Two docker stats in each of G0 and D0, then the window's four.
    obs = first_window("cpu", lambda b: b.stats.extend([cool] * 4 + [hot] * 4 + [cool]))
    assert ["gateway CPU-bound" in e for e in obs["product_events"]] == [True]
    # Scrapes: the preflight's 2, G0's 2, D0's 2, then the window's.
    expiry = [86400.0] * 7 + [200000.0]
    obs = first_window("tls", lambda b: setattr(b, "cert_expiry", expiry))
    assert ["client certificate changed" in e for e in obs["product_events"]] == [True]
    no_gateway = "\n".join(ln for ln in cool.splitlines() if "gateway" not in ln) + "\n"
    obs = first_window("stats", lambda b: b.stats.extend([cool] * 4 + [no_gateway, cool]))
    assert obs["product_events"] == [] and "has no gateway container" in obs["stats_missing"][0]

    def refuse(box: Any) -> None:
        real = load.DEPS.metrics

        def metrics(url: str) -> str:
            page = str(real(url))
            if box.scrapes in (7, 8):
                raise httpx.ConnectError("refused")
            return page

        monkeypatch.setattr(load.DEPS, "metrics", metrics)

    obs = first_window("page", refuse)
    assert ["did not answer its metrics page" in e for e in obs["product_events"]] == [True]


def test_a_window_with_no_ready_replica_does_not_run_and_says_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k, fake, box = setup(tmp_path, monkeypatch)

    def gone(data: dict[str, Any]) -> None:
        if len(fake.calls) == 2:  # the third gateway repetition; the last window follows it
            k.platform.pools[ctx.model]["replicas"] = []

    fake.hook = gone
    res = run_c10(ctx)
    last = res.numbers["attempts"][0]["shared"][2]
    assert last["ran"] is False and last["pod"] is None
    assert last["why"] == "no ready replica for the direct path"
    assert res.numbers["attempts"][0]["verdict"] == "miss"  # the pod missing: a product event
    assert len(box.shared_calls) == 2


def test_the_real_clients_output_is_what_the_driver_needs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The driver's data through `m4_c10_direct.run_shared` itself (stand-in connections, a
    window of 0.8 s), and its real output through the driver."""
    ctx, k, _, _ = setup(tmp_path, monkeypatch)
    short = mr.SharedTarget(
        SHORT_SHARED.reps, SHORT_SHARED.seeds, SHORT_SHARED.rate_req_s, warmup_s=0.2, pass_s=0.3
    )
    monkeypatch.setitem(mr.SHARED_TARGETS, "8b", short)
    write_set(Path(ctx.args.requests_dir), "8b")
    use_fakes(monkeypatch, Fake(), Fake())
    ids: list[str] = []

    def real(args: list[str], stdin: str) -> str:
        ids.append(args[1])
        data = _data(stdin)
        planned = data["start_at_unix"]  # the fake clock's; the client waits on the real one
        out = client.run_shared(
            args[1], {**data, "start_at_unix": time.time()}, pid_dir=str(tmp_path)
        )
        return json.dumps({**out, "t0_unix": planned}, default=str) + "\n"

    k.runner.scripts["c10-shared"] = real
    # The stand-ins answer without a cached share, so (b)'s windows are not valid (no second
    # attempt here: it would load for real again); the client printed all the driver needs.
    monkeypatch.setattr(load, "INVALID_RERUNS", 0)
    res = run_c10(ctx)
    assert not any("shared-window client" in n for n in res.notes), res.notes
    shared = res.numbers["attempts"][0]["shared"]
    assert [s["run_id"] for s in shared] == ids and len(ids) == 3
    for s in shared:
        for path in ("gateway", "direct"):
            assert s[path]["sends"]["planned"] == s[path]["sends"]["sent"]
            assert s["checks"]["V1"]["ok"] is True
            assert s[path]["counts"]["ok"] == 5 and s[path]["not_ok_by_status"] == {}
            assert all(v > 0 for v in s[path]["pass_ttft_p95_ms"])
        assert s["t0_gap_ms"] >= 0 and s["duration_s"] == pytest.approx(0.8)
