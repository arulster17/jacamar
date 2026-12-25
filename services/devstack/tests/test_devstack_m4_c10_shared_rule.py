"""C10's rule (b) read from the shared windows (`m4_c10_judge.judge_shared`; the owner's
decision by name of 2026-12-24T03:55:34.677Z, M4 spec §9 item 37): the limit is still 10 ms
at p95 and still needs three figures; a shared window's checks V1 to V12, each just inside,
just outside and with its input missing, with its effect, and none a pass; the error limit
with cancelled requests in it; the product events; the noise rule on the shared windows'
differences; c2's own checks; what is shown and never judged; a stored report
without shared windows; the rehearsal's forms. Pure functions, but for the last part's fakes.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import devstack_m4_c10_bare_cases as cases
import devstack_m4_c10_old_rule as old_rule
import devstack_m4_shared_cases as shared
import pytest
from devstack_m4_c10_kit import run_c10, setup
from test_devstack_m4_c10_noise import path_rep, summary

from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load
from loom_gateway.routing import UPSTREAM_KEEPALIVE_S

Edit = Callable[[dict[str, Any]], Any]


def judged(
    g_s: tuple[float, ...] = (300.0,) * 3, d_s: tuple[float, ...] = (295.0,) * 3, *,
    edit: Edit | None = None, g: float = 300.0, d: float = 295.0, rehearsal: bool = False,
    windows: int | None = None, reps_over: dict[tuple[str, int], dict[str, Any]] | None = None,
    attempt: dict[str, Any] | None = None, every: Edit | None = None,
) -> dict[str, Any]:  # fmt: skip
    """One attempt whose shared windows have the TTFT p95s `g_s` and `d_s` (ms) and whose
    separate windows have `g` and `d`. `edit` changes shared window 1 (the rehearsal's only
    one), `every` each of them, `windows` keeps the first n, `reps_over` changes a separate
    repetition."""
    n = 1 if rehearsal else 3
    reps = [
        path_rep(p, i, **(reps_over or {}).get((p, i), {}))
        for i in range(n)
        for p in ("direct", "gateway")
    ]
    a: dict[str, Any] = {"reps": reps, **(attempt or {})}
    sums = shared.mirrored(
        a, [summary(x) for x in g_s], [summary(x) for x in d_s], rehearsal=rehearsal
    )
    if edit is not None:
        edit(a["shared"][0 if rehearsal else 1])
    if every is not None:
        for w in a["shared"]:
            every(w)
    if windows is not None:
        a["shared"], sums = a["shared"][:windows], sums[:windows]
    judge.judge_attempt(
        a, [summary(g)] * n, [summary(d)] * n, rtt_hist_p95_ms=60.0,
        raw_rtt=judge.rtt_raw([60.0] * 5, []), lab=None, rehearsal=rehearsal,
        bare=None if rehearsal else cases.arm(), shared_summaries=sums,
    )  # fmt: skip
    return a


PASS = dict.fromkeys(["c", "r", "a", "b", "c2"], "pass")
OVER = (320.0,) * 3  # G_S 25 ms over D_S: a (b) miss with no noise


# ---------------------------------------------------------------------------- the limit


@pytest.mark.parametrize(
    ("g_s", "want"), [(305.0, "pass"), (305.001, "miss"), (304.999, "pass"), (290.0, "pass")]
)
def test_ten_ms_is_still_ten_ms(g_s: float, want: str) -> None:
    a = judged((g_s,) * 3)
    b = a["gates"]["b"]
    assert judge.GATEWAY_BUDGET_MS == 10.0 and b["bound"] == 305.0 and b["value"] == g_s
    assert a["rules"] == {**PASS, "b": want} and a["verdict"] == want
    assert b["pass"] is (want == "pass") and b["windows"] == 3 and b["gated"] is True
    if want == "miss":
        assert a["misses"] == [
            "(b) gateway TTFT p95 305.001 > 305.000"
            " (the direct path's without its client's own handshakes)"
        ]


def test_the_windows_are_combined_as_g_and_d_are() -> None:
    """The geometric mean of the three windows' p95s on each path, to 3 decimals."""
    g_s, d_s = (300.0, 330.0, 310.0), (290.0, 300.0, 320.0)
    b = judged(g_s, d_s)["gates"]["b"]
    g, d = judge.estimate(g_s), judge.estimate(d_s)
    assert g is not None and d is not None
    assert (b["value"], b["direct"], b["bound"]) == (g["mean"], d["mean"], d["mean"] + 10.0)


def test_b_reads_the_shared_windows_and_nothing_else() -> None:
    """The separate windows far over 10 ms, the shared ones within it, and the reverse; and
    the gateway's own timer in the records, whatever it says, moves nothing."""
    a = judged(g=340.0)
    assert a["rules"]["b"] == "pass" and a["verdict"] == "pass"
    b = judged(OVER, g=295.0)
    assert b["rules"] == {**PASS, "b": "miss"} and b["verdict"] == "miss"

    def timer(w: dict[str, Any]) -> None:
        w["gateway"]["upstream_timing"] = {"log": {"ttft_ms": {"n": 36, "p95": 9000.0}}}

    c = judged(edit=timer)
    assert c["gates"]["b"] == judged()["gates"]["b"] and c["verdict"] == "pass"
    assert c["gates"]["b_beside"]["windows"][1]["gateway_own_ttft_ms"]["p95"] == 9000.0


