"""D, the driver's stop right after the wake (the owner's rule of 2026-12-13T09:51:27.958Z;
M4 spec §3 stop rules, "No cgroup counter after the wake (D)", §9 item 29), on fakes: the
pod script's read of the sampler's lines and its outcomes, reading 3's quota flag, the
check's wait, the stop in the 8B and the 70B session and in the probe's bare trial (the
record saved before the pod is stopped; NOT RUN, never a pass and never a FAIL; exit 4, or
1 when the stop's cleanup failed or its record is not on disk), the report checks, and the
two-in-a-row limit counted from the reports with the owner's word at the MANUAL step
`cgroup-reopen`. The clock moves only when slept on, so nothing here waits.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from devstack_m4_driver_kit import T0, Kit, answer_manual, hypothetical_70b_track, make_ctx
from test_devstack_m4_driver_preflight import CONFIRM, box_ready
from test_devstack_m4_driver_reports import C18_AT
from test_devstack_m4_driver_reports import RELEASE as V_RELEASE
from test_devstack_m4_driver_reports import report as verdict_report

from loom_devstack import m4_acceptance as m4
from loom_devstack import m4_items_pod as pod
from loom_devstack import m4_probe as probe
from loom_devstack.acceptance import ItemResult
from loom_devstack.m4_session import (
    CGROUP_REOPENS_FILE,
    CGROUP_REOPENS_FORMAT,
    CGROUP_STOP,
    FALLBACK_SETTLE_S,
    MODEL_OF,
    PENDING,
    M4Report,
    M4Start,
    SessionCtx,
    SessionStop,
    StopRequested,
    Trickle,
    not_run_stop,
)


@pytest.fixture(autouse=True)
def _seventy_b_track(monkeypatch: pytest.MonkeyPatch) -> None:
    """The 70B's tests here run its code under M4's old figures (`hypothetical_70b_track`):
    the owner has not set the 70B track; `test_devstack_nw_money.py` checks the refusal."""
    hypothetical_70b_track(monkeypatch)


STARTED = T0 - dt.timedelta(days=5)

# ---------------------------------------------------------------------------- P1


def test_the_owner_answered_p1_before_this_ships() -> None:
    """The owner answered P1 (design section 14) at 2026-12-13T14:39:32.669Z: a sampler
    that wrote no line within 60 s after the wake stops the session as a D stop.
    `NO_LINES_STOPS` holds that answer, quoted with its time beside it; this guards that it
    stays a bool and stays the answer (True). The stop itself is tested below."""
    assert isinstance(pod.NO_LINES_STOPS, bool), "m4_items_pod.NO_LINES_STOPS is not a bool"
    assert pod.NO_LINES_STOPS is True, "the owner's answer to P1 is yes: NO_LINES_STOPS True"


# ---------------------------------------------------------------------------- the parse

START = {
    "kind": "start",
    "t": 1.0,
    "version": 3,
    "engine_pid": 7,
    "uid": 10003,
    "cgroup": {"cpu.stat": "/sys/fs/cgroup/cpu.stat"},
    "cpu_quota": {"cpu.max": "1360000 100000"},
    "cgroup_facts": {"dirs": {"cpu": "/sys/fs/cgroup"}, "quota_nearest_set": None},
}


def output(
    *,
    files: int = 1,
    unreadable: int = 0,
    start: dict[str, Any] | str | None = None,
    s_lines: int = 3,
    with_counter: int = 3,
    bad: int = 0,
    partial: int = 0,
    end: bool = True,
) -> str:
    """The pod script's output, as `CGROUP_CHECK_PY` prints it."""
    st = START if start is None else start
    shown = st if isinstance(st, str) else json.dumps(st, separators=(",", ":"))
    lines = [
        f"files {files}",
        f"unreadable {unreadable}",
        f"start {shown}",
        f"s_lines {s_lines}",
        f"with_counter {with_counter}",
        f"bad_lines {bad}",
        f"partial {partial}",
        "first_t 10.0" if s_lines else "first_t none",
        "last_t 12.0" if s_lines else "last_t none",
        "last_nr_throttled 4" if with_counter else "last_nr_throttled none",
    ]
    if end:
        lines.append(pod.CGROUP_CHECK_END)
    return "\n".join(lines) + "\n"


def test_a_counter_in_the_s_lines_is_found() -> None:
    rec = pod.parse_cgroup_check(output())
    assert rec["outcome"] == "counter_found" and rec["with_counter"] == 3
    assert rec["sampler_version"] == 3 and rec["cgroup"] == START["cgroup"]
    assert rec["cpu_quota"] == START["cpu_quota"] and rec["cgroup_facts"] == START["cgroup_facts"]
    assert rec["quota_flag"] == "set" and "tell_owner" not in rec
    assert rec["first_t"] == 10.0 and rec["last_t"] == 12.0 and rec["last_nr_throttled"] == 4


def test_s_lines_with_no_integer_counter_are_no_counter() -> None:
    rec = pod.parse_cgroup_check(output(with_counter=0))
    assert rec["outcome"] == "no_counter" and rec["s_lines"] == 3
    assert "none with an integer nr_throttled" in rec["why"]


@pytest.mark.parametrize(
    ("kw", "why"),
    [
        ({"files": 0, "start": "none", "s_lines": 0, "with_counter": 0}, "no pod sampler file"),
        ({"start": "none", "s_lines": 0, "with_counter": 0}, "no start line"),
        ({"s_lines": 0, "with_counter": 0}, "no s line after"),
    ],
)
def test_no_sampler_lines_is_its_own_outcome(kw: dict[str, Any], why: str) -> None:
    rec = pod.parse_cgroup_check(output(**kw))
    assert rec["outcome"] == "no_sampler_lines" and why in rec["why"]


@pytest.mark.parametrize(
    ("text", "why"),
    [
        (output(bad=1, with_counter=0), "unparsable sampler lines"),
        (output(start="unparsable", with_counter=0, bad=1), "start line does not parse"),
        (output(start="none", with_counter=0), "with no start line before them"),
        (output(end=False), "no end line"),
        ("no-python3\n", "no python3"),
        ("garbage\n" + pod.CGROUP_CHECK_END + "\n", "does not parse"),
        (output().replace("s_lines 3", "s_lines x"), "does not parse"),
        (output().replace("files 1", "files 1\nfiles 2"), "does not parse"),
        (output().replace("s_lines 3", "s_lines 2"), "does not parse"),  # 3 with a counter
        (output().replace("start {", "start ["), "does not parse"),
        (output().replace("unreadable 0\n", ""), "does not parse"),
        (output(unreadable=1, files=0, start="none", s_lines=0, with_counter=0), "not be read"),
        (output(unreadable=1), "could not be read"),  # beside a counter: still not read
        ("", "no end line"),
        # Counts the script cannot print together are never a missing line or counter.
        (output(files=0, with_counter=0), "lines counted from no file"),
        (output(files=0, s_lines=0, with_counter=0), "lines counted from no file"),
        (
            output(files=0, start="none", s_lines=0, with_counter=0, partial=1),
            "lines counted from no file",
        ),
        (
            output(s_lines=0, with_counter=0).replace("last_t none", "last_t 12.0"),
            "s line times with no s line",
        ),
        (
            output(with_counter=0).replace("last_nr_throttled none", "last_nr_throttled 4"),
            "a counter value with no line holding it",
        ),
    ],
)
def test_a_read_that_did_not_work_is_never_no_counter(text: str, why: str) -> None:
    rec = pod.parse_cgroup_check(text)
    assert rec["outcome"] == "not_read" and why in rec["why"], rec


def test_unparsable_lines_beside_a_counter_still_find_it() -> None:
    assert pod.parse_cgroup_check(output(bad=2))["outcome"] == "counter_found"


@pytest.mark.parametrize(
    ("quota", "flag"),
    [
        ({"cpu.max": "1360000 100000"}, "set"),
        ({"cpu.max": "max 100000"}, "max"),
        ({"cfs_quota": "-1", "cfs_period": "100000"}, "max"),
        ({"cfs_quota": "1600000", "cfs_period": "100000"}, "set"),
        ({}, "not read"),
        (None, "not read"),
        ({"cpu.max": ""}, "not read"),
        ({"cfs_quota": "x"}, "not read"),
    ],
)
def test_reading_3s_quota_flag(quota: Any, flag: str) -> None:
    assert pod.quota_flag(quota) == flag


