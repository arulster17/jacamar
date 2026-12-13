"""Rule (a)'s direct TTFT figure without the direct test client's own new-connection cost
(`m4_c10_judge.direct_a_ttft`; the owner's answer of 2026-12-12T23:41:01Z, "1. Take the
test client's own new-connection cost out of rule (a).", the design newconn-final; DRAFT,
proposed in the package, NOT approved).

Per direct repetition, a measured request (not warm-up, ok, with a first token) QUALIFIES
when its row has `new_conn`, its connection was first used by it, `min_rtt_ms` and
`wire_ms` are numbers with `wire_ms >= sent_ms`, and at its send every connection the
client had opened earlier was carrying another request or was last used 60 s or more
before (the client's own keep-alive expiry), and no earlier request that failed before its
headers (a row with no connection and a status not ok, warm-up included) ended less than
60 s before the send or never (one still in flight at the send was carrying; an earlier
request without a finite end makes its named connection idle unless another of its
requests is carrying at the send). A qualifying request
counts its TTFT less min(2 x min_rtt, wire - sent); every other request its whole TTFT.
The figure is the summary's TTFT p95 when none qualifies, else the smaller of it and the
values' p95 + the rows' rounding; any doubt about the rows gives the summary's p95 (the
stricter figure).
"""

from __future__ import annotations

import random
from typing import Any

import pytest

from loom_bench.stats import percentile
from loom_devstack import m4_c10_direct as direct
from loom_devstack import m4_c10_judge as judge

FIELDS = list(direct.REQUEST_FIELDS)
RTT = 30.0  # ms: each connection's min_rtt in these tables


def row(
    i: int, *, sent: float, ttft: float, conn: int | None, new: bool, done: float | None = None,
    wire: float | None = None, rtt: float | None = RTT, warmup: Any = False,
    status: str = "ok",
) -> dict[str, Any]:  # fmt: skip
    """One request's row: `wire` is the time before the wire (wire - sent), default the
    two handshake round trips + 5 ms on a new connection, 0.7 ms on a reused one."""
    w = (2 * RTT + 5.0 if new else 0.7) if wire is None else wire
    return {
        "request_id": f"r{i}", "x_request_id": f"x{i}", "status": status, "http_status": 200,
        "warmup": warmup, "scheduled_ms": sent, "sent_ms": sent, "wire_ms": sent + w,
        "headers_ms": sent + ttft - 1, "first_byte_ms": sent + ttft - 1,
        "first_token_ms": sent + ttft, "last_token_ms": sent + ttft + 100,
        "done_ms": sent + ttft + 100 if done is None else done, "prompt_tokens": 10,
        "completion_tokens": 5, "cached_tokens": 0, "new_conn": new, "conn": conn,
        "min_rtt_ms": rtt,
    }  # fmt: skip


def table(rows: list[dict[str, Any]], fields: list[str] | None = None) -> dict[str, Any]:
    f = FIELDS if fields is None else fields
    return {"fields": f, "rows": [[r.get(k) for k in f] for r in rows]}


def measured_ttfts(rows: list[dict[str, Any]]) -> list[float]:
    return [
        r["first_token_ms"] - r["sent_ms"]
        for r in rows
        if r["warmup"] is False and r["status"] == "ok" and r["first_token_ms"] is not None
    ]


def judged(rows: list[dict[str, Any]], p95: float | None = None) -> dict[str, Any]:
    """`direct_a_ttft` with the rows' own p95 and count, as the summary gives them."""
    t = measured_ttfts(rows)
    return judge.direct_a_ttft(table(rows), percentile(t, 95.0) if p95 is None else p95, len(t))


def base(n: int = 21) -> list[dict[str, Any]]:
    """`n` measured requests reusing connection 0 (opened by a warm-up request that is
    still carrying at every send), TTFTs 200 + i ms: with 21 rows the p95 is exactly the
    second slowest (rank 0.95 x 20 = 19)."""
    rows = [row(100, sent=0.0, ttft=50.0, conn=0, new=True, done=1e9, warmup=True)]
    rows += [row(i, sent=10.0 * (i + 1), ttft=200.0 + i, conn=0, new=False) for i in range(n)]
    return rows


