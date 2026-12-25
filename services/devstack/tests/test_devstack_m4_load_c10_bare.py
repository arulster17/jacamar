"""C10's same-pod bare arm B in the driver (the owner's decision of 2026-12-12T18:42Z; the
package's C10 row of 2026-12-12, approved 2026-12-13), on fakes (`devstack_m4_c10_kit`:
B's SSH session from the poolmgr container is a fake that reads the launch lines and the
frame the driver sends): the order G0 D0 B0 | B1 D1 G1 | B2 D2 G2, B's requests and times
(the paired repetition's, with a fresh salt and the direct path's start lead), B's
preflight before any load and judged at the attempt's end, the stop by run id, a
lost session, what B records for its validity (the engine cgroup's throttling from the pod
sampler, the longest all-stream chunk gap) and beside the rules, the records file, the
rehearsal's "no bare arm", and how B's presence, absence and faults change the verdict
(`test_devstack_m4_c10_bare_rule.py` has the judge's own cases).
"""

from __future__ import annotations

import base64
import datetime as dt
import gzip
import itertools
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from devstack_m4_c10_kit import (
    KEY,
    NEWCONN_CONN,
    NEWCONN_HANDSHAKE_MS,
    TOKEN,
    parse_bare_stdin,
    run_c10,
    setup,
)

from loom_bench.stats import percentile
from loom_devstack import m4_c10_bare as bare_client
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load
from loom_devstack import m4_pod_checks as checks
from loom_devstack import m4_requests
from loom_devstack.acceptance import AcceptanceError, ItemResult
from loom_devstack.m4_session import SessionStop

SRC = Path(load.__file__).parent


def _rep_calls(box: Any) -> list[dict[str, Any]]:
    return [c for c in box.bare_calls if c["mode"] == "c10-bare"]


def test_the_order_puts_b_in_every_plan_and_never_two_gateway_reps_in_a_row() -> None:
    assert load.c10_order(True) == load.C10_ORDER == (
        ("gateway", "direct", "bare"), ("bare", "direct", "gateway"), ("bare", "direct", "gateway"),
    )  # fmt: skip
    assert load.c10_order(False) == load.C10_ORDER_TWO_PATHS
    for order in (load.C10_ORDER, load.C10_ORDER_TWO_PATHS):
        flat = [p for plan in order for p in plan]
        assert all(not (a == b == "gateway") for a, b in itertools.pairwise(flat))
    # Without B, the gateway and direct repetitions are in the order they were before it.
    assert tuple(tuple(p for p in plan if p != "bare") for plan in load.C10_ORDER) == (
        load.C10_ORDER_TWO_PATHS
    )


def test_b_runs_the_paired_requests_at_the_same_times_with_its_own_salt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k, _, box = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    reps = _rep_calls(box)
    assert len(reps) == 3 and len(box.direct_calls) == 3
    # The program sent is this release's file, byte for byte (its sha256 in the frame).
    sha = load.bare_sha256()
    assert all(c["sha256"] == sha for c in box.bare_calls)
    salts = {c["data"]["cache_salt"] for c in reps} | {
        c["data"]["cache_salt"] for c in box.direct_calls
    }
    assert len(salts) == 6  # every repetition its own
    for b in reps:
        d = next(
            c["data"] for c in box.direct_calls if c["data"]["requests"] == b["data"]["requests"]
        )
        assert b["data"]["arrivals"] == d["arrivals"]
        for key in ("duration_s", "warmup_s", "drain_timeout_s", "max_inflight", "model"):
            assert b["data"][key] == d[key]
        # Loopback only: no URL, no pod token, no key in B's data.
        assert not {"url", "server_name", "token", "api_key", "base_url"} & set(b["data"])
    # The direct path's start lead (20 s from the call, on the fake clock).
    starts = [c["data"]["start_at_unix"] for c in reps]
    assert load.BARE_START_LEAD_S == load.DIRECT_START_LEAD_S == 20.0
    assert all(s > ctx.clock.start.timestamp() for s in starts)
    # The SSH session's limits: past start lead + window + drain, the client's own
    # deadline and hard exit first, then the docker exec's.
    wire = reps[0]["wire"]
    assert wire["timeout_s"] == 20.0 + 12.0 + load.BARE_SSH_SLACK_S
    assert load.BARE_SSH_SLACK_S > bare_client.DEADLINE_SLACK_S + bare_client.HARD_KILL_GRACE_S
    assert wire["host"] == "198.51.100.7" and wire["port"] == 40022 and wire["pod_id"] == "pod1"
    # Nothing secret in an argv, nothing secret in B's stdin.
    assert all(KEY not in a and TOKEN not in a for argv in k.runner.calls for a in argv)
    for c in box.bare_calls:
        raw = base64.b64decode(c["wire"]["stdin_b64"])
        assert KEY.encode() not in raw and TOKEN.encode() not in raw
    # The pod sampler is never paused: no SSH call to the pod but B's own.
    assert not any(a and a[0] == "pod-ssh" for a in k.runner.script_calls)


