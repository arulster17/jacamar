"""C10's rules (b) and c2 without the direct test client's own handshakes (the owner's
decision by name of 2026-12-25, M4 spec §9 item 43; `m4_c10_judge.own_handshakes`,
`direct_b_ttft`, `out_of_pod`): the direct figure leaves them out as rule (a) does; the
gateway's keeps every connection it waited for; a handshake that is not known is the test
client's fault and never a pass; the limits, the noise formula and the other rules stay.

What the old forms settled and these may not, and the reverse, is written down at the end.
Pure functions, but for the last test's fakes: nothing here is timed.
"""

from __future__ import annotations

import itertools
from pathlib import Path
from typing import Any

import devstack_m4_shared_cases as shared
import pytest
from devstack_m4_c10_kit import NEWCONN_HANDSHAKE_MS, run_c10, setup
from test_devstack_m4_c10_newconn import FIELDS, RTT, at_rank, base, row, table, with_new
from test_devstack_m4_c10_newconn import judged as rule_a
from test_devstack_m4_c10_newconn import measured_ttfts as ttfts
from test_devstack_m4_c10_shared_rule import OVER, PASS, judged

from loom_bench.stats import percentile
from loom_devstack import m4_c10_judge as judge
from loom_devstack.m4_items_load import c10_outcome

Rows = list[dict[str, Any]]


def b_of(rows: Rows, fields: list[str] | None = None) -> dict[str, Any]:
    """`direct_b_ttft` with the rows' own p95 and count, as the summary gives them."""
    t = ttfts(rows)
    return judge.direct_b_ttft(table(rows, fields), percentile(t, 95.0), len(t))


def c2_of(rows: Rows, path: str = "direct") -> tuple[list[float], dict[str, Any]]:
    """c2's values; on the gateway path the log's first byte is each row's own."""
    log = {r["x_request_id"]: r["first_byte_ms"] - (r["wire_ms"] or 0.0) for r in rows}
    return judge.out_of_pod(table(rows), log, path=path)


# ---------------------------------------------------------------------------- the figures


def test_b_s_direct_figure_drops_the_clients_two_round_trips() -> None:
    """The new-connection request at the p95 rank: 400 ms, of which 2 x 30 ms were its own
    handshakes. (b) reads 340, and rule (a)'s figure is the same + (a)'s row rounding."""
    out = b_of(at_rank())
    assert out["as_measured_ms"] == 400.0 and out["source"] == "rows"
    assert out["p95_ms"] == pytest.approx(400.0 - 2 * RTT, abs=1e-9)
    assert (out["new"], out["qualified"], out["kept"], out["client_faults"]) == (1, 1, {}, [])
    a = rule_a(at_rank())
    assert a["p95_ms"] == pytest.approx(out["p95_ms"] + judge.BARE_ROW_ROUNDING_MS, abs=1e-9)


def test_c2_s_direct_value_drops_them_from_the_time_before_the_wire() -> None:
    """65 ms before the wire (2 x 30 of round trips + 5 of work) + 1 ms from the first byte
    to the first token: 66 as measured, 6 without the round trips. A reused connection's
    value is untouched."""
    rows = [
        row(0, sent=0.0, ttft=300.0, conn=0, new=False),
        row(1, sent=10.0, ttft=365.0, conn=1, new=True),
    ]
    assert rows[0]["wire_ms"] == 0.7 and rows[1]["wire_ms"] - rows[1]["sent_ms"] == 65.0
    values, rec = c2_of(rows)
    assert values == pytest.approx([1.7, 6.0]) and "not_measured" not in rec
    own = rec["own_handshakes"]
    assert own["as_measured_ms"]["p95"] == pytest.approx(percentile([1.7, 66.0], 95.0))
    assert rec["ms"]["p95"] == pytest.approx(percentile([1.7, 6.0], 95.0))
    assert (own["new"], own["qualified"], own["client_faults"]) == (1, 1, [])


def test_the_gateway_path_keeps_every_connection() -> None:
    """The same rows read as the gateway path's: a new connection and its min_rtt change
    nothing, and no handshake record is made."""
    rows = with_new(base(3), 400.0)
    kept, rec = c2_of(rows, "gateway")
    reused = [{**r, "new_conn": False} for r in rows]
    assert kept == c2_of(reused, "gateway")[0] and max(kept) == pytest.approx(66.0)
    assert "own_handshakes" not in rec
    # A `b_ttft` on a shared window's gateway side is read by nothing.
    a = judged(OVER, edit=lambda w: w["gateway"].update(b_ttft=shared.b_ttft(1.0)))
    assert a["gates"]["b"]["value"] == 320.0 and a["rules"]["b"] == "miss"


