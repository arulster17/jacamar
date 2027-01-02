"""The RunPod key file of `c18-late` in serving mode m3 (deploy.py `late_key_file`;
docs/phase1-m4-spec.md §7 "Secrets"), with the real loom-deploy process against the fakes of
`devstack_m3_kit.py`. Linux only (the deploy root is under /dev/shm): CI runs it.

In mode m3 no container holds the manager's RunPod key. For this one command loom-deploy
writes it into the manager's secrets directory (0400, in a 0500 directory) and removes it
when the command ends: on success, on a failure, and on SIGTERM or SIGHUP. After SIGKILL it
stays, and the next loom-deploy command removes it. The value is never an argument, printed,
or written to a disk. What loom-deploy refuses, it refuses before it moves or starts anything.

A small wrapper over the fake `docker` keeps what the container would see at its start, and
can hold `docker logs -f` open so that a test can send a signal.
"""

from __future__ import annotations

import contextlib
import os
import shlex
import signal
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from devstack_m3_kit import Box, deploy_root_base, full_store, mode, rmtree, text_files
from devstack_m4_kit import m4_site

from loom_devstack import deploy

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the deploy root is under /dev/shm (Linux)"
)

SHA = "e5" * 20
PROJECT = "loom-unit"
KEY = "rpa_MADEUPKEYFORTHISTEST0123456789"
SECRET = "poolmgr-runpod-key"
REPORT = "m4-c18-late.json"
TEMP = f".{deploy.LATE_KEY_FILE}.tmp"

# `logs` with <state>/hold: says so, then waits (30 s at most; the test ends it sooner).
WRAPPER = """#!/bin/bash
S={state}; K={folder}; F={name}
case " $* " in *" loom-m4-acceptance "*)
    stat -c %a "$K" > "$S/seen-folder-mode"
    ls -A "$K" > "$S/seen-names"
    if [ -e "$K/$F" ]; then
        stat -c %a "$K/$F" > "$S/seen-mode"
        cat "$K/$F" > "$S/seen-key"
    fi;;
esac
if [ "$1" = logs ] && [ -e "$S/hold" ]; then
    echo following
    exec sleep 30
fi
exec {real} "$@"
"""


@pytest.fixture(scope="module")
def applied() -> Iterator[Box]:
    """One box with a release applied in mode m3, cloned for each test."""
    store = {**full_store(), SECRET: KEY}
    b = Box(deploy_root_base(), store=store, site_doc=m4_site())
    try:
        b.publish(SHA)
        proc = b.deploy("apply", "--release", SHA, LOOM_DEPLOY_PROJECT=PROJECT)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        yield b
    finally:
        b.close()


@pytest.fixture
def box(applied: Box) -> Iterator[Box]:
    b = applied.clone()
    try:
        fake, real = b.bin / "docker", b.bin / "docker-fake"
        fake.rename(real)
        fake.write_text(
            WRAPPER.format(
                state=shlex.quote(str(b.state)),
                folder=shlex.quote(str(folder(b))),
                name=deploy.LATE_KEY_FILE,
                real=shlex.quote(str(real)),
            )
        )
        fake.chmod(0o755)
        (b.var_lib / "acceptance").mkdir(parents=True, exist_ok=True)
        (b.var_lib / "acceptance" / REPORT).write_text('{"earlier": true}')
        yield b
    finally:
        b.close()


def folder(b: Box) -> Path:
    return b.run_loom / "secrets" / "poolmgr"


def key_files(b: Box) -> list[str]:
    names = {deploy.LATE_KEY_FILE, TEMP}
    return sorted(p.name for p in folder(b).iterdir() if p.name in names)


def seen(b: Box, name: str) -> str | None:
    p = b.state / f"seen-{name}"
    return p.read_text() if p.exists() else None


def m4(b: Box, *args: str) -> subprocess.CompletedProcess[str]:
    return b.deploy("acceptance", "--driver", "m4", "--", *args, LOOM_DEPLOY_PROJECT=PROJECT)


def assert_gone_and_never_told(b: Box, output: str) -> None:
    assert key_files(b) == []
    assert mode(folder(b)) == 0o500
    assert KEY not in output, "loom-deploy printed the key"
    assert KEY not in b.all_argv(), "the key is on a command line"
    assert not [p for p, text in text_files(b.var_lib).items() if KEY in text], "on a disk"
    assert not [p for p, text in text_files(b.run_loom).items() if KEY in text], "left behind"


def secret_reads(timeline: list[dict[str, Any]]) -> list[list[str]]:
    return [r["argv"] for r in timeline if r["tool"] == "aws" and SECRET in " ".join(r["argv"])]


@pytest.mark.parametrize("code", [0, 1, 4])
def test_the_key_file_is_there_for_the_driver_and_gone_after(box: Box, code: int) -> None:
    box.docker_cfg["run_exit"] = {"acceptance": code}
    box.save_docker()
    before = {p.name for p in folder(box).iterdir()}
    n = len(box.timeline())
    proc = m4(box, "c18-late")
    assert proc.returncode == code, proc.stdout + proc.stderr
    assert seen(box, "key") == KEY
    assert seen(box, "mode") == "400\n" and seen(box, "folder-mode") == "500\n"
    assert set((seen(box, "names") or "").split()) == before | {deploy.LATE_KEY_FILE}
    # Owned by the manager's uid before it is placed (not root here: the chown tool).
    if os.geteuid() != 0:
        chowns = [r["argv"] for r in box.timeline()[n:] if r["tool"] == "chown"]
        assert chowns == [["0:0", str(folder(box) / TEMP)]]
    assert {p.name for p in folder(box).iterdir()} == before
    assert_gone_and_never_told(box, proc.stdout + proc.stderr)
    assert not (box.var_lib / "acceptance" / REPORT).exists(), "the earlier report is kept aside"


