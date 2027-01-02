"""`loom-deploy acceptance --driver m4 -- c18-late` (deploy.py; docs/phase1-m4-spec.md §4 C18,
§7): the teardown's late re-read, its arguments, its report name and its serving modes, and
the key file `loom-deploy` places for it in mode m3, with the box's tools replaced by fakes.

Runs on native Windows too: nothing here needs the modes or the owner of the key file. Those,
and a real kill, are in `test_devstack_m4_c18_late_key.py` (Linux).
"""

from __future__ import annotations

import contextlib
import json
import signal
import subprocess
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest

from loom_devstack import deploy, m4_billing_ops

RELEASE = "e5" * 20
KEY = "rpa_MADEUPKEYFORTHISTEST"
SECRET = "loom/platform/poolmgr-runpod-key"
CONTAINER = "loom-m4-acceptance"
SIGNALS = [
    s for s in (getattr(signal, n, None) for n in ("SIGTERM", "SIGHUP", "SIGINT")) if s is not None
]


# ---------------------------------------------------------------------------- arguments


def test_deploy_reads_c18_late() -> None:
    got = deploy.m4_args(["c18-late"])
    assert (got.command, got.phase, got.only) == ("c18-late", None, None)
    assert got.report() == "m4-c18-late.json"
    assert deploy.m4_args(["teardown-money"]).report() == "m4-teardown-money.json"
    assert deploy.m4_args(["teardown"]).report() == "m4-teardown.json"


@pytest.mark.parametrize(
    "extra",
    [
        ["c18-late", "--phase", "teardown"],
        ["--phase", "8b", "c18-late"],
        ["c18-late", "--phase=8b"],
        ["c18-late", "--phase="],
        ["c18-late", "--only", "c18"],
        ["c18-late", "--only=c18"],
    ],
)
def test_c18_late_takes_no_phase_or_items(extra: list[str]) -> None:
    with pytest.raises(deploy.Refused, match="c18-late takes no --phase or --only after --"):
        deploy.m4_args(extra)


@pytest.mark.parametrize("extra", [["c18-look"], ["c18-look", "--phase", "teardown"]])
def test_c18_look_is_an_unknown_subcommand(extra: list[str]) -> None:
    with pytest.raises(deploy.Refused, match="subcommand"):
        deploy.m4_args(extra)


@pytest.mark.parametrize(
    ("command", "phase", "mode", "runs"),
    [
        ("teardown-money", None, "m4-8b", True),
        ("teardown-money", None, "m4-70b", True),
        ("teardown-money", None, "m3", False),  # no RunPod key there
        ("teardown-money", None, None, False),
        ("teardown", None, "m4-70b", True),  # it checks the mode itself (exit 1)
        ("teardown", None, "m3", True),
        ("c18-late", None, "m3", True),
        ("c18-late", None, "m4-8b", True),
        ("c18-late", None, "m4-70b", True),
        ("rehearse", None, "m4-8b", False),
        ("run", "8b", "m4-70b", False),
        ("run", "70b", "m4-70b", True),
    ],
)
def test_loom_deploys_mode_gate(
    command: str, phase: str | None, mode: str | None, runs: bool
) -> None:
    assert (deploy.m4_mode_refusal(command, phase, mode) is None) is runs


def test_the_piped_script_reads_the_file_deploy_places() -> None:
    """deploy.py imports nothing of its package, so the path is written twice."""
    placed = f"{deploy.POOLMGR_SECRETS_IN_CONTAINER}/{deploy.LATE_KEY_FILE}"
    assert placed == m4_billing_ops.LATE_KEY_PATH


# ---------------------------------------------------------------------------- the key


@pytest.fixture
def paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[deploy.Paths]:
    """A deploy root with the manager's secrets directory, `write_file` replaced (the real
    one needs Linux), and this process's signal handlers put back at the end."""

    def write(path: Path, data: str | bytes, mode: int, owner: int | None = None) -> None:
        path.write_bytes(data if isinstance(data, bytes) else data.encode())

    monkeypatch.setenv("LOOM_DEPLOY_ROOT", str(tmp_path))
    monkeypatch.delenv("LOOM_DEPLOY_PROJECT", raising=False)
    monkeypatch.setattr(deploy, "write_file", write)
    before = {s: signal.getsignal(s) for s in SIGNALS}
    p = deploy.Paths()
    deploy.late_key_dir(p).mkdir(parents=True)
    yield p
    for s, handler in before.items():
        signal.signal(s, handler)


def key_file(p: deploy.Paths) -> Path:
    return deploy.late_key_dir(p) / deploy.LATE_KEY_FILE


def secret(monkeypatch: pytest.MonkeyPatch, value: str | None) -> list[str]:
    asked: list[str] = []

    def get(name: str) -> str | None:
        asked.append(name)
        return value

    monkeypatch.setattr(deploy, "get_secret", get)
    return asked


