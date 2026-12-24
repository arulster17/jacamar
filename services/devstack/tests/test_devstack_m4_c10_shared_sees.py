"""What C10's rule (b) sees since the owner's decision of 2026-12-24, and what it does not
(M4 spec §9 items 37 and 41), in three tests, each at the 8B's and at the 70B's shape: 15 ms
added in the gateway is a miss; the same 15 ms added in the engine, so on every path, is not;
15 ms added in the gateway only above 1.5 requests a second is NOT seen by (b), and the
separate windows' figure shows it.

What is real here: the whole C10 item of the driver (`m4_items_load.c10`), at each phase's
pinned rate and its pinned shared windows (the 8B's 45 s of warm-up and two passes of 420 s,
the 70B's 30 s and two of 150 s; the three seeds of each): the assignment of requests to paths
(`assign_paths`, `shared_sends`), the data each client is given, the bench's summaries, the
shared windows' checks V1 to V12, every rule of the judge and C10's result line.

What is a model: every TTFT. No request is sent and no time passes: the clients' answers are
the kit's (`devstack_m4_c10_kit`), and `Model` below says how long each request took: an
engine time that depends on the request only, plus what the engine or the gateway adds. So
these tests prove the judge's reading and the arithmetic of the half rate. They prove
nothing of the real gateway: whether it has such a fault, or how one would behave.

They stand in for the design's three dev-stack tests, because a new Docker test needs an edit
of the CI workflow and a delay inside the real gateway needs a change of the gateway (M4 spec
§9 item 37, "The free tests of what the rule sees").
"""

from __future__ import annotations

import hashlib
import json
from bisect import bisect_right
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import devstack_m4_c10_kit as kit
import numpy as np
import pytest
from devstack_m4_shared_kit import add_shared_set

from loom_bench.loadgen.arrivals import poisson
from loom_bench.records import RequestRecord
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_requests as mr
from loom_devstack.acceptance import ItemResult

PINNED = dict(mr.SHARED_TARGETS)  # the real windows, before the kit's `setup` shortens them
PHASES = pytest.mark.parametrize("phase", ["8b", "70b"])

# The three faults' numbers are the approved design's (its tests list, "15 ms added" and
# "only above 1.5 requests a second"): over (b)'s 10 ms, and between the gateway's rate in a
# shared window (about 1.1 a second on the 8B, 1.0 on the 70B) and in a separate one (2.2 and
# 2.0). They judge no run.
ADDED_MS = 15.0
FAULT_ABOVE_REQ_S = 1.5
# The model's own: how far back the faulty gateway counts its arrivals. Long enough that
# Poisson arrivals at either rate seldom cross 1.5 a second (asserted below).
RATE_OVER_S = 60.0
# The model's own: engine TTFTs spread evenly over 100 to 300 ms, near the kit's 295 ms at
# p95. Any spread does: both paths of a shared window send the same requests.
ENGINE_MS = (100.0, 300.0)
# The separate windows measure 210 s and 150 s, as the Lab's (`write_set` has 2 s of warm-up).
SEPARATE_S = {"8b": 212.0, "70b": 152.0}


def engine_ms(request_id: str) -> float:
    """The engine's own time for a request: the same whichever path sends it, and in both
    passes."""
    low, high = ENGINE_MS
    draw = int.from_bytes(hashlib.sha256(request_id.encode()).digest()[:4], "big") / 2**32
    return low + (high - low) * draw


def rate_at(arrivals: Sequence[float], i: int) -> float:
    """Requests a second that reached the gateway over the last `RATE_OVER_S`, counting
    request `i` (`arrivals` in order; the time since the load began, when that is less)."""
    at = arrivals[i]
    seen = i + 1 - bisect_right(arrivals, at - RATE_OVER_S)
    return seen / max(min(at, RATE_OVER_S), 1.0)