def test_rule_b_s_source_is_exempt_by_the_owners_decision_of_2026_12_24_only() -> None:
    """The fifth place the current rule can be looser than the old one, by the owner's
    decision by name of 2026-12-24T03:55:34.677Z (M4 spec §9 item 37): not shown to be at
    least as strict. In a shared window the gateway carries about half its request rate, so
    a gateway fault that adds 15 ms only at the full rate shows in the separate windows and
    not in the shared ones: the frozen old rule misses, (b) passes. The owner decided it by
    name, because the old form also measured what changed between two windows. The 10 ms
    does not move, and the separate windows' figure is still named beside the verdict."""
    assert judge.RULE_B_DECIDED_ON == "2026-12-24T03:55:34.677Z"
    new = judged(g=310.0)
    assert new["verdict"] == "pass" and new["rules"]["b"] == "pass"
    old: dict[str, Any] = {
        "reps": [path_rep(p, i) for i in range(3) for p in ("direct", "gateway")]
    }
    old_rule.judge_attempt(
        old, [summary(310.0)] * 3, [summary(295.0)] * 3, rtt_hist_p95_ms=60.0,
        raw_rtt=judge.rtt_raw([60.0] * 5, []), lab=None, rehearsal=False,
    )  # fmt: skip
    assert old["verdict"] == "miss" and old["gates"]["b"]["bound"] == new["gates"]["b"]["bound"]
    line = judge.separate_form_line(new)
    assert line is not None and "15.000 ms over the direct path's" in line
    # The same fault in the shared windows misses.
    assert judged((310.0,) * 3)["rules"]["b"] == "miss"


# ---------------------------------------------------------------------------- not run


@pytest.mark.parametrize("n", [0, 1, 2])
def test_fewer_than_three_windows_is_not_run_never_a_pass(n: int) -> None:
    """None: a report stored before the shared windows. Never a verdict of its
    own: C10 is NOT RUN at best, and a miss elsewhere still stands."""
    assert judge.SHARED_WINDOWS == judge.NOISE_REPETITIONS == len(load.C10_ORDER) == 3
    a = judged(windows=n)
    assert a["rules"] == {**PASS, "b": judge.B_NOT_RUN} and a["verdict"] == judge.NOT_RUN
    b = a["gates"]["b"]
    assert b["value"] is None and b["pass"] is False
    assert b["not_run"][0] == f"{n} shared windows, not 3"
    assert b["errors"]["pass"] is (n > 0)  # nothing measured is not within a limit
    assert f"(b): {n} shared windows, not 3" in judge.not_run_reasons(a)
    assert load.c10_outcome([a["verdict"]]) == judge.NOT_RUN  # not run again
    assert judged(OVER, windows=n)["rules"]["b"] == judge.B_NOT_RUN
    assert judged(windows=n, g=500.0)["verdict"] == "miss"  # (c)
    term = a["gates"]["noise"]["terms"]["b.ttft_p95_ms"]
    assert term["noise_ms"] is None and term["inconclusive"] is False


def test_an_attempt_with_no_shared_record_at_all_is_not_run() -> None:
    """As a stored report's attempt: no `shared` key, no summaries."""
    a: dict[str, Any] = {"reps": [path_rep(p, i) for i in range(3) for p in ("direct", "gateway")]}
    judge.judge_attempt(
        a, [summary(300.0)] * 3, [summary(295.0)] * 3, rtt_hist_p95_ms=60.0,
        raw_rtt=judge.rtt_raw([60.0] * 5, []), lab=None, rehearsal=False, bare=cases.arm(),
    )  # fmt: skip
    assert a["rules"]["b"] == judge.B_NOT_RUN and a["verdict"] == judge.NOT_RUN
    assert "shared" not in a and "shared_gateway_5xx_rate" not in a["gates"]


def test_windows_without_their_summaries_have_no_figure() -> None:
    a: dict[str, Any] = {"reps": [path_rep(p, i) for i in range(3) for p in ("direct", "gateway")]}
    sums = shared.mirrored(a, [summary(300.0)] * 3, [summary(295.0)] * 3)
    judge.judge_attempt(
        a, [summary(300.0)] * 3, [summary(295.0)] * 3, rtt_hist_p95_ms=60.0,
        raw_rtt=judge.rtt_raw([60.0] * 5, []), lab=None, rehearsal=False, bare=cases.arm(),
        shared_summaries=sums[:2],
    )  # fmt: skip
    assert a["rules"]["b"] == judge.B_NOT_RUN and a["verdict"] == judge.NOT_RUN


# ---------------------------------------------------------------------------- V1 to V12


def put(value: Any, *keys: str) -> Edit:
    def edit(w: dict[str, Any]) -> None:
        for k in keys[:-1]:
            w = w[k]
        w[keys[-1]] = value

    return edit


def gone(*keys: str) -> Edit:
    def edit(w: dict[str, Any]) -> None:
        for k in keys[:-1]:
            w = w[k]
        del w[keys[-1]]

    return edit


def both(*edits: Edit) -> Edit:
    return lambda w: [e(w) for e in edits]


def new_conns(g: Any, d: Any, requests: int = 930) -> Edit:
    return both(
        put(g, "gateway", "connections", "upstream_new_in_window"),
        put(d, "direct", "connections", "new_in_window"),
        put(requests, "gateway", "connections", "requests_in_window"),
        put(requests, "direct", "connections", "requests_in_window"),
    )


