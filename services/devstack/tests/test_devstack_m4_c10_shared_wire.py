"""C10's shared window over real sockets, with 15 ms added in the gateway or in the engine:
the real client (`m4_c10_direct.run_shared`, one process, both paths) must show the first to
rule (b) as over its 10 ms, and must not show the second (M4 spec §9 item 37).

What is real here: the client, its two connection pools and its clock, the assignment of
requests to paths, the bench's summaries and the judge's reading of rule (b). What is a
stand-in: the engine (answers after a sleep) and the gateway (forwards to it, after a sleep
or not), both on 127.0.0.1 in this process, never the real gateway; and the records of what
watches a window (CPU, connections, loop lag), which are the kit's valid ones. The rate is
far over the 8B's, to have enough requests in short windows, so a fault that depends on the
rate is not tried here (`test_devstack_m4_c10_shared_sees.py` has that one, as a model).

It stands in for the first two of the design's three dev-stack tests, because a new Docker
test needs an edit of the CI workflow and a delay inside the real gateway needs a change of
the gateway (M4 spec §9 item 37, "The free tests of what the rule sees").

It measures real milliseconds, so it is a `perf` test: alone, nothing else on the CPU, one
measurement, no retries. It asserts only on which side of the judge's 10 ms each case falls;
the 15 ms leaves 5 ms and more either way.

    uv run pytest -n 0 -m perf services/devstack/tests/test_devstack_m4_c10_shared_wire.py -s
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

import devstack_m4_shared_cases as shared
import pytest
from test_devstack_m4_c10_shared_client import new_run_id, rows_of, shared_data
from test_devstack_m4_load_c10_direct import Server, request

from loom_bench.client.openai_stream import PreparedRequest
from loom_bench.metrics.summary import RunSummary
from loom_devstack import m4_c10_direct as direct
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_requests as mr

pytestmark = pytest.mark.perf

ADDED_S = 0.015  # the approved design's 15 ms, over (b)'s 10; it judges no run
ENGINE_S = 0.010  # the engine's own time, any: it is on both paths
# This test's own sizes. It judges real milliseconds, so one stall of the machine must not
# decide a window: 240 requests a pass, 16 ms apart, so 240 per path in a window, whose p95
# takes 13 slow requests of one path to move by a stall's length (with 60 it took 4, and
# one window read 10.7 ms off). A window is about 8 s and a test about 25 s, inside
# flake-check's 4 minutes for two runs of both tests (`ci.yml`, the `perf` run).
WARMUP, MEASURED, GAP_S = 6, 240, 0.016
PASS_S = MEASURED * GAP_S


async def read_request(reader: asyncio.StreamReader) -> bytes:
    head = await reader.readuntil(b"\r\n\r\n")
    (size,) = (
        int(line.split(b":")[1])
        for line in head.split(b"\r\n")
        if line.lower().startswith(b"content-length:")
    )
    return head + await reader.readexactly(size)


class Engine(Server):
    """A server whose first token comes `delay_s` after the request."""

    def __init__(self, delay_s: float) -> None:
        super().__init__()
        self.delay_s = delay_s

    async def answer(self, raw: bytes, writer: asyncio.StreamWriter) -> None:
        await asyncio.sleep(self.delay_s)
        usage = {"prompt_tokens": 5, "completion_tokens": 2,
                 "prompt_tokens_details": {"cached_tokens": 0}}  # fmt: skip
        out = b""
        for text, why in (("a", None), ("b", "stop")):
            choice = {"index": 0, "delta": {"content": text}, "finish_reason": why}
            out += b"data: " + json.dumps({"choices": [choice], "usage": usage}).encode() + b"\n\n"
        out += b"data: [DONE]\n\n"
        writer.write(
            b"HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\n"
            b"transfer-encoding: chunked\r\n\r\n" + f"{len(out):x}\r\n".encode() + out
            + b"\r\n0\r\n\r\n"
        )  # fmt: skip
        await writer.drain()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        me = asyncio.current_task()
        assert me is not None
        self.accepted += 1
        self.handlers.append(me)
        try:
            while True:
                await self.answer(await read_request(reader), writer)
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()


class Gateway(Engine):
    """Forwards each request to the engine, `delay_s` after it came, and its answer back."""

    def __init__(self, delay_s: float, engine: Engine) -> None:
        super().__init__(delay_s)
        self.engine = engine
        self.idle: list[tuple[asyncio.StreamReader, asyncio.StreamWriter]] = []

    async def answer(self, raw: bytes, writer: asyncio.StreamWriter) -> None:
        if self.delay_s:
            await asyncio.sleep(self.delay_s)
        up = self.idle.pop() if self.idle else await asyncio.open_connection(
            "127.0.0.1", self.engine.port
        )  # fmt: skip
        up[1].write(raw)
        writer.write(await up[0].readuntil(b"\r\n0\r\n\r\n"))
        await writer.drain()
        self.idle.append(up)

    async def _shutdown(self, server: asyncio.Server) -> None:
        for _, w in self.idle:
            w.close()
        await super()._shutdown(server)


def trace(rep: int, seed: int) -> mr.SharedTrace:
    n = WARMUP + MEASURED
    asked = [PreparedRequest(**request(1000 * rep + i)) for i in range(n)]
    arrivals = [GAP_S * i for i in range(n)]
    paths = mr.assign_paths(seed, WARMUP, MEASURED)
    warm = [i < WARMUP for i in range(n)]
    return mr.SharedTrace(mr.Repetition(rep, seed, arrivals, asked, warm), paths, "", PASS_S)


def one_window(t: mr.SharedTrace, gateway: Gateway, engine: Engine, pid_dir: Path) -> Any:
    sends = mr.shared_sends(t)
    data = shared_data(
        gateway.url, engine.url, start_at_unix=time.time() + 0.2,
        warmup_s=WARMUP * GAP_S, duration_s=WARMUP * GAP_S + 2 * PASS_S,
        pass_split_s=WARMUP * GAP_S + PASS_S,
    )  # fmt: skip
    for path, items in sends.items():
        ids = [s.request.request_id for s in items]
        data[path].update(
            arrivals=[s.arrival_s for s in items], max_inflight=64,
            requests=[{**request(0), "request_id": i, "payload": s.request.payload}
                      for i, s in zip(ids, items, strict=True)],
        )  # fmt: skip
    out = direct.run_shared(new_run_id(), data, pid_dir=str(pid_dir))
    for path in ("gateway", "direct"):
        rows = [r for r in rows_of(out[path]) if not r["warmup"]]
        assert len(rows) == MEASURED and all(r["status"] == "ok" for r in rows)
    return out


def rule_b(tmp_path: Path, *, in_gateway: float = 0.0, in_engine: float = 0.0) -> judge.RuleB:
    """Rule (b) over three real windows on the pinned seeds."""
    seeds = mr.SHARED_TARGETS["8b"].seeds
    engine = Engine(ENGINE_S + in_engine)
    gateway = Gateway(in_gateway, engine)
    with engine, gateway:
        outs = [one_window(trace(i, s), gateway, engine, tmp_path) for i, s in enumerate(seeds)]
    sums = [
        {p: RunSummary.model_validate(o[p]["summary"]) for p in ("gateway", "direct")} for o in outs
    ]
    windows = [shared.window(i) for i in range(3)]
    for w, out, by_path in zip(windows, outs, sums, strict=True):
        ttft = by_path["direct"].ttft_ms
        w["direct"]["b_ttft"] = judge.direct_b_ttft(out["direct"]["requests"], ttft.p95, ttft.n)
        if not sys.platform.startswith("linux"):  # TCP_INFO min_rtt is read on Linux only
            w["direct"]["b_ttft"]["client_faults"] = []
    b = judge.judge_shared(
        windows,
        sums,
        {i: {"loop_lag_ms": {"p99": 2.0}} for i in range(3)},
        rehearsal=False,
    )  # fmt: skip
    print(f"\ngateway {b.gate['value']} ms, direct {b.gate['direct']} ms; by window {b.d_ms}")
    assert b.not_run == b.invalid == b.easier == b.product == b.error_misses == []
    return b


def test_15_ms_in_the_gateway_reaches_rule_b_as_a_miss(tmp_path: Path) -> None:
    b = rule_b(tmp_path, in_gateway=ADDED_S)
    assert b.state() == "miss", b.d_ms


def test_the_same_15_ms_in_the_engine_does_not(tmp_path: Path) -> None:
    b = rule_b(tmp_path, in_engine=ADDED_S)
    assert b.state() == "pass", b.d_ms
    assert b.gate["direct"] >= (ENGINE_S + ADDED_S) * 1000  # the 15 ms was there