def test_a_counter_with_no_quota_of_its_own_tells_the_owner() -> None:
    near = {"levels_up": 1, "dir": "/sys/fs/cgroup", "text": "1360000 100000"}
    start = {**START, "cpu_quota": {"cpu.max": "max 100000"}}
    start["cgroup_facts"] = {"quota_nearest_set": near, "quota_above": None}
    rec = pod.parse_cgroup_check(output(start=start))
    assert rec["outcome"] == "counter_found" and rec["quota_flag"] == "max"
    assert "own CPU quota is max" in rec["tell_owner"]
    assert "1360000 100000 at /sys/fs/cgroup, 1 level(s) up" in rec["tell_owner"]
    assert "reading 3 of 2026-12-13: no stop; tell the owner" in rec["tell_owner"]
    above = "the mount's root is cgroup /docker/x: nothing above /sys/fs/cgroup/cpu is visible"
    start["cgroup_facts"] = {"quota_nearest_set": None, "quota_above": above}
    start["cpu_quota"] = {}
    rec = pod.parse_cgroup_check(output(start=start))
    assert rec["quota_flag"] == "not read"
    assert f"none at any visible level ({above})" in rec["tell_owner"]


# ---------------------------------------------------------------------------- the pod script


def run_script(d: Path) -> str:
    r = subprocess.run(
        [sys.executable, "-I", "-", str(d)],
        input=pod.CGROUP_CHECK_PY.encode(),
        capture_output=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr
    return r.stdout.decode()


def jl(*docs: dict[str, Any]) -> str:
    return "".join(json.dumps(d, separators=(",", ":")) + "\n" for d in docs)


def s(t: float, cg: Any = None, **over: Any) -> dict[str, Any]:
    d: dict[str, Any] = {"kind": "s", "t": t}
    if cg is not None:
        d["cg_cpu"] = cg
    d.update(over)
    return d


NOFOLLOW = pytest.mark.skipif(
    not hasattr(os, "O_NOFOLLOW"), reason="the pod's script needs O_NOFOLLOW (Linux, CI)"
)


@NOFOLLOW
def test_the_script_reads_both_files_after_the_last_start_line(tmp_path: Path) -> None:
    full = {**START, "gpu_facts": {"x": 1}, "pod_env": {"PATH": "/usr/bin"}}
    (tmp_path / "podstats.jsonl.1").write_text(jl(full, s(2.0, {"nr_throttled": 0})))
    (tmp_path / "podstats.jsonl").write_text(jl(s(3.0, {"nr_throttled": 5})))
    text = run_script(tmp_path)
    f = pod.fields(text)
    assert f["files"] == ["2"] and f["s_lines"] == ["2"] and f["with_counter"] == ["2"]
    assert f["first_t"] == ["2.0"] and f["last_t"] == ["3.0"] and f["last_nr_throttled"] == ["5"]
    kept = json.loads(f["start"][0])
    assert set(kept) == set(pod.CGROUP_START_KEEP)  # gpu_facts and pod_env are dropped
    assert pod.parse_cgroup_check(text)["outcome"] == "counter_found"


@NOFOLLOW
def test_the_script_counts_only_the_lines_after_the_last_start(tmp_path: Path) -> None:
    second = {**START, "t": 50.0, "cgroup": {}}
    (tmp_path / "podstats.jsonl").write_text(
        jl(START, s(2.0, {"nr_throttled": 1}), second, s(51.0, None), s(52.0, None))
    )
    rec = pod.parse_cgroup_check(run_script(tmp_path))
    assert rec["outcome"] == "no_counter" and rec["s_lines"] == 2 and rec["cgroup"] == {}


@NOFOLLOW
@pytest.mark.parametrize(
    "cg", [None, {}, {"nr_throttled": True}, {"nr_throttled": "5"}, {"nr_throttled": 1.5}, []]
)
def test_the_script_takes_only_an_integer_counter(tmp_path: Path, cg: Any) -> None:
    line = s(2.0, cg) if cg is not None else {**s(2.0), "cg_cpu": None}
    (tmp_path / "podstats.jsonl").write_text(jl(START, line))
    rec = pod.parse_cgroup_check(run_script(tmp_path))
    assert rec["outcome"] == "no_counter" and rec["with_counter"] == 0


@NOFOLLOW
def test_the_script_does_not_follow_a_link(tmp_path: Path) -> None:
    """A link is opened with O_NOFOLLOW (ELOOP): a file that exists but was not read, so
    "not_read", never "no pod sampler file" (which could be a D stop)."""
    other = tmp_path / "elsewhere.jsonl"
    other.write_text(jl(START, s(2.0, {"nr_throttled": 3})))
    (tmp_path / "podstats.jsonl").symlink_to(other)
    rec = pod.parse_cgroup_check(run_script(tmp_path))
    assert rec["files"] == 0 and rec["unreadable"] == 1
    assert rec["outcome"] == "not_read" and "could not be read" in rec["why"]


@NOFOLLOW
def test_the_script_counts_a_file_that_is_not_regular_as_unreadable(tmp_path: Path) -> None:
    (tmp_path / "podstats.jsonl.1").write_text(jl(START, s(2.0, {"nr_throttled": 3})))
    (tmp_path / "podstats.jsonl").mkdir()
    rec = pod.parse_cgroup_check(run_script(tmp_path))
    assert rec["files"] == 1 and rec["unreadable"] == 1
    assert rec["outcome"] == "not_read"  # the older file's counter does not end a row


@NOFOLLOW
@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root reads a file of mode 000"
)
def test_the_script_counts_a_file_it_may_not_open_as_unreadable(tmp_path: Path) -> None:
    f = tmp_path / "podstats.jsonl"
    f.write_text(jl(START, s(2.0)))
    f.chmod(0)
    try:
        rec = pod.parse_cgroup_check(run_script(tmp_path))
    finally:
        f.chmod(0o600)
    assert rec["files"] == 0 and rec["unreadable"] == 1 and rec["outcome"] == "not_read"


@NOFOLLOW
def test_the_script_counts_a_sampler_dir_that_is_a_file_as_unreadable(tmp_path: Path) -> None:
    (tmp_path / "podstats").write_text("")
    rec = pod.parse_cgroup_check(run_script(tmp_path / "podstats"))  # ENOTDIR
    assert rec["files"] == 0 and rec["unreadable"] == 2 and rec["outcome"] == "not_read"


@NOFOLLOW
def test_the_script_counts_an_unparsable_complete_line_as_bad(tmp_path: Path) -> None:
    (tmp_path / "podstats.jsonl").write_text(jl(START, s(2.0)) + '{"kind":"s","t":3.0,"cg\n')
    rec = pod.parse_cgroup_check(run_script(tmp_path))
    assert rec["bad_lines"] == 1 and rec["s_lines"] == 1
    assert rec["outcome"] == "not_read" and "unparsable sampler lines" in rec["why"]


@NOFOLLOW
def test_the_script_counts_a_too_deep_line_as_bad(tmp_path: Path) -> None:
    """json raises RecursionError (not a ValueError) on a deeply nested line: bad, no crash."""
    deep = '{"kind":"s","t":3.0,"x":' + "[" * 200_000 + "]" * 200_000 + "}\n"
    (tmp_path / "podstats.jsonl").write_text(jl(START, s(2.0)) + deep)
    rec = pod.parse_cgroup_check(run_script(tmp_path))
    assert rec["bad_lines"] == 1 and rec["s_lines"] == 1 and rec["outcome"] == "not_read"