NAN = float("nan")
OTHER = {"n": 18, "sha256": "other"}
FEWER = {"n": 17, "sha256": "gateway-pass1"}
# Just inside: every rule as with nothing changed.
HOLDS: list[tuple[str, str, Edit]] = [
    ("V2", "50 ms apart", put(50.0, "t0_gap_ms")),
    ("V5", "send lag 50 ms", put(50.0, "gateway", "send_lag_p99_ms")),
    ("V5", "two slices at the limit", put([95.0, 95.0, 94.9, 95.0], "generator", "cpu_pct")),
    ("V7", "gateway 0.01 above", put(0.01, "gateway", "cached_prompt_fraction")),
    ("V7", "both at 0.02", both(put(0.02, "gateway", "cached_prompt_fraction"),
                                put(0.02, "direct", "cached_prompt_fraction"))),
    ("V8", "2% of 930 over", new_conns(2, 21)),
    ("V8", "5 over", new_conns(2, 7, 36)),
    ("V8", "0.25 a request", new_conns(9, 9, 36)),
    ("V9", "60 s", put(60.0, "gateway_idle_before_s")),
    ("V10", "1 ms above", put({"p99": 3.0}, "gateway", "loop_lag_ms")),
]  # fmt: skip
# Just outside, or missing: a would-be pass is never one, and a miss does as the effect says.
NOT_RUN, EASIER, INVALID = judge.NOT_RUN, judge.EASIER, judge.INVALID
# A window that ran without a count of one path's measured requests.
UNCOUNTED: list[tuple[str, str, Edit]] = [
    (path, how, e)
    for path in ("gateway", "direct")
    for how, e in (("deleted", gone(path, "counts")), ("None", put(None, path, "counts")),
                   ("empty", put({}, path, "counts")))
]  # fmt: skip
BREAKS: list[tuple[str, str, str, Edit]] = [
    ("V1", "another request", NOT_RUN, put(OTHER, "gateway", "sends", "sent", "pass1")),
    ("V1", "one fewer", NOT_RUN, put(FEWER, "gateway", "sends", "sent", "pass1")),
    ("V1", "pass 2, direct", NOT_RUN, put(OTHER, "direct", "sends", "sent", "pass2")),
    ("V1", "warm-up", NOT_RUN, put(OTHER, "direct", "sends", "sent", "warmup")),
    ("V1", "not recorded", NOT_RUN, gone("direct", "sends")),
    ("V1", "a part missing", NOT_RUN, both(gone("direct", "sends", "sent", "pass2"),
                                           gone("direct", "sends", "planned", "pass2"))),
    ("V2", "50.001 ms apart", EASIER, put(50.001, "t0_gap_ms")),
    ("V2", "missing", EASIER, put(None, "t0_gap_ms")),
    ("V5", "saturated", INVALID, put(1, "direct", "client_saturated_count")),
    ("V5", "saturated, gateway", INVALID, put(1, "gateway", "client_saturated_count")),
    ("V5", "saturation missing", INVALID, gone("direct", "client_saturated_count")),
    ("V5", "send lag 50.001 ms", INVALID, put(50.001, "gateway", "send_lag_p99_ms")),
    ("V5", "send lag 50.001 ms, direct", INVALID, put(50.001, "direct", "send_lag_p99_ms")),
    ("V5", "send lag missing", INVALID, put(None, "direct", "send_lag_p99_ms")),
    ("V5", "three slices at the limit", INVALID, put([95.0] * 3, "generator", "cpu_pct")),
    ("V5", "slices missing", INVALID, put(["missing generator CPU slices"], "generator",
                                          "missing")),
    ("V5", "no CPU record", INVALID, gone("generator")),
    ("V5", "a slice not a number", INVALID, put([20.0, NAN, 20.0, 20.0], "generator", "cpu_pct")),
    ("V5", "a direct handshake not known", EASIER, put(["not known"], "direct", "b_ttft",
                                                       "client_faults")),
    ("V5", "no record of the direct handshakes", EASIER, gone("direct", "b_ttft")),
    ("V5", "no figure in it", EASIER, put(None, "direct", "b_ttft", "p95_ms")),
    *[("V6", f"counts {how}, {path}", NOT_RUN, e) for path, how, e in UNCOUNTED],
    ("V7", "gateway over 0.01 above", EASIER, put(0.0101, "gateway", "cached_prompt_fraction")),
    ("V7", "gateway over 0.02", EASIER, both(put(0.0201, "gateway", "cached_prompt_fraction"),
                                             put(0.02, "direct", "cached_prompt_fraction"))),
    ("V7", "direct over 0.02", INVALID, put(0.0201, "direct", "cached_prompt_fraction")),
    ("V7", "gateway missing", INVALID, put(None, "gateway", "cached_prompt_fraction")),
    ("V7", "direct missing", INVALID, put(None, "direct", "cached_prompt_fraction")),
    ("V7", "gateway not a number", INVALID, put(NAN, "gateway", "cached_prompt_fraction")),
    ("V7", "direct not a number", INVALID, put(NAN, "direct", "cached_prompt_fraction")),
    ("V8", "one more than 2% over", EASIER, new_conns(2, 22)),
    ("V8", "6 over", EASIER, new_conns(2, 8, 36)),
    ("V8", "over 0.25 a request", EASIER, new_conns(10, 10, 36)),
    ("V8", "gateway count missing", INVALID, new_conns(None, 2)),
    ("V8", "direct count missing", INVALID, new_conns(2, None)),
    ("V8", "requests missing", INVALID, gone("direct", "connections", "requests_in_window")),
    ("V9", "59.999 s", EASIER, put(59.999, "gateway_idle_before_s")),
    ("V9", "missing", EASIER, put(None, "gateway_idle_before_s")),
    ("V10", "1.001 ms above, one path", EASIER, put({"p99": 3.001}, "direct", "loop_lag_ms")),
    ("V10", "1.001 ms above, the other", EASIER, put({"p99": 3.001}, "gateway", "loop_lag_ms")),
    ("V10", "missing", INVALID, put(None, "gateway", "loop_lag_ms")),
    ("V10", "no direct window beside", INVALID, put(9, "after_rep")),
    ("V11", "a sample missing", INVALID, put(["missing stats sample: 1 of 2"], "observer",
                                             "stats_missing")),
    ("V11", "no record", INVALID, gone("observer", "stats_missing")),
]  # fmt: skip