class Model:
    """Each request's TTFT, on any path of any window. Stands in for the kit's `records`,
    from which every one of its clients makes its answer; a profile's `at` says which path
    it is. The healthy gateway adds nothing, so a difference between paths is the fault's."""

    def __init__(
        self, *, engine: float = 0.0, gateway: float = 0.0, above_req_s: float | None = None
    ) -> None:
        self.engine, self.gateway, self.above = engine, gateway, above_req_s
        # Per gateway window: its rate and the share of its measured requests that waited.
        self.rate: dict[str, list[float]] = {"separate": [], "shared": []}
        self.slowed: dict[str, list[float]] = {"separate": [], "shared": []}
        self.plain = kit.records

    def records(
        self, requests: Sequence[Any], arrivals: Sequence[float], warmup_s: float,
        p: dict[str, Any],
    ) -> list[RequestRecord]:  # fmt: skip
        recs = self.plain(requests, arrivals, warmup_s, p)
        slow = [
            p["at"] != "engine" and (self.above is None or rate_at(arrivals, i) > self.above)
            for i in range(len(recs))
        ]
        for r, s in zip(recs, slow, strict=True):
            assert r.sent_at_s is not None
            ttft_ms = engine_ms(r.request_id) + self.engine + (self.gateway if s else 0.0)
            r.first_token_at_s = r.sent_at_s + ttft_ms / 1000
            r.finished_at_s = r.first_token_at_s + p["tpot"] * (p["tokens"] - 1)
        if p["at"] != "engine":
            measured = [s for r, s in zip(recs, slow, strict=True) if not r.warmup]
            self.slowed[p["at"]].append(sum(measured) / len(measured))
            self.rate[p["at"]].append(len(recs) / max(arrivals))
        return recs


def write_traces(d: Path, phase: str) -> None:
    """The kit's set, with separate windows as long as the Lab's, and the shared windows'
    three traces at the pinned rate, length and seeds (Poisson, as the real set's; the
    prompts are not the real ones)."""
    kit.write_set(d, phase, duration=SEPARATE_S[phase])
    pinned = PINNED[phase]
    rows, reps = [], []
    for rep, seed in zip(pinned.reps, pinned.seeds, strict=True):
        arrivals = [
            float(a)
            for a in poisson(pinned.rate_req_s, pinned.duration_s, np.random.default_rng(seed))
        ]
        warmup = sum(a < pinned.warmup_s for a in arrivals)
        measured = len(arrivals) - warmup
        paths = mr.assign_paths(seed, warmup, measured)
        reps.append(
            {"rep": rep, "seed": seed, "requests": len(arrivals), "measured": measured,
             "path_list_sha256": mr.path_list_sha256(seed, paths)}
        )  # fmt: skip
        rows += [
            {"rep": rep, "i": i, "request_id": f"s{rep}-{i}", "arrival_s": at,
             "warmup": at < pinned.warmup_s, "endpoint": "chat",
             "path": "/v1/chat/completions", "expected_prompt_tokens": 50, "max_tokens": 400,
             "meta": {},
             "body": {"model": "m", "messages": [{"role": "user", "content": f"q{rep}-{i}"}],
                      "max_tokens": 400}}
            for i, at in enumerate(arrivals)
        ]  # fmt: skip
    add_shared_set(d, phase, rows=rows, edit=lambda info: info.update(kit.SHARED_LIMITS, reps=reps))


def run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, model: Model, phase: str
) -> tuple[ItemResult, dict[str, Any]]:
    """C10 as a paid session of `phase` runs it, on the model's times: its result and its
    only attempt."""
    ctx, _, _, box = kit.setup(tmp_path, monkeypatch, {"at": "separate"}, phase=phase)
    pinned = PINNED[phase]
    monkeypatch.setitem(mr.SHARED_TARGETS, phase, pinned)
    write_traces(Path(ctx.args.requests_dir), phase)
    monkeypatch.setattr(kit, "records", model.records)
    box.direct_profiles = box.bare_profiles = [{"at": "engine"}]
    box.shared_profiles = [{"gateway": {"at": "shared"}, "direct": {"at": "engine"}}]
    res = kit.run_c10(ctx)
    (attempt,) = res.numbers["attempts"]
    # The windows are the real ones, every check on them holds, and nothing is invalid: what
    # follows is the figures' doing alone.
    assert [s["seed"] for s in attempt["shared"]] == list(pinned.seeds)
    for s in attempt["shared"]:
        window = {"8b": (45.0, 420.0, 885.0), "70b": (30.0, 150.0, 330.0)}[phase]
        assert (s["warmup_s"], s["pass_s"], s["duration_s"]) == window
        assert all(c["ok"] for c in s["checks"].values()), json.dumps(s["checks"])
        n = s["gateway"]["counts"]["ok"]
        assert n == s["direct"]["counts"]["ok"] > {"8b": 800, "70b": 280}[phase]
    assert attempt["invalid_reasons"] == [] and attempt["product"] == []
    # The gateway's rate, as drawn: about 2.2 a second (the 70B's 2.0) in a separate window,
    # about half that in a shared one. The fault's 1.5 lies between: the arithmetic of the
    # third test.
    assert max(model.rate["shared"]) < FAULT_ABOVE_REQ_S < min(model.rate["separate"])
    return res, attempt