@NOFOLLOW
def test_the_script_sets_aside_a_line_still_being_written(tmp_path: Path) -> None:
    text = jl(START, s(2.0)) + '{"kind":"s","t":3.0,"cg_cpu":{"nr_throttled":4'
    (tmp_path / "podstats.jsonl").write_text(text)
    rec = pod.parse_cgroup_check(run_script(tmp_path))
    assert rec["partial"] == 1 and rec["s_lines"] == 1 and rec["bad_lines"] == 0
    assert rec["with_counter"] == 0 and rec["outcome"] == "no_counter"


@NOFOLLOW
def test_the_script_reports_an_unparsable_start_line(tmp_path: Path) -> None:
    text = jl(START, s(2.0, {"nr_throttled": 1})) + '{"kind":"start","t":9\n' + jl(s(10.0))
    (tmp_path / "podstats.jsonl").write_text(text)
    out = run_script(tmp_path)
    assert pod.fields(out)["start"] == ["unparsable"]
    rec = pod.parse_cgroup_check(out)
    assert rec["outcome"] == "not_read" and "start line does not parse" in rec["why"]


@NOFOLLOW
def test_the_script_with_no_files(tmp_path: Path) -> None:
    rec = pod.parse_cgroup_check(run_script(tmp_path / "missing"))
    assert rec["files"] == 0 and rec["unreadable"] == 0
    assert rec["outcome"] == "no_sampler_lines" and rec["why"] == "no pod sampler file"


def test_the_pod_command_wraps_the_script() -> None:
    sh = pod.cgroup_check_script()
    assert 'echo "no-python3"' in sh and pod.CGROUP_CHECK_PY in sh
    assert f'"$py" -I - {pod.CGROUP_LOG_DIR} <<' in sh and pod.CGROUP_LOG_DIR.endswith("podstats")


# ---------------------------------------------------------------------------- the check's wait


def ssh_box(
    ctx: SessionCtx,
    k: Kit,
    answers: list[dict[str, Any]],
    took: Callable[[float], float] = lambda t: 0.0,
) -> list[float]:
    """A ready pod with an SSH endpoint; `pod-ssh` gives `answers` in turn (the last one
    again after them), each read taking `took(its start time)` seconds of the clock.
    Returns the clock times the reads started."""
    k.platform.add_row("pod1", ready=True, public_ip="198.51.100.7", ssh_port=40022)
    at: list[float] = []

    def pod_ssh(args: list[str], stdin: str) -> str:
        at.append(k.clock.t)
        k.clock.t += took(k.clock.t)
        return json.dumps(answers[min(len(at), len(answers)) - 1])

    k.runner.scripts["pod-ssh"] = pod_ssh
    return at


def ok(stdout: str) -> dict[str, Any]:
    return {"rc": 0, "stdout": stdout, "stderr_tail": ""}


def test_the_check_reads_again_until_the_sampler_has_lines(tmp_path: Path) -> None:
    ctx, k = make_ctx(tmp_path)
    nothing = output(files=0, start="none", s_lines=0, with_counter=0)
    at = ssh_box(ctx, k, [ok(nothing), ok(output())])
    rec = pod.cgroup_check(ctx)
    assert rec["outcome"] == "counter_found" and rec["reads"] == 2 and at == [0.0, 5.0]
    assert rec["pod_id"] == "pod1" and rec["waited_s"] == 5.0


def test_the_check_waits_60_s(tmp_path: Path) -> None:
    ctx, k = make_ctx(tmp_path)
    at = ssh_box(ctx, k, [ok(output(s_lines=0, with_counter=0))])
    rec = pod.cgroup_check(ctx)
    assert rec["outcome"] == "no_sampler_lines" and at[-1] == pod.CGROUP_CHECK_WAIT_S
    assert at == [5.0 * i for i in range(13)] and rec["reads"] == 13
    assert rec["last_read_s"] == 60.0
    assert "no s line after the sampler's start line after 60.0 s (13 reads)" in rec["why"]


def test_slow_reads_still_end_on_a_read_at_60_s(tmp_path: Path) -> None:
    """Each read takes 2 s: the reads start at 0, 7, ..., 56 s, and the last sleep is cut
    to 2 s so one more read starts at 60 s. Before, the check gave up after the read at
    56 s and could stop on a sampler whose first line came at 58 s (within the owner's
    60 s)."""
    ctx, k = make_ctx(tmp_path)
    at = ssh_box(ctx, k, [ok(output(s_lines=0, with_counter=0))], took=lambda t: 2.0)
    rec = pod.cgroup_check(ctx)
    assert at == [7.0 * i for i in range(9)] + [60.0]
    assert rec["outcome"] == "no_sampler_lines" and rec["last_read_s"] == 60.0
    assert rec["reads"] == 10 and rec["waited_s"] == 62.0


def test_a_read_that_spans_the_60_s_mark_is_followed_by_one_more(tmp_path: Path) -> None:
    """The read that starts at 55 s takes 10 s: it started before 60 s, so one more read
    starts at once (65 s), and only that one ends the wait."""
    ctx, k = make_ctx(tmp_path)
    nothing = ok(output(s_lines=0, with_counter=0))
    at = ssh_box(ctx, k, [nothing], took=lambda t: 10.0 if t == 55.0 else 0.0)
    rec = pod.cgroup_check(ctx)
    assert at == [5.0 * i for i in range(12)] + [65.0]
    assert rec["outcome"] == "no_sampler_lines" and rec["last_read_s"] == 65.0


def test_lines_in_the_last_read_are_no_stop(tmp_path: Path) -> None:
    """The sampler's first lines arrive between the 56 s read and 60 s: the read at 60 s
    finds them, so the outcome is no "no_sampler_lines" stop."""
    ctx, k = make_ctx(tmp_path)
    nothing = ok(output(s_lines=0, with_counter=0))
    at = ssh_box(ctx, k, [nothing] * 9 + [ok(output())], took=lambda t: 2.0)
    rec = pod.cgroup_check(ctx)
    assert at[-1] == 60.0 and rec["outcome"] == "counter_found" and rec["reads"] == 10


def test_a_failed_ssh_read_is_not_read_at_once(tmp_path: Path) -> None:
    ctx, k = make_ctx(tmp_path)
    at = ssh_box(ctx, k, [{"rc": 255, "stdout": "", "stderr_tail": "Connection refused"}])
    rec = pod.cgroup_check(ctx)
    assert rec["outcome"] == "not_read" and "exit 255" in rec["why"]
    assert at == [0.0] and k.clock.slept == 0 and rec["reads"] == 1


def test_a_signal_during_the_wait_goes_through(tmp_path: Path) -> None:
    ctx, k = make_ctx(tmp_path)
    ssh_box(ctx, k, [ok(output(s_lines=0, with_counter=0))])
    k.clock.on_sleep.append(lambda t: ctx.stop_event.set())
    with pytest.raises(SessionStop):
        pod.cgroup_check(ctx)


# ---------------------------------------------------------------------------- sessions


class Table:
    """A fake item table whose D check returns `record` (or raises `check_raises`)."""

    def __init__(self, record: dict[str, Any] | None = None) -> None:
        self.calls: list[str] = []
        self.checks = 0
        self.record = record or {"outcome": "counter_found", "why": "fake", "pod_id": "pod1"}
        self.raises: dict[str, BaseException] = {}
        self.check_raises: BaseException | None = None

    def _item(self, name: str) -> Any:
        def fn(ctx: SessionCtx, res: ItemResult, *extra: Any) -> Any:
            self.calls.append(name)
            if name == "c0":
                ctx.c5b_enabled = True
                ctx.c5b_gate = {"enabled": True, "why": "test gate"}
            if name in self.raises:
                raise self.raises[name]
            return name

        return fn

    def check(self, ctx: SessionCtx) -> dict[str, Any]:
        self.checks += 1
        if self.check_raises is not None:
            raise self.check_raises
        return dict(self.record)

    def table(self) -> m4.ItemTable:
        return m4.ItemTable(
            items={i: self._item(i) for i in m4.ITEMS if i not in ("c3", "c8", "c9", "c4")},
            companions={c: self._item(c) for c in m4.C10_COMPANIONS},
            c4_open=self._item("c4_open"),
            c4_close=self._item("c4_close"),
            cgroup_check=self.check,
        )