@pytest.mark.parametrize(("v", "name", "edit"), HOLDS, ids=[f"{v} {n}" for v, n, _ in HOLDS])
def test_a_check_just_inside_its_number_holds(v: str, name: str, edit: Edit) -> None:
    a = judged(edit=edit)
    assert a["rules"] == PASS and a["verdict"] == "pass", a["invalid_reasons"]
    checks = a["shared"][1]["checks"]
    assert list(checks) == [f"V{i}" for i in range(1, 13)]
    assert all(c["ok"] is True and c["found"] == [] for c in checks.values())


@pytest.mark.parametrize(
    ("v", "name", "effect", "edit"), BREAKS, ids=[f"{v} {n}" for v, n, _, _ in BREAKS]
)
def test_a_check_just_outside_has_its_effect_and_never_a_pass(
    v: str, name: str, effect: str, edit: Edit
) -> None:
    a = judged(edit=edit)
    checks = a["shared"][1]["checks"]
    assert [k for k, c in checks.items() if not c["ok"]] == [v]
    assert {f["effect"] for f in checks[v]["found"]} == {effect}
    assert all(f["why"].startswith("shared window 1: ") for f in checks[v]["found"])
    # The other windows are not touched, and no other rule moves.
    assert all(c["ok"] for i in (0, 2) for c in a["shared"][i]["checks"].values())
    assert {k: x for k, x in a["rules"].items() if k != "b"} == {
        k: x for k, x in PASS.items() if k != "b"
    }
    missed = judged(OVER, edit=edit)
    if effect == NOT_RUN:
        assert a["rules"]["b"] == missed["rules"]["b"] == judge.B_NOT_RUN
        assert a["verdict"] == missed["verdict"] == NOT_RUN
        return
    assert a["rules"]["b"] == "invalid" and a["verdict"] == "invalid"
    assert {f["why"] for f in checks[v]["found"]} <= set(a["invalid_reasons"])
    # A miss with only inputs that make it easier stays a miss; with an unknown input it is
    # invalid.
    assert missed["rules"]["b"] == ("miss" if effect == EASIER else "invalid")
    assert missed["verdict"] == missed["rules"]["b"]


def test_an_invalid_shared_window_never_hides_another_rules_miss() -> None:
    a = judged(edit=put(1, "direct", "client_saturated_count"), g=500.0)
    assert a["rules"]["b"] == "invalid" and a["rules"]["c"] == "miss" and a["verdict"] == "miss"


def test_the_checks_numbers_are_the_existing_ones() -> None:
    assert judge.SHARED_T0_GAP_MAX_MS == judge.SEND_LAG_P99_MS == load.SEND_LAG_P99_MS == 50.0
    assert judge.SHARED_LOOP_LAG_ASYM_MS == judge.LOOP_LAG_ASYM_MS == 1.0
    assert judge.SHARED_GATEWAY_IDLE_MIN_S == UPSTREAM_KEEPALIVE_S == 60.0
    assert load.GATEWAY_IDLE_S > judge.SHARED_GATEWAY_IDLE_MIN_S
    assert set(judge.SHARED_PARTS) == set(load.PART_OF_PASS.values())


# -- V6: the error limit


def failing(n: int, status: str, total: int = 1000, path: str = "gateway") -> Edit:
    """Window 1's `path` side: `n` of its `total` measured requests ended `status`."""
    return both(
        put({"ok": total - n, "error": 0, "timeout": 0, "aborted": 0, status: n},
            path, "counts"),
        put({f"{status} None": n}, path, "not_ok_by_status"),
    )  # fmt: skip