@pytest.mark.parametrize("value", [KEY, KEY + "\n", json.dumps({"value": KEY})])
def test_the_key_is_the_managers_secret(
    paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    asked = secret(monkeypatch, value)
    assert deploy.late_runpod_key(paths) == KEY
    assert asked == [SECRET]


@pytest.mark.parametrize("value", [None, "", " ", f"{KEY} {KEY}", json.dumps({"value": ""})])
def test_a_secret_that_is_not_one_key_is_refused_by_name(
    paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    secret(monkeypatch, value)
    with pytest.raises(deploy.Refused) as e:
        deploy.late_runpod_key(paths)
    assert SECRET in str(e.value) and KEY not in str(e.value)


def test_without_the_secrets_directory_it_is_refused_before_the_secret_is_read(
    paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = secret(monkeypatch, KEY)
    deploy.late_key_dir(paths).rmdir()
    with pytest.raises(deploy.Refused, match="run `loom-deploy apply` first"):
        deploy.late_runpod_key(paths)
    assert asked == []


def test_the_file_is_there_for_the_block_only(paths: deploy.Paths) -> None:
    before = {s: signal.getsignal(s) for s in SIGNALS}
    with deploy.late_key_file(paths, KEY):
        assert key_file(paths).read_text() == KEY
    assert not key_file(paths).exists()
    assert {s: signal.getsignal(s) for s in SIGNALS} == before


def test_an_error_in_the_block_removes_the_file(paths: deploy.Paths) -> None:
    with pytest.raises(deploy.DeployError, match="boom"), deploy.late_key_file(paths, KEY):
        raise deploy.DeployError("boom")
    assert not key_file(paths).exists()


@pytest.mark.parametrize("sig", SIGNALS)
def test_a_signal_removes_the_file_and_raises_once(
    paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch, sig: signal.Signals
) -> None:
    """A second signal, sent while the file is being removed, changes nothing."""
    real, removals = deploy.remove_late_key, []

    def remove(p: deploy.Paths) -> bool:
        for s in SIGNALS:
            signal.raise_signal(s)
        removals.append(real(p))
        return removals[-1]

    monkeypatch.setattr(deploy, "remove_late_key", remove)
    before = {s: signal.getsignal(s) for s in SIGNALS}
    with pytest.raises(KeyboardInterrupt), deploy.late_key_file(paths, KEY):
        signal.raise_signal(sig)
        pytest.fail("the signal did not stop the block")
    assert removals == [True] and not key_file(paths).exists()
    assert {s: signal.getsignal(s) for s in SIGNALS} == before


def test_a_signal_while_the_file_is_written_leaves_nothing(
    paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`write_file` cut off before it places the file: its temporary file goes too."""
    tmp = key_file(paths).with_name(f".{deploy.LATE_KEY_FILE}.tmp")

    def write(path: Path, data: str, mode: int, owner: int | None = None) -> None:
        tmp.write_text(data)
        signal.raise_signal(signal.SIGTERM)

    monkeypatch.setattr(deploy, "write_file", write)
    with pytest.raises(KeyboardInterrupt), deploy.late_key_file(paths, KEY):
        pytest.fail("the block ran")
    assert list(deploy.late_key_dir(paths).iterdir()) == []


def test_an_ignored_signal_stays_ignored(paths: deploy.Paths) -> None:
    """As SIGHUP is under `nohup`."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    with deploy.late_key_file(paths, KEY):
        signal.raise_signal(signal.SIGTERM)
        assert key_file(paths).exists()
    assert signal.getsignal(signal.SIGTERM) == signal.SIG_IGN


def test_a_file_that_cannot_be_written_fails_without_the_key_in_the_text(
    paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch
) -> None:
    def write(*args: Any, **kw: Any) -> None:
        raise OSError("No space left on device")

    monkeypatch.setattr(deploy, "write_file", write)
    with (
        pytest.raises(deploy.DeployError, match="No space left") as e,
        deploy.late_key_file(paths, KEY),
    ):
        pytest.fail("the block ran")
    assert KEY not in str(e.value)


def test_every_command_removes_a_file_left_behind(
    paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(deploy, "cmd_status", lambda: 0)
    key_file(paths).write_text(KEY)
    assert deploy.main(["status"]) == 0
    assert not key_file(paths).exists()
    err = capsys.readouterr().err
    assert deploy.LATE_KEY_FILE in err and KEY not in err
    assert deploy.main(["status"]) == 0
    assert capsys.readouterr().err == ""


def test_a_file_that_cannot_be_removed_is_a_warning(
    paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def remove(p: deploy.Paths) -> bool:
        raise PermissionError("not allowed")

    monkeypatch.setattr(deploy, "cmd_status", lambda: 0)
    monkeypatch.setattr(deploy, "remove_late_key", remove)
    assert deploy.main(["status"]) == 0
    assert "warning: cannot remove" in capsys.readouterr().err


# ---------------------------------------------------------------------------- the command


class Docker:
    """`deploy.run_cmd` replaced: what each docker call was, and if the key file was there."""

    def __init__(self, p: deploy.Paths) -> None:
        self.paths = p
        self.calls: list[tuple[str, bool]] = []
        self.during_logs: Callable[[], None] = lambda: None
        self.start_exit = 0
        self.driver_exit = "0"

    def __call__(self, cmd: Sequence[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        assert cmd[0] == "docker", cmd
        assert KEY not in " ".join(cmd) and KEY not in str(kw)
        word = "start" if cmd[1] == "compose" else cmd[1]
        self.calls.append((word, key_file(self.paths).exists()))
        code, out = 0, ""
        if word == "inspect":
            code = 1  # no earlier container
        elif word == "start":
            code = self.start_exit
        elif word == "logs":
            self.during_logs()
        elif word == "wait":
            out = self.driver_exit + "\n"
        return subprocess.CompletedProcess(list(cmd), code, out, "")


@pytest.fixture
def docker(paths: deploy.Paths, monkeypatch: pytest.MonkeyPatch) -> Docker:
    d = Docker(paths)
    monkeypatch.setattr(deploy, "run_cmd", d)
    monkeypatch.setattr(deploy, "check_tmpfs", lambda p: None)
    monkeypatch.setattr(deploy, "m4_site_args", lambda rec, mode: ["--release", RELEASE])
    secret(monkeypatch, KEY)
    return d


def record(p: deploy.Paths, mode: str | None) -> Path:
    """release.json in `mode`, and the report of an earlier late read."""
    p.acceptance.mkdir(parents=True)
    rec = {"release": RELEASE, **({} if mode is None else {"serving": mode})}
    p.release_json.write_text(json.dumps(rec))
    report = p.acceptance / "m4-c18-late.json"
    report.write_text("{}")
    return report


TAIL = ["start", "logs", "wait", "rm"]


@pytest.mark.parametrize("mode", ["m3", None])  # None: recorded before the modes, so m3
@pytest.mark.parametrize("code", ["0", "1", "4"])
def test_in_m3_the_file_covers_the_driver_from_start_to_end(
    paths: deploy.Paths, docker: Docker, mode: str | None, code: str
) -> None:
    report = record(paths, mode)
    docker.driver_exit = code
    assert deploy.main(["acceptance", "--driver", "m4", "--", "c18-late"]) == int(code)
    assert docker.calls == [("inspect", False), *((w, True) for w in TAIL)]
    assert not key_file(paths).exists()
    assert not report.exists(), "the earlier report is moved aside"


@pytest.mark.parametrize(
    ("mode", "command"),
    [("m4-8b", "c18-late"), ("m4-70b", "c18-late"), ("m3", "teardown"), ("m3", "rehearse")],
)
def test_no_other_command_or_mode_places_the_key(
    paths: deploy.Paths, docker: Docker, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    record(paths, mode)
    asked = secret(monkeypatch, KEY)
    assert deploy.main(["acceptance", "--driver", "m4", "--", command]) == 0
    assert docker.calls == [(w, False) for w in ["inspect", *TAIL]]
    assert asked == []


def test_a_driver_that_does_not_start_leaves_no_file(paths: deploy.Paths, docker: Docker) -> None:
    record(paths, "m3")
    docker.start_exit = 1
    assert deploy.main(["acceptance", "--driver", "m4", "--", "c18-late"]) == 1
    assert docker.calls == [("inspect", False), ("start", True), ("rm", True)]
    assert not key_file(paths).exists()


def test_a_missing_secret_refuses_before_anything_is_moved(
    paths: deploy.Paths, docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = record(paths, "m3")
    secret(monkeypatch, None)
    assert deploy.main(["acceptance", "--driver", "m4", "--", "c18-late"]) == 2
    assert docker.calls == [] and report.exists()


def test_a_secret_that_cannot_be_read_fails_before_anything_is_moved(
    paths: deploy.Paths, docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    def denied(name: str) -> str | None:
        raise deploy.DeployError("aws secretsmanager get-secret-value failed: AccessDenied")

    report = record(paths, "m3")
    monkeypatch.setattr(deploy, "get_secret", denied)
    assert deploy.main(["acceptance", "--driver", "m4", "--", "c18-late"]) == 1
    assert docker.calls == [] and report.exists()


@pytest.mark.parametrize(
    ("mode", "said", "not_said"),
    [
        ("m3", "the key file is removed, so the read may fail", "keeps running"),
        ("m4-8b", "the driver keeps running", "key file"),
    ],
)
def test_ctrl_c_while_following(
    paths: deploy.Paths,
    docker: Docker,
    capsys: pytest.CaptureFixture[str],
    mode: str,
    said: str,
    not_said: str,
) -> None:
    record(paths, mode)
    docker.during_logs = lambda: signal.raise_signal(signal.SIGINT)
    code = 0
    with contextlib.suppress(KeyboardInterrupt):  # never let it end the test run
        code = deploy.main(["acceptance", "--driver", "m4", "--", "c18-late"])
    assert code == 130
    assert [w for w, _ in docker.calls] == ["inspect", "start", "logs"]
    assert not key_file(paths).exists()
    err = capsys.readouterr().err
    assert said in err and not_said not in err and KEY not in err