NO_COUNTER = {"outcome": "no_counter", "why": "3 s line(s)", "pod_id": "pod1", "s_lines": 3}
NO_LINES = {"outcome": "no_sampler_lines", "why": "no pod sampler file", "pod_id": "pod1"}
NO_LINES_LEAD = (
    "a read for the pod sampler's lines that started 60 s or more after the check's first read"
)


def session(
    tmp_path: Path,
    table: Table,
    phase: str = "8b",
    only: str | None = None,
    still_live: Any = (),
) -> tuple[SessionCtx, Kit, list[tuple[str, Any]]]:
    """A session on the fakes; returns the saves and the stop in the order they came."""
    ctx, k = make_ctx(tmp_path, phase=phase, start=M4Start(started_at=T0))
    k.platform.add_row("pod1", model=MODEL_OF[phase], ready=True, created_at=T0, price=None)
    ctx.trickle = Trickle(lambda: None, k.clock)
    events: list[tuple[str, Any]] = []
    real = ctx.stop_and_wait

    def stop_and_wait(reason: str, *, settle_s: float = FALLBACK_SETTLE_S) -> dict[str, Any]:
        events.append(("stop", reason))
        out = real(reason, settle_s=settle_s)
        if still_live != ():
            out["still_live"] = still_live
        return out

    ctx.stop_and_wait = stop_and_wait  # type: ignore[method-assign]
    m4.run_session(
        ctx,
        m4.select_items(phase, only),
        table.table(),
        save=lambda c: events.append(("save", json.loads(json.dumps(c.report.to_json())))),
    )
    return ctx, k, events


def saved_before_stop(events: list[tuple[str, Any]]) -> bool:
    at = next(i for i, (kind, _) in enumerate(events) if kind == "stop")
    return any(
        kind == "save" and ((doc.get("session") or {}).get("cgroup_check") or {}).get("stops")
        for kind, doc in events[:at]
    )


@pytest.mark.parametrize("phase", ["8b", "70b"])
def test_no_counter_stops_the_session_as_not_run(tmp_path: Path, phase: str) -> None:
    t = Table(NO_COUNTER)
    ctx, k, events = session(tmp_path, t, phase)
    r = ctx.report
    assert t.checks == 1 and t.calls == ["c0", "c7", "c18"]
    assert saved_before_stop(events)  # on disk before the pod is stopped
    assert r.stop is not None and r.stop["reason"] == CGROUP_STOP == "no_cgroup_counter"
    assert (
        "pod1: the pod sampler's 3 s lines after its start line hold no integer"
        in (r.stop["detail"])
    )
    assert [i.item for i in r.items] == ["c0", "c7", "c18"]
    assert r.not_run_stop and not r.failed and not r.passed and r.exit_code == 4
    doc = r.to_json()
    assert doc["not_run_stop"] is True and doc["d_stop_problems"] == []
    rec = r.session["cgroup_check"]
    assert rec["stops"] is True and rec["rule"] == m4.CGROUP_RULE
    assert dt.datetime.fromisoformat(rec["checked_at"]) >= T0
    assert ctx.trickle is not None and ctx.trickle._thread is None  # never started
    assert k.runner.cli_count("stop", MODEL_OF[phase]) == 1


def test_a_d_stop_whose_c18_failed_exits_1_and_is_still_no_fail(tmp_path: Path) -> None:
    t = Table(NO_COUNTER)
    t.raises["c18"] = AssertionError("RunPod still lists a pod")
    ctx, _, _ = session(tmp_path, t)
    r = ctx.report
    assert r.d_stop_problems == ["C18 FAIL: AssertionError: RunPod still lists a pod"]
    assert r.exit_code == 1 and not r.failed and not r.passed


@pytest.mark.parametrize(
    ("still_live", "why"),
    [(["p1"], "pods still live after the stop: ['p1']"), (None, "could not be read")],
)
def test_a_d_stop_that_left_pods_exits_1(tmp_path: Path, still_live: Any, why: str) -> None:
    ctx, _, _ = session(tmp_path, Table(NO_COUNTER), still_live=still_live)
    assert ctx.report.exit_code == 1 and why in ctx.report.d_stop_problems[0]


@pytest.mark.parametrize("phase", ["8b", "70b"])
def test_a_counter_found_runs_every_item(tmp_path: Path, phase: str) -> None:
    t = Table()
    ctx, _, _ = session(tmp_path, t, phase)
    assert t.checks == 1 and ctx.report.stop is None and ctx.report.passed
    assert ctx.report.session["cgroup_check"]["stops"] is False
    assert "c15" in t.calls if phase == "8b" else "c15" not in t.calls
    assert ctx.trickle is not None and ctx.trickle._thread is not None


@pytest.mark.parametrize("raised", [None, RuntimeError("driver bug")])
def test_a_failed_read_goes_on(tmp_path: Path, raised: Exception | None) -> None:
    t = Table({"outcome": "not_read", "why": "the read over SSH failed: exit 255"})
    t.check_raises = raised
    ctx, _, _ = session(tmp_path, t)
    rec = ctx.report.session["cgroup_check"]
    assert rec["outcome"] == "not_read" and rec["stops"] is False
    assert ctx.report.stop is None and ctx.report.passed and "c19" in t.calls
    if raised is not None:
        assert "RuntimeError: driver bug" in rec["why"]


def test_an_unknown_outcome_is_not_read(tmp_path: Path) -> None:
    ctx, _, _ = session(tmp_path, Table({"outcome": "maybe"}))
    assert ctx.report.session["cgroup_check"]["outcome"] == "not_read"
    assert ctx.report.stop is None


@pytest.mark.parametrize("phase", ["8b", "70b"])
def test_no_sampler_lines_stops_the_session_as_not_run(tmp_path: Path, phase: str) -> None:
    """The owner's answer of 2026-12-13T14:39:32.669Z, as built (no monkeypatch): a sampler
    that wrote no line in a read that started 60 s or more after the check's first read is
    a D stop, named by its own outcome and by what that read found."""
    t = Table(NO_LINES)
    ctx, _, events = session(tmp_path, t, phase)
    r = ctx.report
    assert t.calls == ["c0", "c7", "c18"] and saved_before_stop(events)
    assert r.stop is not None and r.stop["reason"] == CGROUP_STOP and r.exit_code == 4
    assert r.not_run_stop and not r.failed and not r.passed
    detail = r.stop["detail"]
    assert detail.startswith(f"pod1: {NO_LINES_LEAD} found no pod sampler file (no_sampler_lines;")
    assert "2026-12-13T14:39:32.669Z" in detail and "no_counter;" not in detail
    rec = r.session["cgroup_check"]
    assert rec["outcome"] == "no_sampler_lines" and rec["stops"] is True
    assert "2026-12-13T14:39:32.669Z" in rec["rule"]
    _, incomplete = m4.report_items_problems(r.to_json(), phase)
    assert f"{NO_LINES_LEAD} found no pod sampler file (no_sampler_lines;" in incomplete[0]
    assert "no cgroup counter found" not in incomplete[0]


def test_a_start_line_only_d_stop_says_what_the_read_found(tmp_path: Path) -> None:
    """A sampler that wrote its start line and then no s line: the stop text leads with the
    record's own why (no s line after the start line), not "wrote no line"."""
    ctx, k = make_ctx(tmp_path)
    ssh_box(ctx, k, [ok(output(s_lines=0, with_counter=0))])
    into: dict[str, Any] = {}
    with pytest.raises(SessionStop) as e:
        m4.after_wake_cgroup_check(ctx, "8b", pod.cgroup_check, into, lambda: None)
    found = "found no s line after the sampler's start line after 60.0 s (13 reads)"
    want = f"pod1: {NO_LINES_LEAD} {found} (no_sampler_lines; D,"
    assert e.value.reason == CGROUP_STOP and e.value.detail.startswith(want)
    assert "2026-12-13T14:39:32.669Z" in e.value.detail and "wrote no line" not in e.value.detail
    assert into["cgroup_check"]["outcome"] == "no_sampler_lines"
    assert m4.d_stop_what(into["cgroup_check"]) == e.value.detail.removeprefix("pod1: ")