@pytest.mark.parametrize("path", ["gateway", "direct"])
@pytest.mark.parametrize("status", ["aborted", "error", "timeout"])
def test_a_path_over_one_percent_not_ok_misses_cancelled_requests_included(
    status: str, path: str
) -> None:
    """On each path, over the three windows together: 36 + 1000 + 36 measured requests, so 10
    are within 1% and 11 are not."""
    within = judged(edit=failing(10, status, path=path))
    assert within["rules"] == PASS and within["verdict"] == "pass"
    a = judged(edit=failing(11, status, path=path))
    assert a["rules"] == {**PASS, "b": "miss"} and a["verdict"] == "miss"
    assert a["misses"] == [f"(b) {path} requests not ok in the shared windows 11 of 1072 > 0.01"]
    errors = a["gates"]["b"]["errors"]
    assert errors[path] == {"not_ok": 11, "measured": 1072, "rate": 0.010261}
    assert errors["bound"] == judge.MAX_ERROR_RATE and errors["pass"] is False
    assert a["gates"]["b"]["pass"] is False  # although its TTFT is within 10 ms
    # Never inconclusive: an error limit is no noise term, beside a TTFT miss inside its noise.
    b = judged((300.0, 330.0, 292.0), edit=failing(11, status, path=path))
    assert b["gates"]["noise"]["terms"]["b.ttft_p95_ms"]["under_noise_and_cap"] is True
    assert b["rules"]["b"] == "miss" and b["verdict"] == "miss"


def test_a_path_with_no_ok_request_misses_although_it_has_no_ttft() -> None:
    """The record as the driver makes it: bench's summary has no cached share when no request
    ended ok, so V7 is missing too, and does not cancel the miss."""
    all_failed = both(failing(36, "aborted", 36), put(None, "gateway", "cached_prompt_fraction"))
    a: dict[str, Any] = {"reps": [path_rep(p, i) for i in range(3) for p in ("direct", "gateway")]}
    sums = shared.mirrored(a, [summary(300.0)] * 3, [summary(295.0)] * 3)
    all_failed(a["shared"][1])
    sums[1] = {"direct": sums[1]["direct"]}
    judge.judge_attempt(
        a, [summary(300.0)] * 3, [summary(295.0)] * 3, rtt_hist_p95_ms=60.0,
        raw_rtt=judge.rtt_raw([60.0] * 5, []), lab=None, rehearsal=False, bare=cases.arm(),
        shared_summaries=sums,
    )  # fmt: skip
    assert a["gates"]["b"]["value"] is None and a["gates"]["b"]["not_run"]
    assert a["shared"][1]["checks"]["V7"]["ok"] is False
    assert a["rules"]["b"] == "miss" and a["verdict"] == "miss"


@pytest.mark.parametrize(
    ("v", "name", "edit"),
    [(v, n, e) for v, n, effect, e in BREAKS if effect == INVALID],
    ids=[f"{v} {n}" for v, n, effect, _ in BREAKS if effect == INVALID],
)
def test_an_error_miss_is_cancelled_only_by_what_an_error_count_depends_on(
    v: str, name: str, edit: Edit
) -> None:
    """V5 (the client) and V11 (the gateway container's CPU record), as in (a) and (c); never
    the TTFT comparison's guards, V7, V8 and V10. A TTFT miss beside it is still cancelled
    by any of them, and is then not named among the misses."""
    want = "invalid" if v in ("V5", "V11") else "miss"
    assert want == "invalid" or v in ("V7", "V8", "V10")
    for g_s in ((300.0,) * 3, OVER):
        a = judged(g_s, edit=both(failing(200, "aborted"), edit))
        assert a["shared"][1]["checks"][v]["ok"] is False
        assert a["rules"]["b"] == want == a["verdict"]
        assert a["misses"] == (
            ["(b) gateway requests not ok in the shared windows 200 of 1072 > 0.01"]
            if want == "miss"
            else []
        )
    # On valid inputs both are named.
    assert len(judged(OVER, edit=failing(200, "aborted"))["misses"]) == 2


def test_an_error_miss_does_not_stand_without_three_windows_that_sent_what_they_were_given() -> (
    None
):
    """An error miss stands without a TTFT figure only when every window ran and sent what it
    was given: with V1 broken, or with two windows, (b) is not run."""
    over = failing(200, "aborted")
    assert judged(edit=over)["rules"]["b"] == "miss"
    unsent = put(OTHER, "gateway", "sends", "sent", "pass1")
    for a in (judged(edit=both(over, unsent)), judged(edit=over, windows=2)):
        assert a["gates"]["b"]["errors"]["pass"] is False
        assert a["rules"]["b"] == judge.B_NOT_RUN and a["verdict"] == NOT_RUN


@pytest.mark.parametrize(
    ("path", "how", "edit"), UNCOUNTED, ids=[f"{p} {how}" for p, how, _ in UNCOUNTED]
)
def test_a_window_without_a_count_of_a_paths_requests_is_not_run_never_a_pass(
    path: str, how: str, edit: Edit
) -> None:
    """Missing data never counts as a pass: a window that ran without its count is not 0 of 0
    requests, which the other windows would carry within the 1%. In one window or in all
    three (b) is not run, as with its `sends` missing: no re-run, and a miss of another rule
    stands."""
    why = f"shared window 1: the {path} path's measured requests are not counted"
    for a in (judged(edit=edit), judged(every=edit)):
        assert why in a["gates"]["b"]["not_run"] and a["gates"]["b"]["pass"] is False
        assert a["rules"] == {**PASS, "b": judge.B_NOT_RUN} and a["verdict"] == NOT_RUN
        assert load.c10_outcome([a["verdict"]]) == NOT_RUN  # not run again
    assert len(judged(every=edit)["gates"]["b"]["not_run"]) == 3
    # Beside a miss: (b)'s own is not run, as with V1 broken; another rule's stays a miss.
    other = "direct" if path == "gateway" else "gateway"
    for a in (judged(OVER, edit=edit), judged(edit=both(failing(200, "error", path=other), edit))):
        assert a["rules"]["b"] == judge.B_NOT_RUN and a["verdict"] == NOT_RUN
    assert judged(edit=edit, g=500.0)["verdict"] == "miss"