def test_b_records_what_its_validity_needs_apart_from_the_verdicts_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k, _, box = setup(tmp_path, monkeypatch)
    box.bare_profiles = [{"throttle_rise": 0}, {"throttle_rise": 3}, {}]
    seen = {"n": 0}

    def engine(args: list[str], stdin: str) -> str:  # every window: 10 requests, 250 ms each
        seen["n"] += 1
        n = seen["n"]
        return (
            f'vllm:time_to_first_token_seconds_bucket{{le="0.5"}} {10 * n}\n'
            f'vllm:time_to_first_token_seconds_bucket{{le="+Inf"}} {10 * n}\n'
            f"vllm:time_to_first_token_seconds_count {10 * n}\n"
            f"vllm:time_to_first_token_seconds_sum {2.5 * n}\n"
        )

    k.runner.scripts["engine-metrics"] = engine
    res = run_c10(ctx)
    # The engine cgroup's nr_throttled (the pod sampler's lines) rose in B1's window: class
    # (2), so (a) and (c) are not measured where they would pass, C10 NOT RUN (never a
    # pass, never re-run).
    assert res.status == "NOT RUN", res.notes
    assert any("nr_throttled (the pod sampler's) rose by 3 in B's window" in x for x in res.notes)
    n = res.numbers
    assert len(n["attempts"]) == 1
    rules = n["attempts"][0]["rules"]
    assert rules["a"] == rules["c"] == judge.BARE_NOT_MEASURED
    assert n["bare_arm"]["run"] is True and n["bare_arm"]["client_sha256"] == load.bare_sha256()
    pre = n["preflight"]["bare"]
    assert pre["python"] == "3.12.3" and pre["sha256"] == load.bare_sha256()
    assert pre["statuses"] == [200] * 3 and pre["cache_salt"] == "accepted"
    assert pre["passed"] is True and pre["faults"] == {"client": [], "other": []}
    attempt = n["attempts"][0]
    # B's repetitions are kept apart from the gateway and direct records (`reps`).
    assert {r["path"] for r in attempt["reps"]} == {"gateway", "direct"}
    bare = attempt["bare"]
    assert bare["run"] is True and len(bare["reps"]) == 3 and bare["faults"] == []
    assert bare["repetitions_with_a_result"] == 3 and bare["pods"] == ["pod1"] * 3
    b0 = bare["reps"][0]
    assert b0["path"] == "bare" and b0["faults"] == [] and b0["run_id"].startswith("c10-")
    assert b0["ttft_p95_ms"] == pytest.approx(290.0) and b0["window_clock"] == "pod"
    assert b0["client"] == {
        "python": "3.12.3",
        "sha256": load.bare_sha256(),
        "sha256_matches": True,
    }
    assert b0["send_lag_p99_ms"] == 0.0 and b0["loop_lag_ms"]["p99"] == 2.0
    assert b0["cpu_pct"] and len(b0["cpu_pct"]) == len(b0["cpu_t"])
    assert "cpu" not in b0  # no docker stats for B: its load runs on the pod
    assert b0["engine"]["ttft"]["mean_ms"] == pytest.approx(250.0)
    assert (
        b0["cgroup"]["nr_throttled_rise"] == 0
        and bare["reps"][1]["cgroup"]["nr_throttled_rise"] == 3
    )
    # The throttling input is the engine cgroup's, from the pod sampler's lines; the
    # client's own cgroup read is kept beside it, information only.
    assert "pod sampler" in b0["cgroup"]["source"] and "engine cgroup" in b0["cgroup"]["source"]
    assert b0["client_cgroup"]["path"] == "/sys/fs/cgroup/cpu.stat"
    assert b0["longest_chunk_gap_ms"] == 40.0
    assert b0["measured_tokens"] == {"not_ok": 0, "short": 0}
    assert b0["guard_sampler"]["read"] is True and b0["guard_sampler"]["signs"]["total"] == 0
    # The guard's and sampler's read is of B's own window and its drain, on the pod's clock
    # (P3 (iii): from t0 + warm-up 2 s to t0 + duration 10 s + drain 2 s).
    w = box.bare_windows[0]["window"]
    t0 = next(r["t0_unix"] for r in ctx.shared["c10_requests"] if r["run_id"] == b0["run_id"])
    assert w == [t0 + 2.0, t0 + 12.0]
    assert b0["checked_window_from"] == "t0" and b0["guard_sampler"]["window_from"] == "t0"
    assert b0["window"] == [
        dt.datetime.fromtimestamp(t0 + 2.0, dt.UTC).isoformat(),
        dt.datetime.fromtimestamp(t0 + 10.0, dt.UTC).isoformat(),
    ]  # the measured window, as before (vLLM's TTFT mean, CPU and lags stay on it)
    pairs = {p["rep"]: p for p in bare["pairs"]}
    assert set(pairs) == {0, 1, 2}
    p0 = pairs[0]
    assert p0["request_ids"]["same"] is True and p0["request_ids"]["only_bare"] == []
    assert p0["engine_ttft_mean_ms"] == {"bare": 250.0, "direct": 250.0, "bare_minus_direct": 0.0}
    assert p0["cached_prompt_fraction"]["direct_minus_bare"] == 0.0
    assert p0["loop_lag_p99_ms"]["bare_minus_direct"] == 0.0
    assert pairs[1]["nr_throttled_rise"] == 3
    assert p0["longest_chunk_gap_ms"] == {"bare": 40.0, "direct": 40.0, "bare_minus_direct": 0.0}
    assert p0["same_load"]["readable"] is True and p0["same_load"]["differ"] == 0
    # Every gateway and direct repetition records its chunk gap too (information on G).
    assert all(r["longest_chunk_gap_ms"] == 40.0 for r in attempt["reps"])
    # Beside the rules: D - B and G - B of the combined figures, and each arm on the Lab row.
    beside = bare["beside_rules"]
    assert beside["gated"] is False
    # Beside (a)'s TTFT also D', the figure (a) compared, and D' - B (D stays as measured).
    d_a = attempt["gates"]["a"]["d_ttft_p95_ms"]["rule_a"]["mean"]
    assert beside["a"]["ttft_p95_ms"] == {
        "direct": 295.0, "bare": 290.0, "direct_minus_bare": 5.0,
        "direct_a": d_a, "direct_a_minus_bare": round(d_a - 290.0, 3),
    }  # fmt: skip
    assert d_a == attempt["gates"]["a"]["ttft_p95_ms"]["value"] and d_a <= 295.0
    assert beside["c"]["ttft_p95_ms"] == {
        "gateway": 300.0,
        "bare": 290.0,
        "gateway_minus_bare": 10.0,
    }
    assert beside["a"]["tpot_p95_ms"]["direct_minus_bare"] == 0.0
    lab = beside["lab"]
    assert set(lab) == {"bare", "direct", "gateway"}
    assert lab["bare"]["ttft_p95_ms"]["lab_hi"] == pytest.approx(360.854)
    assert lab["bare"]["ttft_p95_ms"]["minus_lab_mean"] == pytest.approx(290.0 - 338.9468, abs=0.01)
    assert bare["estimates"]["ttft_p95_ms"]["n"] == 3
    # B's windows are kept apart from C8's and C9's (6 and the 3 shared windows).
    assert len(ctx.shared["c10_windows"]) == 9 and len(ctx.shared["c10_bare_windows"]) == 3


def test_a_lost_session_is_b_s_test_client_fault_and_buys_the_one_re_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """B1's SSH session lost before its result: class (1), an invalid input, so the
    would-be pass is invalid and C10 runs its one re-run (here it passes)."""
    ctx, _, fake, box = setup(tmp_path, monkeypatch)
    box.bare_profiles = [{}, {"session": "eof"}, {}]
    res = run_c10(ctx)
    assert res.status == "PASS" and len(res.numbers["attempts"]) == 2, res.notes
    first = res.numbers["attempts"][0]
    assert first["verdict"] == "invalid" and first["rules"]["a"] == first["rules"]["c"] == (
        "invalid"
    )
    assert any("rep 1 (bare): the bare arm's SSH session ended" in r
               for r in first["invalid_reasons"])  # fmt: skip
    bare = first["bare"]
    lost = bare["reps"][1]
    assert any(
        f.startswith("the bare arm's SSH session ended before its result (eof")
        for f in lost["faults"]
    )
    assert any("no bare result: no result block" in f for f in lost["faults"])
    assert "ttft_p95_ms" not in lost and bare["repetitions_with_a_result"] == 2
    assert len(fake.calls) == 6  # the one re-run
    # The lost session's run is stopped by its id (nothing left draining into D1), and
    # no other run is.
    runs = [c["run_id"] for c in box.bare_calls if c["mode"] == "c10-bare"]
    assert box.bare_stops == [runs[1]]


STALL = {"total": 1, "guard_signs": 0, "guard_sign_kinds": [], "stall_seconds": [1.0],
         "compiler_seconds": 0, "files": 0, "files_not_listed": 0}  # fmt: skip


def _sign_in_read(k: Any, read_no: int) -> list[dict[str, Any]]:
    """The `bare-window` fake with a stall second in its `read_no`-th read (from 1); returns
    the list of every read's data."""
    real = k.runner.scripts["bare-window"]
    seen: list[dict[str, Any]] = []

    def bare_window(args: list[str], stdin: str) -> str:
        doc = json.loads(real(args, stdin))
        seen.append(doc)
        if len(seen) == read_no:
            doc["signs"] = dict(STALL)
        return json.dumps(doc) + "\n"

    k.runner.scripts["bare-window"] = bare_window
    return seen