@pytest.mark.parametrize(("value", "stops"), [(True, True), (False, False)])
def test_no_sampler_lines_stops_by_the_constant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: bool, stops: bool
) -> None:
    """The stop follows `NO_LINES_STOPS` (True, the owner's answer); False is kept as the
    control that the constant, not something else, makes this stop."""
    monkeypatch.setattr(pod, "NO_LINES_STOPS", value)
    ctx, _, events = session(tmp_path, Table(NO_LINES))
    r = ctx.report
    assert r.session["cgroup_check"]["stops"] is stops
    if stops:
        assert r.stop is not None and r.stop["reason"] == CGROUP_STOP and r.exit_code == 4
        assert "found no pod sampler file" in r.stop["detail"] and saved_before_stop(events)
    else:
        assert r.stop is None and r.passed and not r.not_run_stop


def test_the_texts_tell_a_no_counter_stop_from_a_no_line_stop() -> None:
    assert m4.d_stop_what({"outcome": "no_counter"}).startswith("no cgroup counter found")
    no_lines = m4.d_stop_what({"outcome": "no_sampler_lines"})
    assert "(no_sampler_lines;" in no_lines and "no cgroup counter" not in no_lines
    assert no_lines.startswith(f"{NO_LINES_LEAD} found no sampler line (its why not recorded)")
    assert "not recorded (None;" in m4.d_stop_what(None)
    doc = d_stopped()
    doc["session"]["cgroup_check"]["outcome"] = "no_sampler_lines"
    _, incomplete = m4.report_items_problems(doc, "8b")
    assert "(no_sampler_lines;" in incomplete[0] and "no cgroup counter" not in incomplete[0]


def test_the_fallback_text_tells_no_outcome_from_a_non_stop_outcome() -> None:
    """A record with an outcome that is not a stop outcome (only a hand-edited or damaged
    report) says so; only a missing record or outcome says 'not recorded'."""
    held = m4.d_stop_what({"outcome": "not_read"})
    assert held.startswith("its check's record holds no stop outcome ('not_read'; D, ")
    assert "not recorded" not in held
    for record in (None, {}, {"why": "x"}, {"outcome": None}):
        text = m4.d_stop_what(record)
        assert text.startswith("its check's outcome not recorded (None; D, "), record
        assert "holds no stop outcome" not in text
    doc = d_stopped()
    doc["session"]["cgroup_check"]["outcome"] = "not_read"
    problems, incomplete = m4.report_items_problems(doc, "8b")
    assert problems == [] and "holds no stop outcome ('not_read';" in incomplete[0]


def test_a_signal_during_the_save_before_a_d_stop_exits_1(tmp_path: Path) -> None:
    """The record says D made the stop, but the run ended as a signal stop: its C18 is NOT
    RUN (teardown-money is owed), so it exits 1, never 4, and is still no FAIL."""
    ctx, k = make_ctx(tmp_path, phase="8b", start=M4Start(started_at=T0))
    k.platform.add_row("pod1", model=MODEL_OF["8b"], ready=True, created_at=T0, price=None)
    ctx.trickle = Trickle(lambda: None, k.clock)
    fired: list[bool] = []

    def save(c: SessionCtx) -> None:
        if (c.report.session.get("cgroup_check") or {}).get("stops") and not fired:
            fired.append(True)
            raise StopRequested("SIGTERM")

    m4.run_session(ctx, m4.select_items("8b", None), Table(NO_COUNTER).table(), save=save)
    r = ctx.report
    assert fired and r.stop is not None and r.stop["reason"] == "signal"
    assert r.session["cgroup_check"]["stops"] is True and r.not_run_stop
    assert ctx.results["c18"].status == "NOT RUN"
    assert r.exit_code == 1 and not r.failed and not r.passed
    problems = r.d_stop_problems
    assert any(p.startswith("C18 NOT RUN: ") and "teardown-money" in p for p in problems)
    assert any("ended as a signal stop, not D's own: SIGTERM" in p for p in problems)


def test_a_signal_from_the_check_is_the_normal_signal_stop(tmp_path: Path) -> None:
    t = Table()
    t.check_raises = SessionStop("signal", "SIGTERM")
    ctx, _, _ = session(tmp_path, t)
    r = ctx.report
    assert r.stop is not None and r.stop["reason"] == "signal"
    assert "cgroup_check" not in r.session and not r.not_run_stop and r.exit_code == 1
    assert ctx.results["c18"].status == "NOT RUN"


def test_the_rehearsal_records_the_check_as_skipped(tmp_path: Path) -> None:
    t = Table(NO_COUNTER)
    ctx, k = make_ctx(tmp_path, phase="rehearse")
    k.platform.add_row("local-1", ready=True, price=None, created_at=T0)
    m4.run_session(ctx, m4.select_items("rehearse", None), t.table())
    assert t.checks == 0 and ctx.report.session["cgroup_check"] == m4.CGROUP_SKIPPED
    assert ctx.report.session["cgroup_check"]["outcome"] == "skipped"


def test_an_only_run_is_checked_once(tmp_path: Path) -> None:
    t = Table()
    session(tmp_path, t, only="c2")
    assert t.checks == 1 and t.calls == ["c0", "c7", "c2", "c18"]


# ---------------------------------------------------------------------------- the report checks


def d_stopped(c7: str = "PASS", c18: str = "PASS", still_live: Any = ()) -> dict[str, Any]:
    """An 8B report as the driver writes it after a D stop."""
    doc = verdict_report("8b")
    items = {i["item"]: i for i in doc["items"]}
    doc["items"] = [
        items["c0"],
        {**items["c7"], "status": c7, "notes": ["C7 failed"] if c7 == "FAIL" else []},
        {**items["c18"], "status": c18, "notes": ["money off"] if c18 == "FAIL" else []},
    ]
    at = (C18_AT["8b"] - dt.timedelta(minutes=30)).isoformat()
    doc.update(
        passed=False,
        stop={"reason": CGROUP_STOP, "detail": "pod1: ...", "at": at},
        stopping={"reason": CGROUP_STOP, "still_live": list(still_live)},
    )
    doc["session"]["cgroup_check"] = {"outcome": "no_counter", "stops": True, "checked_at": at}
    return doc


# The deleted `verdict` command read these through `check_session_report` (the owner's
# answer of 2026-12-21, "Delete it (Recommended)"): the tests now call it themselves.
@pytest.mark.parametrize("c7", ["PASS", "FAIL"])
def test_the_report_check_reads_a_d_stop_as_incomplete(c7: str) -> None:
    problems = m4.check_session_report(d_stopped(c7=c7), "8b", V_RELEASE)
    assert not any("did not pass" in p for p in problems), problems
    assert any("stopped right after the wake" in p and "m4-8b.json" in p for p in problems)


def test_the_report_check_names_the_d_stops_failed_cleanup() -> None:
    problems = m4.check_session_report(d_stopped(c18="FAIL"), "8b", V_RELEASE)
    assert not any("did not pass" in p for p in problems), problems
    assert any("the stop's cleanup failed: C18 FAIL: money off" in p for p in problems)


def test_the_70b_refuses_after_a_d_stopped_8b() -> None:
    problems = m4.check_before_70b(d_stopped(), V_RELEASE, M4Start(started_at=T0))
    assert problems and all("incomplete" in p for p in problems)
    assert any("§3 step 4" in p for p in problems)


def test_a_recomputed_d_stop_keeps_its_exit_code() -> None:
    assert M4Report.judged(d_stopped()).exit_code == 4
    assert M4Report.judged(d_stopped(c7="FAIL")).exit_code == 4
    assert M4Report.judged(d_stopped(c18="FAIL")).exit_code == 1
    assert M4Report.judged(d_stopped(still_live=["p1"])).exit_code == 1
    doc = d_stopped()
    doc["stopping"] = {"still_live": None}
    assert M4Report.judged(doc).exit_code == 1
    # Saved before the stop by a driver that was then killed: the record, no stop field.
    early = d_stopped()
    early.update(stop=None, stopping=None)
    assert not_run_stop(early) and M4Report.judged(early).exit_code == 4
    assert not M4Report.judged(early).passed
    assert m4.report_items_problems(early, "8b")[0] == []
    assert not not_run_stop(verdict_report("8b"))