def test_no_more_comes_off_than_the_time_before_the_wire() -> None:
    """Rule (a)'s cap: 2 x min_rtt = 200 ms, but only 65 ms passed before the wire."""
    rows = with_new(base(19), 400.0, rtt=100.0, wire=65.0)
    rows.append(row(50, sent=20_000.0, ttft=500.0, conn=0, new=False))
    out = b_of(rows)
    assert out["p95_ms"] == pytest.approx(400.0 - 65.0, abs=1e-9)
    assert out["taken_off_max_ms"] == 65.0
    values, rec = c2_of(rows)
    assert values[-2] == pytest.approx(1.0)  # the first byte to the first token is left
    assert rec["own_handshakes"]["taken_off_max_ms"] == 65.0


def test_a_connection_the_client_did_not_have_to_open_keeps_its_time() -> None:
    """As in rule (a): with an earlier connection idle for 100 ms at the send, the new one
    is not the client's own cost. The time stays, counted by reason; it is known, so it is
    no fault of the client."""
    idle = row(200, sent=0.0, ttft=50.0, conn=3, new=True, done=9_900.0, warmup=True)
    rows = [idle, *at_rank()]
    out = b_of(rows)
    assert out["p95_ms"] == 400.0 and out["source"] == "as measured"
    assert list(out["kept"]) == ["earlier connection 3 idle 100.000 ms"]
    assert out["client_faults"] == [] and out["p95_ms"] == rule_a(rows)["p95_ms"]
    assert max(c2_of(rows)[0]) == pytest.approx(66.0)


def test_with_no_new_connection_the_figure_is_the_summarys_own() -> None:
    p95 = percentile(ttfts(base()), 95.0) + 0.0004  # the summary's own, unrounded
    out = judge.direct_b_ttft(table(base()), p95, 21)
    assert out["p95_ms"] == p95 and out["source"] == "as measured"
    none = judge.direct_b_ttft(table(base()), None, 21)
    assert none["p95_ms"] is None and none["client_faults"] == []  # (b) is then not run


# ---------------------------------------------------------------------------- the faults


def changed(**over: Any) -> Rows:
    return [{**r, **over} if r["conn"] == 7 else r for r in at_rank()]


FAULTS: list[tuple[str, dict[str, Any]]] = [
    ("no min_rtt", {"min_rtt_ms": None}),
    ("no min_rtt", {"min_rtt_ms": float("nan")}),
    ("no wire time", {"wire_ms": None}),
    ("no wire time", {"wire_ms": 9_999.0}),  # 1 ms before its send
    ("its new connection not named", {"conn": None}),
    ("no record of whether it opened a connection", {"new_conn": None}),
]


@pytest.mark.parametrize(("why", "over"), FAULTS)
def test_a_handshake_that_is_not_known_is_the_clients_fault(why: str, over: dict[str, Any]) -> None:
    """The whole TTFT counts, as in rule (a). There that is the strict side; here it is the
    easy one, so the record names the fault."""
    out = b_of(changed(**over))
    fault = f"the direct client's own handshake not known on 1 measured request(s): {why}"
    assert out["p95_ms"] == 400.0 and out["client_faults"] == [fault]
    values, rec = c2_of(changed(**over))
    assert rec["own_handshakes"]["client_faults"] == [fault]
    # With no wire time c2 has no value for the request at all: not run, as before.
    assert ("not_measured" in rec) is (over.get("wire_ms", 0) is None)
    if "wire_ms" not in over:
        assert max(values) == pytest.approx(66.0)  # whole


def after(**over: Any) -> Rows:
    """`at_rank` after one more warm-up request, on a connection of its own, changed so."""
    warm = row(200, sent=9_000.0, ttft=50.0, conn=3, new=True, done=9_900.0, warmup=True)
    return [{**warm, **over}, *at_rank()]


EARLIER: list[tuple[str, Rows]] = [
    ("an earlier request failed on a connection not named",
     after(status="error", conn=None, new_conn=None, first_token_ms=None)),
    ("an earlier connection idle (no end)", after(done_ms=None)),
    # Its new connection is one that an earlier request of the rows had used already.
    ("its connection used before", changed(conn=0)),
]  # fmt: skip


