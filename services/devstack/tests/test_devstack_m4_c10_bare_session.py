"""The bare arm's SSH session as the poolmgr container runs it (`m4_pod_checks`): the session
holds the program's stdin open (its lifeline) until the run's end line, then closes it;
how a session ends (its end, it ended first, a stop, the timeout, a client that ignores
the close and is killed); a cut output; the stop by run id (this container's session
first, then the stop program); the read of the guard's and sampler's lines around a bare
window and its summary. One test runs the real program (`m4_c10_bare`'s loader and
preflight) through `pod_bare` against the loopback engine stub, as the pod would, and
reads it back with the driver's own reader. The SSH client is replaced by a local
process; nothing here is timed against a wall-clock limit that load could miss.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import signal
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
from devstack_m4_c10_bare_stub import MODEL, Engine, request

from loom_devstack import m4_c10_bare as bare_client
from loom_devstack import m4_c10_judge as judge
from loom_devstack import m4_items_load as load
from loom_devstack import m4_pod_checks as checks
from loom_poolmgr import podlogs
from loom_poolmgr.scripts import pod_compile_guard as cg

RID = "c10-0123456789abcdef"
END = f"{checks.BARE_END} {RID}"
LINUX = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="/proc and signals")

# A stand-in for the pod's program behind the SSH client: it reads its input (n bytes),
# then, by mode: "end" prints the end line, then waits for its stdin to close and says so
# ("LOST" if it closed before the end line was printed); "eof" ends at once; "hold" waits
# for the close and says so; "stuck" ignores the close.
CHILD = r"""
import os, sys, threading, time
mode, n, end = sys.argv[1], int(sys.argv[2]), sys.argv[3]
got = sys.stdin.buffer.read(n)
out = sys.stdout.buffer
def say(text):
    out.write(text.encode() + b"\n")
    out.flush()
say("got %d" % len(got))
if mode == "eof":
    os._exit(0)
closed = threading.Event()
def watch():
    sys.stdin.buffer.read(1)
    closed.set()
threading.Thread(target=watch, daemon=True).start()
if mode == "end":
    time.sleep(0.2)
    if closed.is_set():
        say("LOST")
    say(end)
    closed.wait(120)
    say("closed-after-end")
elif mode == "hold":
    closed.wait(120)
    say("closed")
elif mode == "stuck":
    time.sleep(120)