def test_a_d_stop_without_a_checked_c18_or_ended_by_another_stop_exits_1() -> None:
    assert M4Report.judged(d_stopped(c18=PENDING)).exit_code == 4
    not_run = M4Report.judged(d_stopped(c18="NOT RUN"))
    assert not_run.exit_code == 1 and not not_run.failed
    assert not_run.d_stop_problems == ["C18 NOT RUN: (no note)"]
    no_c18 = d_stopped()
    no_c18["items"] = [i for i in no_c18["items"] if i["item"] != "c18"]
    r = M4Report.judged(no_c18)
    assert r.exit_code == 1 and not r.failed and not r.passed
    assert r.d_stop_problems == ["C18 not recorded: M4's money was not checked after the stop"]
    signal = d_stopped()
    signal["stop"] = {**signal["stop"], "reason": "signal", "detail": "SIGHUP"}
    r = M4Report.judged(signal)
    assert r.not_run_stop and r.exit_code == 1 and not r.failed and not r.passed
    assert r.d_stop_problems == ["the run ended as a signal stop, not D's own: SIGHUP"]
    _, incomplete = m4.report_items_problems(signal, "8b")
    assert "the stop's cleanup failed: the run ended as a signal stop" in incomplete[0]


# ---------------------------------------------------------------------------- the on-disk check


def run_cmd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, json_path: Path | None, record: Any
) -> tuple[int, SessionCtx]:
    ctx, k = make_ctx(tmp_path, start=M4Start(started_at=T0))
    k.platform.add_row("pod1", ready=True, created_at=T0, price=None)
    ctx.trickle = Trickle(lambda: None, k.clock)
    ctx.args.json = None if json_path is None else str(json_path)
    monkeypatch.setattr(m4, "box_ctx", lambda args, phase: ctx)
    monkeypatch.setattr(m4, "box_setup", lambda c: None)
    monkeypatch.setattr(m4, "box_finish", lambda c: None)
    return m4._session(ctx.args, "8b", Table(record).table()), ctx


def test_a_d_stop_on_disk_exits_4(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    code, ctx = run_cmd(tmp_path, monkeypatch, None, NO_COUNTER)
    assert code == 4
    doc = json.loads((ctx.acceptance_dir / "m4-8b.json").read_text())
    assert doc["session"]["cgroup_check"]["stops"] is True and doc["not_run_stop"] is True


def test_a_no_line_d_stop_on_disk_exits_4_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, ctx = run_cmd(tmp_path, monkeypatch, None, NO_LINES)
    assert code == 4
    doc = json.loads((ctx.acceptance_dir / "m4-8b.json").read_text())
    assert doc["session"]["cgroup_check"]["outcome"] == "no_sampler_lines"
    assert doc["session"]["cgroup_check"]["stops"] is True and doc["not_run_stop"] is True
    out = capsys.readouterr().out
    assert f"NOT RUN (exit 4): stopped right after the wake, {NO_LINES_LEAD} found no pod" in out
    assert "no cgroup counter found" not in out


def test_a_d_stop_outside_the_acceptance_dir_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _ = run_cmd(tmp_path, monkeypatch, tmp_path / "elsewhere" / "m4-8b.json", NO_COUNTER)
    assert code == 1
    assert "the D stop is not on disk where the two-in-a-row count reads it" in (
        capsys.readouterr().out
    )


def test_a_d_stop_whose_report_was_not_written_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "acceptance" / "m4-8b.json"
    path.mkdir(parents=True)  # write_report's replace fails (its OSError path)
    code, _ = run_cmd(tmp_path, monkeypatch, path, NO_COUNTER)
    out = capsys.readouterr().out
    assert code == 1 and "report not written" in out and "not on disk" in out


def test_no_on_disk_check_without_a_d_stop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    code, _ = run_cmd(tmp_path, monkeypatch, tmp_path / "elsewhere" / "m4-8b.json", None)
    assert code == 0


@pytest.mark.parametrize("killed", [False, True])
def test_a_run_never_writes_over_a_d_stopped_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    killed: bool,
) -> None:
    """Without loom-deploy's move aside the next run's first save would replace the earlier
    D-stopped m4-8b.json, and the two-in-a-row count would lose that stop."""
    path = tmp_path / "acceptance" / "m4-8b.json"
    path.parent.mkdir(parents=True)
    old = d_stopped()
    if killed:  # saved before the stop by a driver that was then killed: the record only
        old.update(stop=None, stopping=None)
    path.write_text(json.dumps(old))
    before = path.read_bytes()
    code, ctx = run_cmd(tmp_path, monkeypatch, None, None)
    out = capsys.readouterr().out
    assert code == 1 and "holds a D-stopped report" in out and "move it aside" in out
    assert path.read_bytes() == before and ctx.report.items == [] and ctx.results == {}
    n, _, problems = m4.cgroup_row(path.parent)
    assert n == 1 and problems == []


def test_a_run_writes_over_a_report_that_is_no_d_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "acceptance" / "m4-8b.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(verdict_report("8b")))
    code, _ = run_cmd(tmp_path, monkeypatch, None, None)
    assert code == 0
    assert json.loads(path.read_text())["session"]["cgroup_check"]["outcome"] == "counter_found"


# ---------------------------------------------------------------------------- two in a row


def rec(at: dt.datetime, outcome: str = "no_counter", stops: bool = True) -> dict[str, Any]:
    return {"outcome": outcome, "stops": stops, "checked_at": at.isoformat()}


def write_session(
    acc: Path, name: str, record: dict[str, Any] | None, phase: str = "8b", stop: str | None = None
) -> None:
    r = M4Report(phase, MODEL_OF[phase])
    if record is not None:
        r.session["cgroup_check"] = record
    if stop is not None:
        r.stop = {"reason": stop, "detail": "x", "at": T0.isoformat()}
    acc.mkdir(parents=True, exist_ok=True)
    (acc / name).write_text(json.dumps(r.to_json(), default=str))


def write_probe(tmp_path: Path, acc: Path, name: str, record: dict[str, Any] | None) -> None:
    ctx, _ = make_ctx(tmp_path / f"probe-{name}", phase=probe.PROBE_PHASE)
    report = probe.new_report(ctx, probe.ProbePlan(bare_trial=True))
    report["cgroup_check"] = record
    if record is not None and record.get("stops"):
        report["exit_reason"] = CGROUP_STOP
        report["stop"] = {"reason": CGROUP_STOP, "detail": "x", "at": T0.isoformat()}
    probe.write_report(report, acc / name)


def write_reopen(acc: Path, *ats: dt.datetime) -> None:
    reopens = [
        {
            "at": at.isoformat(),
            "owner_words": "Go on.",
            "owner_words_at": at.isoformat(),
            "after_stops": 2,
            "last_stop": "m4-8b.json",
        }
        for at in ats
    ]
    doc = {"format": CGROUP_REOPENS_FORMAT, "reopens": reopens}
    (acc / CGROUP_REOPENS_FILE).write_text(json.dumps(doc))


def h(hours: float) -> dt.datetime:
    return T0 - dt.timedelta(hours=hours)


def test_two_stops_are_two_in_a_row(tmp_path: Path) -> None:
    acc = tmp_path / "acc"
    write_session(acc, "m4-8b.20261207T090000Z.json", rec(h(3)))
    write_session(acc, "m4-8b.json", rec(h(1)))
    n, row, problems = m4.cgroup_row(acc)
    assert (n, problems) == (2, [])
    assert [e["report"] for e in row] == ["m4-8b.20261207T090000Z.json", "m4-8b.json"]