def test_a_sign_in_a_lost_b_repetitions_window_is_a_miss_not_a_re_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P3 (i): B1's SSH session lost before its result, so no start time from B; its window
    is still read, from the driver's own planned start (on the pod's clock) to the later
    of the planned drain's end and the call's end, and a stall second there is a product
    event, judged before B's lost result: a miss, never the invalid attempt (and its
    re-run that could pass) that the lost result alone gives."""
    ctx, k, fake, box = setup(tmp_path, monkeypatch)
    box.bare_profiles = [{}, {"session": "eof"}, {}]
    reads = _sign_in_read(k, 2)
    res = run_c10(ctx)
    assert res.status == "FAIL" and res.numbers["verdict"] == "miss", res.notes
    (attempt,) = res.numbers["attempts"]
    assert attempt["verdict"] == "miss"
    assert any("rep 1 (bare): a stall or compile sign in B's window" in p
               for p in attempt["product"])  # fmt: skip
    lost = attempt["bare"]["reps"][1]
    assert lost["checked_window_from"] == "planned"
    assert lost["guard_sampler"]["read"] is True
    assert lost["guard_sampler"]["window_from"] == "planned"
    data = _rep_calls(box)[1]["data"]
    planned = data["start_at_unix"]
    w0, w1 = box.bare_windows[1]["window"]
    # The package's span: the driver's planned start (warm-up included) to the later of
    # the planned drain's end and the call's end (`bare_check_window`, pinned exactly in
    # test_the_no_t0_window_is_the_packages_span_and_the_read_bound_follows_the_plan).
    assert w0 == pytest.approx(planned, abs=1e-6)  # the driver's planned start
    assert w1 >= planned + data["duration_s"] + data["drain_timeout_s"] - 1e-6
    assert len(reads) == 3 and len(fake.calls) == 3  # no re-run


def test_a_sign_in_a_b_window_without_a_start_time_is_a_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P3 (i): B0 printed a result without `t0_unix` (a test-client fault on its own); its
    window is read over the driver's planned window, and a stall second there is a miss."""
    ctx, k, fake, _ = setup(tmp_path, monkeypatch)
    real = k.runner.scripts["pod-bare"]
    first = {"n": 0}

    def pod_bare(args: list[str], stdin: str) -> str:
        doc = json.loads(real(args, stdin))
        read = bare_client.read_output(doc["stdout"], args[1])
        if read["result"] is not None and "summary" in read["result"]:
            first["n"] += 1
            if first["n"] == 1:
                result = {**read["result"], "t0_unix": None}
                ready = doc["stdout"].splitlines()[0]
                doc["stdout"] = ready + "\n" + bare_client.pack_result(args[1], result)
        return json.dumps(doc) + "\n"

    k.runner.scripts["pod-bare"] = pod_bare
    _sign_in_read(k, 1)
    res = run_c10(ctx)
    assert res.status == "FAIL" and res.numbers["verdict"] == "miss", res.notes
    (attempt,) = res.numbers["attempts"]
    assert any("rep 0 (bare): a stall or compile sign in B's window" in p
               for p in attempt["product"])  # fmt: skip
    b0 = attempt["bare"]["reps"][0]
    assert b0["checked_window_from"] == "planned"
    assert any("printed no t0_unix" in f for f in b0["faults"])
    assert len(fake.calls) == 3


@pytest.mark.parametrize("t0", [float("nan"), float("inf"), float("-inf")])
def test_a_start_time_that_is_not_finite_is_no_start_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, t0: float
) -> None:
    """Review of 2026-12-12 (review-gate-r3): B0 printed a t0_unix that is a number but not
    finite. It counts as no start time: the planned span is read (`bare_check_window`'s
    "planned" branch), B's start is a class (1) fault ("printed no t0_unix"), no measured
    window is derived from it, and nothing raises. The attempt is invalid (the one
    re-run, which passes here), never a pass."""
    ctx, k, fake, box = setup(tmp_path, monkeypatch)
    real = k.runner.scripts["pod-bare"]
    first = {"n": 0}

    def pod_bare(args: list[str], stdin: str) -> str:
        doc = json.loads(real(args, stdin))
        read = bare_client.read_output(doc["stdout"], args[1])
        if read["result"] is not None and "summary" in read["result"]:
            first["n"] += 1
            if first["n"] == 1:
                result = {**read["result"], "t0_unix": t0}
                ready = doc["stdout"].splitlines()[0]
                doc["stdout"] = ready + "\n" + bare_client.pack_result(args[1], result)
        return json.dumps(doc) + "\n"

    k.runner.scripts["pod-bare"] = pod_bare
    res = run_c10(ctx)
    assert res.status == "PASS" and len(res.numbers["attempts"]) == 2, res.notes
    first_attempt = res.numbers["attempts"][0]
    assert first_attempt["verdict"] == "invalid"
    b0 = first_attempt["bare"]["reps"][0]
    assert b0["checked_window_from"] == "planned"
    assert b0["guard_sampler"]["read"] is True
    assert b0["guard_sampler"]["window_from"] == "planned"
    assert "the bare client printed no t0_unix: its start cannot be checked" in b0["faults"]
    assert b0["start"]["late_s"] is None and "window" not in b0
    assert any("rep 0 (bare)" in r and "printed no t0_unix" in r
               for r in first_attempt["invalid_reasons"])  # fmt: skip
    # The planned span: from the driver's planned start (on the pod's clock).
    data = _rep_calls(box)[0]["data"]
    w0, w1 = box.bare_windows[0]["window"]
    assert w0 == pytest.approx(data["start_at_unix"], abs=1e-6)
    assert w1 >= data["start_at_unix"] + data["duration_s"] + data["drain_timeout_s"] - 1e-6
    assert len(fake.calls) == 6  # the one re-run


def test_the_window_is_read_once_the_pods_clock_is_past_its_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The read waits until the pod's clock is `BARE_SIGN_LATENCY_S` (the guard's walk and
    look, D2) and then `BARE_WINDOW_READ_AFTER_S` past the window's end (the drain's), so
    a sign stamped up to the latency's end and the sampler's first line at or after it
    can exist: a missing end line or a late-stamped sign is then never a race. The read
    counts signs up to the window's end + `BARE_SIGN_LATENCY_S`."""
    ctx, k, _, box = setup(tmp_path, monkeypatch)
    box.bare_clock = {**box.bare_clock, "theta_lo": 4.996, "theta_hi": 5.004}
    real = k.runner.scripts["bare-window"]
    at: list[float] = []

    def bare_window(args: list[str], stdin: str) -> str:
        at.append(ctx.clock.now().timestamp() + 5.0)  # the pod's clock at the read
        return str(real(args, stdin))

    k.runner.scripts["bare-window"] = bare_window
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    assert judge.BARE_WINDOW_READ_AFTER_S == judge.BARE_SAMPLER_MAX_GAP_S == 2.0
    assert len(at) == 3
    assert judge.BARE_SIGN_LATENCY_S == 6.0
    for t, read in zip(at, box.bare_windows, strict=True):
        assert read["signs_until"] == read["window"][1] + judge.BARE_SIGN_LATENCY_S
        assert t >= read["signs_until"] + judge.BARE_WINDOW_READ_AFTER_S - 1e-6


def test_a_start_time_far_ahead_never_makes_the_driver_wait_for_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """B0 prints a t0 an hour ahead (a pod clock stepped forward, say): the read is made at
    the driver's own bound (the planned drain's end + `BARE_START_ALIGN_MAX_S`, or the
    call's end, + `BARE_WINDOW_READ_AFTER_S`), not an hour later; the window is still B's
    own as printed, and B's start is a class (1) alignment fault: never a pass."""
    ctx, k, _, box = setup(tmp_path, monkeypatch)
    real = k.runner.scripts["pod-bare"]
    seen = {"n": 0}

    def pod_bare(args: list[str], stdin: str) -> str:
        doc = json.loads(real(args, stdin))
        read = bare_client.read_output(doc["stdout"], args[1])
        if read["result"] is not None and "summary" in read["result"]:
            seen["n"] += 1
            if seen["n"] == 1:
                result = {**read["result"], "t0_unix": float(read["result"]["t0_unix"]) + 3600}
                ready = doc["stdout"].splitlines()[0]
                doc["stdout"] = ready + "\n" + bare_client.pack_result(args[1], result)
        return json.dumps(doc) + "\n"

    k.runner.scripts["pod-bare"] = pod_bare
    real_window = k.runner.scripts["bare-window"]
    at: list[float] = []

    def bare_window(args: list[str], stdin: str) -> str:
        at.append(ctx.clock.now().timestamp())  # the kit's pod clock is the box's +- 4 ms
        return str(real_window(args, stdin))

    k.runner.scripts["bare-window"] = bare_window
    res = run_c10(ctx)
    first = res.numbers["attempts"][0]
    assert first["verdict"] == "invalid", first["verdict"]
    assert any("rep 0 (bare)" in r and "from its planned start" in r
               for r in first["invalid_reasons"]), first["invalid_reasons"]  # fmt: skip
    data = _rep_calls(box)[0]["data"]
    planned_end = data["start_at_unix"] + data["duration_s"] + data["drain_timeout_s"]
    w1 = box.bare_windows[0]["window"][1]
    assert w1 > planned_end + 3000  # B's own window, as printed
    assert at[0] < planned_end + 120.0  # read at the driver's bound, not an hour later