def test_a_container_that_does_not_start_leaves_no_key(box: Box) -> None:
    box.docker_cfg["run_start_exit"] = 1
    box.save_docker()
    proc = m4(box, "c18-late")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert seen(box, "key") == KEY
    assert_gone_and_never_told(box, proc.stdout + proc.stderr)


def test_in_an_m4_mode_the_container_has_the_key_already(box: Box) -> None:
    record = box.var_lib / "release.json"
    text = record.read_text()
    assert '"serving": "m3"' in text
    record.chmod(0o644)
    record.write_text(text.replace('"serving": "m3"', '"serving": "m4-8b"'))
    n = len(box.timeline())
    proc = m4(box, "c18-late")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert seen(box, "names") is not None and seen(box, "key") is None
    assert secret_reads(box.timeline()[n:]) == []


@pytest.mark.parametrize("args", [["teardown"], ["plan", "--phase", "8b"]])
def test_no_other_command_places_or_reads_the_key(box: Box, args: list[str]) -> None:
    n = len(box.timeline())
    proc = m4(box, *args)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert seen(box, "names") is not None and seen(box, "key") is None
    assert secret_reads(box.timeline()[n:]) == []


@pytest.mark.parametrize("value", [None, "", f"{KEY} {KEY}"])
def test_a_secret_without_one_key_is_refused_before_anything_moves(
    box: Box, value: str | None
) -> None:
    box.store[SECRET] = value
    box.save_store()
    proc = m4(box, "c18-late")
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert f"loom/platform/{SECRET}" in proc.stderr
    assert seen(box, "names") is None, "the driver started"
    assert (box.var_lib / "acceptance" / REPORT).read_text() == '{"earlier": true}'
    assert_gone_and_never_told(box, proc.stdout + proc.stderr)


def test_nothing_rendered_since_the_boot_is_refused(box: Box) -> None:
    rmtree(folder(box))
    n = len(box.timeline())
    proc = m4(box, "c18-late")
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "run `loom-deploy apply` first" in proc.stderr
    assert seen(box, "names") is None, "the driver started"
    assert secret_reads(box.timeline()[n:]) == []
    assert (box.var_lib / "acceptance" / REPORT).read_text() == '{"earlier": true}'


@contextlib.contextmanager
def following(b: Box) -> Iterator[tuple[subprocess.Popen[str], Path]]:
    """loom-deploy, stopped in `docker logs -f` with the key file in place, and the file its
    stderr goes to. Its process group is ended afterwards."""
    (b.state / "hold").touch()
    err = b.state / "stderr"
    with err.open("w") as f:
        proc = subprocess.Popen(
            [sys.executable, "-S", "-m", "loom_devstack.deploy",
             "acceptance", "--driver", "m4", "--", "c18-late"],
            env=b.env(LOOM_DEPLOY_PROJECT=PROJECT),
            cwd=b.work,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=f,
            text=True,
            start_new_session=True,
        )  # fmt: skip
    try:
        assert proc.stdout is not None
        # Ends at the line or, when loom-deploy ended first, at the end of its output.
        assert any(line == "following\n" for line in proc.stdout), err.read_text()
        assert key_files(b) == [deploy.LATE_KEY_FILE]
        yield proc, err
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(timeout=60)
        if proc.stdout is not None:
            proc.stdout.close()


@pytest.mark.parametrize("name", ["SIGTERM", "SIGHUP"])
def test_a_signal_while_following_removes_the_key(box: Box, name: str) -> None:
    with following(box) as (proc, err):
        proc.send_signal(getattr(signal, name))
        assert proc.wait(timeout=60) == 130, err.read_text()
        text = err.read_text()
    assert "the key file is removed" in text and "run c18-late again" in text
    assert_gone_and_never_told(box, text)


def test_after_sigkill_the_next_command_removes_the_key(box: Box) -> None:
    with following(box) as (proc, _):
        proc.kill()
        assert proc.wait(timeout=60) == -signal.SIGKILL
    assert key_files(box) == [deploy.LATE_KEY_FILE], "nothing could have removed it"
    status = box.deploy("status", LOOM_DEPLOY_PROJECT=PROJECT)
    assert deploy.LATE_KEY_FILE in status.stderr, status.stdout + status.stderr
    assert_gone_and_never_told(box, status.stdout + status.stderr)


def test_a_leftover_temporary_file_is_removed_too(box: Box) -> None:
    d = folder(box)
    d.chmod(0o700)
    for name in (deploy.LATE_KEY_FILE, TEMP):
        (d / name).write_text(KEY)
        (d / name).chmod(0o400)
    d.chmod(0o500)
    status = box.deploy("status", LOOM_DEPLOY_PROJECT=PROJECT)
    assert_gone_and_never_told(box, status.stdout + status.stderr)