def test_only_a_found_counter_ends_a_row(tmp_path: Path) -> None:
    acc = tmp_path / "acc"
    write_session(acc, "m4-8b.20261207T080000Z.json", rec(h(3)))
    write_session(acc, "m4-8b.20261207T090000Z.json", rec(h(2), "counter_found", False))
    write_session(acc, "m4-8b.json", rec(h(1)))
    assert m4.cgroup_row(acc)[0] == 1
    # A read that failed, a skipped check, a no-line read that did not stop and a report of
    # an older release (no record) neither count nor end a row.
    write_session(acc, "m4-8b.20261207T090000Z.json", rec(h(2), "not_read", False))
    write_session(acc, "m4-8b.20261207T093000Z.json", rec(h(1.8), "no_sampler_lines", False))
    write_session(acc, "m4-8b.20261207T094000Z.json", None, stop="time_box")
    write_session(acc, "m4-70b.json", rec(h(1.5), "skipped", False), phase="70b")
    assert m4.cgroup_row(acc)[0] == 2


def test_the_trial_pods_stops_count_in_the_same_row(tmp_path: Path) -> None:
    acc = tmp_path / "acc"
    write_probe(tmp_path, acc, "m4-probe-20261207T090000Z.json", rec(h(3)))
    write_session(acc, "m4-70b.20261207T100000Z-1.json", rec(h(2)), phase="70b")
    n, row, _ = m4.cgroup_row(acc)
    assert n == 2 and row[0]["report"] == "m4-probe-20261207T090000Z.json"
    write_probe(tmp_path, acc, "m4-probe-20261207T110000Z.json", rec(h(1), "counter_found", False))
    assert m4.cgroup_row(acc)[0] == 0


def test_a_stop_reason_alone_counts(tmp_path: Path) -> None:
    acc = tmp_path / "acc"
    write_session(acc, "m4-8b.20261207T090000Z.json", None, stop=CGROUP_STOP)
    write_session(acc, "m4-8b.json", rec(h(1)))
    assert m4.cgroup_row(acc)[0] == 2


def test_the_events_are_ordered_by_their_time_not_their_names(tmp_path: Path) -> None:
    acc = tmp_path / "acc"
    write_session(acc, "m4-70b.json", rec(h(1)), phase="70b")  # the latest, first by name
    write_session(acc, "m4-8b.json", rec(h(2), "counter_found", False))
    write_session(acc, "m4-8b.20261207T090000Z.json", rec(h(3)))
    n, row, _ = m4.cgroup_row(acc)
    assert n == 1 and row == [{"report": "m4-70b.json", "at": h(1).isoformat()}]


def test_the_owners_word_ends_a_row(tmp_path: Path) -> None:
    acc = tmp_path / "acc"
    write_session(acc, "m4-8b.20261207T080000Z.json", rec(h(3)))
    write_session(acc, "m4-8b.json", rec(h(2)))
    assert m4.cgroup_row(acc)[0] == 2  # no reopens file: no reopen (the strict case)
    write_reopen(acc, h(1.5))
    assert m4.cgroup_row(acc)[0] == 0
    write_session(acc, "m4-70b.json", rec(h(1)), phase="70b")
    assert m4.cgroup_row(acc)[0] == 1


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("m4-8b.json", "{not json"),
        ("m4-probe-20261207T090000Z.json", "[1, 2]"),
        (CGROUP_REOPENS_FILE, "{not json"),
        (CGROUP_REOPENS_FILE, json.dumps({"format": "other", "reopens": []})),
        (CGROUP_REOPENS_FILE, json.dumps({"format": CGROUP_REOPENS_FORMAT, "reopens": [{}]})),
    ],
)
def test_a_file_that_does_not_parse_is_a_problem(tmp_path: Path, name: str, text: str) -> None:
    acc = tmp_path / "acc"
    acc.mkdir()
    (acc / name).write_text(text)
    _, _, problems = m4.cgroup_row(acc)
    assert len(problems) == 1 and name in problems[0] and "repair it by hand" in problems[0]


def test_an_event_with_no_time_is_a_problem(tmp_path: Path) -> None:
    acc = tmp_path / "acc"
    acc.mkdir()
    doc = {"driver": "loom-m4-acceptance", "phase": "8b", "session": {}}
    doc["session"]["cgroup_check"] = {"outcome": "no_counter", "stops": True}
    (acc / "m4-8b.json").write_text(json.dumps(doc))
    assert "with no time" in m4.cgroup_row(acc)[2][0]
    doc["started_at"] = h(1).isoformat()  # the report's own start time stands in
    (acc / "m4-8b.json").write_text(json.dumps(doc))
    assert m4.cgroup_row(acc)[:2] == (1, [{"report": "m4-8b.json", "at": h(1).isoformat()}])


def two_stops(acc: Path) -> None:
    write_session(acc, "m4-8b.20261207T090000Z.json", rec(h(2)))
    write_session(acc, "m4-70b.20261207T100000Z.json", rec(h(1)), phase="70b")


def c0_ctx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[SessionCtx, Kit]:
    ctx, k = make_ctx(tmp_path, phase="8b", manual_timeout_s=20.0)
    box_ready(tmp_path, ctx, k, "8b", monkeypatch)
    two_stops(ctx.acceptance_dir)
    return ctx, k


def test_c0_refuses_after_two_stops_with_no_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = c0_ctx(tmp_path, monkeypatch)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL" and any("cgroup-reopen" in n for n in res.notes), res.notes
    assert [m["name"] for m in ctx.report.manual] == ["cgroup-reopen"]  # C0's own not asked
    assert res.numbers["cgroup_stops_in_row"] == 2 and len(res.numbers["cgroup_row_evidence"]) == 2
    assert k.runner.cli == [] and not (ctx.acceptance_dir / "m4-start.json").exists()
    assert not (ctx.acceptance_dir / CGROUP_REOPENS_FILE).exists()


def test_c0_takes_the_owners_word_and_records_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = c0_ctx(tmp_path, monkeypatch)
    words = {"owner_words": "Go on.", "owner_words_at": h(0.5).isoformat()}
    answer_manual(ctx, k.clock, "cgroup-reopen", words, at=4)
    answer_manual(ctx, k.clock, "c0", CONFIRM, at=10)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "PASS", res.notes
    kept = json.loads((ctx.acceptance_dir / CGROUP_REOPENS_FILE).read_text())
    assert kept["format"] == CGROUP_REOPENS_FORMAT and len(kept["reopens"]) == 1
    reopen = kept["reopens"][0]
    assert reopen == res.numbers["cgroup_reopen"]
    assert reopen["owner_words"] == "Go on." and reopen["after_stops"] == 2
    assert reopen["last_stop"] == "m4-70b.20261207T100000Z.json"
    assert m4.cgroup_row(ctx.acceptance_dir)[0] == 0


@pytest.mark.parametrize(
    "words",
    [
        {"owner_words": "Go on.", "owner_words_at": h(1.5).isoformat()},  # before the 2nd
        {"owner_words": " ", "owner_words_at": h(0.5).isoformat()},
        {"owner_words": "Go on.", "owner_words_at": "soon"},
        {"owner_words_at": h(0.5).isoformat()},
    ],
)
def test_c0_refuses_a_wrong_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, words: dict[str, Any]
) -> None:
    ctx, k = c0_ctx(tmp_path, monkeypatch)
    answer_manual(ctx, k.clock, "cgroup-reopen", words, at=4)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL" and any("two D stops in a row" in n for n in res.notes)
    assert not (ctx.acceptance_dir / CGROUP_REOPENS_FILE).exists()


def test_c0_refuses_an_owners_time_later_than_the_drivers_clock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = c0_ctx(tmp_path, monkeypatch)
    words = {"owner_words": "Go on.", "owner_words_at": (T0 + dt.timedelta(minutes=5)).isoformat()}
    answer_manual(ctx, k.clock, "cgroup-reopen", words, at=4)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL" and any("cannot be in the future" in n for n in res.notes)
    assert m4.cgroup_row(ctx.acceptance_dir)[0] == 2


def test_c0_refuses_when_the_reopen_cannot_be_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = c0_ctx(tmp_path, monkeypatch)
    (ctx.acceptance_dir / "m4-cgroup-reopens.tmp").mkdir()  # the write's tmp file
    words = {"owner_words": "Go on.", "owner_words_at": h(0.5).isoformat()}
    answer_manual(ctx, k.clock, "cgroup-reopen", words, at=4)
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL" and any("could not be written" in n for n in res.notes)
    assert m4.cgroup_row(ctx.acceptance_dir)[0] == 2


