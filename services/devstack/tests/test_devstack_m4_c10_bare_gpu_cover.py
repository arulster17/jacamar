"""The bare arm's window is covered only with enough lines on which a stall could be seen,
0.9 a second (audit finding F30, 2026-12-24): the pod sampler goes on writing a line a
second when its GPU reader has ended or the engine's metrics do not answer, and no stall
sign can come from such lines. The window's summary counts the lines on which the sign
could be read (`m4_pod_checks.stall_reading_counts`), and the judge reads a window with too
few of them, or without the count, as not covered: rules (a) and (c) not measured, as for
any window not covered, never "0 stall signs" and never a pass. A blind run of up to about
a tenth of the window still counts as covered (`test_the_fraction_is_the_line_counts_own`).
Pure functions: no process, no clock.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import devstack_m4_c10_bare_cases as cases
import devstack_m4_shared_cases as shared
import pytest
from devstack_m4_c10_kit import REPO

from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load
from loom_devstack import m4_pod_checks as checks
from loom_poolmgr import podlogs

LAB = load.lab_figures("8b", [REPO])
W0, W1 = 1000.0, 1120.0  # 120 s: 108 lines are 0.9 a second
SECONDS = range(-1, 123)  # the sampler's lines, from 1 s before the window to past its end
FREEZE = range(50, 56)  # the engine stops for these seconds: tokens flat, every GPU at 0

Edit = Callable[[int, dict[str, Any]], None]


def line(i: int, *, frozen: bool = False) -> dict[str, Any]:
    """The sampler's line `i` seconds into the window: requests running, a new scrape."""
    flat = frozen and i in FREEZE
    return {
        "kind": "s", "t": W0 + i, "vllm_t": W0 + i - 0.4,
        "vllm": {"num_requests_running": 3,
                 "generation_tokens_total": 10 * (FREEZE[0] - 1 if flat else i) + 5000},
        "gpu": [{"util": 0.0 if flat else 97.0}], "cg_cpu": {"nr_throttled": 4},
    }  # fmt: skip


def read(edit: Edit | None = None, *, frozen: bool = False) -> dict[str, Any]:
    """The driver's read of the window (`m4_items_load.bare_window`'s shape), summarized by
    the real `bare_window_summary` from the lines, each changed by `edit`."""
    docs = [line(i, frozen=frozen) for i in SECONDS]
    for i, d in zip(SECONDS, docs, strict=True):
        if edit is not None:
            edit(i, d)
    guard = [{"kind": "start", "t": W0 - 500}, {"kind": "summary", "t": W0 + 30},
             {"kind": "summary", "t": W0 + 90}]  # fmt: skip
    out = [
        *("G " + json.dumps(d) for d in guard),
        *("S " + json.dumps(d) for d in docs),
        "G-files 1",
        "S-files 1",
    ]
    return {"read": True, **checks.bare_window_summary(
        "\n".join(out), W0, W1, podlogs.compiles_after,
        signs_until=W1 + judge.BARE_SIGN_LATENCY_S)}  # fmt: skip


def counts(gs: dict[str, Any]) -> tuple[int, int, int]:
    s = gs["sampler"]
    return s["gpu_util_lines"], s["vllm_lines"], s["stall_readable_lines"]


def path_rep(path: str, n: int) -> dict[str, Any]:
    """A gateway or direct repetition's record, valid and like-for-like with B's."""
    conns: dict[str, Any] = {"requests_in_window": 36}
    if path == "gateway":
        conns.update(upstream_new_in_window=2, client={"new_in_window": 2})
    else:
        conns["new_in_window"] = 2
    return {
        "rep": n, "path": path, "connections": conns, "loop_lag_ms": {"p99": 2.0},
        "cached_prompt_fraction": 0.0, "invalid": [], "invalid_new": [], "product": [],
        "engine": {"ttft": {"p95_ms": 500.0, "mean_ms": 180.0}}, "longest_chunk_gap_ms": 40.0,
        "out_of_pod": {"path": path, "population": 36, "joined": 36, "missing": 0,
                       "ms": {"n": 36, "p50": 2.0, "p95": 4.0, "p99": 4.0},
                       **shared.own_handshakes(path)},
    }  # fmt: skip


