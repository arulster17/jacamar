"""The bare arm's client (`loom_devstack.m4_c10_bare`) against the direct path's
(`m4_c10_direct`, the bench's open loop and streaming client) fed the same scripted stream:
they must report the same TTFT, TPOT and tok/s (the package of 2026-12-12 proposes TTFT p95
within `m4_c10_judge.BARE_CLIENT_AGREE_MS`, 0.5 ms; proposed, not approved).

Why a virtual clock, not the wall clock: two clients measured on a loaded machine differ
by whatever the scheduler does between their stamps (a preempted process loses a whole
time slice, several ms), so a 0.5 ms bound on wall-clock figures would fail by noise under
the CPU load the flake check puts on every PR test. Here `time.perf_counter`, the clock
both clients stamp with, is a virtual clock that only the fake engine moves: it sets the
clock to each event's scripted time just before the client reads that event, and the
client reads one event at a time. So every stamp is exactly the scripted time, on any
machine at any load, and the two clients can differ only by what their code does: a
different timing point (the send stamped late, the first token at the headers, the end
not at `[DONE]`), a different body, a different TPOT or tok/s formula. All of each client
runs (the open loop, the transport or the connection, the HTTP and chunked decoding, the
SSE lines, the summary); only the socket is replaced.

What the virtual clock cannot see is a gap in the two clients' real I/O cost (a slower
connect, read or parse in one of them). So the first page's form runs beside it
(`test_on_real_sockets_the_two_clients_ttft_p95_agree`): both clients against one stub
engine on 127.0.0.1 with known first-token delays, on the wall clock, in
`m4_c10_judge.BARE_CLIENT_AGREE_ROUNDS` rounds, the median of the per-round TTFT p95 gaps
within `BARE_CLIENT_AGREE_MS` (why a median of rounds: the judge's comment). The other
real-socket runs (`test_devstack_m4_c10_bare.py`, `test_devstack_m4_c10_bare_proc.py`)
check behaviour, not that bound.
"""

from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from devstack_m4_c10_bare_stub import (
    MODEL,
    RUN_ID,
    BareFake,
    DirectFake,
    Engine,
    Plan,
    VClock,
    index_of,
    request,
)

from loom_bench.stats import percentile
from loom_devstack import m4_c10_bare as bare
from loom_devstack import m4_c10_direct as direct
from loom_devstack import m4_c10_judge as judge

N = 20


def plan_of(body: dict[str, Any], i: int) -> Plan:
    """Distinct first-token delays and token gaps per request, so the p95s are set by two
    known requests."""
    return Plan(first_s=0.050 + 0.005 * i, gaps=[0.010 + 0.0005 * i] * 5, prompt_tokens=100 + i)


def common(**over: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "model": MODEL,
        "requests": [request(i) for i in range(N)],
        "arrivals": [0.0] * N,  # one at a time (max_inflight 1), each as soon as it can
        "duration_s": 1000.0,
        "warmup_s": 0.0,
        "drain_timeout_s": 5.0,
        "request_timeout_s": 10.0,
        "max_inflight": 1,
        "rate_req_s": 1.0,
        "gpus": 1,
        "cache_salt": "0123456789abcdef",
        "start_at_unix": time.time(),
    }
    d.update(over)
    return d


def run_both(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, **over: Any
) -> tuple[dict[str, Any], dict[str, Any], DirectFake, BareFake]:
    clock = VClock()
    monkeypatch.setattr(time, "perf_counter", clock)
    dfake = DirectFake(clock, plan_of)
    timing = direct._transport_classes()[1]
    monkeypatch.setattr(
        direct,
        "build_transport",
        lambda d, n, ssl_context=None: timing(dfake, str(d["server_name"]), str(d["token"])),
    )
    bfake = BareFake(clock, plan_of)
    monkeypatch.setattr(bare, "connect", bfake.connect)
    d_data = common(url="http://127.0.0.1:9", server_name="pod1", token="podtoken-x", **over)
    out_d = direct.run_rep(RUN_ID, d_data, pid_dir=str(tmp_path))
    out_b = bare.run_mode("c10-bare", common(engine_port=9, **over))
    return out_d, out_b, dfake, bfake


def _rows(out: dict[str, Any]) -> list[dict[str, Any]]:
    t = out["requests"]
    return [dict(zip(t["fields"], r, strict=True)) for r in t["rows"]]


