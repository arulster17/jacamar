"""The bare arm's program as the pod runs it (`loom_devstack.m4_c10_bare`): the loader reading
the frame from stdin, the refusals (an old python, a wrong sha256, no frame, a cut one),
stdin as the lifeline (closed, or a byte on it, stops the run), SIGTERM, the stop mode
(only that run's process), the hard deadline, the launch lines under `bash -s`, and the
program on the oldest python it accepts (`MIN_PYTHON`, 3.12) and the shipped loader's
refusal on the one just below it (3.11), when the machine has them (the runner's tool
cache, `python3.12` / `python3.11` on the PATH, or `uv python find`: CI's `bench` and
`flake-session` jobs install both with `uv python install`; on CI a missing one fails its
test, so both are always exercised there). Each
process is the real program in its own process; the engine
is the local loopback one (`devstack_m4_c10_bare_stub.Engine`).
"""

from __future__ import annotations

import glob
import hashlib
import os
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from devstack_m4_c10_bare_stub import MODEL, Engine, Plan, request

from loom_devstack import m4_c10_bare as bare

SALT = "0011223344556677"
POSIX = pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals and /proc")
WAIT_S = 60.0  # generous: a loaded runner; nothing here is timed against it


class Proc:
    """A process with its stdout read by line in a thread (stderr read too, so neither
    pipe fills), stdin kept open until `close_stdin`. The first write to stdin may meet a
    process that has already exited without reading it all (more than a pipe's 64 KiB
    buffer, and the reader gone): the error is recorded in `write_error` (its class
    name; None when the write went through), as `m4_pod_checks.held_session` records its
    own. Only a test that passes `allow_write_error` allows one (and then checks it);
    elsewhere it is raised, as before."""

    def __init__(
        self,
        argv: list[str],
        stdin: bytes = b"",
        env: dict[str, str] | None = None,
        allow_write_error: bool = False,
    ):
        self.p = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env
        )
        self.lines: list[str] = []
        self.err = b""
        self.cond = threading.Condition()
        self.readers = [
            threading.Thread(target=self._out, daemon=True),
            threading.Thread(target=self._err, daemon=True),
        ]
        for t in self.readers:
            t.start()
        assert self.p.stdin is not None
        self.allow_write_error = allow_write_error
        self.write_error: str | None = None
        if stdin:
            try:
                self.p.stdin.write(stdin)
                self.p.stdin.flush()
            except (BrokenPipeError, ConnectionResetError) as e:
                if not allow_write_error:
                    raise
                self.write_error = type(e).__name__

    def _out(self) -> None:
        assert self.p.stdout is not None
        for raw in self.p.stdout:
            with self.cond:
                self.lines.append(raw.decode("utf-8", "replace"))
                self.cond.notify_all()

    def _err(self) -> None:
        assert self.p.stderr is not None
        self.err = self.p.stderr.read()

    def wait_line(self, prefix: str, timeout: float = WAIT_S) -> str:
        """The first stdout line that starts with `prefix`; fails when the process has
        ended (its output all read) without one, or after `timeout`."""
        end = time.monotonic() + timeout
        with self.cond:
            while True:
                for line in self.lines:
                    if line.startswith(prefix):
                        return line
                ended = self.p.poll() is not None and not self.readers[0].is_alive()
                if ended or time.monotonic() > end:
                    pytest.fail(f"no {prefix!r} line: {self.text()!r} {self.err[-500:]!r}")
                self.cond.wait(0.2)

    def write(self, data: bytes) -> None:
        assert self.p.stdin is not None
        self.p.stdin.write(data)
        self.p.stdin.flush()

    def close_stdin(self) -> None:
        assert self.p.stdin is not None
        if not self.p.stdin.closed:
            try:
                self.p.stdin.close()  # flushes what a broken write left in the buffer
            except (BrokenPipeError, ConnectionResetError) as e:
                if not self.allow_write_error:
                    raise
                self.write_error = self.write_error or type(e).__name__

    def finish(self, timeout: float = WAIT_S) -> int:
        self.close_stdin()
        code = self.p.wait(timeout)
        for t in self.readers:
            t.join(timeout)
        return code

    def text(self) -> str:
        """stdout as the pod's (Windows' text mode writes CRLF; Linux's, LF)."""
        return "".join(self.lines).replace("\r\n", "\n")

    def kill(self) -> None:
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(WAIT_S)
        self.close_stdin()
        for t in self.readers:
            t.join(WAIT_S)