os._exit(0)
"""


def child(mode: str, n: int) -> list[str]:
    return [sys.executable, "-I", "-c", CHILD, mode, str(n), END]


def test_the_session_holds_stdin_open_until_the_end_line_then_closes_it() -> None:
    data = b"x" * 100_000
    r = checks.held_session(child("end", len(data)), data, END, 120)
    assert r["ended"] == "end" and r["rc"] == 0 and not r["killed"], r
    lines = r["stdout"].splitlines()
    assert lines[0] == "got 100000" and END in lines and "LOST" not in lines
    assert lines[-1] == "closed-after-end"  # stdin closed only after the end line
    assert r["cut"] is False and r["write_error"] is None


def test_a_session_that_ends_first_is_eof() -> None:
    r = checks.held_session(child("eof", 3), b"abc", END, 120)
    assert r["ended"] == "eof" and r["rc"] == 0 and END not in r["stdout"]


def test_the_timeout_closes_stdin_and_the_program_stops_on_its_lifeline() -> None:
    r = checks.held_session(child("hold", 3), b"abc", END, 0.5, grace_s=60)
    assert r["ended"] == "timeout" and not r["killed"] and r["rc"] == 0
    assert r["stdout"].splitlines()[-1] == "closed"


def test_a_stop_closes_stdin_at_once() -> None:
    stop = threading.Event()
    stop.set()
    r = checks.held_session(child("hold", 3), b"abc", END, 120, stop=stop, grace_s=60)
    assert r["ended"] == "stopped" and r["stdout"].splitlines()[-1] == "closed"


def test_a_client_that_ignores_the_close_is_killed_after_its_grace() -> None:
    r = checks.held_session(child("stuck", 3), b"abc", END, 0.2, grace_s=0.5)
    assert r["ended"] == "timeout" and r["killed"] is True


def test_an_output_past_the_limit_is_cut_and_said_so() -> None:
    r = checks.held_session(child("end", 3), b"abc", END, 120, max_stdout=10)
    assert r["ended"] == "end" and r["cut"] is True and r["stdout_bytes"] <= 10


def test_pod_bare_takes_its_input_from_the_data_and_refuses_a_bad_run_id() -> None:
    raw = b"frame bytes"
    data = {"stdin_b64": base64.b64encode(raw).decode(), "timeout_s": 120, "stop_grace_s": 60}
    r = checks.pod_bare(RID, data, argv=child("end", len(raw)), stop=threading.Event())
    assert r["ended"] == "end" and r["stdout"].splitlines()[0] == f"got {len(raw)}"
    with pytest.raises(SystemExit, match="bad run id"):
        checks.pod_bare("Bad Id!", data, argv=child("end", 1), stop=threading.Event())


def test_the_real_program_runs_through_the_session_and_reads_back() -> None:
    """`m4_c10_bare`'s loader and preflight in their own process, its frame and data sent
    as the driver sends them (`m4_items_load.bare_stdin`, less the `bash -s` lines this
    machine may not run), through `pod_bare`, read back by `read_bare`."""
    with Engine() as engine:
        data = {
            "model": MODEL,
            "requests": [request(i, max_tokens=4) for i in range(3)],
            "cache_salt": "0011223344556677",
            "request_timeout_s": 30.0,
            "engine_port": engine.port,
        }
        stdin = bare_client.frame_input(bare_client.source_bytes(), data)
        argv = [sys.executable, "-I", "-B", "-c", bare_client.LOADER, "c10-bare-preflight", RID]
        wire = {"stdin_b64": base64.b64encode(stdin).decode(), "timeout_s": 120}
        session = checks.pod_bare(RID, wire, argv=argv, stop=threading.Event())
    assert session["ended"] == "end", session
    result, faults = load.read_bare("ok", json.dumps(session) + "\n", RID)
    assert faults == [] and result is not None
    assert result["statuses"] == [200] * 3 and result["cache_salt"] == "accepted"
    assert result["sha256"] == load.bare_sha256() and result["first_token_read"] == 3


def test_read_bare_names_each_fault_and_never_reads_around_one() -> None:
    def line(**over: Any) -> str:
        doc = {"rc": 0, "ended": "end", "stdout": "", "cut": False, "stderr_tail": ""}
        return json.dumps({**doc, **over}) + "\n"

    assert load.read_bare("error", "DockerError: exit 1", RID)[1] == [
        "the bare arm's SSH call failed: DockerError: exit 1"
    ]
    assert load.read_bare("ok", "not json", RID) == (
        None, ["the bare arm's SSH call printed no JSON object"],
    )  # fmt: skip
    ready = f"{bare_client.READY} {RID} 3.12.3 {load.bare_sha256()}\n"
    good = ready + bare_client.pack_result(RID, {"ok": 3})
    assert load.read_bare("ok", line(stdout=good), RID) == ({"ok": 3}, [])
    _, faults = load.read_bare("ok", line(stdout=good, cut=True), RID)
    assert faults == ["the bare arm's output was cut"]
    _, faults = load.read_bare("ok", line(stdout=ready, ended="timeout", rc=None), RID)
    assert faults[0].startswith("the bare arm's SSH session ended before its result (timeout")
    assert faults[-1] == "no bare result: no result block"
    cut = good.splitlines()
    result, faults = load.read_bare("ok", line(stdout="\n".join(cut[:-1])), RID)
    assert result is None and "no bare result: a result block without its end line" in faults
    other = good.replace(load.bare_sha256(), "f" * 64)
    _, faults = load.read_bare("ok", line(stdout=other), RID)
    assert faults == ["the bare client on the pod is not this release's (its sha256)"]
    refused = f"{bare_client.REFUSED} python 3.8.10 is older than 3.10\n"
    result, faults = load.read_bare("ok", line(stdout=refused, ended="eof", rc=3), RID)
    assert result is None
    assert "the bare client refused: python 3.8.10 is older than 3.10" in faults
    assert "the bare client never reported ready (no READY line)" in faults
    stopped = ready + bare_client.pack_result(RID, {"stopped": True, "why": "sigterm"})
    assert load.read_bare("ok", line(stdout=stopped), RID) == (
        None, ["the bare run was stopped (sigterm)"],
    )  # fmt: skip


def test_the_stop_runs_the_stop_program_even_with_no_session_here() -> None:
    rid = f"c10-{secrets.token_hex(8)}"  # its own: copies of these tests run side by side
    raw = bare_client.ssh_script(bare_client.STOP_MODE, rid).encode()
    argv = [sys.executable, "-I", "-c", "import sys; print(len(sys.stdin.buffer.read()))"]
    data = {"stdin_b64": base64.b64encode(raw).decode(), "timeout_s": 60}
    out = checks.pod_bare_stop(rid, data, argv=argv, wait_s=0.1)
    assert out["local"] == {"found": 0, "signalled": 0, "still_running": 0}
    assert out["pod"]["rc"] == 0 and out["pod"]["stdout"].strip() == str(len(raw))


@LINUX
def test_the_stop_ends_this_containers_session_of_that_run_only() -> None:
    sleeper = "import time; time.sleep(120)"
    rid, rid2 = (f"c10-{secrets.token_hex(8)}" for _ in range(2))  # copies run side by side
    mine = subprocess.Popen([sys.executable, "-c", sleeper, "pod-bare", rid])
    other = subprocess.Popen([sys.executable, "-c", sleeper, "pod-bare", rid2])
    try:
        argv = [sys.executable, "-I", "-c", "import sys; sys.stdin.buffer.read()"]
        data = {"stdin_b64": base64.b64encode(b"x").decode(), "timeout_s": 60}
        reaped = threading.Thread(target=mine.wait, daemon=True)
        reaped.start()
        out = checks.pod_bare_stop(rid, data, argv=argv, wait_s=60)
        reaped.join(60)
        assert out["local"] == {"found": 1, "signalled": 1, "still_running": 0}
        assert mine.returncode == -signal.SIGTERM
        assert other.poll() is None  # another run's session is left alone
    finally:
        for p in (mine, other):
            if p.poll() is None:
                p.kill()
                p.wait()


# -- the guard's and sampler's lines around a bare window

W0, W1 = 1000.0, 1008.0


def s_line(t: float, running: int = 2, gen: int | None = None, util: float = 50.0) -> str:
    vllm = {"num_requests_running": running, "generation_tokens_total": gen or int(t * 10)}
    doc = {"kind": "s", "t": t, "vllm": vllm, "vllm_t": t, "gpu": [{"util": util}]}
    return "S " + json.dumps(doc, separators=(",", ":"))


def g_line(kind: str, t: float, **kw: Any) -> str:
    return "G " + json.dumps({"kind": kind, "t": t, **kw}, separators=(",", ":"))


def test_the_window_summary_reads_coverage_and_signs() -> None:
    lines = [
        g_line("start", 900.0),
        g_line("summary", 990.0),
        g_line("summary", 1004.0),
        g_line("sign", 1005.0, sign="file"),
        g_line("summary", 1050.0),
        "S " + json.dumps({"kind": "start", "t": 899.0}, separators=(",", ":")),
        *[s_line(1000.0 + i) for i in range(5)],
        s_line(1005.0, gen=1004 * 10),  # flat: a stall second, every GPU at 0 below
        *[s_line(1006.0 + i) for i in range(4)],
        "G-files 1",
        "S-files 2",
    ]
    lines[lines.index(s_line(1005.0, gen=1004 * 10))] = s_line(1005.0, gen=1004 * 10, util=0.0)
    out = checks.bare_window_summary(
        "\n".join(lines), W0, W1, podlogs.compiles_after, signs_until=W1
    )
    assert out["clock"] == "pod" and out["problems"] == []
    s = out["sampler"]
    assert s["files"] == 2 and s["s_lines"] == 9 and s["first_t"] == 1000.0
    assert s["last_t"] == 1008.0 and s["max_gap_s"] == 1.0 and s["next_after_end_t"] == 1009.0
    g = out["guard"]
    assert g["started_before"] == 900.0 and g["stopped_in_window"] is False
    assert g["summaries_in_window"] == 1 and g["next_summary_after_end_t"] == 1050.0
    # The guard's longest gap between summaries in the window, its edges included:
    # [1000, 1004, 1008] gives 4 s (`m4_c10_judge.BARE_GUARD_MAX_GAP_S` judges it).
    assert g["max_gap_s"] == 4.0
    signs = out["signs"]
    assert signs["guard_signs"] == 1 and signs["guard_sign_kinds"] == ["file"]
    assert signs["stall_seconds"] == [1005.0] and signs["total"] == 2


def test_signs_count_up_to_the_guards_detection_latency_past_the_window() -> None:
    """D2 (the operator's decision of 2026-12-12): the guard stamps a `sign` line when it
    writes it, after its file walk (every `WALK_EVERY_S`) or its look (every
    `LOOK_EVERY_S`) found the compile, so a compile in the window's last seconds is
    stamped after its end. Signs count up to `signs_until` (the driver passes the window's
    end + `m4_c10_judge.BARE_SIGN_LATENCY_S`); cover and throttling stay on the window."""
    until = W1 + judge.BARE_SIGN_LATENCY_S
    new_file = {"kind": "s", "t": W1 + 3.0, "new_files": {"n": 1, "newest": [
        [W1 - 2.0, 10, "/root/.cache/k.cubin"]]}}  # fmt: skip
    late = {"kind": "s", "t": W1 + 7.0, "new_files": {"n": 1, "newest": [
        [W1 + 6.5, 10, "/root/.cache/late.cubin"]]}}  # fmt: skip
    lines = [
        g_line("start", 900.0),
        g_line("summary", 1004.0),
        g_line("sign", W1 + 3.0, sign="file"),  # found by the walk 3 s after the end: counts
        g_line("sign", until, sign="compiler"),  # exactly at the latency's end: counts
        g_line("sign", until + 0.5, sign="file"),  # past it: not B's
        *[s_line(1000.0 + i) for i in range(9)],
        "S " + json.dumps(new_file, separators=(",", ":")),  # written in the window, listed after
        "S " + json.dumps(late, separators=(",", ":")),  # written past the latency: not B's
        "G-files 1",
        "S-files 1",
    ]
    out = checks.bare_window_summary("\n".join(lines), W0, W1, podlogs.compiles_after,
                                     signs_until=until)  # fmt: skip
    signs = out["signs"]
    assert signs["guard_signs"] == 2 and signs["files"] == 1 and signs["total"] == 3, signs
    assert signs["until"] == until
    # Cover and throttling stay on [W0, W1].
    assert out["window"] == [W0, W1]
    assert out["sampler"]["s_lines"] == 9 and out["sampler"]["last_t"] == W1
    # With the window's end only (the read before D2), the guard's late-stamped signs were
    # missed (the file counts by its mtime either way, if the read came after its listing).
    before = checks.bare_window_summary("\n".join(lines), W0, W1, podlogs.compiles_after,
                                        signs_until=W1)  # fmt: skip
    assert before["signs"]["guard_signs"] == 0 and before["signs"]["total"] == 1
    # The read's lines reach past the latency (the window script reads 120 s past the end).
    assert checks.BARE_WINDOW_AFTER_S > judge.BARE_SIGN_LATENCY_S


def test_the_sign_latency_is_the_guards_walk_plus_its_look() -> None:
    """`BARE_SIGN_LATENCY_S` is derived from the guard's own periods, copied (the judge
    cannot import the pod's script): 5 s + 1 s = 6.0 s, pinned here to the guard's."""
    assert judge.BARE_GUARD_WALK_EVERY_S == cg.WALK_EVERY_S == 5.0
    assert judge.BARE_GUARD_LOOK_EVERY_S == cg.LOOK_EVERY_S == 1.0
    assert judge.BARE_SIGN_LATENCY_S == cg.WALK_EVERY_S + cg.LOOK_EVERY_S == 6.0


def throttle_line(t: float, nr: int | None, *, cg: bool = True) -> str:
    doc: dict[str, Any] = {"kind": "s", "t": t}
    if cg:
        doc["cg_cpu"] = None if nr is None else {"nr_throttled": nr, "throttled_usec": 10 * nr}
    return "S " + json.dumps(doc, separators=(",", ":"))


def test_the_engine_cgroups_throttling_brackets_the_window() -> None:
    """The engine cgroup's `nr_throttled` as the pod sampler's lines hold it (`cg_cpu`):
    from the last line at or before the window's start to the first at or after its end,
    so a throttle anywhere inside the window counts; not read: None, never 0."""
    lines = [throttle_line(997.5, 4), throttle_line(999.5, 5), throttle_line(1003.0, 6),
             throttle_line(1008.5, 6), throttle_line(1009.5, 9), "S-files 1"]  # fmt: skip
    eng = checks.bare_window_summary(
        "\n".join(lines), W0, W1, podlogs.compiles_after, signs_until=W1
    )["engine_cgroup"]
    assert (eng["start_t"], eng["end_t"]) == (999.5, 1008.5)
    assert (eng["nr_throttled_start"], eng["nr_throttled_end"], eng["nr_throttled_rise"]) == (
        5, 6, 1,
    )  # fmt: skip
    assert "engine cgroup" in eng["source"]
    flat = [throttle_line(1000.0, 5), throttle_line(1008.0, 5)]
    assert (
        checks.engine_throttling([json.loads(x[2:]) for x in flat], W0, W1)["nr_throttled_rise"]
        == 0
    )
    for gone in (
        [throttle_line(1000.5, 5), throttle_line(1009.0, 5)],  # no line at or before the start
        [throttle_line(999.0, 5), throttle_line(1007.0, 5)],  # no line at or after the end
        [throttle_line(999.0, None), throttle_line(1009.0, 5)],  # cg_cpu not read
        [throttle_line(999.0, 5, cg=False), throttle_line(1009.0, 5)],  # no cg_cpu at all
    ):
        eng = checks.engine_throttling([json.loads(x[2:]) for x in gone], W0, W1)
        assert eng["nr_throttled_rise"] is None, gone


def test_a_window_without_records_says_so() -> None:
    out = checks.bare_window_summary(
        "G-files 0\nS-files 0\n", W0, W1, podlogs.compiles_after, signs_until=W1
    )
    assert out["sampler"]["s_lines"] == 0 and out["sampler"]["max_gap_s"] == W1 - W0
    assert out["guard"]["max_gap_s"] == W1 - W0  # no summary in it: the whole window
    assert out["guard"]["started_before"] is None
    assert out["problems"] == ["no compile guard file on the pod", "no pod sampler file on the pod"]
    stopped = "\n".join([g_line("start", 900.0), g_line("stop", 1002.0), "G-files 1", "S-files 1"])
    assert checks.bare_window_summary(stopped, W0, W1, podlogs.compiles_after, signs_until=W1)[
        "guard"
    ]["stopped_in_window"]


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="the pod's script needs O_NOFOLLOW")
def test_the_pods_window_script_prints_the_lines_in_range(tmp_path: Path) -> None:
    (tmp_path / "compile-guard").mkdir()
    (tmp_path / "podstats").mkdir()
    guard = [
        {"kind": "start", "t": 10.0},
        {"kind": "summary", "t": 500.0},
        {"kind": "sign", "t": 995.0, "sign": "file"},
        {"kind": "summary", "t": 1100.0},
    ]
    (tmp_path / "compile-guard" / "compile-guard.jsonl").write_text(
        "".join(json.dumps(d, separators=(",", ":")) + "\n" for d in guard)
    )
    stats = [{"kind": "start", "t": 5.0}, {"kind": "s", "t": 100.0}, {"kind": "s", "t": 995.0},
             {"kind": "s", "t": 1004.0}]  # fmt: skip
    (tmp_path / "podstats" / "podstats.jsonl.1").write_text(
        "".join(json.dumps(d, separators=(",", ":")) + "\n" for d in stats[:2])
    )
    (tmp_path / "podstats" / "podstats.jsonl").write_text(
        "".join(json.dumps(d, separators=(",", ":")) + "\n" for d in stats[2:])
    )
    r = subprocess.run(
        [sys.executable, "-I", "-", "990", "1010", str(tmp_path)],
        input=checks.BARE_WINDOW_PY.encode(),
        capture_output=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr
    lines = r.stdout.decode().splitlines()
    assert lines == [
        'G {"kind":"start","t":10.0}',
        'G {"kind":"sign","t":995.0,"sign":"file"}',
        "G-files 1",
        'S {"kind":"start","t":5.0}',
        'S {"kind":"s","t":995.0}',
        'S {"kind":"s","t":1004.0}',
        "S-files 2",
    ]


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="the pod's script needs O_NOFOLLOW")
def test_the_pods_window_script_keeps_only_the_fields_the_summary_reads(tmp_path: Path) -> None:
    """A whole sampler line is about 4 kB on a real pod; the script keeps the fields
    `bare_window_summary` reads (the stall sign's, the throttling count's, the compiler
    processes named in its last argument, the new files) and drops the rest, so the
    summary of the cut-down lines is the summary of the whole ones."""
    (tmp_path / "compile-guard").mkdir()
    (tmp_path / "podstats").mkdir()
    guard = [{"kind": "start", "t": 10.0, "pid": 7, "argv": ["x"] * 50},
             {"kind": "summary", "t": 1004.0, "checked": 900},
             {"kind": "sign", "t": 1005.0, "sign": "file", "path": "/x"}]  # fmt: skip
    vllm = {"num_requests_running": 2, "generation_tokens_total": 50, "other": 1}
    big = {"kind": "s", "t": 1003.0, "vllm_t": 1003.0, "vllm": vllm, "vllm_ms": 3.0,
           "gpu": [{"i": 0, "util": 0, "mem": 1}], "cg_cpu": {"nr_throttled": 4, "usage_usec": 9},
           "procs": [[11, "python3", 5.0], [12, "ptxas", 1.0]], "threads": [[1, "a"]] * 200,
           "new_files": {"n": 1, "newest": [[1003.5, 10, "/root/.cache/k.cubin"]]}}  # fmt: skip
    (tmp_path / "compile-guard" / "compile-guard.jsonl").write_text(
        "".join(json.dumps(d, separators=(",", ":")) + "\n" for d in guard)
    )
    (tmp_path / "podstats" / "podstats.jsonl").write_text(
        json.dumps({"kind": "pause", "paused": True, "t": 1001.0}, separators=(",", ":"))
        + "\n"
        + json.dumps(big, separators=(",", ":"))
        + '\nnot json, but "t":1003.5\n'
    )

    def run(*extra: str) -> list[str]:
        r = subprocess.run(
            [sys.executable, "-I", "-", "990", "1010", str(tmp_path), *extra],
            input=checks.BARE_WINDOW_PY.encode(),
            capture_output=True,
            timeout=120,
        )
        assert r.returncode == 0, r.stderr
        return r.stdout.decode().splitlines()

    want_s = {"kind": "s", "t": 1003.0, "vllm_t": 1003.0,
              "vllm": {"num_requests_running": 2, "generation_tokens_total": 50},
              "gpu": [{"util": 0}], "cg_cpu": {"nr_throttled": 4},
              "new_files": big["new_files"], "procs": [[12, "ptxas", 1.0]]}  # fmt: skip
    lines = run(",".join(sorted(podlogs.COMPILER_COMMS)))
    assert [json.loads(x[2:]) for x in lines if x[:2] in ("G ", "S ")] == [
        {"kind": "start", "t": 10.0},
        {"kind": "summary", "t": 1004.0},
        {"kind": "sign", "t": 1005.0, "sign": "file"},
        {"kind": "pause", "t": 1001.0, "paused": True},
        want_s,
    ]
    assert lines[-1] == "S-files 1"
    # Without the compiler list every process row is kept (nothing a sign needs is lost).
    whole = json.loads(next(x for x in run() if x.startswith('S {"kind":"s"'))[2:])
    assert whole["procs"] == big["procs"]
    # The same summary as the whole lines give.
    whole_lines = [
        *("G " + json.dumps(d, separators=(",", ":")) for d in guard),
        "G-files 1",
        'S {"kind":"pause","paused":true,"t":1001.0}',
        "S " + json.dumps(big, separators=(",", ":")),
        "S-files 1",
    ]
    whole_sum = checks.bare_window_summary(
        "\n".join(whole_lines), W0, W1, podlogs.compiles_after, signs_until=W1
    )
    assert whole_sum["signs"]["total"] == 3  # the guard's sign, ptxas, the new file
    assert (
        checks.bare_window_summary("\n".join(lines), W0, W1, podlogs.compiles_after, signs_until=W1)
        == whole_sum
    )


def test_a_cut_window_read_is_a_problem_never_read_as_whole(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`ssh` cuts silently; the window read asks for one character more than it keeps, so a
    cut read says so (`cut`, a problem the coverage check turns into class (2))."""
    whole = "\n".join([g_line("start", 900.0), *[s_line(1000.0 + i) for i in range(9)],
                       "G-files 1", "S-files 1"]) + "\n"  # fmt: skip
    asked: list[int] = []

    def fake_ssh(data: Any, script: str, *, timeout_s: float, max_stdout: int) -> dict[str, Any]:
        asked.append(max_stdout)
        return {"rc": 0, "stdout": whole[:max_stdout], "stderr_tail": ""}

    monkeypatch.setattr(checks, "ssh", fake_ssh)
    data = {"window": [W0, W1], "signs_until": W1}
    ok = checks.bare_window(data, max_stdout=len(whole))
    assert ok["cut"] is False and not any("cut" in p for p in ok["problems"])
    assert ok["sampler"]["s_lines"] == 9
    # The cut-down lines as read, for C10's records file (`m4_items_load.bare_window_read`).
    assert ok["lines"] == {
        "G": [g_line("start", 900.0)[2:]],
        "S": [s_line(1000.0 + i)[2:] for i in range(9)],
    }
    cut = checks.bare_window(data, max_stdout=len(whole) - 1)
    assert cut["cut"] is True and any("was cut" in p for p in cut["problems"])
    assert asked == [len(whole) + 1, len(whole)]
    assert checks.BARE_WINDOW_STDOUT_MAX > checks.STDOUT_MAX


def test_the_window_read_hands_signs_until_to_the_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D2's pod-side link (review of 2026-12-12, review-pod-and-plan-r3): `bare_window`
    hands the data's `signs_until` (the driver sends the window's end +
    `m4_c10_judge.BARE_SIGN_LATENCY_S`) to the summary, so a guard sign stamped 3 s after
    the window's end counts; with `signs_until` at the window's end, the same lines give
    none. No wall clock: the pod's lines come from a stand-in for `ssh`."""
    lines = [
        g_line("start", 900.0),
        g_line("summary", 1004.0),
        g_line("sign", W1 + 3.0, sign="file"),  # found by the walk 3 s after the end
        *[s_line(1000.0 + i) for i in range(9)],
        "G-files 1",
        "S-files 1",
    ]
    stdout = "\n".join(lines) + "\n"

    def fake_ssh(data: Any, script: str, *, timeout_s: float, max_stdout: int) -> dict[str, Any]:
        return {"rc": 0, "stdout": stdout[:max_stdout], "stderr_tail": ""}

    monkeypatch.setattr(checks, "ssh", fake_ssh)
    until = W1 + judge.BARE_SIGN_LATENCY_S
    out = checks.bare_window({"window": [W0, W1], "signs_until": until})
    assert out["signs"]["until"] == until
    assert out["signs"]["guard_signs"] == 1 and out["signs"]["total"] == 1
    # Cover stays on the window.
    assert out["window"] == [W0, W1] and out["sampler"]["last_t"] == W1
    at_end = checks.bare_window({"window": [W0, W1], "signs_until": W1})
    assert at_end["signs"]["until"] == W1
    assert at_end["signs"]["guard_signs"] == 0 and at_end["signs"]["total"] == 0
    # Without `signs_until` the read refuses (the driver always sends it): never a
    # silent default to the window's end.
    with pytest.raises(KeyError):
        checks.bare_window({"window": [W0, W1]})


@pytest.mark.skipif(sys.platform == "win32", reason="bash")
def test_the_window_script_reads_from_bash_with_its_padding(tmp_path: Path) -> None:
    script = checks.bare_window_script(W0, W1)
    lo, hi = W0 - checks.BARE_WINDOW_BEFORE_S, W1 + checks.BARE_WINDOW_AFTER_S
    assert f" {lo:.3f} {hi:.3f} {checks.POD_LOG_DIR} " in script
    assert script.endswith(checks.BARE_WINDOW_PY + "LOOM_BARE_WINDOW_PY\n")
    # Under bash, against a log directory that is not there: both counts 0, exit 0.
    r = subprocess.run(
        ["bash", "-s"],
        input=script.replace(checks.POD_LOG_DIR, str(tmp_path / "none")).encode(),
        capture_output=True,
        timeout=120,
    )
    assert r.returncode == 0 and r.stdout.decode().splitlines() == ["G-files 0", "S-files 0"]