@pytest.mark.parametrize(("why", "rows"), EARLIER, ids=["failed", "no end", "used before"])
def test_an_earlier_connection_that_is_not_known_is_the_clients_fault_too(
    why: str, rows: Rows
) -> None:
    """One warm-up request that failed before its headers, or has no end, or a new connection
    that had carried a request before (review of PR #211, finding 1): whether the later
    request had to open its connection is not known. Its
    handshake stays in, the easy side for (b) and c2, so the direct figure never rises
    unflagged, and no pass rests on it. Rule (a) reads the whole TTFT, as before."""
    known = b_of(at_rank())
    out = b_of(rows)
    fault = f"the direct client's own handshake not known on 1 measured request(s): {why}"
    assert out["p95_ms"] == 400.0 > known["p95_ms"] and out["client_faults"] == [fault]
    values, rec = c2_of(rows)
    assert max(values) == pytest.approx(66.0)
    assert rec["own_handshakes"]["client_faults"] == [fault]
    assert rule_a(rows)["p95_ms"] == 400.0 and "client_faults" not in rule_a(rows)

    def window(w: dict[str, Any]) -> None:
        w["direct"]["b_ttft"] = out

    a = judged((390.0,) * 3, (400.0,) * 3, edit=window, g=300.0)
    assert a["rules"]["b"] == "invalid" and a["shared"][1]["checks"]["V5"]["ok"] is False
    assert judged((420.0,) * 3, (400.0,) * 3, edit=window)["rules"]["b"] == "miss"


@pytest.mark.parametrize("rows", ["no table", "a field missing", "another count"])
def test_rows_that_cannot_be_read_are_the_clients_fault(rows: str) -> None:
    fields = [f for f in FIELDS if f != "min_rtt_ms"]
    t = None if rows == "no table" else table(at_rank(), fields if "field" in rows else None)
    out = judge.direct_b_ttft(t, 400.0, 20 if rows == "another count" else 21)
    assert out["p95_ms"] == 400.0 and out["source"] == "fallback"
    (fault,) = out["client_faults"]
    assert fault == f"the direct client's own handshakes not known: {out['reason']}"


def c2_reps(gateway: float, direct: float, *faults: str) -> dict[tuple[str, int], dict[str, Any]]:
    """Each repetition's c2 record: the p95s given, `faults` on the direct client's in
    repetition 1."""
    return {
        (path, n): {
            "out_of_pod": {
                "path": path, "population": 36, "joined": 36, "missing": 0,
                "ms": {"n": 36, "p95": p95},
                **shared.own_handshakes(path, *(faults if n == 1 else ())),
            }
        }
        for path, p95 in (("gateway", gateway), ("direct", direct))
        for n in range(3)
    }  # fmt: skip


def test_the_fault_is_never_a_pass_of_c2_and_its_miss_stands() -> None:
    a = judged(reps_over=c2_reps(5.0, 3.0, "not known"))
    assert a["rules"] == {**PASS, "c2": "invalid"} and a["verdict"] == "invalid"
    assert a["invalid_reasons"] == ["rep 1: not known"]
    missed = judged(reps_over=c2_reps(14.0, 3.0, "not known"))
    assert missed["rules"]["c2"] == missed["verdict"] == "miss"
    no_record = c2_reps(5.0, 3.0)
    del no_record["direct", 2]["out_of_pod"]["own_handshakes"]
    b = judged(reps_over=no_record)
    assert b["rules"]["c2"] == "invalid"
    assert b["invalid_reasons"] == ["rep 2: no record of the direct client's own handshakes"]


def test_a_miss_with_the_fault_is_never_inconclusive() -> None:
    """1 ms over with a noise of 4 ms: inconclusive on known handshakes, a miss with one not
    known (the noise rule's flagged inputs, unchanged)."""
    g_s = (299.0, 306.0, 313.0)

    def fault(w: dict[str, Any]) -> None:
        w["direct"]["b_ttft"]["client_faults"] = ["not known"]

    assert judged(g_s)["rules"]["b"] == judge.INCONCLUSIVE
    assert judged(g_s, edit=fault)["rules"]["b"] == "miss"


def test_in_the_rehearsal_the_fault_makes_the_attempt_invalid() -> None:
    def fault(w: dict[str, Any]) -> None:
        w["direct"]["b_ttft"]["client_faults"] = ["not known"]

    a = judged((300.0,), (295.0,), rehearsal=True, edit=fault)
    assert a["verdict"] == "invalid" and a["invalid_reasons"] == ["shared window 0: not known"]