# -- V12 and the product events


def test_a_window_that_did_not_run_is_a_product_event() -> None:
    def not_run(w: dict[str, Any]) -> None:
        w.update(ran=False, why="no ready replica for the direct path")

    a = judged(edit=not_run)
    assert a["product"] == [
        "shared window 1: it did not run (no ready replica for the direct path)"
    ]
    assert a["verdict"] == "miss" and a["rules"]["b"] == judge.B_NOT_RUN
    checks = a["shared"][1]["checks"]
    assert checks["V12"]["ok"] is False
    assert all(c["ok"] is None for v, c in checks.items() if v != "V12")
    # A record that does not say it ran: the same.
    assert judged(edit=gone("ran"))["verdict"] == "miss"


def test_a_gateway_event_in_a_shared_window_is_a_miss_whatever_else_is_invalid() -> None:
    event = put(["gateway CPU-bound: it sat at its CPU limit"], "observer", "product_events")
    a = judged(edit=both(event, put(1, "direct", "client_saturated_count")))
    assert a["product"] == [
        "shared window 1: gateway CPU-bound: it sat at its CPU limit",
    ]
    assert a["verdict"] == "miss"


@pytest.mark.parametrize(("bad", "over"), [(10, False), (11, True)])
def test_the_gateways_5xx_are_read_again_for_the_shared_windows_alone(bad: int, over: bool) -> None:
    """1% of the 1,072 measured requests of the three shared windows, apart from the gateway
    windows', which would dilute it; and a miss whatever the client did."""

    def edit(w: dict[str, Any]) -> None:
        failing(bad, "error")(w)
        w["gateway"]["failed_by_status"] = {"error 502": bad}
        w["direct"]["client_saturated_count"] = 1

    clean = {"counts": {"ok": 5000, "error": 0, "timeout": 0}}
    a = judged(edit=edit, reps_over={("gateway", i): clean for i in range(3)})
    assert a["gates"]["gateway_5xx_rate"] == 0.0
    assert a["gates"]["shared_gateway_5xx_rate"] == pytest.approx(bad / 1072, abs=1e-6)
    assert a["product"] == (
        ["gateway 5xx rate in the shared windows 0.0103 > 0.01"] if over else []
    )
    assert a["verdict"] == ("miss" if over else "invalid")


# ---------------------------------------------------------------------------- the noise rule


def test_the_noise_of_b_is_of_the_shared_windows_differences() -> None:
    """d_i = G_S,i - D_S,i, unrounded; the same formula and the same 10 ms cap. The separate
    windows' differences (5 ms each) enter nothing."""
    g_s, d_s = (300.0, 330.0, 292.0), (295.0, 295.0, 295.0)
    a = judged(g_s, d_s)
    term = a["gates"]["noise"]["terms"]["b.ttft_p95_ms"]
    assert term["d_ms"] == pytest.approx([5.0, 35.0, -3.0])
    assert term["noise_ms"] == pytest.approx(judge.noise_ms([5.0, 35.0, -3.0]))
    assert term["cap_ms"] == judge.GATEWAY_BUDGET_MS == 10.0
    assert 0 < term["miss_ms"] < min(term["noise_ms"], 10.0)
    assert a["rules"] == {**PASS, "b": judge.INCONCLUSIVE}
    assert a["verdict"] == judge.INCONCLUSIVE and term["inconclusive"] is True
    # A flagged input: an easier one keeps the miss a miss, an unknown one makes it invalid.
    for edit, want in ((put(None, "t0_gap_ms"), "miss"),
                       (put(None, "direct", "send_lag_p99_ms"), "invalid")):  # fmt: skip
        flagged = judged(g_s, d_s, edit=edit)
        term = flagged["gates"]["noise"]["terms"]["b.ttft_p95_ms"]
        assert flagged["rules"]["b"] == want == flagged["verdict"]
        assert len(term["flagged_inputs"]) == 1 and term["inconclusive"] is False
    # An input of the separate windows is not (b)'s: it flags nothing here.
    other = judged(g_s, d_s, reps_over={("direct", 1): {"loop_lag_ms": {"p99": 2.9}}})
    assert other["gates"]["noise"]["terms"]["b.ttft_p95_ms"]["flagged_inputs"] == []


# ---------------------------------------------------------------------------- c2's own checks

PAIR_INPUTS: list[tuple[str, dict[str, Any], str]] = [
    ("direct", {"loop_lag_ms": {"p99": 3.5}}, "easier"),
    ("direct", {"loop_lag_ms": {"p99": None}}, "invalid"),
    ("gateway", {"cached_prompt_fraction": 0.015}, "easier"),
    ("direct", {"cached_prompt_fraction": 0.021}, "invalid"),
    ("gateway", {"cached_prompt_fraction": None}, "invalid"),
    ("direct", {"connections": {"requests_in_window": 36, "new_in_window": 8}}, "easier"),
    ("direct", {"invalid": [f"rep 1: {judge.GEN_CPU_LIMIT_REASON}"]}, "easier"),
    ("direct", {"invalid": ["send lag p99 80.0 ms > 50 ms"]}, "invalid"),
    ("gateway", {"invalid": ["client_saturated_count 1 > 0"]}, "invalid"),
]