def shared_diffs(attempt: dict[str, Any]) -> list[float]:
    """G_S - D_S of each shared window (ms), as the judge took them."""
    diffs: list[float] = attempt["gates"]["noise"]["terms"]["b.ttft_p95_ms"]["d_ms"]
    assert len(diffs) == 3
    return diffs


def separate_lines(res: ItemResult) -> list[str]:
    return [n for n in res.notes if "the separate windows' gateway TTFT p95" in n]


@PHASES
def test_15_ms_added_in_the_gateway_is_a_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    """At every rate: all three shared windows show the 15 ms, over (b)'s 10. (b) is the only
    rule that misses, and the miss is no noise."""
    res, attempt = run(tmp_path, monkeypatch, Model(gateway=ADDED_MS), phase)
    assert shared_diffs(attempt) == pytest.approx([ADDED_MS] * 3, abs=0.01)
    b = attempt["gates"]["b"]
    assert b["value"] - b["direct"] == pytest.approx(ADDED_MS, abs=0.01)
    assert b["bound"] == b["direct"] + judge.GATEWAY_BUDGET_MS and b["pass"] is False
    assert {r for r, s in attempt["rules"].items() if s != "pass"} == {"b"}
    assert attempt["rules"]["b"] == attempt["verdict"] == "miss" and res.status == "FAIL"
    assert any("(b) gateway TTFT p95" in n for n in res.notes), res.notes


@PHASES
def test_the_same_15_ms_added_in_the_engine_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    """All else as in the test above; the 15 ms is on every path, so no difference between
    two paths holds it."""
    slow, attempt = run(tmp_path / "slow", monkeypatch, Model(engine=ADDED_MS), phase)
    assert shared_diffs(attempt) == pytest.approx([0.0] * 3, abs=0.01)
    assert attempt["rules"]["b"] == attempt["verdict"] == "pass" and slow.status == "PASS"
    assert separate_lines(slow) == []
    # The 15 ms is there: each path is that much slower than with no fault at all.
    monkeypatch.undo()
    _, healthy = run(tmp_path / "healthy", monkeypatch, Model(), phase)
    for k in ("value", "direct"):
        added = attempt["gates"]["b"][k] - healthy["gates"]["b"][k]
        assert added == pytest.approx(ADDED_MS, abs=0.01)


@PHASES
def test_15_ms_added_only_above_1_5_requests_a_second_is_not_seen_by_rule_b(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    """THE KNOWN GAP of rule (b), written down as a test. It is not a defect to fix: it is
    the stated price of the owner's decisions of 2026-12-24 (M4 spec §9 item 37, and item 41
    for the 70B). In a shared window the gateway carries about half the request rate (1.1 a
    second at the 8B's 2.2, 1.0 at the 70B's 2.0), so a gateway fault that needs more than 1.5
    a second does not happen there, and (b) passes. The separate windows, at the full rate,
    show it: their gateway TTFT p95 less the direct path's is over 10 ms, recorded and named
    in C10's result line, never judged.

    Here the time is lost inside the gateway's round trip to the pod, so c2, which leaves
    that round trip out, does not see it either, and it is within (c)'s allowance: C10
    passes. A later change that makes the shared form see this fault must change this test
    knowingly, with the text of items 37 and 41."""
    model = Model(gateway=ADDED_MS, above_req_s=FAULT_ABOVE_REQ_S)
    res, attempt = run(tmp_path, monkeypatch, model, phase)
    # The fault was there: on nearly every request at the full rate, hardly any at half.
    assert min(model.slowed["separate"]) > 0.95 and max(model.slowed["shared"]) < 0.05
    # The shared form does not see it.
    assert max(abs(d) for d in shared_diffs(attempt)) < 1.0
    assert set(attempt["rules"].values()) == {"pass"} and attempt["misses"] == []
    assert attempt["verdict"] == "pass" and res.status == "PASS"
    # The separate windows do, and C10's result line says so.
    form = attempt["gates"]["b_separate_windows"]
    assert form["over"] is True and form["judged"] is False
    assert form["diff_ms"] == pytest.approx(ADDED_MS, abs=1.0) and form["diff_ms"] > 10.0
    (line,) = separate_lines(res)
    assert line.startswith("C10 pass; ") and f"is {form['diff_ms']:.3f} ms over" in line
    assert "never judged" in line and "only at the full rate" in line