def judged(
    gs: dict[str, Any], *, g_ms: float = 300.0, d_ms: tuple[float, float, float] = (295.0,) * 3
) -> dict[str, Any]:
    """One paid attempt with B at 290 ms, repetition 1's window read as `gs` and the others'
    covered: G at `g_ms`, D at `d_ms` by repetition (TTFT p95)."""
    whole = read()
    a: dict[str, Any] = {"reps": [path_rep(p, n) for n in range(3) for p in ("direct", "gateway")]}
    g_sum = [cases.rep_summary_and_table(ttft_s=g_ms / 1000)[0]] * 3
    d_sum = [cases.rep_summary_and_table(ttft_s=ms / 1000)[0] for ms in d_ms]
    judge.judge_attempt(
        a, g_sum, d_sum, rtt_hist_p95_ms=10.0, raw_rtt=judge.rtt_raw([21.0] * 5, []),
        lab=LAB, rehearsal=False,
        bare=cases.arm(docs={r: {"guard_sampler": gs if r == 1 else whole} for r in range(3)}),
        shared_summaries=shared.mirrored(a, g_sum, d_sum),
    )  # fmt: skip
    return a


def no_gpu(i: int, d: dict[str, Any]) -> None:
    d["gpu"] = []  # what the sampler writes when its GPU reader has ended


def gpu_util_null(i: int, d: dict[str, Any]) -> None:
    d["gpu"] = [{"util": None}]


def no_gpu_key(i: int, d: dict[str, Any]) -> None:
    del d["gpu"]


def no_vllm(i: int, d: dict[str, Any]) -> None:
    d["vllm"] = None  # the scrape failed: the sampler writes null


def no_running(i: int, d: dict[str, Any]) -> None:
    d["vllm"].pop("num_requests_running")


def no_tokens(i: int, d: dict[str, Any]) -> None:
    d["vllm"].pop("generation_tokens_total")


def same_scrape(i: int, d: dict[str, Any]) -> None:
    d["vllm_t"] = W0 - 5.0  # the metrics reader hangs: every line repeats one reading


BLIND: dict[str, tuple[Edit, tuple[int, int, int]]] = {
    "the GPU reader ended": (no_gpu, (0, 121, 0)),
    "the GPU utilisation null": (gpu_util_null, (0, 121, 0)),
    "no GPU field": (no_gpu_key, (0, 121, 0)),
    "the engine's metrics null": (no_vllm, (121, 0, 0)),
    "no running requests": (no_running, (121, 0, 0)),
    "no generated tokens": (no_tokens, (121, 0, 0)),
    "one scrape repeated": (same_scrape, (121, 121, 0)),
}


def test_a_window_whose_lines_hold_both_readings_is_covered_as_before() -> None:
    gs = read()
    assert gs["sampler"] == {
        "files": 1, "s_lines": 121, "first_t": W0, "last_t": W1, "max_gap_s": 1.0,
        "next_after_end_t": W1 + 1.0,
        "gpu_util_lines": 121, "vllm_lines": 121, "stall_readable_lines": 121,
    }  # fmt: skip
    assert gs["signs"]["total"] == 0 and gs["problems"] == []
    assert judge._coverage(gs, 1) == []
    a = judged(gs)
    assert a["verdict"] == "pass", (a["misses"], a["gates"]["bare"])


def test_a_freeze_seen_on_readable_lines_is_still_a_product_event() -> None:
    gs = read(frozen=True)
    assert gs["signs"]["stall_seconds"] == [W0 + i for i in FREEZE]
    assert counts(gs) == (121, 121, 121)  # a stalled second is a readable one
    a = judged(gs)
    assert a["verdict"] == "miss"
    assert any("a stall or compile sign in B's window" in p for p in a["product"])


@pytest.mark.parametrize("frozen", [False, True])
@pytest.mark.parametrize("name", sorted(BLIND))
def test_lines_that_cannot_show_a_stall_do_not_cover_the_window(name: str, frozen: bool) -> None:
    """Every line written, no reading on them: with a real freeze in the window no sign can
    be raised, so it is not measured, never a window with 0 stall signs, never a pass, and
    never a product event made from missing data; a miss elsewhere stays a miss."""
    edit, want = BLIND[name]
    gs = read(edit, frozen=frozen)
    assert gs["sampler"]["s_lines"] == 121 and gs["sampler"]["max_gap_s"] == 1.0
    assert counts(gs) == want and gs["signs"]["total"] == 0
    (why,) = judge._coverage(gs, 1)
    assert "rep 1 (bare): a stall could be seen on only 0 of" in why
    assert f"lines with a GPU utilisation: {want[0]}" in why
    assert f"with the engine's metrics: {want[1]}" in why
    assert "stalls not measured, it does not cover the window" in why
    a = judged(gs)
    assert a["verdict"] == judge.NOT_RUN and a["product"] == [] and a["misses"] == []
    assert a["rules"]["a"] == a["rules"]["c"] == judge.BARE_NOT_MEASURED
    assert a["gates"]["bare"]["not_measured"] == [why]
    assert a["gates"]["bare"]["client_faults"] == []
    assert load.c10_outcome([a["verdict"]]) == judge.NOT_RUN  # not re-run in the session
    assert judged(gs, g_ms=500.0)["verdict"] == "miss"