def with_new(rows: list[dict[str, Any]], ttft: float, **kw: Any) -> list[dict[str, Any]]:
    """`rows` with one more measured request on a new connection (conn 7) sent after them:
    every earlier connection (conn 0) is carrying (its warm-up request ends at 1e9)."""
    return [*rows, row(99, sent=10_000.0, ttft=ttft, conn=7, new=True, **kw)]


def test_no_new_connection_row_gives_the_summarys_p95_exactly() -> None:
    rows = base()
    p95 = percentile(measured_ttfts(rows), 95.0) + 0.0004  # the summary's own, unrounded
    out = judged(rows, p95)
    assert out["p95_ms"] == p95 and out["source"] == "as measured"
    assert out["new"] == 0 and out["qualified"] == 0 and out["measured"] == 21


def at_rank() -> list[dict[str, Any]]:
    """21 measured requests: 19 reused at 200..218, the new-connection one at 400 and a
    reused one at 500, so the new-connection request is the p95 (rank 0.95 x 20 = 19)."""
    late = row(50, sent=20_000.0, ttft=500.0, conn=0, new=False)
    return [*with_new(base(19), 400.0), late]


def test_a_qualifying_row_at_the_p95_rank_drops_by_exactly_two_round_trips() -> None:
    rows = at_rank()
    t = measured_ttfts(rows)
    assert sorted(t)[19] == 400.0 and percentile(t, 95.0) == 400.0
    out = judged(rows)
    assert out["source"] == "rows" and out["qualified"] == 1 and out["new"] == 1
    # 400 - 60 = 340 is still above every other but the 500: the p95 is exactly 340.
    assert out["p95_ms"] == pytest.approx(400.0 - 2 * RTT + judge.BARE_ROW_ROUNDING_MS, abs=1e-9)
    assert out["taken_off_total_ms"] == pytest.approx(2 * RTT)
    assert out["taken_off_max_ms"] == pytest.approx(2 * RTT)
    # Above the p95 rank (the slowest of 21) it moves nothing: the summary's p95 exactly
    # (the smaller of it and the rows' p95 + the rounding).
    above = with_new(base(20), 300.0)
    p95 = percentile(measured_ttfts(above), 95.0)
    out2 = judged(above, p95)
    assert out2["qualified"] == 1 and out2["p95_ms"] == p95


def test_a_slow_handshake_keeps_all_but_the_two_round_trips() -> None:
    """The pod proxy's accept and TLS work stay in (a): wire - sent = 2 x RTT + 300 ms."""
    rows = at_rank()
    rows[-2] = {**rows[-2], "wire_ms": rows[-2]["sent_ms"] + 2 * RTT + 300.0}
    out = judged(rows)
    assert out["taken_off_max_ms"] == pytest.approx(2 * RTT)  # 300 ms of it stays
    assert out["p95_ms"] == pytest.approx(400.0 - 2 * RTT + judge.BARE_ROW_ROUNDING_MS)


def test_the_cut_is_never_more_than_the_time_before_the_wire() -> None:
    rows = at_rank()
    rows[-2] = {**rows[-2], "wire_ms": rows[-2]["sent_ms"] + 1.0}  # 2 x RTT (60) > 1 ms
    out = judged(rows)
    assert out["qualified"] == 1 and out["taken_off_max_ms"] == pytest.approx(1.0)
    assert out["p95_ms"] == pytest.approx(400.0 - 1.0 + judge.BARE_ROW_ROUNDING_MS)


@pytest.mark.parametrize(
    ("kw", "reason"),
    [
        ({"rtt": None}, "no min_rtt"),
        ({"wire": -1.0}, "no wire time"),  # the wire before the send
    ],
)
def test_without_its_numbers_a_new_connection_row_keeps_its_whole_ttft(
    kw: dict[str, Any], reason: str
) -> None:
    rows = with_new(base(20), 300.0, **kw)
    out = judged(rows)
    assert out["qualified"] == 0 and out["new"] == 1 and out["kept"] == {reason: 1}
    assert out["source"] == "as measured"
    assert out["p95_ms"] == percentile(measured_ttfts(rows), 95.0)


def test_without_a_wire_time_a_new_connection_row_keeps_its_whole_ttft() -> None:
    rows = with_new(base(20), 300.0)
    rows[-1]["wire_ms"] = None
    out = judged(rows)
    assert out["qualified"] == 0 and out["kept"] == {"no wire time": 1}


