"""The gateway freezes its startup heap before it serves (`loom_gateway.loop_lag.freeze_heap`;
the generation-2 pauses measured in PR #155's CI rehearsal legs). The wiring into
`GatewayServer` is in test_gateway_gc_freeze_server.py.

- With fakes: the order is collect, freeze, collect; the `gc frozen` line's fields come
  from those calls; exactly one `gc frozen` record is logged.
- With a real `GcTimer`/`Gen2Log` and a collect that drives the callback for generation 2:
  both collections get a `gc gen2` record, and `gc_frozen_seq` is the sequence number of
  the second one, so every later `gc_seq` is a collection in service.
- In a fresh interpreter (a subprocess, never this test process: the CI heap gate counts
  frozen objects, and a freeze lasts for the life of the process): a real freeze raises the
  freeze count, and an object made before it is no longer in `gc.get_objects()` while one
  made after it is.

No timing is asserted.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from typing import Any

import pytest

from loom_gateway.logs import JsonFormatter
from loom_gateway.loop_lag import GcTimer, Gen2Log, freeze_heap

WAIT_S = 60.0  # a safety net for the subprocess; it takes well under a second
FROZEN_KEYS = (
    "gc_frozen",
    "gc_frozen_before",
    "gc_startup_collected",
    "gc_startup_collect_ms",
    "gc_after_freeze_collect_ms",
    "gc_frozen_seq",
)


def _frozen_lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    fmt = JsonFormatter()
    return [
        json.loads(fmt.format(r))
        for r in caplog.records
        if r.name == "loom_gateway.loop_lag" and r.getMessage() == "gc frozen"
    ]


def test_freeze_heap_collects_freezes_collects_and_logs_one_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="loom_gateway.loop_lag")
    calls: list[str] = []
    now = [100.0]
    frozen = [377]
    collected = iter([4321, 2])

    def collect() -> int:
        calls.append("collect")
        now[0] += 0.0125 if calls.count("collect") == 1 else 0.0005
        return next(collected)

    def freeze() -> None:
        calls.append("freeze")
        frozen[0] = 157_000

    def freeze_count() -> int:
        calls.append("count")
        return frozen[0]

    gen2 = Gen2Log()
    gen2.seq = 7  # generation-2 collections before the freeze
    out = freeze_heap(
        gen2, collect=collect, freeze=freeze, freeze_count=freeze_count, clock=lambda: now[0]
    )
    assert calls == ["count", "collect", "freeze", "collect", "count"]
    assert tuple(out) == FROZEN_KEYS
    assert out["gc_frozen"] == 157_000 and out["gc_frozen_before"] == 377
    assert out["gc_startup_collected"] == 4321  # the first collection's count, not the second
    assert out["gc_startup_collect_ms"] == pytest.approx(12.5)
    assert out["gc_after_freeze_collect_ms"] == pytest.approx(0.5)
    assert out["gc_frozen_seq"] == 7  # the fake collect drove no callback
    [line] = _frozen_lines(caplog)
    assert line["logger"] == "loom_gateway.loop_lag" and line["msg"] == "gc frozen"
    assert {k: line[k] for k in FROZEN_KEYS} == out


def test_both_collections_get_a_gen2_record_and_the_frozen_seq_is_the_second(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The real recorder, driven as CPython drives it: each collect runs the callback's
    start and stop for generation 2."""
    caplog.set_level(logging.INFO, logger="loom_gateway.loop_lag")
    timer = GcTimer(gen2=Gen2Log())
    collected = iter([680, 3])

    def collect() -> int:
        n = next(collected)
        timer("start", {"generation": 2})
        timer("stop", {"generation": 2, "collected": n, "uncollectable": 0})
        return n

    out = freeze_heap(timer.gen2, collect=collect, freeze=lambda: None, freeze_count=lambda: 0)
    records, dropped = timer.gen2.take()
    assert dropped == 0
    assert [r["gc_seq"] for r in records] == [1, 2]
    assert [r["gc_collected"] for r in records] == [680, 3]
    assert out["gc_frozen_seq"] == 2 and out["gc_startup_collected"] == 680
    assert timer.take()["gc_collections"] == [0, 0, 2]
    assert len(_frozen_lines(caplog)) == 1


_FRESH = r"""
import gc, json, logging
from loom_gateway.loop_lag import GcTimer, freeze_heap

lines = []

class Keep(logging.Handler):
    def emit(self, record):
        lines.append((record.getMessage(), getattr(record, "fields", None)))

logging.getLogger("loom_gateway.loop_lag").addHandler(Keep())
logging.getLogger("loom_gateway.loop_lag").setLevel(logging.INFO)
timer = GcTimer()
gc.callbacks.append(timer)

class Marker:
    pass

before_obj = Marker()
count_before = gc.get_freeze_count()
out = freeze_heap(timer.gen2)
seq = timer.gen2.seq
count_after = gc.get_freeze_count()
after_obj = Marker()
objs = gc.get_objects()
print(json.dumps({
    "out": out,
    "count_before": count_before,
    "count_after": count_after,
    "before_seen": any(o is before_obj for o in objs),
    "after_seen": any(o is after_obj for o in objs),
    "seq": seq,
    "lines": [m for m, _ in lines],
}))
"""


def test_a_real_freeze_in_a_fresh_interpreter_hides_the_startup_heap() -> None:
    done = subprocess.run(
        [sys.executable, "-I", "-c", _FRESH],
        capture_output=True,
        text=True,
        timeout=WAIT_S,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    out = got["out"]
    assert got["count_after"] > got["count_before"]
    assert out["gc_frozen"] == got["count_after"]
    assert out["gc_frozen_before"] == got["count_before"]
    assert got["before_seen"] is False  # frozen: no collection examines it
    assert got["after_seen"] is True  # made after the freeze: collected as before
    # Both collections ran through the callback; nothing collected after them.
    assert out["gc_frozen_seq"] == got["seq"] and got["seq"] >= 2
    assert got["lines"] == ["gc frozen"]