@pytest.mark.parametrize(("path", "over", "effect"), PAIR_INPUTS)
def test_the_separate_pairs_checks_guard_c2_with_the_same_effects(
    path: str, over: dict[str, Any], effect: str
) -> None:
    """The numbers and effects (b) had on the pair until 2026-12-24, now c2's own list: a
    would-be pass is invalid; a c2 miss stands with an input that only makes it easier. (b)
    is not moved by them, but where V10 reads the direct window's own loop lag."""
    slow = {"out_of_pod": {**path_rep("gateway", 0)["out_of_pod"], "ms": {"n": 36, "p95": 20.0}}}
    a = judged(reps_over={(path, 1): over})
    b = "invalid" if over == {"loop_lag_ms": {"p99": None}} else "pass"
    assert a["rules"]["c2"] == "invalid" and a["rules"]["b"] == b
    assert a["verdict"] == "invalid"
    reps_over = {("gateway", i): dict(slow) for i in range(3)}
    reps_over.setdefault((path, 1), {}).update(over)
    missed = judged(reps_over=reps_over)
    assert missed["rules"]["c2"] == ("miss" if effect == "easier" else "invalid")
    assert missed["rules"]["b"] == b


def test_nothing_in_the_shared_windows_moves_another_rule() -> None:
    """(a), (c), c2, (r), their error limits, the bare arm and their noise terms are the same
    whatever the shared windows hold, or without any."""

    def view(a: dict[str, Any]) -> str:
        others = ("a", "c", "c2", "r", "errors", "gateway_5xx_rate", "bare")
        gates = {k: a["gates"][k] for k in others}
        terms = {k: v for k, v in a["gates"]["noise"]["terms"].items() if not k.startswith("b.")}
        rules = {k: v for k, v in a["rules"].items() if k != "b"}
        return json.dumps([gates, terms, rules, a["pairs"], a["estimates"], a["bounds"]])

    base = view(judged())
    assert view(judged(OVER)) == view(judged(windows=0)) == base
    for _, _, _, edit in BREAKS:
        assert view(judged(edit=edit)) == base


# ---------------------------------------------------------------------------- shown, not judged


@pytest.mark.parametrize(("g", "over"), [(305.0, False), (305.001, True)])
def test_the_separate_windows_form_is_named_over_ten_ms_and_never_judged(
    g: float, over: bool
) -> None:
    a = judged(g=g)
    assert a["verdict"] == "pass" and a["rules"] == PASS and a["misses"] == []
    form = a["gates"]["b_separate_windows"]
    assert form == {
        "judged": False, "gateway": g, "direct": 295.0, "diff_ms": pytest.approx(g - 295.0),
        "budget_ms": 10.0, "over": over, "direct_as_measured": 295.0,
        # These made-up repetitions have no `b_ttft`: the figure is D as measured, and says so.
        "note": "it reads D as measured: a direct repetition has no new-connection record or"
                " figure",
    }  # fmt: skip
    line = judge.separate_form_line(a)
    assert (line is not None) is over
    if line:
        assert "shown, never judged" in line


def test_what_is_recorded_beside_b() -> None:
    beside = judged()["gates"]["b_beside"]
    assert beside["judged"] is False and len(beside["windows"]) == 3
    assert beside["windows"][0] == {
        "index": 0, "gateway_own_ttft_ms": judge.NOT_AVAILABLE,
        "pass_ttft_p95_ms": {"gateway": [300.0, 301.0], "direct": [300.0, 301.0]},
    }  # fmt: skip
    assert beside["c2_form"] == {
        "gateway": 4.0, "direct": 3.0, "diff_ms": 1.0, "not_measured": [],
    }  # fmt: skip


# ---------------------------------------------------------------------------- the rehearsal


def test_the_rehearsal_records_b_from_its_one_window_and_gates_nothing_of_it() -> None:
    a = judged((320.0,), rehearsal=True)
    assert a["verdict"] == "pass" and a["rules"]["b"] == judge.NOT_GATED
    b = a["gates"]["b"]
    assert (b["value"], b["direct"], b["gated"], b["windows"]) == (320.0, 295.0, False, 1)
    term = a["gates"]["noise"]["terms"]["b.ttft_p95_ms"]
    assert (
        term["d_ms"] == pytest.approx([25.0]) and term["noise_ms"] is None
    )  # one window: no noise figure
    # Its window must have run what it was given: else not run, never a pass.
    for kw in ({"windows": 0}, {"edit": put(OTHER, "gateway", "sends", "sent", "pass1")}):
        c = judged(rehearsal=True, **kw)  # type: ignore[arg-type]
        assert c["verdict"] == NOT_RUN and c["rules"]["b"] == judge.B_NOT_RUN