def test_an_earlier_connection_idle_at_the_send_keeps_the_whole_ttft() -> None:
    """Connection 0's last request ended 5 ms before the new connection's send (the pool
    had an idle connection: closed by the other end, or not yet back): not the client's
    own cost. Idle 60 s or more (the client's own expiry): it qualifies. An earlier
    request with no end never makes its connection carrying."""

    def rows_idle(gap_ms: float, done: float | None = 1.0) -> list[dict[str, Any]]:
        rows = [row(i, sent=10.0 * i, ttft=200.0 + i, conn=0, new=False) for i in range(20)]
        send = max(r["done_ms"] for r in rows) + gap_ms  # connection 0 idle since its end
        if done is None:
            rows[-1]["done_ms"] = None
        return [*rows, row(99, sent=send, ttft=300.0, conn=7, new=True)]

    idle = judged(rows_idle(5.0))
    assert idle["qualified"] == 0
    ((reason, count),) = idle["kept"].items()
    assert reason.startswith("earlier connection 0 idle 5.000 ms") and count == 1
    expired = judged(rows_idle(judge.A_IDLE_EXPIRY_MS))
    assert expired["qualified"] == 1
    just_under = judged(rows_idle(judge.A_IDLE_EXPIRY_MS - 0.001))
    assert just_under["qualified"] == 0
    # The last request on connection 0 with no end: not carrying (its end not known), and
    # its other requests ended 5 ms before: kept whole.
    no_end = judged(rows_idle(5.0, done=None))
    assert no_end["qualified"] == 0


def test_an_earlier_connection_whose_only_request_has_no_end_is_not_carrying() -> None:
    rows = [row(0, sent=0.0, ttft=200.0, conn=0, new=True, warmup=True)]
    rows[0]["done_ms"] = None  # its only request has no end
    rows += [row(i, sent=10.0 * i, ttft=200.0 + i, conn=1, new=i == 1, done=1e9)
             for i in range(1, 21)]  # fmt: skip
    rows.append(row(99, sent=5_000.0, ttft=300.0, conn=7, new=True))
    out = judged(rows)
    assert any(k.startswith("earlier connection 0 idle (no end)") for k in out["kept"])
    assert out["qualified"] == 0


def test_new_conn_on_a_connection_used_before_keeps_its_whole_ttft() -> None:
    rows = base(20)
    rows.append(row(99, sent=10_000.0, ttft=300.0, conn=0, new=True))  # conn 0 used before
    out = judged(rows)
    assert out["qualified"] == 0 and out["kept"] == {"its connection used before": 1}


def test_ok_rows_without_a_connection_never_count_as_an_earlier_connection() -> None:
    """A row with no connection but status ok is no earlier connection (a failed one is:
    `test_an_unnamed_failure_keeps_the_whole_ttft_unless_expired_or_not_earlier`)."""
    rows = base(20)
    rows.append(row(98, sent=9_000.0, ttft=250.0, conn=None, new=False, done=9_001.0))
    rows = with_new(rows, 300.0)
    out = judged(rows)
    assert out["qualified"] == 1


def failed_before(
    send: float, gap_ms: float | None, *, named: bool, sent: float | None = None,
    warmup: bool = False,
) -> dict[str, Any]:  # fmt: skip
    """An earlier request that failed `gap_ms` before `send` (None: no end) on a fresh
    connection. `named`: its headers came back first (a 5xx), so the row names its
    connection (conn 5, `new_conn`); else it failed before its headers and the transport
    never named it (the direct client's row: no connection, no `new_conn`, no wire time,
    no min_rtt)."""
    s0 = send - 100.0 if sent is None else sent
    r = row(97, sent=s0, ttft=50.0, conn=5 if named else None, new=named, status="error",
            done=None if gap_ms is None else send - gap_ms, warmup=warmup,
            rtt=RTT if named else None)  # fmt: skip
    if gap_ms is None:  # `row` fills a missing end in; this one has none (code-r3)
        r["done_ms"] = None
    if not named:
        r.update(new_conn=None, wire_ms=None)
    return r


def with_failed(failed: dict[str, Any]) -> list[dict[str, Any]]:
    """`at_rank()`'s rows with `failed` sent before the new-connection request (sent at
    10 000 ms; the p95 rank): the failed request is not measured (not ok)."""
    rows = at_rank()
    return [*rows[:-2], failed, *rows[-2:]]