def test_the_window_ends_as_one_with_too_few_lines_does() -> None:
    """The same end as today's window not covered (too few sampler lines)."""
    few = read()
    few["sampler"]["s_lines"] = 107
    old, new = judged(few), judged(read(no_gpu))
    for key in ("verdict", "rules", "misses", "product", "invalid_reasons"):
        assert old[key] == new[key], key


@pytest.mark.parametrize("edit", [no_gpu, no_vllm])
def test_the_fraction_is_the_line_counts_own(edit: Edit) -> None:
    """108 of 120 s is 0.9 a second, covered; 107 is not. Blind lines at the window's end,
    so no line inside it follows a blind one."""
    assert judge.BARE_SAMPLER_MIN_LINES_FRACTION * (W1 - W0) == 108.0

    def blind_from(first: int) -> dict[str, Any]:
        return read(lambda i, d: edit(i, d) if i >= first else None)

    at, under = blind_from(108), blind_from(107)
    assert counts(at)[2] == 108 and judge._coverage(at, 1) == []
    assert judged(at)["verdict"] == "pass"
    assert counts(under)[2] == 107 and len(judge._coverage(under, 1)) == 1
    assert judged(under)["verdict"] == judge.NOT_RUN


def test_the_counted_lines_are_those_the_sign_itself_can_read() -> None:
    """`_stall_readable` against `podlogs._flat_second` itself: with tokens flat, requests
    running and every GPU at 0, the sign is raised on exactly the lines counted readable,
    whatever each line and the one before it hold, across a pause, and with a scrape or a
    metrics reading missing now and then."""

    def edit(i: int, d: dict[str, Any]) -> None:
        d["vllm"]["generation_tokens_total"] = 7000
        d["gpu"] = [{"util": 0}, {"util": None}] if i % 2 else [{"util": 0}]
        for every, change in ((7, no_gpu), (11, no_vllm), (13, no_tokens), (17, no_running)):
            if i % every == 3 and isinstance(d.get("vllm"), dict):
                change(i, d)
        if i % 19 == 5:
            d["vllm_t"] = W0 + i - 1.4  # the line before's scrape
        if i == 60:
            d["kind"] = "pause"

    gs = read(edit)
    # The sign counts after W0 and up to the signs' end; the cover is on [W0, W1].
    seen = [t for t in gs["signs"]["stall_seconds"] if t <= W1]
    first = checks.stall_reading_counts([line(-1), line(0)], W0, W0)["stall_readable_lines"]
    assert 0 < len(seen) < 100 and first == 1
    assert gs["sampler"]["stall_readable_lines"] == len(seen) + 1  # and W0's own line


@pytest.mark.parametrize("value", [None, float("nan"), True, "121"])
def test_a_read_without_the_count_is_not_covered(value: Any) -> None:
    """A read by an older `m4_pod_checks` (no count), or a count that is no number: not
    known is not covered, never "0 stall signs"."""
    gs = read()
    if value is None:
        for key in ("gpu_util_lines", "vllm_lines", "stall_readable_lines"):
            del gs["sampler"][key]
    else:
        gs["sampler"]["stall_readable_lines"] = value
    (why,) = judge._coverage(gs, 1)
    assert "were not counted: stalls not measured, it does not cover the window" in why
    a = judged(gs)
    assert a["verdict"] == judge.NOT_RUN and a["product"] == []
    assert a["rules"]["a"] == a["rules"]["c"] == judge.BARE_NOT_MEASURED


def test_a_compile_sign_in_a_blind_window_stays_a_product_event() -> None:
    gs = read(no_gpu)
    gs["signs"].update(total=1, guard_signs=1, guard_sign_kinds=["file"])
    a = judged(gs)
    assert a["verdict"] == "miss" and len(a["product"]) == 1


def test_a_blind_window_never_softens_a_miss_of_rule_a() -> None:
    """A miss of (a) inside the noise (D 320, 340 and 345 ms on a bound of 331) is
    INCONCLUSIVE on valid inputs; with a B window not covered the rule's input is flagged,
    and its miss is a miss (the noise rule's own reading, unchanged): never a pass."""
    d = (320.0, 340.0, 345.0)
    assert judged(read(), d_ms=d)["verdict"] == "inconclusive"
    assert judged(read(no_gpu), d_ms=d)["verdict"] == "miss"