def test_c0_asks_nothing_when_another_problem_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, k = c0_ctx(tmp_path, monkeypatch)
    k.runner.scripts["list-pods"] = lambda args, stdin: json.dumps([{"id": "theirs"}])
    res = m4.run_item(ctx, "c0", m4.c0)
    assert res.status == "FAIL" and ctx.report.manual == []
    assert any("RunPod lists 1 pod" in n for n in res.notes)
    assert any("two D stops in a row" in n for n in res.notes)


def probe_ctx(tmp_path: Path) -> tuple[SessionCtx, Kit]:
    start = M4Start(
        started_at=STARTED, balance_baseline_usd=Decimal("50"), balance_baseline_at=STARTED
    )
    ctx, k = make_ctx(tmp_path, phase=probe.PROBE_PHASE, start=start, manual_timeout_s=20.0)
    ctx.time_box_s = probe.PROBE_TIME_BOX_S
    return ctx, k


@pytest.mark.parametrize("trial", [True, False])
def test_the_probes_preflight_refuses_the_same_way(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, trial: bool
) -> None:
    ctx, k = probe_ctx(tmp_path)
    acc = ctx.acceptance_dir
    acc.mkdir(parents=True)
    two_stops(acc)
    release = {"release": "a" * 40, "serving": "m4-8b", "manifest": {"podproxy_bundle": "x"}}
    (acc / "release.json").write_text(json.dumps(release))
    k.runner.scripts["preflight"] = lambda a, s: json.dumps({"mock_backend": False})
    k.runner.scripts["lease-check"] = lambda a, s: json.dumps({"problems": []})
    k.runner.scripts["list-pods"] = lambda a, s: "[]"
    monkeypatch.setattr(m4, "fetch_text", lambda url: "\n".join(m4.GATEWAY_METRICS))
    plan = probe.ProbePlan(bare_trial=trial)
    report = probe.new_report(ctx, plan)
    with pytest.raises(probe.ProbeRefused) as e:
        probe.probe_preflight(ctx, plan, report)
    assert "two D stops in a row" in str(e.value) and "no rehearsal report" in str(e.value)
    assert ctx.report.manual == []  # another problem refuses too: no MANUAL step
    assert report["preflight"]["cgroup_stops_in_row"] == 2


def test_the_probes_reopen_is_its_own_manual_step_and_its_only_new_file(tmp_path: Path) -> None:
    ctx, k = probe_ctx(tmp_path)
    acc = ctx.acceptance_dir
    two_stops(acc)
    before = {p.name for p in acc.iterdir()}
    words = {"owner_words": "Go on.", "owner_words_at": h(0.5).isoformat()}
    answer_manual(ctx, k.clock, "cgroup-reopen", words, at=4)
    record: dict[str, Any] = {}
    assert m4.cgroup_row_problems(ctx, record, ask=True) == []
    assert ctx.report.manual[0]["name"] == "cgroup-reopen"
    assert ctx.manual_path("cgroup-reopen").name == "probe-cgroup-reopen.json"
    after = {p.name for p in acc.iterdir()}
    assert after - before - {"manual"} == {CGROUP_REOPENS_FILE}
    assert list((acc / "manual").iterdir()) == []  # the answer was taken
    assert record["cgroup_reopen"]["owner_words"] == "Go on."


# ---------------------------------------------------------------------------- the probe


class ProbeBox:
    def __init__(self, ctx: SessionCtx, k: Kit, record: dict[str, Any]) -> None:
        self.ctx, self.k, self.record = ctx, k, record
        self.calls: list[str] = []
        self.checks = 0

    def step(self, name: str) -> Any:
        def fn(ctx: SessionCtx, plan: Any, out: dict[str, Any], report: Any) -> None:
            self.calls.append(name)
            if name == "wake":
                self.k.platform.add_row("pod1", ready=True)
                ctx.note_first_create(ctx.rows())

        return fn

    def check(self, ctx: SessionCtx) -> dict[str, Any]:
        self.checks += 1
        self.calls.append("check")
        return dict(self.record)

    def table(self) -> probe.ProbeTable:
        return probe.ProbeTable(
            preflight=lambda c, p, r: self.calls.append("preflight"),
            setup=lambda c: None,
            finish=lambda c: None,
            steps={n: self.step(n) for n in (*probe.STEPS, *probe.TRIAL_STEPS)},
            cgroup_check=self.check,
        )


TRIAL = probe.ProbePlan(bare_trial=True, gateway_rep=False, sweep=False, sampler_ab=False)


def run_trial(
    tmp_path: Path, record: dict[str, Any], plan: probe.ProbePlan = TRIAL
) -> tuple[ProbeBox, dict[str, Any], list[tuple[str, Any]], Path]:
    ctx, k = probe_ctx(tmp_path)
    box = ProbeBox(ctx, k, record)
    path = ctx.acceptance_dir / "m4-probe-20261213T000000Z.json"
    report = probe.new_report(ctx, plan)
    events: list[tuple[str, Any]] = []
    real = ctx.stop_and_wait

    def stop_and_wait(reason: str, *, settle_s: float = FALLBACK_SETTLE_S) -> dict[str, Any]:
        events.append(("stop", reason))
        return real(reason, settle_s=settle_s)

    ctx.stop_and_wait = stop_and_wait  # type: ignore[method-assign]

    def save() -> None:
        probe.write_report(report, path)
        events.append(("save", json.loads(path.read_text())))

    probe.run_probe(ctx, plan, box.table(), report, save=save)
    return box, json.loads(path.read_text()), events, path


def test_a_trial_with_no_counter_stops_after_its_wake(tmp_path: Path) -> None:
    box, doc, events, path = run_trial(tmp_path, NO_COUNTER)
    assert box.calls == ["preflight", "wake", "check"]  # no paths_preflight
    assert doc["exit_reason"] == CGROUP_STOP and doc["stop"]["reason"] == CGROUP_STOP
    assert doc["cgroup_check"]["stops"] is True and doc["verdict_fields_withheld"] == []
    at = next(i for i, (kind, _) in enumerate(events) if kind == "stop")
    assert any(
        kind == "save" and (d.get("cgroup_check") or {}).get("stops") for kind, d in events[:at]
    )
    assert m4.d_stop_on_disk_problem(path, path.parent, probe=True) is None
    # F5: the run left only its own report in the acceptance directory.
    assert sorted(p.name for p in path.parent.iterdir()) == [path.name]
    assert m4.cgroup_row(path.parent)[0] == 1


def test_a_trial_with_a_counter_runs_every_step(tmp_path: Path) -> None:
    box, doc, _, path = run_trial(tmp_path, {"outcome": "counter_found", "why": "fake"})
    assert box.calls == ["preflight", "wake", "check", "paths_preflight", "bare_pairs", "pod_logs"]
    assert doc["exit_reason"] == "end" and doc["cgroup_check"]["stops"] is False
    assert sorted(p.name for p in path.parent.iterdir()) == [path.name]


def test_the_plain_probe_is_not_checked(tmp_path: Path) -> None:
    box, doc, _, _ = run_trial(tmp_path, NO_COUNTER, probe.ProbePlan())
    assert box.checks == 0 and doc["exit_reason"] == "end" and "cgroup_check" not in doc


def test_the_probe_command_exits_1_on_a_d_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ctx, k = probe_ctx(tmp_path)
    box = ProbeBox(ctx, k, NO_COUNTER)
    monkeypatch.setattr(m4, "box_ctx", lambda args, phase: ctx)
    args = m4.parser().parse_args(
        ["probe", "--bare-trial", "--acceptance-dir", str(ctx.acceptance_dir)]
    )
    assert probe._probe(args, box.table()) == 1
    out = capsys.readouterr().out
    assert f"probe ended: {CGROUP_STOP}" in out and "not on disk" not in out
    names = [p.name for p in ctx.acceptance_dir.iterdir()]
    assert names == ["m4-probe-20270107T120000Z.json"]