@contextmanager
def started(argv: list[str], stdin: bytes = b"", **kw: Any) -> Iterator[Proc]:
    proc = Proc(argv, stdin, **kw)
    try:
        yield proc
    finally:
        proc.kill()


def new_id() -> str:
    """A run id of its own for each test: the stop mode finds processes by their run id,
    and other tests (other xdist workers, pytest-repeat's copies) run at the same time."""
    return f"c10-{secrets.token_hex(8)}"


def loader_argv(
    mode: str, run_id: str, python: str = sys.executable, loader: str = bare.LOADER
) -> list[str]:
    return [python, "-I", "-B", "-c", loader, mode, run_id]


def frame(data: Any) -> bytes:
    return bare.frame_input(bare.source_bytes(), data)


def preflight_data(port: int) -> dict[str, Any]:
    return {"engine_port": port, "model": MODEL, "cache_salt": SALT,
            "requests": [request(i) for i in range(3)], "request_timeout_s": 10.0}  # fmt: skip


def long_rep(port: int) -> dict[str, Any]:
    """A repetition that would run a minute: one request now, one at 30 s."""
    return {"engine_port": port, "model": MODEL, "cache_salt": SALT,
            "requests": [request(i) for i in range(2)], "arrivals": [0.0, 30.0],
            "duration_s": 60.0, "warmup_s": 0.0, "drain_timeout_s": 5.0,
            "request_timeout_s": 10.0, "max_inflight": 4, "rate_req_s": 1.0, "gpus": 1,
            "start_at_unix": time.time() + 0.5}  # fmt: skip


def _until(cond: Any, timeout: float = WAIT_S) -> None:
    end = time.monotonic() + timeout
    while not cond():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.05)


def test_a_preflight_through_the_loader() -> None:
    rid = new_id()
    with (
        Engine() as eng,
        started(loader_argv("c10-bare-preflight", rid), frame(preflight_data(eng.port))) as proc,
    ):
        proc.wait_line(bare.END)
        assert proc.finish() == 0
    got = bare.read_output(proc.text(), rid)
    assert got["problem"] is None and got["refused"] is None
    sha = hashlib.sha256(bare.source_bytes()).hexdigest()
    assert got["ready"] == {"python": bare.python_version(), "sha256": sha}
    res = got["result"]
    assert res["ok"] == 3 and res["cache_salt"] == "accepted" and res["sha256"] == sha
    assert eng.per_connection == [1, 1, 1]


@pytest.mark.parametrize("how", ["close", "byte"])
def test_the_lifeline_stops_a_repetition(how: str) -> None:
    """stdin closed (the SSH session lost) or a byte on it: the run stops at once and
    prints a stopped result, not a measured one."""
    rid = new_id()
    with (
        Engine(lambda b, i: Plan(first_s=0.01, gaps=[0.01] * 3)) as eng,
        started(loader_argv("c10-bare", rid), frame(long_rep(eng.port))) as proc,
    ):
        _until(lambda: len(eng.bodies) >= 1)
        assert proc.text() == ""  # a repetition holds all its output, READY included
        begun = time.monotonic()
        if how == "close":
            proc.close_stdin()
        else:
            proc.write(b"x")
        proc.wait_line(bare.END)
        assert proc.finish() == 0
        assert time.monotonic() - begun < 50  # below the minute the run would take
    res = bare.read_output(proc.text(), rid)["result"]
    assert res["stopped"] is True and "summary" not in res
    assert res["why"] == ("stdin closed" if how == "close" else "stdin stop")
    assert len(eng.bodies) == 1


@POSIX
def test_sigterm_stops_a_repetition() -> None:
    rid = new_id()
    with Engine() as eng, started(loader_argv("c10-bare", rid), frame(long_rep(eng.port))) as proc:
        _until(lambda: len(eng.bodies) >= 1)
        proc.p.send_signal(signal.SIGTERM)
        proc.wait_line(bare.END)
        assert proc.p.wait(WAIT_S) == 0
    res = bare.read_output(proc.text(), rid)["result"]
    assert res == {"stopped": True, "why": "sigterm", "python": bare.python_version(),
                   "sha256": hashlib.sha256(bare.source_bytes()).hexdigest()}  # fmt: skip