@pytest.mark.parametrize(
    ("v", "name", "effect", "edit"), BREAKS, ids=[f"{v} {n}" for v, n, _, _ in BREAKS]
)
def test_a_reader_of_the_forms_sees_an_invalid_shared_window(
    v: str, name: str, effect: str, edit: Edit
) -> None:
    """Every reason reaches `like_for_like.pairs`, with a pair's fields; those the rehearsal
    applies (all but V7 and V10, as the pair's cache and loop-lag guards) make the attempt
    invalid or not run, and reach `invalid_reasons` too."""
    a = judged(rehearsal=True, edit=edit)
    a["shared"][0]["mock_clock"] = {"shape_held": True}
    forms = load.rehearsal_forms(a, 0)
    entry = forms["like_for_like"]["pairs"][-1]
    assert entry["rep"] == "shared 3"
    why = [f["why"] for f in a["shared"][0]["checks"][v]["found"]]
    assert why and entry["b_easier" if effect == EASIER else "b_invalid"] == why
    if v in ("V7", "V10") and name != "no direct window beside":
        assert a["verdict"] == "pass" and forms["invalid_reasons"] == []
        assert a["shared"][0]["checks"][v]["applied"] is False
    elif effect == NOT_RUN:
        assert forms["verdict"] == NOT_RUN and forms["b"]["not_run"] == why
    elif v != "V10":
        assert forms["verdict"] == "invalid" and set(why) <= set(forms["invalid_reasons"])


def test_the_forms_name_a_lost_mock_shape_and_a_path_over_the_error_limit() -> None:
    def forms(clock: Any, edit: Edit | None = None) -> dict[str, Any]:
        a = judged(rehearsal=True, edit=edit)
        a["shared"][0]["mock_clock"] = clock
        entry: dict[str, Any] = load.rehearsal_forms(a, 0)["like_for_like"]["pairs"][-1]
        return entry

    assert forms({"shape_held": True})["b_invalid"] == []
    for clock in ({"shape_held": False}, None):
        (why,) = forms(clock)["b_invalid"]
        assert "8B C10 shape was not confirmed" in why
    (why,) = forms({"shape_held": True}, failing(11, "aborted"))["b_invalid"]
    assert "not ok over the limit" in why
    # One path not counted and the other over the limit: both are named.
    edit = both(gone("direct", "counts"), failing(11, "aborted"))
    uncounted, over = forms({"shape_held": True}, edit)["b_invalid"]
    assert "not counted" in uncounted and "not ok over the limit" in over


# ---------------------------------------------------------------------------- the whole item


def test_the_70bs_rule_b_is_read_from_its_own_three_shared_windows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Since 2026-12-24 (spec §9 item 41) the 70B has a shared set: three windows of its own
    traces, read by the same rule at the same 10 ms."""
    for name, gateway_ttft, status in (("near", 0.304, "PASS"), ("over", 0.320, "FAIL")):
        ctx, _, _, box = setup(tmp_path / name, monkeypatch, phase="70b")
        box.shared_profiles = [{"gateway": {"ttft": gateway_ttft}}]
        res = run_c10(ctx)
        assert res.status == status, res.notes
        (attempt,) = res.numbers["attempts"]
        assert [(s["index"], s["after_rep"], s["rep"], s["seed"]) for s in attempt["shared"]] == [
            (0, 0, 3, 1435412897), (1, 1, 4, 851590322), (2, 2, 5, 18418030),
        ]  # fmt: skip
        b = attempt["gates"]["b"]
        assert b["windows"] == 3 and b["bound"] == b["direct"] + judge.GATEWAY_BUDGET_MS
        assert judge.GATEWAY_BUDGET_MS == 10.0
        assert attempt["rules"]["b"] == ("pass" if status == "PASS" else "miss")
        shown = res.numbers["shared_windows"]
        assert shown["run"] is True and shown["judged"] is True and shown["rate_req_s"] == 2.0


def test_a_phase_with_no_shared_set_is_not_run_never_a_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from loom_devstack import m4_requests

    monkeypatch.delitem(m4_requests.SHARED_TARGETS, "8b")
    ctx, _, _, _ = setup(tmp_path, monkeypatch)
    res = run_c10(ctx)
    assert res.status == "NOT RUN" and res.numbers["verdict"] == NOT_RUN
    assert any("(b): 0 shared windows, not 3" in n for n in res.notes), res.notes


def test_the_result_line_names_the_separate_form_and_the_verdict_does_not_move(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The separate gateway windows 15 ms over the direct ones, the shared windows 5 ms."""
    ctx, _, _, _ = setup(tmp_path, monkeypatch, {"ttft": 0.310})
    res = run_c10(ctx)
    assert res.status == "PASS", res.notes
    (line,) = [n for n in res.notes if n.startswith("C10 pass; ")]
    assert "the separate windows' gateway TTFT p95 is 15.000 ms over" in line
    ctx, _, _, _ = setup(tmp_path / "b", monkeypatch)
    assert not any("separate windows' gateway TTFT" in n for n in run_c10(ctx).notes)


def test_the_pod_changing_for_a_shared_window_alone_is_a_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k, _, box = setup(tmp_path, monkeypatch)
    replica = k.platform.pools[ctx.model]["replicas"][0]

    def back(data: dict[str, Any]) -> None:
        replica["id"] = "pod1"

    def swap(data: dict[str, Any]) -> None:  # the last bare window: the third shared one next
        if len([c for c in box.bare_calls if c["mode"] == "c10-bare"]) == 1:
            replica["id"] = "pod2"

    box.bare_hook, box.shared_hook = swap, back
    res = run_c10(ctx)
    (attempt,) = res.numbers["attempts"]
    assert [s["pod"] for s in attempt["shared"]] == ["pod2", "pod1", "pod1"]
    assert attempt["verdict"] == "miss"
    assert any("the ready pod changed within the attempt" in p for p in attempt["product"])