def test_a_fault_beside_a_rule_not_run_makes_the_attempt_invalid() -> None:
    """Written down (review of PR #211, finding 2): the verdict's order puts an invalid input
    before a rule not run, so a window that did not send what it was given (V1) and also has
    the fault is run again, once, where V1 alone is NOT RUN. Any "easier" check does the
    same. The second attempt is judged on its own: not run again is NOT RUN, never a pass."""

    def unsent(w: dict[str, Any]) -> None:
        w["gateway"]["sends"]["sent"]["pass1"]["sha256"] = "other"

    def both(w: dict[str, Any]) -> None:
        unsent(w)
        w["direct"]["b_ttft"]["client_faults"] = ["not known"]

    def both_v9(w: dict[str, Any]) -> None:
        unsent(w)
        w["gateway_idle_before_s"] = None

    alone, first = judged(edit=unsent), judged(edit=both)
    assert alone["verdict"] == judge.NOT_RUN and first["rules"]["b"] == judge.B_NOT_RUN
    assert first["verdict"] == judged(edit=both_v9)["verdict"] == "invalid"
    assert c10_outcome([alone["verdict"]]) == judge.NOT_RUN
    assert c10_outcome([first["verdict"]]) is None  # run again
    assert c10_outcome([first["verdict"], alone["verdict"]]) == judge.NOT_RUN


# ---------------------------------------------------------------------------- the verdict


def own_out(*p95s: float) -> Any:
    """Shared window i's direct figure without the client's own handshakes."""
    left = iter(p95s)

    def edit(w: dict[str, Any]) -> None:
        whole = w["direct"]["b_ttft"]["p95_ms"]
        w["direct"]["b_ttft"] = shared.b_ttft(next(left), whole=whole)

    return edit


def test_b_and_its_noise_read_the_new_direct_figures() -> None:
    """D_S 295 as measured, 285, 283 and 281 without the client's own handshakes: the bound,
    the three differences and the verdict follow; 295 is recorded beside."""
    d_s = (285.0, 283.0, 281.0)
    a = judged((294.0,) * 3, every=own_out(*d_s))
    b, term = a["gates"]["b"], a["gates"]["noise"]["terms"]["b.ttft_p95_ms"]
    combined = judge.estimate(d_s)
    assert combined is not None and b["direct"] == combined["mean"]
    assert b["bound"] == combined["mean"] + 10.0 and b["direct_as_measured"] == 295.0
    assert term["d_ms"] == pytest.approx([9.0, 11.0, 13.0])
    assert term["noise_ms"] == pytest.approx(2 / 3**0.5) and term["cap_ms"] == 10.0
    # 1 ms over, inside its noise.
    assert term["miss_ms"] == pytest.approx(1.0, abs=0.01) and a["rules"]["b"] == "inconclusive"
    assert judged((294.0,) * 3)["rules"]["b"] == "pass"  # as measured, the old form: 1 ms under


def test_a_record_above_the_summary_never_raises_the_bound() -> None:
    a = judged(every=lambda w: w["direct"].update(b_ttft=shared.b_ttft(900.0)))
    assert a["gates"]["b"]["direct"] == 295.0


def test_leaving_the_handshakes_out_is_never_looser() -> None:
    """On the same data the new forms pass nothing that the old ones did not: the direct
    figure can only fall. Over gateway and direct figures around the limit, (b) and c2 apart.
    An old miss may become inconclusive or the reverse, since the noise moves too."""
    for g, off in itertools.product((290.0, 300.0, 305.0, 306.0, 320.0), (0.0, 4.0, 30.0)):
        old = judged((g,) * 3)["rules"]["b"]
        new = judged((g,) * 3, every=own_out(*(295.0 - off,) * 3))["rules"]["b"]
        assert old == "pass" or new != "pass", (g, off)
    for g2, off in itertools.product((5.0, 60.0, 90.0), (0.0, 4.0, 70.0)):
        old = judged(reps_over=c2_reps(g2, 78.0))["rules"]["c2"]
        new = judged(reps_over=c2_reps(g2, 78.0 - off))["rules"]["c2"]
        assert old == "pass" or new != "pass", (g2, off)


# ---------------------------------------------------------------------------- what each sees


def test_c2_sees_a_gateway_fault_that_the_clients_own_handshakes_hid() -> None:
    """The 70B's shape with the gateway's spare connections: the direct client's handshakes
    sit at c2's p95 (78 ms as measured, 6 without them), the gateway waits for none. 40 ms
    lost in the gateway (48 in all): the old form reads 30 ms under and passes."""
    assert judged(reps_over=c2_reps(48.0, 78.0))["rules"]["c2"] == "pass"
    assert judged(reps_over=c2_reps(48.0, 6.0))["rules"]["c2"] == "miss"