@POSIX
def test_the_stop_mode_signals_only_that_runs_process() -> None:
    rid = new_id()
    sleeper = "import time; time.sleep(60)"
    with (
        Engine() as eng,
        started(loader_argv("c10-bare", rid), frame(long_rep(eng.port))) as run,
        started([sys.executable, "-c", sleeper, "c10-bare", new_id()]) as other_run,
        started([sys.executable, "-c", sleeper, "c10-bare-stop", rid]) as not_a_run,
    ):
        _until(lambda: len(eng.bodies) >= 1)  # its loop runs: its signal handlers are set
        with started(loader_argv(bare.STOP_MODE, rid), frame({})) as stopper:
            stopper.wait_line(bare.END)
            assert stopper.finish() == 0
        run.wait_line(bare.END)
        assert other_run.p.poll() is None and not_a_run.p.poll() is None
    assert bare.read_output(stopper.text(), rid)["result"] == {
        "found": 1, "signalled": 1, "killed": 0}  # fmt: skip
    assert bare.read_output(run.text(), rid)["result"]["why"] == "sigterm"


def test_a_frame_that_does_not_match_its_sha256_is_refused() -> None:
    rid = new_id()
    src = bare.source_bytes()
    bad = bare.frame_input(src, {}).replace(hashlib.sha256(src).hexdigest().encode(), b"0" * 64)
    with started(loader_argv("c10-bare-preflight", rid), bad) as proc:
        assert proc.finish() == 3
    assert proc.text().startswith(f"{bare.REFUSED} the program does not match its sha256")
    assert bare.READY not in proc.text()


@pytest.mark.parametrize(
    ("stdin", "why"),
    [
        (b"hello\n", "no input frame"),
        (f"{bare.FRAME_IN} 1 1000 {'0' * 64} 2\nshort".encode(), "the input ended inside"),
        (f"{bare.FRAME_IN} 9 1 {'0' * 64} 2\nx{{}}".encode(), "no input frame"),
    ],
    ids=["garbage", "cut", "protocol"],
)
def test_a_missing_or_cut_frame_is_refused(stdin: bytes, why: str) -> None:
    rid = new_id()
    with started(loader_argv("c10-bare-preflight", rid), stdin) as proc:
        proc.close_stdin()
        assert proc.finish() == 3
    assert proc.text().startswith(f"{bare.REFUSED} {why}")


def test_an_older_python_is_refused_before_anything_is_read() -> None:
    """The loader's version check, with the minimum raised past this interpreter: one
    refusal line, exit 3, nothing else (the frame is not even read)."""
    rid = new_id()
    loader = bare.loader((99, 0))
    with started(loader_argv("c10-bare", rid, loader=loader)) as proc:
        assert proc.finish() == 3
    assert proc.text() == f"{bare.REFUSED} python {sys.version.split()[0]} is older than 99.0\n"


def test_the_hard_deadline_ends_the_process() -> None:
    code = (
        "from loom_devstack import m4_c10_bare as b\n"
        "import time\n"
        "b._hard_deadline(0.2)\n"
        "time.sleep(60)\n"
    )
    with started([sys.executable, "-c", code]) as proc:
        assert proc.finish() == 124
    assert proc.text() == f"{bare.REFUSED} hard deadline: killed\n"


BASH = shutil.which("bash") if sys.platform != "win32" else None


@pytest.mark.skipif(BASH is None, reason="needs bash (POSIX)")
def test_the_launch_lines_under_bash() -> None:
    """As the pod's SSH session runs it: `bash -s` reads the lines, execs python3, and the
    program reads its frame from the rest of the same stdin."""
    rid = new_id()
    assert BASH is not None
    script = bare.ssh_script("c10-bare-preflight", rid).encode()
    with Engine() as eng, started([BASH, "-s"], script + frame(preflight_data(eng.port))) as proc:
        proc.wait_line(bare.END)
        assert proc.finish() == 0
    got = bare.read_output(proc.text(), rid)
    assert got["result"]["ok"] == 3, (proc.text(), proc.err)
    assert got["ready"]["sha256"] == hashlib.sha256(bare.source_bytes()).hexdigest()