def test_an_earlier_failure_on_a_connection_named_or_not_keeps_the_whole_ttft() -> None:
    """Review of 2026-12-12 (code-r2; probe1b's pair): an earlier request on a fresh
    connection failed 8 ms before the new-connection request's send. With its headers
    back first (a 5xx) its row names connection 5, idle 8 ms at the send; failed before
    its headers, its row names no connection. Both keep the whole TTFT (400 ms, the p95):
    the same verdict."""
    named = judged(with_failed(failed_before(10_000.0, 8.0, named=True)))
    assert named["qualified"] == 0 and named["kept"] == {"earlier connection 5 idle 8.000 ms": 1}
    unnamed = judged(with_failed(failed_before(10_000.0, 8.0, named=False)))
    assert unnamed["qualified"] == 0
    assert unnamed["kept"] == {"an earlier request failed on a connection not named": 1}
    assert named["p95_ms"] == unnamed["p95_ms"] == 400.0
    assert named["source"] == unnamed["source"] == "as measured"


@pytest.mark.parametrize(
    ("gap_ms", "sent", "warmup", "qualifies"),
    [
        (None, None, False, False),  # no end: kept whole
        (judge.A_IDLE_EXPIRY_MS - 0.001, 9_900.0 - 60_000.0, False, False),
        (8.0, None, True, False),  # a warm-up request counts too
        (judge.A_IDLE_EXPIRY_MS, 9_900.0 - 60_000.0, False, True),  # the client's own expiry
        (8.0, 10_000.0, False, True),  # sent at the same time, not earlier
        # Still in flight at the send (sent 100 ms before, ended 50 ms after): carrying,
        # as a named connection carrying a request is (review of 2026-12-12, code-r3; the
        # package's "sent before its send, done after it"). Every named connection is
        # carrying too (connection 0's warm-up request ends at 1e9), so it qualifies.
        (-50.0, None, False, True),
    ],
)
def test_an_unnamed_failure_keeps_the_whole_ttft_unless_expired_or_not_earlier(
    gap_ms: float | None, sent: float | None, warmup: bool, qualifies: bool
) -> None:
    failed = failed_before(10_000.0, gap_ms, named=False, sent=sent, warmup=warmup)
    out = judged(with_failed(failed))
    assert out["qualified"] == int(qualifies), out
    if qualifies:
        assert out["p95_ms"] == pytest.approx(400.0 - 2 * RTT + judge.BARE_ROW_ROUNDING_MS)
    else:
        assert out["kept"] == {"an earlier request failed on a connection not named": 1}
        assert out["p95_ms"] == 400.0


def test_an_unnamed_failure_in_flight_still_lets_an_idle_named_connection_keep_it_whole() -> None:
    """The in-flight unnamed failure only stops being a reason by itself: an idle named
    connection at the same send still keeps the request whole (code-r3)."""
    rows = with_failed(failed_before(10_000.0, -50.0, named=False))
    rows.insert(-2, row(96, sent=9_000.0, ttft=20.0, conn=4, new=True, done=9_995.0,
                        warmup=True))  # fmt: skip
    out = judged(rows)
    assert out["qualified"] == 0 and out["kept"] == {"earlier connection 4 idle 5.000 ms": 1}
    assert out["p95_ms"] == 400.0


def rows_with_conn3(*extra: dict[str, Any]) -> list[dict[str, Any]]:
    """`at_rank()` with warm-up rows on connection 3 sent before the new-connection
    request (sent at 10 000 ms, the p95 rank)."""
    rows = at_rank()
    return [*rows[:-2], *extra, *rows[-2:]]


def test_a_named_connection_with_any_earlier_request_without_a_finite_end_is_idle() -> None:
    """Review of 2026-12-12 (code-r3, probe_newconn.py cases 2 and 3): connection 3 with one
    request ended 70 s before the send and a later one sent 10 s before with no end was
    used within 60 s: idle (no end), never expired. An infinite or NaN end is no end: never
    carrying, never a gap."""
    old = row(90, sent=10_000.0 - 70_100.0, ttft=20.0, conn=3, new=True, warmup=True,
              done=10_000.0 - 70_000.0)  # fmt: skip
    for end in (None, float("inf"), float("nan")):
        late = row(91, sent=10_000.0 - 10_000.0, ttft=20.0, conn=3, new=False, warmup=True)
        late["done_ms"] = end
        out = judged(rows_with_conn3(old, late))
        assert out["qualified"] == 0, (end, out)
        assert out["kept"] == {"earlier connection 3 idle (no end)": 1}, (end, out)
        assert out["p95_ms"] == 400.0
    # Its only request with an infinite end: idle (no end), not carrying.
    only = row(92, sent=9_000.0, ttft=20.0, conn=3, new=True, warmup=True)
    only["done_ms"] = float("inf")
    out = judged(rows_with_conn3(only))
    assert out["qualified"] == 0 and out["kept"] == {"earlier connection 3 idle (no end)": 1}