def test_an_old_miss_can_only_become_inconclusive_never_a_pass() -> None:
    """What the old form could settle and the new one may not, written down: the noise rule
    reads the new figures too. With the client's handshakes at c2's p95 in one repetition
    only, taking them out moves that repetition alone, so the noise grows (here from 0 to
    16.7 ms) and a miss of 9.6 ms is inside it: INCONCLUSIVE where the old form missed. It
    is measured again, never passed."""
    old, own = (10.0, 100.0, 100.0), (10.0, 100.0, 50.0)

    def reps(direct: tuple[float, ...]) -> dict[tuple[str, int], dict[str, Any]]:
        out = c2_reps(0.0, 0.0)
        for n in range(3):
            out["gateway", n]["out_of_pod"]["ms"]["p95"] = old[n] + 6.03
            out["direct", n]["out_of_pod"]["ms"]["p95"] = direct[n]
        return out

    assert judged(reps_over=reps(old))["rules"]["c2"] == "miss"
    a = judged(reps_over=reps(own))
    assert a["rules"]["c2"] == a["verdict"] == judge.INCONCLUSIVE
    term = a["gates"]["noise"]["terms"]["c2.out_of_pod_p95_ms"]
    assert term["noise_ms"] == pytest.approx(50 / 3) and 9.0 < term["miss_ms"] < 10.0


def test_c2_whose_direct_figure_falls_to_nothing_is_not_run_never_a_pass() -> None:
    """The other loss (review of PR #211, finding 4): each direct request spent 70 ms before
    the wire, all of it taken off (2 x 40 ms, capped), and its first byte was its first
    token. A p95 of 0 has no geometric mean, so c2 is not run where the old form missed
    (150 against 70 + 10)."""
    rows = [
        row(i, sent=10.0 * i, ttft=300.0, conn=i, new=True, rtt=40.0, wire=70.0, done=1e9)
        for i in range(5)
    ]
    for r in rows:
        r["first_byte_ms"] = r["first_token_ms"]
    values, rec = c2_of(rows)
    assert values == [0.0] * 5 and rec["own_handshakes"]["as_measured_ms"]["p95"] == 70.0
    reps = c2_reps(150.0, 70.0)
    assert judged(reps_over=reps)["verdict"] == "miss"
    for n in range(3):
        reps["direct", n]["out_of_pod"] = rec
    a = judged(reps_over=reps)
    assert a["rules"]["c2"] == judge.C2_NOT_RUN and a["verdict"] == judge.NOT_RUN


# ---------------------------------------------------------------------------- the driver


def test_the_driver_hands_both_rules_their_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End to end on the kit's fakes: in every direct repetition and shared window the slowest
    measured request opened its own connection (65 ms before the wire, a min_rtt of 30 ms).
    (b) and c2 read the direct path without its 60 ms, and the figures as measured stand
    beside."""
    ctx, _, _, box = setup(tmp_path, monkeypatch)
    box.direct_profiles = [{"row_newconn_rank": True}]
    box.shared_profiles = [{"direct": {"row_newconn_rank": True}}]
    res = run_c10(ctx)
    (attempt,) = res.numbers["attempts"]
    cut = 2 * 30.0
    assert cut < NEWCONN_HANDSHAKE_MS
    for w in attempt["shared"]:
        own = w["direct"]["b_ttft"]
        assert own["qualified"] >= 1 and own["taken_off_max_ms"] == pytest.approx(cut)
        assert own["p95_ms"] < own["as_measured_ms"] and own["client_faults"] == []
        assert w["checks"]["V5"]["ok"] is True and "b_ttft" not in w["gateway"]
    b = attempt["gates"]["b"]
    figures = judge.estimate([w["direct"]["b_ttft"]["p95_ms"] for w in attempt["shared"]])
    assert figures is not None and b["direct"] == figures["mean"] < b["direct_as_measured"]
    for r in attempt["reps"]:
        if r["path"] == "direct":
            own = r["out_of_pod"]["own_handshakes"]
            assert own["qualified"] == 1 and own["client_faults"] == []
            assert r["out_of_pod"]["ms"]["p95"] <= own["as_measured_ms"]["p95"]
    assert attempt["gates"]["c2"]["direct"] <= attempt["gates"]["c2"]["direct_as_measured"]