def test_a_stop_during_the_window_reads_wait_is_seen_within_a_slice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The wait before B's window read goes through the session's checkpoint in slices of
    at most `BARE_WINDOW_WAIT_SLICE_S`: a stop set 3 s into a 100 s wait ends it within a
    slice, never after the whole wait."""
    ctx, _, _, _ = setup(tmp_path, monkeypatch)
    row = ctx.ready_pod()
    rp: Any = SimpleNamespace(rep=0)  # not read before the read itself
    t_start = ctx.clock.now().timestamp()

    def hook(t: float) -> None:
        if ctx.clock.now().timestamp() - t_start >= 3.0:
            ctx.stop_event.set()

    ctx.clock.on_sleep.append(hook)
    window = (t_start - 10.0, t_start + 98.0, "planned")
    with pytest.raises(SessionStop):
        load.bare_window_read(ctx, row, rp, "run-x", window, 0.0, t_start + 100.0)
    waited = ctx.clock.now().timestamp() - t_start
    assert 3.0 <= waited <= 3.0 + judge.BARE_WINDOW_WAIT_SLICE_S + 1e-6
    assert judge.BARE_WINDOW_WAIT_SLICE_S == 1.0


def test_the_no_t0_window_is_the_packages_span_and_the_read_bound_follows_the_plan() -> None:
    """`bare_check_window` with no t0: the package's span, from the planned start (warm-up
    included) to the later of the planned drain's end and the call's end (moved to the
    pod's clock); no other number (d44e523's union with 10 s and 120 s margins is gone);
    with a t0, B's own window. `bare_read_at`: 6 s (the guard's sign latency, D2) + 2 s
    past the window's end, the end capped with a t0 at the driver's plan (the planned
    drain's end + 0.5 s, or the call's end)."""
    rp: Any = SimpleNamespace(warmup_s=30.0, duration_s=255.0, drain_timeout_s=60.0,
                              planned_s=315.0)  # fmt: skip
    assert not hasattr(judge, "BARE_NO_T0_BEFORE_S") and not hasattr(judge, "BARE_NO_T0_AFTER_S")
    w = load.bare_check_window(rp, 1000.0, 0.0, 1200.0, None)
    assert w == (1000.0, 1000.0 + 255.0 + 60.0, "planned")  # 8B: the planned drain's end
    late_call = load.bare_check_window(rp, 1000.0, 0.0, 1400.0, None)
    assert late_call[1] == 1400.0  # the call's end, when later
    assert load.bare_check_window(rp, 1000.0, 5.0, 1400.0, None)[1] == 1405.0  # pod clock
    assert load.bare_check_window(rp, 1005.0, 5.0, 1200.0, None)[:2] == (1005.0, 1320.0)
    short_warmup: Any = SimpleNamespace(warmup_s=2.0, duration_s=10.0, drain_timeout_s=2.0,
                                        planned_s=12.0)  # fmt: skip
    assert load.bare_check_window(short_warmup, 1000.0, 0.0, 1000.0, None)[0] == 1000.0
    seventy: Any = SimpleNamespace(warmup_s=30.0, duration_s=180.0, drain_timeout_s=90.0,
                                   planned_s=270.0)  # fmt: skip
    assert load.bare_check_window(seventy, 1000.0, 0.0, 1100.0, None)[1] == 1270.0  # +270 s
    t0 = load.bare_check_window(rp, 1000.0, 0.0, 1200.0, 1000.2)
    assert t0 == (1030.2, 1000.2 + 315.0, "t0")
    assert load.bare_read_at(rp, 1000.0, 0.0, 1200.0, w) == w[1] + 6.0 + 2.0
    assert load.bare_read_at(rp, 1000.0, 0.0, 1200.0, t0) == t0[1] + 6.0 + 2.0  # in the cap
    far = load.bare_check_window(rp, 1000.0, 0.0, 1200.0, 4600.0)
    assert load.bare_read_at(rp, 1000.0, 0.0, 1200.0, far) == 1000.0 + 315.0 + 0.5 + 6.0 + 2.0
    assert load.bare_read_at(rp, 1000.0, 0.0, 1500.0, far) == 1500.0 + 6.0 + 2.0


def test_no_serving_pods_row_for_b_is_the_pod_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No `serving_pods` row for the ready replica when a B repetition starts: the pod
    missing, a product event (a miss), the stricter of the two readings; only a pod
    without an SSH endpoint is B's test client."""
    ctx, _, fake, _ = setup(tmp_path, monkeypatch)
    real = ctx.ready_pod

    def ready_pod() -> Any:
        if sys._getframe(1).f_code.co_name == "bare_rep":
            raise AcceptanceError("no serving_pods row for the ready replica pod1")
        return real()

    monkeypatch.setattr(ctx, "ready_pod", ready_pod)
    res = run_c10(ctx)
    assert res.status == "FAIL" and res.numbers["verdict"] == "miss", res.notes
    (attempt,) = res.numbers["attempts"]
    assert any("pod changed or missing" in p for p in attempt["product"])
    assert attempt["bare"]["reps"][0]["faults"] == [judge.BARE_NO_REPLICA]
    assert len(fake.calls) == 3


def test_no_serving_pods_row_at_b_s_preflight_is_the_pod_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No `serving_pods` row for the ready replica at B's preflight: the pod missing, a
    product event (a miss), as in a B repetition; never B's test client (an invalid
    attempt with a re-run). The B repetitions themselves find the pod."""
    ctx, _, fake, _ = setup(tmp_path, monkeypatch)
    real = ctx.ready_pod

    def ready_pod() -> Any:
        if sys._getframe(1).f_code.co_name == "bare_preflight":
            raise AcceptanceError("no serving_pods row for the ready replica pod1")
        return real()

    monkeypatch.setattr(ctx, "ready_pod", ready_pod)
    res = run_c10(ctx)
    assert res.status == "FAIL" and res.numbers["verdict"] == "miss", res.notes
    pre = res.numbers["preflight"]["bare"]
    assert pre["passed"] is False and pre["faults"]["client"] == []
    assert pre["faults"]["product"] == [
        f"B's preflight: {judge.BARE_NO_REPLICA} (the pod changed or missing)"
    ]
    (attempt,) = res.numbers["attempts"]
    assert any(p.startswith("B's preflight:") and "pod changed or missing" in p
               for p in attempt["product"])  # fmt: skip
    assert not any(r.startswith("B's preflight:") for r in attempt["invalid_reasons"])
    assert len(fake.calls) == 3  # no re-run


def test_the_records_file_keeps_each_b_windows_cut_down_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The guard's and the sampler's lines of each B window as the checks read them go to
    the records file (not the report), with the window they cover."""
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    box.bare_window["lines"] = {"G": ['{"kind":"summary","t":1.0}'],
                                "S": ['{"kind":"s","t":1.0}']}  # fmt: skip
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    for doc in res.numbers["attempts"][0]["bare"]["reps"]:
        assert "lines" not in doc["guard_sampler"]
    rec = res.numbers["records_file"]
    doc = json.loads(gzip.decompress((ctx.acceptance_dir / rec["file"]).read_bytes()))
    kept = doc["bare_window_lines"]
    assert len(kept) == 3 and [k["rep"] for k in kept] == [0, 1, 2]
    assert all(k["lines"] == box.bare_window["lines"] and k["clock"] == "pod" for k in kept)
    assert [k["window"] for k in kept] == [w["window"] for w in box.bare_windows]