@pytest.mark.skipif(BASH is None, reason="needs bash (POSIX)")
def test_bash_never_reads_the_frame_as_commands() -> None:
    """No python3 to be found: one refusal line and exit 3; bash stops before the frame.
    The launch lines and the frame are more than a pipe's 64 KiB buffer, so bash, having
    refused and exited without reading the rest, may leave the test's write with a broken
    pipe: that, and only that, is allowed (the product's `held_session` records the same
    as `write_error`)."""
    rid = new_id()
    assert BASH is not None
    script = bare.ssh_script("c10-bare-preflight", rid).encode()
    stdin = script + frame({})
    assert len(stdin) > 65536  # the case a refusal before the frame's end meets on Linux
    env = {"PATH": "/nonexistent-loom-test"}
    with started([BASH, "-s"], stdin, env=env, allow_write_error=True) as proc:
        assert proc.finish() == 3
    assert proc.text() == f"{bare.REFUSED} no python3 on the pod\n"
    assert bare.FRAME_IN.encode() not in proc.err and b"__future__" not in proc.err
    assert proc.write_error in (None, "BrokenPipeError"), proc.write_error


def _uv_python(tag: str) -> list[str]:
    """A uv-managed or system interpreter of that version, as `uv python find` sees it
    (CI installs 3.11 and 3.12 with `uv python install`); never a download from here."""
    uv = shutil.which("uv")
    if uv is None:
        return []
    try:
        r = subprocess.run(
            [uv, "python", "find", "--no-project", "--no-python-downloads", tag],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    path = r.stdout.strip()
    return [path] if r.returncode == 0 and path and os.path.exists(path) else []


def _interpreters(version: tuple[int, int]) -> list[str]:
    tag = f"{version[0]}.{version[1]}"
    found = sorted(glob.glob(f"/opt/hostedtoolcache/Python/{tag}.*/x64/bin/python3"))
    which = shutil.which(f"python{tag}")
    return [*found, *([which] if which else []), *_uv_python(tag)]


# The python just below `MIN_PYTHON`, which the real loader must refuse.
BELOW_MIN = (bare.MIN_PYTHON[0], bare.MIN_PYTHON[1] - 1)


def _interpreter_or_skip(version: tuple[int, int]) -> str:
    """The first interpreter of `version`; on CI (which installs both) a missing one fails,
    so neither test below is ever skipped there."""
    found = _interpreters(version)
    if not found:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail(f"no python {version} on this runner: the test is not exercised")
        pytest.skip(f"no python {version} here")
    return found[0]


def test_the_program_runs_on_the_oldest_python_it_accepts() -> None:
    """The loader, a preflight and a short repetition under `MIN_PYTHON`'s interpreter."""
    version = bare.MIN_PYTHON
    rid = new_id()
    py = _interpreter_or_skip(version)
    with Engine() as eng:
        with started(
            loader_argv("c10-bare-preflight", rid, py), frame(preflight_data(eng.port))
        ) as p1:
            p1.wait_line(bare.END)
            assert p1.finish() == 0, p1.err
        rep = dict(long_rep(eng.port), arrivals=[0.0, 0.1], duration_s=0.3,
                   start_at_unix=time.time() + 0.3)  # fmt: skip
        with started(loader_argv("c10-bare", rid, py), frame(rep)) as p2:
            p2.wait_line(bare.END)
            assert p2.finish() == 0, p2.err
    got1, got2 = bare.read_output(p1.text(), rid), bare.read_output(p2.text(), rid)
    assert got1["ready"]["python"].startswith(f"{version[0]}.{version[1]}.")
    assert got1["result"]["ok"] == 3
    assert got2["result"]["summary"]["counts"]["ok"] == 2
    assert got2["result"]["requests"]["joined"] == 2
    assert got2["result"]["client_load"]["window_s"] == [0.0, 0.3]  # its load records too


def test_the_real_loader_refuses_the_python_just_below_its_minimum() -> None:
    """The shipped loader (`bare.LOADER`, `MIN_PYTHON` 3.12) under a 3.11 interpreter: one
    refusal line naming both versions, exit 3, the frame not read (the package's item 28:
    an older python refuses before B runs, a test-client fault (1))."""
    py = _interpreter_or_skip(BELOW_MIN)
    rid = new_id()
    # No frame written: the version check comes first and exits without reading stdin (a
    # frame written to it would only meet a closed pipe).
    with started(loader_argv("c10-bare", rid, py)) as proc:
        assert proc.finish() == 3
    text = proc.text()
    tag = f"{BELOW_MIN[0]}.{BELOW_MIN[1]}."
    want = f" is older than {bare.MIN_PYTHON[0]}.{bare.MIN_PYTHON[1]}\n"
    assert text.startswith(f"{bare.REFUSED} python {tag}") and text.endswith(want), text
    assert text.count("\n") == 1, text
    got = bare.read_output(text, rid)
    assert got["refused"] is not None and got["result"] is None and got["ready"] is None
