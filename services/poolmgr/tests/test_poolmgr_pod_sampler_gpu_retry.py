"""The pod sampler's GPU reader (`pod_sampler.GpuReader`) after an nvidia-smi that failed:
it tries again, instead of ending for the pod's life (audit finding F30).

- A probe that times out or cannot start once, then answers: the GPU rows come.
- A loop that cannot start once, then starts: the GPU rows come.
- Probes that keep failing: a wait of `SMI_RESTART_S` after each, never two nvidia-smi at
  a time, one line in `sampler.log`; `stop()` in such a wait ends the reader.
- A pause in such a wait: no nvidia-smi starts until the resume.

`run()` is called in the test's own thread, against a scripted nvidia-smi and events whose
waits return at once: no process, no thread, no real wait.
"""

from __future__ import annotations

import io
import subprocess
import threading
from collections.abc import Callable, Iterator, Sequence
from types import SimpleNamespace
from typing import Any

import pytest

from loom_poolmgr.scripts import pod_sampler as ps

ROW = "2026/12/24 00:00:00.000, 0, 97, 42, 100, 200, 61, 312.40, 2520, 9001, P0, 0x0\n"


class Waits(threading.Event):
    """An event whose `wait` never blocks: it notes the timeout and calls `then`."""

    def __init__(self) -> None:
        super().__init__()
        self.asked: list[float | None] = []
        self.then: Callable[[], None] = lambda: None

    def wait(self, timeout: float | None = None) -> bool:
        self.asked.append(timeout)
        self.then()
        return self.is_set()


class Smi:
    """`subprocess.Popen` as the reader uses it. `probes` and `loops` are the outcomes of the
    first field-set probes and loops ("cannot start", "timeout"); later ones work. A loop
    that starts prints one row, then the reader is stopped, so `run()` returns."""

    def __init__(self, probes: Sequence[str] = (), loops: Sequence[str] = ()) -> None:
        self.outcomes = {"probe": list(probes), "loop": list(loops)}
        self.started: list[str] = []
        self.live = 0
        self.reader: ps.GpuReader | None = None

    def popen(self, argv: list[str], **_: Any) -> Child:
        assert self.live == 0, "two nvidia-smi at a time"
        query = next(a for a in argv if a.startswith("--query-gpu="))
        kind = "loop" if "-lms" in argv else "probe" if "utilization.gpu" in query else "other"
        self.started.append(kind)
        left = self.outcomes.get(kind)
        outcome = left.pop(0) if left else "works"
        if outcome == "cannot start":
            raise OSError("cannot start nvidia-smi")
        self.live += 1
        out = ROW if kind == "probe" else ", ".join(["0"] * len(query.split(","))) + "\n"
        return Child(self, outcome, out)


class Child:
    pid = 0
    returncode: int | None = None

    def __init__(self, smi: Smi, outcome: str, out: str) -> None:
        self.smi, self.outcome, self.out = smi, outcome, out
        self.stdout = self.rows()

    def rows(self) -> Iterator[str]:
        yield ROW
        assert self.smi.reader is not None
        self.smi.reader.stop()

    def end(self) -> None:
        if self.returncode is None:
            self.returncode = 0
            self.smi.live -= 1

    def communicate(self, timeout: float | None = None) -> tuple[str, str]:
        if self.outcome == "timeout" and timeout is not None:
            raise subprocess.TimeoutExpired("nvidia-smi", timeout)
        self.end()
        return self.out, ""

    def poll(self) -> int | None:
        return self.returncode

    def wait(self, timeout: float | None = None) -> int:
        self.end()
        return 0

    def kill(self) -> None:
        pass

    terminate = kill


def _reader(
    monkeypatch: pytest.MonkeyPatch, smi: Smi
) -> tuple[ps.GpuReader, Waits, Waits, io.StringIO]:
    """The reader on `smi`, its `stopping` and `running` events, and its complaints."""
    fake = SimpleNamespace(
        Popen=smi.popen,
        PIPE=subprocess.PIPE,
        DEVNULL=subprocess.DEVNULL,
        TimeoutExpired=subprocess.TimeoutExpired,
        CompletedProcess=subprocess.CompletedProcess,
    )
    monkeypatch.setattr(ps, "subprocess", fake)
    err = io.StringIO()
    reader = ps.GpuReader(ps.Complaints(err))
    stopping, running = Waits(), Waits()
    running.set()
    reader.stopping, reader.running = stopping, running
    smi.reader = reader
    return reader, stopping, running, err


@pytest.mark.parametrize(
    ("probes", "loops"),
    [(["timeout"], []), (["cannot start"], []), ([], ["cannot start"])],
    ids=["probe times out", "probe cannot start", "loop cannot start"],
)
def test_gpu_rows_come_after_one_failed_nvidia_smi(
    monkeypatch: pytest.MonkeyPatch, probes: list[str], loops: list[str]
) -> None:
    smi = Smi(probes, loops)
    reader, stopping, _, _ = _reader(monkeypatch, smi)
    reader.run()
    rows, age = reader.take()
    assert [r["util"] for r in rows] == [97], f"no GPU rows; nvidia-smi started: {smi.started}"
    assert age is not None
    assert stopping.asked == [ps.SMI_RESTART_S]


def test_probes_that_keep_failing_wait_each_time_and_stop_ends_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    smi = Smi(["timeout"] * 100)
    reader, stopping, _, err = _reader(monkeypatch, smi)

    def stop_in_the_fiftieth_wait() -> None:
        if len(stopping.asked) == 50:
            reader.stop()

    stopping.then = stop_in_the_fiftieth_wait
    reader.run()
    assert smi.started.count("probe") == 50  # none after the stop
    assert stopping.asked == [ps.SMI_RESTART_S] * 50
    assert len(err.getvalue().splitlines()) == 1


def test_a_pause_while_waiting_to_try_again_starts_nothing_until_the_resume(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    smi = Smi(["cannot start"])
    reader, stopping, running, _ = _reader(monkeypatch, smi)
    while_paused: list[list[str]] = []

    def resume_when_waited_for() -> None:
        if not running.is_set():
            while_paused.append(list(smi.started))
            reader.resume()

    stopping.then = reader.pause
    running.then = resume_when_waited_for
    reader.run()
    assert while_paused == [["other", "probe"]]  # the facts and the failed probe, no more
    assert [r["util"] for r in reader.take()[0]] == [97]