def test_b_is_sent_its_start_in_the_pods_time_and_its_start_is_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pod's clock 8 s ahead of the box's: B's planned start goes to the pod 8 s later
    in number, so its load starts with the box's engine-page observer; the check passes."""
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    box.bare_clock = {**box.bare_clock, "theta_lo": 7.996, "theta_hi": 8.004}
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    (a,) = res.numbers["attempts"]
    assert box.bare_clock_reads == 3
    for doc in a["bare"]["reps"]:
        start = doc["start"]
        assert start["faults"] == [] and start["late_s"] == 0.0
        assert start["align_max_s"] == pytest.approx(0.004, abs=1e-6)
        assert start["planned_pod_unix"] - start["planned_box_unix"] == pytest.approx(8.0, abs=1e-3)
    frames = [c["data"]["start_at_unix"] for c in _rep_calls(box)]
    assert [round(f - d["start"]["planned_box_unix"], 3) for f, d in
            zip(frames, a["bare"]["reps"], strict=True)] == [8.0] * 3  # fmt: skip


@pytest.mark.parametrize(
    ("profiles", "clock", "fault"),
    [
        ([{"start_late_s": 0.6}, {}], None, "s from the window of its vLLM TTFT mean"),
        ([{}], {"measured": False}, "the pod's clock against the box's was not measured"),
        ([{"start_late_s": 0.45}, {}], {"theta_lo": -0.06, "theta_hi": 0.06}, "up to 0.510 s"),
    ],
)
def test_a_b_start_off_its_planned_start_is_b_s_test_client_fault(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    profiles: list[dict[str, Any]],
    clock: dict[str, Any] | None,
    fault: str,
) -> None:
    """B's start more than 0.5 s from the planned start its vLLM TTFT mean's window is
    anchored to (its lateness plus half the clock offset's bounds), or the offset not
    measured: class (1), the attempt invalid (here once: the re-run passes; with the
    clock never measured, both attempts are invalid: "not measured", a failure)."""
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    box.bare_profiles = profiles
    if clock is not None:
        box.bare_clock = {**box.bare_clock, **clock}
    res = run_c10(ctx)
    first = res.numbers["attempts"][0]
    assert first["verdict"] == "invalid", first["invalid_reasons"]
    assert any(fault in r for r in first["invalid_reasons"]), first["invalid_reasons"]
    if clock == {"measured": False}:
        assert res.status == "FAIL" and res.numbers["verdict"] == "not measured", res.notes
    else:
        assert res.status == "PASS" and len(res.numbers["attempts"]) == 2, res.notes


@pytest.mark.parametrize(
    ("change", "fault"),
    [
        ({"cgroup_cpu_stat": None}, "printed no cgroup_cpu_stat"),
        ({"longest_chunk_gap_ms": None}, "printed no longest_chunk_gap_ms"),
        ({"send_lag_p99_ms": None}, "no send-lag samples"),
        ({"client_saturated_count": 2}, "client_saturated_count 2 > 0"),
        ({"cpu_t": []}, "missing generator CPU slices"),
        ({"stopped": True, "why": "stdin closed"}, "the bare run was stopped (stdin closed)"),
    ],
)
def test_a_missing_or_bad_b_figure_is_a_fault_never_a_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: dict[str, Any], fault: str
) -> None:
    ctx, k, _, _ = setup(tmp_path, monkeypatch)
    real = k.runner.scripts["pod-bare"]

    def pod_bare(args: list[str], stdin: str) -> str:
        doc = json.loads(real(args, stdin))
        read = bare_client.read_output(doc["stdout"], args[1])
        if read["result"] is not None and "summary" in read["result"]:
            result = {**read["result"], **change}
            ready = doc["stdout"].splitlines()[0]
            doc["stdout"] = ready + "\n" + bare_client.pack_result(args[1], result)
        return json.dumps(doc) + "\n"

    k.runner.scripts["pod-bare"] = pod_bare
    res = run_c10(ctx)
    # B's test client in every repetition of both attempts: each attempt invalid, C10 "not
    # measured", a failure (never a pass, never a third attempt).
    assert res.status == "FAIL" and res.numbers["verdict"] == "not measured", res.notes
    assert [a["verdict"] for a in res.numbers["attempts"]] == ["invalid", "invalid"]
    faults = res.numbers["attempts"][0]["bare"]["faults"]
    assert any(fault in f for f in faults), faults