def test_a_named_connection_carrying_a_request_is_carrying_whatever_its_no_end_rows() -> None:
    """Carrying is tested first (review of 2026-12-12, review-package-r3; the design's part
    7, "a connection is carrying when one of its rows has sent_ms < s < done_ms"): with one
    request sent before the send and done after it, connection 3 is carrying though another
    of its earlier requests has no finite end (None, infinity or NaN), and the request
    qualifies. The row with no end still never makes the connection carrying by itself
    (`test_a_named_connection_with_any_earlier_request_without_a_finite_end_is_idle`)."""
    for end in (None, float("inf"), float("nan")):
        no_end = row(93, sent=500.0, ttft=20.0, conn=3, new=True, warmup=True)
        no_end["done_ms"] = end
        carrying = row(94, sent=9_000.0, ttft=20.0, conn=3, new=False, warmup=True,
                       done=12_000.0)  # fmt: skip
        out = judged(rows_with_conn3(no_end, carrying))
        assert out["qualified"] == 1 and out["kept"] == {}, (end, out)
        assert out["p95_ms"] == pytest.approx(400.0 - 2 * RTT + judge.BARE_ROW_ROUNDING_MS)
        # Without the carrying request: idle (no end), kept whole.
        alone = judged(rows_with_conn3(no_end))
        assert alone["qualified"] == 0, (end, alone)
        assert alone["kept"] == {"earlier connection 3 idle (no end)": 1}
        # The carrying request done before the send: not carrying, and the row with no end
        # makes the connection idle (no end), never expired.
        ended = {**carrying, "done_ms": 9_500.0}
        out = judged(rows_with_conn3(no_end, ended))
        assert out["qualified"] == 0 and out["kept"] == {"earlier connection 3 idle (no end)": 1}


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("wire_ms", float("nan"), "no wire time"),
        ("wire_ms", float("inf"), "no wire time"),
        ("min_rtt_ms", float("nan"), "no min_rtt"),
        ("min_rtt_ms", float("inf"), "no min_rtt"),
    ],
)
def test_a_non_finite_wire_or_min_rtt_keeps_the_whole_ttft(
    field: str, value: float, reason: str
) -> None:
    """Review of 2026-12-12 (code-r3, probe_newconn.py case 5): a NaN wire time passed the
    `wire < send` check and min(2 x rtt, NaN) took the full 2 x rtt off; a non-finite
    number is no number."""
    rows = at_rank()
    rows[-2] = {**rows[-2], field: value}
    out = judged(rows)
    assert out["qualified"] == 0 and out["kept"] == {reason: 1}, out
    assert out["p95_ms"] == 400.0 and out["source"] == "as measured"


def test_a_ttft_figure_reads_d_when_the_repetitions_with_a_figure_are_not_ds() -> None:
    """The build's stricter difference: three direct repetitions with a figure while D
    combines two gives D as measured, with the note."""
    directs = {n: {"a_ttft": {"p95_ms": 300.0}} for n in range(3)}
    d = {"ttft_p95_ms": {"mean": 320.0, "lo": 310.0, "hi": 330.0, "n": 2}}
    fig, note = judge.a_ttft_figure(directs, d)
    assert fig == d["ttft_p95_ms"]
    assert note is not None and "D has 2" in note and note.startswith("(a) reads D as measured")
    # The same repetitions with D's n 3: the combined figure, no note.
    fig3, note3 = judge.a_ttft_figure(directs, {"ttft_p95_ms": {**d["ttft_p95_ms"], "n": 3}})
    assert note3 is None and fig3 is not None and fig3["mean"] == pytest.approx(300.0)