def test_both_clients_report_the_same_ttft_tpot_and_tok_s(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    out_d, out_b, _, bfake = run_both(monkeypatch, tmp_path)
    sd, sb = out_d["summary"], out_b["summary"]
    assert sd["counts"] == sb["counts"] == {"ok": N, "error": 0, "timeout": 0, "aborted": 0}
    plans = [plan_of({}, i) for i in range(N)]
    ttft = [p.first_s * 1000 for p in plans]
    tpot = [p.gaps[0] * 1000 for p in plans]
    for key, truth in (("ttft_ms", ttft), ("tpot_ms", tpot)):
        for q in ("p50", "p95", "p99"):
            want = percentile(truth, float(q[1:]))
            # Each client's figure is the scripted one (to float rounding), and the two
            # agree within the proposed tolerance.
            assert sd[key][q] == pytest.approx(want, abs=1e-6), (key, q)
            assert sb[key][q] == pytest.approx(want, abs=1e-6), (key, q)
            assert abs(sd[key][q] - sb[key][q]) <= judge.BARE_CLIENT_AGREE_MS
    assert sb["throughput"]["output_tok_s"] == pytest.approx(sd["throughput"]["output_tok_s"])
    assert sb["throughput"]["output_tok_s"] == pytest.approx(6 * N / 1000.0)
    assert sb["itl_ms"]["n"] == sd["itl_ms"]["n"] == 5 * N
    assert sb["e2e_ms"]["p95"] == pytest.approx(sd["e2e_ms"]["p95"], abs=1e-6)
    # The same requests, in the same order, with the same per-request figures.
    rd, rb = _rows(out_d), _rows(out_b)
    assert [r["request_id"] for r in rd] == [r["request_id"] for r in rb]
    for a, b in zip(rd, rb, strict=True):
        assert b["first_token_ms"] - b["sent_ms"] == pytest.approx(
            a["first_token_ms"] - a["sent_ms"], abs=0.002
        )
        assert b["done_ms"] - b["sent_ms"] == pytest.approx(a["done_ms"] - a["sent_ms"], abs=0.002)
        assert (b["completion_tokens"], b["prompt_tokens"]) == (
            a["completion_tokens"],
            a["prompt_tokens"],
        )
    # Each bare request on a connection of its own; the direct client's pool is the fake.
    assert bfake.connections == N
    assert out_b["connections"]["new_total"] == N
    assert [index_of(b) for b in bfake.bodies] == list(range(N))


def test_a_late_send_stamp_would_be_caught(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The test has teeth: stamps 4 ms off (here the bare send stamped 4 ms before the
    request reached the engine, the fake moving the clock inside the connect) move the
    bare TTFT p95 by 4 ms, beyond the tolerance."""
    out_d, _, _, _ = run_both(monkeypatch, tmp_path)
    clock = time.perf_counter
    assert isinstance(clock, VClock)
    real = BareFake(clock, plan_of)

    async def late(port: int) -> tuple[Any, Any]:
        reader, writer = await real.connect(port)
        clock.t += 0.004
        reader.sent = clock.t
        return reader, writer

    monkeypatch.setattr(bare, "connect", late)
    out_b = bare.run_mode("c10-bare", common(engine_port=9))
    gap = out_b["summary"]["ttft_ms"]["p95"] - out_d["summary"]["ttft_ms"]["p95"]
    assert gap == pytest.approx(4.0, abs=1e-6)
    assert gap > judge.BARE_CLIENT_AGREE_MS


def test_the_bare_body_is_the_sets_body_with_usage_once_and_the_salt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Against the direct path's body: the same request, the bare one with usage only at
    the end (the set's `stream_options`), no explicit gateway fields added."""
    _, _, dfake, bfake = run_both(monkeypatch, tmp_path)
    for i, (db, bb) in enumerate(zip(dfake.bodies, bfake.bodies, strict=True)):
        want = dict(request(i)["payload"], cache_salt="0123456789abcdef")
        assert bb == want
        assert db["stream_options"] == {"include_usage": True, "continuous_usage_stats": True}
        assert {k: v for k, v in db.items() if k != "stream_options"} == {
            k: v for k, v in bb.items() if k != "stream_options"
        }
    assert all(h.startswith("POST /v1/chat/completions HTTP/1.1") for h in bfake.heads)


def real_plan(body: dict[str, Any], i: int) -> Plan:
    """Known first-token delays 10-29 ms, 1 ms apart, so each repetition's TTFT p95 is set
    by the two slowest requests; 3 tokens, as each request asks."""
    return Plan(first_s=0.010 + 0.001 * i, gaps=[0.002] * 2, head_s=0.001, prompt_tokens=100 + i)


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="asyncio fires a timer up to the monotonic clock's resolution early, 15.6 ms on"
    " Windows, so the stub engine's delays are not known there (Linux: 1 ns; CI runs it)",
)
def test_on_real_sockets_the_two_clients_ttft_p95_agree(tmp_path: Path) -> None:
    """The first page's form: the bench's client as the direct path runs it (plain HTTP to
    the stub, its pool and transport as built) and `m4_c10_bare` (a loopback connection per
    request, its send stamped before the connect), each against the same stub engine with
    known first-token delays, on real sockets and the wall clock. In each of
    `BARE_CLIENT_AGREE_ROUNDS` rounds both run the same 20 requests one after the other
    (the order alternating); the median over the rounds of (B's TTFT p95 - the bench
    client's) must be within `BARE_CLIENT_AGREE_MS` either way. Neither client may report
    a first token before the engine sent it."""
    n = 20
    reqs = [request(i, max_tokens=3) for i in range(n)]
    scripted_p95 = percentile([1000 * (0.010 + 0.001 * i) for i in range(n)], 95.0)

    def data(**over: Any) -> dict[str, Any]:
        return common(requests=reqs, arrivals=[0.0] * n, start_at_unix=time.time(), **over)

    gaps: list[float] = []
    with Engine(real_plan) as eng:
        for k in range(judge.BARE_CLIENT_AGREE_ROUNDS):
            p95: dict[str, float] = {}
            for who in ("direct", "bare") if k % 2 == 0 else ("bare", "direct"):
                if who == "direct":
                    url = f"http://127.0.0.1:{eng.port}"
                    out = direct.run_rep(
                        RUN_ID,
                        data(url=url, server_name="pod1", token="podtoken-x"),
                        pid_dir=str(tmp_path),
                    )
                else:
                    out = bare.run_mode("c10-bare", data(engine_port=eng.port))
                s = out["summary"]
                assert s["counts"] == {"ok": n, "error": 0, "timeout": 0, "aborted": 0}, who
                assert s["ttft_ms"]["p95"] >= scripted_p95 - 0.001, (who, s["ttft_ms"])
                p95[who] = s["ttft_ms"]["p95"]
            gaps.append(p95["bare"] - p95["direct"])
    assert len(gaps) == judge.BARE_CLIENT_AGREE_ROUNDS == 15
    median = statistics.median(gaps)
    assert abs(median) <= judge.BARE_CLIENT_AGREE_MS, (median, [round(g, 3) for g in gaps])