def test_a_client_that_is_not_this_releases_is_a_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every B run reports another program's sha256: B's preflight fails for a test-client
    cause (judged at the first attempt's end, never before the load), and every B
    repetition carries the same fault: both attempts invalid, C10 "not measured", a
    failure."""
    ctx, k, fake, _ = setup(tmp_path, monkeypatch)
    real = k.runner.scripts["pod-bare"]

    def pod_bare(args: list[str], stdin: str) -> str:
        doc = json.loads(real(args, stdin))
        doc["stdout"] = re.sub(r"[0-9a-f]{64}", "0" * 64, doc["stdout"], count=1)
        return json.dumps(doc) + "\n"

    k.runner.scripts["pod-bare"] = pod_bare
    res = run_c10(ctx)
    assert res.status == "FAIL" and res.numbers["verdict"] == "not measured", res.notes
    pre = res.numbers["preflight"]["bare"]
    assert pre["passed"] is False and pre["faults"]["other"] == []
    assert any("not this release's" in f for f in pre["faults"]["client"])
    first, second = res.numbers["attempts"]
    assert first["verdict"] == second["verdict"] == "invalid"
    # B's preflight's test-client causes count on the attempt that follows it only (the
    # package's item 28); the re-run is invalid on its own B repetitions' sha256 fault.
    assert any(r.startswith("B's preflight:") for r in first["invalid_reasons"])
    assert not any(r.startswith("B's preflight:") for r in second["invalid_reasons"])
    assert any("not this release's" in r for r in second["invalid_reasons"])
    assert len(fake.calls) == 6  # G ran in both attempts


# A failed B preflight by cause (the package of 2026-12-12): any cause but B's test client.
PREFLIGHT_OTHER = [
    ({"ok": 2, "statuses": [200, 502, 200]}, "B's preflight: HTTP [200, 502, 200]"),
    ({"first_token_read": 2}, "read a first token on 2 of 3"),
    ({"cache_salt": "refused", "ok": 0, "statuses": [400] * 3}, "cache_salt refused"),
    ({"cache_salt": "unknown"}, "cache_salt unknown, not accepted"),
    ({"cached_read": 0}, "cached prompt tokens on 0 of 3"),
]


@pytest.mark.parametrize(("change", "reason"), PREFLIGHT_OTHER)
def test_a_b_preflight_failed_for_another_cause_makes_a_and_c_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: dict[str, Any], reason: str
) -> None:
    """Judged with B's validity at the attempt's end: (a) and (c) not measured, C10 NOT
    RUN (never a pass, never re-run); the attempt still ran G, D and B; the preflight ran
    once."""
    ctx, _, fake, box = setup(tmp_path, monkeypatch)
    box.bare_preflight.update(change)
    res = run_c10(ctx)
    assert res.status == "NOT RUN", res.notes
    (a,) = res.numbers["attempts"]
    assert a["verdict"] == judge.NOT_RUN
    assert a["rules"]["a"] == a["rules"]["c"] == judge.BARE_NOT_MEASURED
    assert any(reason in w for w in a["gates"]["bare"]["not_measured"]), a["gates"]["bare"]
    assert len(fake.calls) == 3 and len(box.direct_calls) == 3 and len(_rep_calls(box)) == 3
    assert [c["mode"] for c in box.bare_calls].count("c10-bare-preflight") == 1


@pytest.mark.parametrize(("change", "reason"), [PREFLIGHT_OTHER[0], PREFLIGHT_OTHER[2]])
def test_a_b_preflight_failed_for_another_cause_is_carried_into_the_re_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: dict[str, Any], reason: str
) -> None:
    """The first attempt invalid for another reason (B1's session lost): its re-run is
    judged with the preflight's other cause too, so it is NOT RUN, never a pass on a B
    whose preflight failed (review of 2026-12-12); the preflight still ran once."""
    ctx, _, fake, box = setup(tmp_path, monkeypatch)
    box.bare_preflight.update(change)
    box.bare_profiles = [{}, {"session": "eof"}, {}]
    res = run_c10(ctx)
    assert res.status == "NOT RUN", res.notes
    first, second = res.numbers["attempts"]
    assert first["verdict"] == "invalid" and second["verdict"] == judge.NOT_RUN
    for a in (first, second):
        assert any(reason in w for w in a["gates"]["bare"]["not_measured"]), a["gates"]["bare"]
    assert second["rules"]["a"] == second["rules"]["c"] == judge.BARE_NOT_MEASURED
    assert len(fake.calls) == 6
    assert [c["mode"] for c in box.bare_calls].count("c10-bare-preflight") == 1


@pytest.mark.parametrize(("change", "reason"), PREFLIGHT_OTHER[:1])
def test_a_miss_stands_whatever_b_s_preflight_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: dict[str, Any], reason: str
) -> None:
    for name, pre in (("other", change), ("client", {"python": None})):
        ctx, _, _, box = setup(tmp_path / name, monkeypatch, {"ttft": 0.5})
        box.bare_preflight.update(pre)
        res = run_c10(ctx)
        assert res.status == "FAIL" and res.numbers["verdict"] == "miss", (name, res.notes)


def test_a_b_preflight_failed_for_a_test_client_cause_makes_the_first_attempt_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The python version not recorded: a test-client cause, so the attempt that follows
    the preflight is invalid (it still ran G, D and B) and C10 runs its one re-run, judged
    on its own B repetitions (the package's item 28, approved 2026-12-13)."""
    ctx, _, fake, box = setup(tmp_path, monkeypatch)
    box.bare_preflight.update({"python": None})
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    assert [a["verdict"] for a in res.numbers["attempts"]] == ["invalid", "pass"]
    first, second = res.numbers["attempts"]
    assert first["rules"]["a"] == first["rules"]["c"] == "invalid"
    assert any("python version or the client's sha256" in r for r in first["invalid_reasons"])
    assert not any(r.startswith("B's preflight:") for r in second["invalid_reasons"])
    assert len(fake.calls) == 6 and len(_rep_calls(box)) == 6
    assert [c["mode"] for c in box.bare_calls].count("c10-bare-preflight") == 1


def test_no_record_of_b_s_preflight_is_a_test_client_cause_then_another_cause(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No record of B's preflight: on the first attempt a test-client cause (invalid), on a
    later attempt another cause ((a) and (c) not measured): never a pass (item 28)."""
    ctx, _, _, _ = setup(tmp_path, monkeypatch)
    ctx.shared.pop("c10_bare_preflight", None)
    for attempt_no, cause in ((0, "client"), (1, "other")):
        ctx.shared["c10_attempt_no"] = attempt_no
        arm = load.bare_inputs(ctx, [], {"reps": []}, {}, [])
        assert arm.preflight is not None
        assert arm.preflight[cause] == ["B's preflight: no record of it"], attempt_no
        other = "other" if cause == "client" else "client"
        assert arm.preflight[other] == [], attempt_no


def test_a_lost_preflight_session_stops_its_run_by_id_and_is_b_s_test_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every B session lost before its result: the preflight's run is stopped by its id
    (nothing left on the pod) and its fault is B's test client; every B repetition is lost
    too, so both attempts are invalid: C10 "not measured", a failure."""
    ctx, k, fake, box = setup(tmp_path, monkeypatch)

    def lost(args: list[str], stdin: str) -> str:
        rid = args[1]
        mode, _, _, _ = parse_bare_stdin(base64.b64decode(json.loads(json.loads(
            stdin.split("loads(", 1)[1].split(")\n", 1)[0]))["stdin_b64"]))  # fmt: skip
        box.bare_calls.append({"mode": mode, "run_id": rid})
        out = f"{bare_client.READY} {rid} 3.12.3 {load.bare_sha256()}\n"
        return json.dumps({"rc": 255, "ended": "eof", "stdout": out, "cut": False,
                           "stderr_tail": "Connection closed"}) + "\n"  # fmt: skip

    k.runner.scripts["pod-bare"] = lost
    res = run_c10(ctx)
    assert res.status == "FAIL" and res.numbers["verdict"] == "not measured", res.notes
    pre = res.numbers["preflight"]["bare"]
    assert any("ended before its result (eof" in f for f in pre["faults"]["client"])
    assert box.bare_calls[0]["mode"] == "c10-bare-preflight"
    assert box.bare_stops[0] == box.bare_calls[0]["run_id"]
    assert len(fake.calls) == 6  # G ran in both attempts


def test_a_signal_during_b_stops_its_run_by_id_and_the_stop_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A signal during a bare repetition: the driver runs the stop by run id (the SSH
    session in the poolmgr container ends, the stop program runs on the pod), waits for
    the session, and the stop goes on."""
    ctx, _, fake, box = setup(tmp_path, monkeypatch)

    def hang(data: dict[str, Any]) -> None:
        ctx.stop_signal = "SIGTERM"
        ctx.stop_event.set()
        assert box.released.wait(10), "the bare stop never ran"

    box.bare_hook = hang
    with pytest.raises(SessionStop, match="SIGTERM"):
        load.c10(ctx, ItemResult("c10", ""))
    (run,) = _rep_calls(box)
    assert box.bare_stops == [run["run_id"]] and run["run_id"].startswith("c10-")
    assert len(fake.calls) == 1 and len(box.direct_calls) == 1  # G0 and D0 ran before B0
    stop = ctx.shared["c10_bare_stops"][0]
    assert stop["run_id"] == run["run_id"] and stop["local"]["signalled"] == 1


def test_the_stop_sends_the_stop_program_and_no_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k, _, box = setup(tmp_path, monkeypatch)
    doc = load.stop_bare(ctx, "c10-0123456789abcdef", ctx.ready_pod())
    assert doc is not None and box.bare_stops == ["c10-0123456789abcdef"]
    argv = next(a for a in k.runner.script_calls if a[0] == "pod-bare-stop")
    assert argv == ["pod-bare-stop", "c10-0123456789abcdef"]
    stdin = next(s for s, c in zip(k.runner.stdins, k.runner.calls, strict=True)
                 if c[6:7] == ["pod-bare-stop"])  # fmt: skip
    assert stdin is not None
    data = json.loads(json.loads(stdin.split("loads(", 1)[1].split(")\n", 1)[0]))
    mode, rid, src, frame = parse_bare_stdin(base64.b64decode(data["stdin_b64"]))
    assert (mode, rid, frame) == ("c10-bare-stop", "c10-0123456789abcdef", {})
    assert src == bare_client.source_bytes()


def test_b_s_presence_absence_and_faults_change_the_verdict_only_as_the_package_says(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole item, on the same gateway and direct data, with B, with B lost in every
    repetition, and with no bare arm at all: a pass needs B; B lost (class (1)) makes a
    would-be pass invalid (the one re-run, then "not measured", a failure); no bare arm
    makes it NOT RUN; a miss stays a miss whatever B does (no bare-arm reason turns a
    miss into anything else)."""

    def view(**kw: Any) -> tuple[str, Any, list[str]]:
        sub = tmp_path / kw.pop("name")
        bare_on = kw.pop("bare_on", True)
        ctx, _, _, box = setup(sub, monkeypatch, *kw.pop("profiles", ()))
        box.shared_profiles = kw.pop("shared", [{}])
        box.bare_profiles = kw.pop("bare", [{}])
        if not bare_on:
            monkeypatch.setattr(load, "bare_arm", lambda ctx: False)
        res = run_c10(ctx)
        monkeypatch.setattr(load, "bare_arm", lambda ctx: not ctx.rehearsal)
        return (
            res.status,
            res.numbers.get("verdict"),
            [a["verdict"] for a in res.numbers.get("attempts") or []],
        )

    lost = [{"session": "eof"}]
    assert view(name="pass-b") == ("PASS", "pass", ["pass"])
    assert view(name="pass-lost", bare=lost) == (
        "FAIL", "not measured", ["invalid", "invalid"],
    )  # fmt: skip
    assert view(name="pass-none", bare_on=False) == ("NOT RUN", judge.NOT_RUN, [judge.NOT_RUN])
    miss = ({"ttft": 0.5},)
    slow = [{"gateway": {"ttft": 0.5}}]  # rule (b)'s miss, from the shared windows
    for name, kw in (("b", {}), ("lost", {"bare": lost}), ("none", {"bare_on": False})):
        got = view(name=f"miss-{name}", profiles=miss, shared=slow, **kw)
        assert got == ("FAIL", "miss", ["miss"]), name
    invalid = ({"saturated": 1}, {}, {}, {})
    assert view(name="inv-b", profiles=invalid) == ("PASS", "pass", ["invalid", "pass"])
    assert view(name="inv-lost", profiles=invalid, bare=lost) == (
        "FAIL", "not measured", ["invalid", "invalid"],
    )  # fmt: skip
    assert view(name="inv-none", profiles=invalid, bare_on=False) == (
        "NOT RUN", judge.NOT_RUN, ["invalid", judge.NOT_RUN],
    )  # fmt: skip


def test_an_invalid_attempts_re_run_budget_holds_b(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, _, box = setup(tmp_path, monkeypatch, {"saturated": 1}, {}, {}, {})
    asked: list[tuple[str, float]] = []
    real = ctx.require_budget

    def spy(label: str, planned_s: float, **kw: Any) -> None:
        asked.append((label, planned_s))
        real(label, planned_s, **kw)

    monkeypatch.setattr(ctx, "require_budget", spy)
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    plans = load.plan_reps(m4_requests.load_set(Path(ctx.args.requests_dir), "8b"), rehearsal=False)
    # The step's whole length: the attempt plus the preflights' 30 s (the package's re-run
    # row), though the preflights run once: no money check below that row.
    assert load.C10_PREFLIGHTS_S == 30.0
    sset = m4_requests.load_shared_set(Path(ctx.args.requests_dir), "8b")
    shared = load.shared_plans(sset, rehearsal=False)
    planned = load.attempt_planned_s(plans, bare=True, shared=shared) + load.C10_PREFLIGHTS_S
    assert asked == [("c10 re-run", planned)]
    # The shared windows too: each its lead, the planned wait, the window, the drain and 30 s.
    assert planned == 3 * (3 * (10 + 2 + 30) + 2 * 20) + 30 + 3 * (20 + 60 + (2 + 8 + 8) + 2 + 30)
    assert len(_rep_calls(box)) == 6  # B ran in both attempts


def test_the_rehearsal_has_no_bare_arm_and_tries_no_ssh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k, _, box = setup(tmp_path, monkeypatch, phase="rehearse", lab_root=str(tmp_path / "no"))
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    assert box.bare_calls == [] and box.bare_windows == [] and box.bare_stops == []
    assert not any(
        a and a[0].startswith(("pod-bare", "bare-window")) for a in k.runner.script_calls
    )
    assert res.numbers["bare_arm"] == {"run": False, "why": load.NO_BARE_ARM}
    assert "bare" not in res.numbers["preflight"]
    attempt = res.numbers["attempts"][0]
    assert attempt["bare"] == {"run": False, "why": load.NO_BARE_ARM}
    assert "bare" not in " ".join(attempt["order"])
    assert any("no bare arm" in n and "no SSH was tried" in n for n in res.notes)
    rec = res.numbers["records_file"]
    doc = json.loads(gzip.decompress((ctx.acceptance_dir / rec["file"]).read_bytes()))
    assert doc["bare_arm"] == load.NO_BARE_ARM
    assert {r["path"] for r in doc["repetitions"]} == {
        "gateway", "direct", "shared-gateway", "shared-direct",
    }  # fmt: skip


def test_a_paid_c10_s_records_say_the_arm_ran(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, _, _ = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    doc = json.loads(
        gzip.decompress((ctx.acceptance_dir / res.numbers["records_file"]["file"]).read_bytes())
    )
    assert doc["bare_arm"] == "on"
    bare = [r for r in doc["repetitions"] if r["path"] == "bare"]
    assert [r["rep"] for r in bare] == [0, 1, 2] and all(r["clock"] == "pod" for r in bare)
    when = [dt.datetime.fromtimestamp(r["t0_unix"], dt.UTC) for r in bare]
    assert when == sorted(when)


def test_every_bare_allowance_and_validity_number_is_defined_once_in_the_judge() -> None:
    """The approved allowances and B's new validity numbers live only in `m4_c10_judge`
    (one place, under the block that says they were approved on 2026-12-13, §9 item 28,
    and that the TTFT allowance was moved by the owner's decision A of 2026-12-14); no
    other source file assigns them, and no rule text or attempt says they are not
    approved."""
    names = [
        "BARE_CLIENT_AGREE_MS", "BARE_TTFT_ALLOWANCE_MS", "BARE_TPOT_ALLOWANCE_MS",
        "BARE_TOK_S_FRACTION", "BARE_SEND_LAG_P99_MS", "BARE_CPU_AT_LIMIT_PCT", "BARE_CPU_RUN",
        "BARE_LOOP_LAG_ASYM_MS", "BARE_CACHE_FRACTION_GAP", "BARE_NR_THROTTLED_RISE_MAX",
        "BARE_VLLM_TTFT_MEAN_GAP_MS", "BARE_CHUNK_GAP_MS", "BARE_SAMPLER_MIN_LINES_FRACTION",
        "BARE_GUARD_SUMMARY_EVERY_S", "BARE_ROW_ROUNDING_MS", "BARE_START_ALIGN_MAX_S",
        "BARE_SAMPLER_MAX_GAP_S", "BARE_SIGN_LATENCY_S", "TTFT_ALLOWANCE_DECIDED_ON",
    ]  # fmt: skip
    text = {p.name: p.read_text(encoding="utf-8") for p in SRC.glob("*.py")}
    for name in names:
        where = [f for f, t in text.items() if re.search(rf"^{name}\s*=", t, re.M)]
        assert where == ["m4_c10_judge.py"], (name, where)
    # The real-socket agreement test and its round count were removed (the operator's D3,
    # 2026-12-12: it failed 5 of 20 flake runs on CI, run 49045144205).
    assert not hasattr(judge, "BARE_CLIENT_AGREE_ROUNDS")
    judge_text = text["m4_c10_judge.py"]
    block = judge_text[judge_text.index("# C10's same-pod bare arm B") :]
    assert "APPROVED by the owner on 2026-12-13T03:39:01Z" in block
    assert "NOT APPROVED" not in block.upper()
    assert judge.APPROVED_ON == "2026-12-13T03:39:01Z"
    # The owner's decision A (2026-12-14T00:44:10.460Z, by name) moved one number of the
    # package after a run: the TTFT allowance of (a) and (c), 10 -> 20 ms. Its own time is
    # recorded beside APPROVED_ON, which stays the package's yes; (a)'s and (c)'s texts say
    # both, the bare arm's text (no TTFT allowance in it) only the package's.
    assert judge.TTFT_ALLOWANCE_DECIDED_ON == "2026-12-14T00:44:10.460Z"
    for key in ("a", "c"):
        assert judge.RULES[key].endswith(
            " (approved 2026-12-13, §9 item 28; the TTFT allowance 20 ms by the owner's"
            " decision A, 2026-12-14T00:44:10.460Z)"
        ), key
    assert judge.RULES["bare"].endswith(" (approved 2026-12-13, §9 item 28)")
    assert not [k for k, v in judge.RULES.items() if "not approved" in v.lower()]
    assert not hasattr(judge, "_PROPOSED")
    assert "never moved after a run" in block
    # ... except by the owner's own decision by name, and the block names the one there is.
    flat = re.sub(r"\n#\s*", " ", block)  # the comment's lines joined
    assert (
        "never moved after a run (the trial pod's run included), except by the owner's own"
        " decision by name" in flat
    )
    assert "by the owner's decision A of 2026-12-14T00:44:10.460Z" in flat
    # The copied validity numbers are the direct path's own, by reference.
    assert judge.BARE_SEND_LAG_P99_MS == judge.SEND_LAG_P99_MS == load.SEND_LAG_P99_MS == 50.0
    assert judge.BARE_LOOP_LAG_ASYM_MS == judge.LOOP_LAG_ASYM_MS
    assert judge.BARE_CACHE_FRACTION_GAP == judge.CACHE_FRACTION_GAP
    assert (judge.BARE_CPU_AT_LIMIT_PCT, judge.BARE_CPU_RUN) == (
        judge.GEN_CPU_AT_LIMIT_PCT, judge.GEN_CPU_RUN,
    )  # fmt: skip
    # The TTFT allowance is no longer copied from the gateway budget (the owner's decision
    # A): 20 ms from the f6ed82b run's pod-hop figures; the gateway budget stays 10 ms and
    # stays (c)'s own extra term (`test_devstack_m4_c10_noise.py` checks the 20 ms against
    # the owner's 12 ms test on those figures).
    assert judge.BARE_TTFT_ALLOWANCE_MS == 20.0
    assert judge.GATEWAY_BUDGET_MS == 10.0
    assert judge.BARE_TOK_S_FRACTION == 1 - judge.MAX_ERROR_RATE  # copied
    assert judge.BARE_CHUNK_GAP_MS == judge.SEND_LAG_P99_MS  # copied, its own name
    # The start lead: the judge's value; the driver's name for it only reads it.
    assert judge.BARE_START_LEAD_S == load.DIRECT_START_LEAD_S == load.BARE_START_LEAD_S
    assert re.search(r"^BARE_START_LEAD_S = judge\.BARE_START_LEAD_S\b", text["m4_items_load.py"],
                     re.M)  # fmt: skip
    assert sorted(f for f, t in text.items() if re.search(r"^BARE_START_LEAD_S\s*=", t, re.M)) == [
        "m4_c10_judge.py", "m4_items_load.py",
    ]  # fmt: skip
    assert judge.BARE_START_ALIGN_MAX_S == load.GATEWAY_START_LATE_MAX_S  # copied
    # B's send-lag check reads its own name (`judge_outcome`'s `send_lag_max_ms`).
    assert "send_lag_max_ms=judge.BARE_SEND_LAG_P99_MS" in text["m4_items_load.py"]


def test_the_poolmgr_scripts_copies_of_the_clients_markers_are_the_clients() -> None:
    assert checks.BARE_END == bare_client.END
    assert checks.BARE_RUN_ID_RE.pattern == bare_client.RUN_ID.pattern
    assert checks.BARE_STOP_GRACE_S == load.BARE_STOP_GRACE_S
    assert re.match(bare_client.RUN_ID, load.new_run_id())


def test_the_report_holds_rule_a_s_new_connection_record_and_b_s_wire_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each direct repetition's record holds rule (a)'s new-connection record
    (`m4_c10_judge.direct_a_ttft` over its rows, with its summary's p95 and count), the
    attempt's (a) both D figures side by side (as measured and as (a) reads it), and each B
    repetition its wire - send, information only."""
    ctx, _, _, _ = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    (attempt,) = res.numbers["attempts"]
    directs = [r for r in attempt["reps"] if r["path"] == "direct"]
    assert len(directs) == 3
    for r in directs:
        a_ttft = r["a_ttft"]
        assert a_ttft["source"] in ("as measured", "rows"), a_ttft
        assert a_ttft["p95_ms"] <= r["ttft_p95_ms"] + 1e-3
        assert a_ttft["measured"] >= 1
    pair = attempt["gates"]["a"]["d_ttft_p95_ms"]
    assert pair["as_measured"] == attempt["estimates"]["direct"]["ttft_p95_ms"]
    assert pair["rule_a"]["mean"] <= pair["as_measured"]["mean"]
    assert attempt["gates"]["a"]["ttft_p95_ms"]["value"] == pair["rule_a"]["mean"]
    assert attempt["gates"]["b"]["bound"] == pytest.approx(
        pair["as_measured"]["mean"] + judge.GATEWAY_BUDGET_MS
    )
    for b in attempt["bare"]["reps"]:
        w = b["wire_minus_sent_ms"]
        assert w["n"] >= 1 and w["p50"] >= 0 and w["p95"] >= w["p50"]


def test_rule_a_reads_d_prime_through_the_driver_when_a_request_had_to_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End to end through the driver (review of 2026-12-12, review-pod-and-plan-r3): in
    every direct repetition the measured TTFTs differ and the slowest request opened its
    own connection while every earlier one was carrying (the kit's `row_newconn_rank`),
    so D' differs from D. Each direct repetition's `a_ttft` is read from the rows with
    the summary's p95 (never its p50), and its figure is the rows' p95 after the cut;
    (a) compares the mean of those figures; the beside block's D' is that figure, apart
    from D; the separate windows' form and c2 leave the same handshake out (as (b) does, in
    its own windows)."""
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    box.direct_profiles = [{"row_newconn_rank": True}]
    res = run_c10(ctx)
    attempt = res.numbers["attempts"][0]
    directs = [r for r in attempt["reps"] if r["path"] == "direct"]
    tables = [e for e in ctx.shared["c10_requests"]
              if e["path"] == "direct" and e["attempt"] == 0]  # fmt: skip
    assert len(directs) == len(tables) == 3
    cut = min(judge.HANDSHAKE_ROUND_TRIPS * 30.0, NEWCONN_HANDSHAKE_MS)
    figures = []
    for r in directs:
        t = next(e["table"] for e in tables if e["run_id"] == r["run_id"])
        f = {k: i for i, k in enumerate(t["fields"])}
        ttfts, values = [], []
        for row in t["rows"]:
            if row[f["warmup"]] or row[f["status"]] != "ok" or row[f["first_token_ms"]] is None:
                continue
            ttft = row[f["first_token_ms"]] - row[f["sent_ms"]]
            ttfts.append(ttft)
            values.append(ttft - cut if row[f["conn"]] == NEWCONN_CONN else ttft)
        # The summary's p95 and p50 differ, and the rows' p95 after the cut is below both
        # the summary's p95 and above its p50 (so a p50 handed in would show).
        p95, p50 = percentile(ttfts, 95.0), percentile(ttfts, 50.0)
        want = percentile(values, 95.0) + judge.BARE_ROW_ROUNDING_MS
        assert p50 < want < p95, (p50, want, p95)
        a_ttft = r["a_ttft"]
        assert a_ttft["source"] == "rows" and a_ttft["qualified"] == 1, a_ttft
        assert a_ttft["new"] == 1 and a_ttft["kept"] == {}
        assert r["ttft_p95_ms"] == pytest.approx(p95, abs=1e-3)
        assert a_ttft["p95_ms"] == pytest.approx(want, abs=1e-6)
        assert a_ttft["taken_off_max_ms"] == pytest.approx(cut)
        figures.append(a_ttft["p95_ms"])
    pair = attempt["gates"]["a"]["d_ttft_p95_ms"]
    assert pair["rule_a"]["mean"] < pair["as_measured"]["mean"]
    assert pair["as_measured"] == attempt["estimates"]["direct"]["ttft_p95_ms"]
    assert attempt["gates"]["a"]["ttft_p95_ms"]["value"] == pair["rule_a"]["mean"]
    gm = float(np.exp(np.mean(np.log(figures))))
    assert pair["rule_a"]["mean"] == pytest.approx(gm, abs=1e-3)
    beside = attempt["bare"]["beside_rules"]["a"]["ttft_p95_ms"]
    assert beside["direct_a"] == pair["rule_a"]["mean"]
    assert beside["direct"] == pair["as_measured"]["mean"] != beside["direct_a"]
    # The separate windows' form reads the same D without (a)'s row rounding, which (a) adds.
    separate = attempt["gates"]["b_separate_windows"]
    assert separate["direct_as_measured"] == pytest.approx(pair["as_measured"]["mean"])
    assert separate["direct"] == pytest.approx(gm - judge.BARE_ROW_ROUNDING_MS, abs=1.1e-3)
    assert "note" not in separate