def test_a_summary_p95_a_rounding_step_off_the_rows_still_applies_the_term() -> None:
    """2026-12-12 rep 1: the rows' p95 439.9605, the report's 439.96 (the summary is not
    rounded, the rows are to the µs): no fallback, the term applies."""
    rows = at_rank()
    rows_p95 = percentile(measured_ttfts(rows), 95.0)
    out = judged(rows, rows_p95 + 0.001)
    assert out["source"] == "rows" and out["qualified"] == 1
    assert out["p95_ms"] == pytest.approx(rows_p95 - 2 * RTT + judge.BARE_ROW_ROUNDING_MS)


@pytest.mark.parametrize(
    ("make", "reason"),
    [
        (lambda rows: (None, 21), "no per-request rows"),
        (lambda rows: ({"fields": FIELDS}, 21), "no per-request rows"),
        (lambda rows: (table(rows), len(measured_ttfts(rows)) + 1), "count"),
        (lambda rows: (table(rows, [f for f in FIELDS if f != "min_rtt_ms"]), 21), "field"),
        (
            lambda rows: ({"fields": FIELDS, "rows": [[None]] + table(rows)["rows"]}, 21),
            "short row",
        ),
        (lambda rows: (table([{**rows[1], "warmup": "no"}, *rows[2:]]), 21), "warm-up"),
        (lambda rows: (table([{**rows[1], "sent_ms": None}, *rows[2:]]), 21), "send"),
        (lambda rows: (table([{**rows[1], "sent_ms": float("nan")}, *rows[2:]]), 21), "send"),
        (
            lambda rows: (table([{**rows[1], "first_token_ms": float("inf")}, *rows[2:]]), 21),
            "first-token",
        ),
        (  # a warm-up row's send not finite: not placed before or after any send
            lambda rows: (table([{**rows[0], "sent_ms": float("inf")}, *rows[1:]]), 21),
            "a request with a send time not finite",
        ),
    ],
)
def test_any_doubt_about_the_rows_gives_the_summarys_p95(make: Any, reason: str) -> None:
    rows = with_new(base(20), 300.0)
    t, n = make(rows)
    out = judge.direct_a_ttft(t, 431.5, n)
    assert out["p95_ms"] == 431.5 and out["source"] == "fallback", out
    assert reason in out["reason"], out["reason"]


def test_no_summary_p95_gives_no_figure() -> None:
    out = judge.direct_a_ttft(table(base()), None, 21)
    assert out["p95_ms"] is None and out["source"] == "fallback"


def test_random_tables_never_rise_above_the_summary_nor_fall_more_than_two_round_trips() -> None:
    rng = random.Random(20261212)
    for _ in range(300):
        n = rng.randint(1, 60)
        rows: list[dict[str, Any]] = []
        conns: list[int] = []
        for i in range(n):
            sent = i * rng.uniform(0.0, 3_000.0)
            new = not conns or rng.random() < 0.3
            conn = len(conns) if new else rng.choice(conns)
            if new:
                conns.append(conn)
            rtt = rng.choice([None, rng.uniform(1.0, 80.0)])
            rows.append(row(i, sent=sent, ttft=rng.uniform(50.0, 800.0), conn=conn, new=new,
                            rtt=rtt, wire=rng.uniform(-1.0, 200.0),
                            done=rng.choice([None, sent + rng.uniform(1.0, 90_000.0)]),
                            warmup=rng.random() < 0.1,
                            status=rng.choice(["ok", "ok", "ok", "error"])))  # fmt: skip
            if rows[-1]["status"] != "ok" and rng.random() < 0.5:  # failed before headers
                rows[-1].update(conn=None, new_conn=None, wire_ms=None, min_rtt_ms=None)
        t = measured_ttfts(rows)
        if not t:
            continue
        p95 = percentile(t, 95.0)
        out = judged(rows, p95)
        rtts = [r["min_rtt_ms"] for r in rows if r["min_rtt_ms"] is not None] or [0.0]
        assert out["p95_ms"] <= p95
        assert out["p95_ms"] >= p95 - 2 * max(rtts) - judge.BARE_ROW_ROUNDING_MS
        assert out["source"] in ("as measured", "rows")


def test_the_terms_numbers_are_copied_not_chosen() -> None:
    assert judge.A_IDLE_EXPIRY_MS == direct.KEEPALIVE_S * 1000 == 60_000.0
    assert judge.HANDSHAKE_ROUND_TRIPS == 2
