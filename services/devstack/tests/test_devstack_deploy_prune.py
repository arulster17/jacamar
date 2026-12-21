"""`loom-deploy`'s image prune, in process (M3 spec §6.6 step 6, §6.12; runbook §5, §6).

Runs on any OS (no /dev/shm, no Docker): the pure planner (`plan_prune`), the reference
form (`split_ref`, `ref_key`), the masking of the ECR host, and the reader and executor
with `run_cmd` (docker) and `s3_get` (the releases bucket) replaced by an in-process fake.
The same prune through a real `loom-deploy apply` against the fake tools is
`test_devstack_deploy_prune_box.py` (Linux: it needs /dev/shm).

What is pinned here:
- the keep set comes from release.json read again after the record step (`release`,
  `previous`, every release in `services`), never from the record before the apply;
- an image is removed only when it is not kept and every reference it has is in a
  repository a kept manifest names; `docker image rm <ref>`, never `-f`, never a `prune`
  subcommand;
- nothing is removed when a current image matches nothing, a container's image is not in
  the image list, a kept release's manifest cannot be read, or release.json or the
  apply-in-progress marker changed before the first removal;
- `prune_images` never raises an Exception; a failure is one `prune`/`failed` record;
- no printed or logged text holds the ECR host or the account id.
"""

from __future__ import annotations

import importlib
import json
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

d = importlib.import_module("loom_devstack.deploy")

ACCOUNT = "123456789012"
REGISTRY = f"{ACCOUNT}.dkr.ecr.us-east-1.amazonaws.com"
SHA_A = "a" * 40
SHA_B = "b" * 40
SHA_C = "c" * 40
SHA_N = "e" * 40
LOOM = ("gateway", "billing", "web", "poolmgr", "migrate", "caddy")
REDIS = "redis:7.4-alpine@sha256:" + "1" * 64
PROM = "prom/prometheus:v3.0.0@sha256:" + "2" * 64
GRAFANA = "grafana/grafana:11.3.0@sha256:" + "3" * 64


def digest(sha: str, key: str) -> str:
    import hashlib

    return "sha256:" + hashlib.sha256(f"{sha}/{key}".encode()).hexdigest()


def manifest(sha: str) -> dict[str, Any]:
    images = {
        k: f"{REGISTRY}/loom/{'devstack' if k == 'migrate' else k}@{digest(sha, k)}" for k in LOOM
    }
    images.update(redis=REDIS, prometheus=PROM, grafana=GRAFANA)
    return {"sha": sha, "images": images}


def shown(value: str) -> str:
    """A manifest value as Docker lists the pulled image: no tag, Docker Hub names short."""
    name, _, dig = value.partition("@")
    head, sep, last = name.rpartition("/")
    return f"{head}{sep}{last.split(':')[0]}@{dig}"


class FakeDocker:
    """`run_cmd` for `docker ...`: an image store and containers, every call recorded."""

    def __init__(self) -> None:
        self.images: dict[str, dict[str, Any]] = {}
        self.containers: dict[str, dict[str, Any]] = {}
        self.calls: list[list[str]] = []
        self.rm_fail: dict[str, str] = {}  # reference -> stderr of a refused removal
        self.hooks: dict[str, Callable[[], None]] = {}  # "ps", ... -> run before answering
        self.override: dict[str, subprocess.CompletedProcess[str]] = {}
        self.root = "/"

    def add(self, refs: Sequence[str], size: int = 2_000_000, image_id: str = "") -> str:
        iid = image_id or "sha256:" + format(abs(hash(tuple(refs))) + len(self.images), "064x")
        self.images[iid] = {
            "RepoTags": [r for r in refs if "@" not in r],
            "RepoDigests": [r for r in refs if "@" in r],
            "Size": size,
        }
        return iid

    def pull(self, m: dict[str, Any]) -> dict[str, str]:
        out = {}
        for key, value in m["images"].items():
            ref = shown(value)
            hit = next((i for i, im in self.images.items() if ref in im["RepoDigests"]), None)
            out[key] = hit or self.add([ref])
        return out

    def run(self, cid: str, image: str, *, running: bool = True) -> None:
        self.containers[cid] = {"Id": cid, "Name": f"/{cid}", "Image": image,
                                "State": {"Running": running}}  # fmt: skip

    def __call__(self, cmd: Sequence[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        argv = list(cmd)
        assert argv[0] == "docker", argv
        self.calls.append(argv[1:])
        words = argv[1:]
        key = " ".join(words[:2])
        if key in self.override:
            return self.override[key]
        for name, hook in self.hooks.items():
            if key.startswith(name):
                hook()

        def done(out: str = "", err: str = "", rc: int = 0) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(argv, rc, out, err)

        if words[:2] == ["image", "ls"]:
            lines = [
                i
                for i, im in self.images.items()
                for _ in ((im["RepoTags"] or []) + (im["RepoDigests"] or [])) or [0]
            ]
            return done("\n".join(lines) + "\n")
        if words[:2] == ["image", "inspect"]:
            ids = [w for w in words[2:] if not w.startswith("-")]
            found = [dict(self.images[i], Id=i) for i in ids if i in self.images]
            missing = [i for i in ids if i not in self.images]
            return done(json.dumps(found), f"Error: No such image: {missing[0]}" if missing else "",
                        1 if missing else 0)  # fmt: skip
        if words[:2] == ["image", "rm"]:
            ref = words[-1]
            if ref in self.rm_fail:
                return done("", self.rm_fail[ref], 1)
            hit = next((i for i, im in self.images.items()
                        if ref in im["RepoTags"] + im["RepoDigests"]), None)  # fmt: skip
            if hit is None:
                return done("", f"Error response from daemon: No such image: {ref}", 1)
            im = self.images[hit]
            for kind in ("RepoTags", "RepoDigests"):
                if ref in im[kind]:
                    im[kind].remove(ref)
            if not im["RepoTags"] and not im["RepoDigests"]:
                del self.images[hit]
            return done(f"Untagged: {ref}\n")
        if words[:1] == ["ps"]:
            return done("\n".join(self.containers) + "\n")
        if words[:2] == ["container", "inspect"]:
            ids = words[2:]
            return done(json.dumps([self.containers[c] for c in ids if c in self.containers]))
        if words[:1] == ["info"]:
            return done(self.root + "\n")
        raise AssertionError(f"unexpected docker call {words}")

    def rms(self) -> list[list[str]]:
        return [c for c in self.calls if c[:2] == ["image", "rm"]]


class Env:
    def __init__(self, root: Path, docker: FakeDocker, bucket: dict[str, Any]) -> None:
        self.root, self.docker, self.bucket = root, docker, bucket
        self.paths = d.Paths()
        self.paths.var_lib.mkdir(parents=True, exist_ok=True)
        self.s3_reads: list[str] = []

    def record(
        self, release: str, previous: str | None, services: dict[str, str] | None = None
    ) -> None:
        rec = {
            "release": release,
            "previous": previous,
            "services": services or dict.fromkeys(d.ORDER, release),
            "manifest": manifest(release),
        }
        self.paths.release_json.write_text(json.dumps(rec))

    def log(self) -> list[dict[str, Any]]:
        p = self.paths.deploy_log
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def prune(self, *, applied: dict[str, Any] | None = None, dry_run: bool = False) -> bool:
        rec = d.load_release(self.paths)
        log = None if dry_run else d.DeployLog(self.paths, str((rec or {}).get("release")))
        site = {"releases_bucket": "loom-test-releases"}
        return bool(d.prune_images(self.paths, site, log, applied=applied, dry_run=dry_run))


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    monkeypatch.setenv("LOOM_DEPLOY_ROOT", str(tmp_path))
    docker = FakeDocker()
    docker.root = str(tmp_path)
    bucket: dict[str, Any] = {
        f"releases/{s}.json": manifest(s) for s in (SHA_A, SHA_B, SHA_C, SHA_N)
    }
    e = Env(tmp_path, docker, bucket)

    def s3_get(b: str, key: str, dest: Path) -> None:
        e.s3_reads.append(key)
        if key not in bucket:
            raise d.DeployError(f"aws s3 cp failed (exit 1) Key {key!r} does not exist")
        dest.write_text(json.dumps(bucket[key]))

    monkeypatch.setattr(d, "run_cmd", docker)
    monkeypatch.setattr(d, "s3_get", s3_get)
    return e


def three_releases(env: Env) -> dict[str, dict[str, str]]:
    """A, B and C pulled; C runs (a container per service); release C, previous B."""
    ids = {s: env.docker.pull(manifest(s)) for s in (SHA_A, SHA_B, SHA_C)}
    for svc in d.ORDER:
        env.docker.run(f"cid-{svc}", ids[SHA_C][svc])
    env.record(SHA_C, SHA_B)
    return ids


def loom_ids(ids: dict[str, str]) -> set[str]:
    return {ids[k] for k in LOOM}


def no_secret_host(text: str) -> None:
    assert ACCOUNT not in text and "dkr.ecr" not in text, text


# ---------------------------------------------------------------- the reference form


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (REDIS, "redis@sha256:" + "1" * 64),
        (REDIS, "docker.io/library/redis@sha256:" + "1" * 64),
        (REDIS, "index.docker.io/library/redis@sha256:" + "1" * 64),
        (REDIS, "docker.io/redis@sha256:" + "1" * 64),
        (PROM, "docker.io/prom/prometheus@sha256:" + "2" * 64),
        ("loom-m3prod-test/gateway:local", "docker.io/loom-m3prod-test/gateway:local"),
        ("redis", "docker.io/library/redis:latest"),
        (f"{REGISTRY}/loom/web@sha256:{'4' * 64}", f"{REGISTRY}/loom/web:x@sha256:{'4' * 64}"),
    ],
)
def test_one_reference_form_on_both_sides(a: str, b: str) -> None:
    assert d.ref_key(a) == d.ref_key(b)


def test_the_form_keeps_registries_and_tags_apart() -> None:
    assert d.split_ref("localhost:5000/x/y:1") == ("localhost:5000/x/y", "1", None)
    assert d.split_ref("registry.example:5000/a") == ("registry.example:5000/a", None, None)
    assert d.split_ref("redis:7.4-alpine") == ("docker.io/library/redis", "7.4-alpine", None)
    assert d.ref_key("redis:7") != d.ref_key("redis:8")
    assert d.ref_key("redis@sha256:" + "1" * 64) != d.ref_key("redis@sha256:" + "5" * 64)
    assert d.ref_key("prom/prometheus@sha256:" + "2" * 64) != d.ref_key(
        "other/prometheus@sha256:" + "2" * 64
    )


def test_the_ecr_host_is_masked() -> None:
    other = "999999999999.dkr.ecr.eu-west-1.amazonaws.com"
    text = f"x {REGISTRY}/loom/gateway@sha256:{'a' * 64} y {other}"
    out = d.mask(text)
    no_secret_host(out)
    assert out.count("<ecr>") == 2
    assert d.shown_ref(f"{REGISTRY}/loom/gateway@sha256:{'a' * 64}") == (
        "<ecr>/loom/gateway@sha256:" + "a" * 12 + "..."
    )


# ---------------------------------------------------------------- the planner


def img(iid: str, *refs: str, size: int = 1_000_000) -> Any:
    return d.DockerImage(iid, list(refs), size)


def test_the_plan_keeps_two_releases_and_in_use_and_removes_the_rest() -> None:
    a, b, c = manifest(SHA_A), manifest(SHA_B), manifest(SHA_C)
    images = []
    ids: dict[str, dict[str, str]] = {}
    for m in (a, b, c):
        ids[m["sha"]] = {}
        for k in LOOM:
            iid = f"sha256:{m['sha'][0]}{k}"
            ids[m["sha"]][k] = iid
            images.append(img(iid, shown(m["images"][k])))
    third = {k: f"sha256:tp-{k}" for k in ("redis", "prometheus", "grafana")}
    images += [img(third[k], shown(c["images"][k])) for k in third]
    images += [
        img("sha256:outside", "nginx:1"),
        img("sha256:dangling"),
        img("sha256:mixed", f"{REGISTRY}/loom/web:old", "x/y:1"),
        img("sha256:oldredis", "redis@sha256:" + "9" * 64),
    ]
    containers = [
        d.DockerContainer("c1", "loom-gateway-1", ids[SHA_C]["gateway"], True),
        d.DockerContainer("c2", "loom-m4-acceptance", ids[SHA_A]["migrate"], False),
    ]
    plan = d.plan_prune([(SHA_C, c["images"]), (SHA_B, b["images"])], images, containers)
    assert plan.problems == []
    removed = {i.id for i in plan.remove}
    assert removed == {ids[SHA_A][k] for k in LOOM if k != "migrate"} | {"sha256:oldredis"}
    assert {i.id for i in plan.left_alone} == {"sha256:outside", "sha256:dangling", "sha256:mixed"}
    assert set(ids[SHA_B].values()) | set(ids[SHA_C].values()) | set(third.values()) <= plan.kept
    assert ids[SHA_A]["migrate"] in plan.kept
    assert (
        "in use by stopped container loom-m4-acceptance: "
        + ids[SHA_A]["migrate"].split(":")[1][:12]
        in plan.lines
    )
    assert f"keep {SHA_C[:12]}: 9 images, 1 in use, 0 absent" in plan.lines
    assert any(line.startswith("left alone: 3 images") for line in plan.lines), plan.lines
    for line in plan.lines:
        no_secret_host(line)


def test_a_current_image_that_matches_nothing_stops_the_plan() -> None:
    c = manifest(SHA_C)
    images = [img(f"sha256:{k}", shown(v)) for k, v in c["images"].items() if k != "web"]
    plan = d.plan_prune([(SHA_C, c["images"])], images, [])
    assert len(plan.problems) == 1 and "web" in plan.problems[0], plan.problems


def test_a_previous_image_not_on_the_box_is_absent_not_a_problem() -> None:
    b, c = manifest(SHA_B), manifest(SHA_C)
    images = [img(f"sha256:c{k}", shown(v)) for k, v in c["images"].items()]
    images.append(img("sha256:bgw", shown(b["images"]["gateway"])))
    plan = d.plan_prune([(SHA_C, c["images"]), (SHA_B, b["images"])], images, [])
    assert plan.problems == [] and plan.remove == []
    assert f"keep {SHA_B[:12]}: 4 images, 0 in use, 5 absent" in plan.lines, plan.lines
    assert f"keep: absent {SHA_B[:12]} web" in plan.lines


def test_a_container_whose_image_is_not_listed_stops_the_plan() -> None:
    c = manifest(SHA_C)
    images = [img(f"sha256:{k}", shown(v)) for k, v in c["images"].items()]
    gone = d.DockerContainer("c9", "stray", "sha256:" + "f" * 64, False)
    plan = d.plan_prune([(SHA_C, c["images"])], images, [gone])
    assert len(plan.problems) == 1 and "stray" in plan.problems[0], plan.problems


def test_the_keep_list_reads_release_previous_and_services() -> None:
    rec = {"release": SHA_C, "previous": SHA_B, "services": {"gateway": SHA_N, "poolmgr": SHA_N,
           "web": SHA_C, "x": "not-a-sha"}}  # fmt: skip
    assert d.keep_shas(rec) == [SHA_C, SHA_B, SHA_N]
    assert d.keep_shas({"release": SHA_C, "previous": None}) == [SHA_C]
    assert d.keep_shas({"release": SHA_C, "previous": SHA_C}) == [SHA_C]
    with pytest.raises(d.PruneFailed):
        d.keep_shas({"release": None})


# ---------------------------------------------------------------- the executor


def test_a_prune_removes_the_oldest_release_and_logs_ok(env: Env) -> None:
    ids = three_releases(env)
    assert env.prune(applied=manifest(SHA_C))
    left = set(env.docker.images)
    assert not loom_ids(ids[SHA_A]) & left, "release A's images were kept"
    assert loom_ids(ids[SHA_B]) | loom_ids(ids[SHA_C]) <= left
    assert {ids[SHA_C][k] for k in ("redis", "prometheus", "grafana")} <= left
    assert env.s3_reads == [f"releases/{SHA_B}.json"], "only the previous manifest is read"
    recs = env.log()
    assert [(r["step"], r["status"]) for r in recs] == [("prune", "start"), ("prune", "ok")]
    assert "removed 6 of 6 images" in recs[-1]["detail"], recs[-1]
    assert env.docker.rms(), "nothing was removed"
    for rm in env.docker.rms():
        assert len(rm) == 3 and not rm[2].startswith("-"), rm  # `image rm <one reference>`
    assert not [c for c in env.docker.calls if "prune" in c], "a docker prune subcommand ran"
    no_secret_host(json.dumps(recs))


def test_the_keep_set_is_release_json_read_after_the_record(env: Env) -> None:
    """A same-release re-apply of C: release.json after the record still says previous B
    (write_release keeps it); the record from before the apply also named C, so a keep
    set taken from it would be {C, C} and remove B."""
    ids = three_releases(env)
    assert env.prune(applied=manifest(SHA_C))
    assert loom_ids(ids[SHA_B]) <= set(env.docker.images), "the real previous was removed"


def test_release_json_must_name_the_applied_release(env: Env) -> None:
    three_releases(env)
    before = set(env.docker.images)
    assert not env.prune(applied=manifest(SHA_A))
    assert set(env.docker.images) == before and env.docker.rms() == []
    assert env.log()[-1]["status"] == "failed"


def test_services_from_an_only_apply_are_kept(env: Env) -> None:
    """After `--only gateway,poolmgr` of N, the standalone prune keeps all of N's images
    (compose pulled the whole release; the next full apply of N needs them)."""
    ids = three_releases(env)
    n_ids = env.docker.pull(manifest(SHA_N))
    services = dict.fromkeys(d.ORDER, SHA_C) | {"gateway": SHA_N, "poolmgr": SHA_N}
    env.record(SHA_C, SHA_B, services)
    assert env.prune()
    assert loom_ids(n_ids) <= set(env.docker.images), "the --only release's images were removed"
    assert not loom_ids(ids[SHA_A]) & set(env.docker.images)


def test_a_dry_run_removes_nothing_and_logs_nothing(env: Env, capsys: Any) -> None:
    ids = three_releases(env)
    before = set(env.docker.images)
    assert env.prune(dry_run=True)
    assert set(env.docker.images) == before and env.docker.rms() == []
    assert env.log() == []
    out = capsys.readouterr().out
    assert "dry run: nothing removed (6 images would be)" in out
    assert sum(1 for line in out.splitlines() if line.startswith("remove ")) == 6, out
    assert ids[SHA_A]["web"].split(":")[1][:12] in out
    no_secret_host(out)


def test_an_unreadable_kept_manifest_removes_nothing(env: Env) -> None:
    three_releases(env)
    del env.bucket[f"releases/{SHA_B}.json"]
    before = set(env.docker.images)
    assert not env.prune(applied=manifest(SHA_C))
    assert set(env.docker.images) == before and env.docker.rms() == []
    rec = env.log()[-1]
    assert rec["status"] == "failed" and f"manifest of {SHA_B} cannot be read" in rec["detail"]


@pytest.mark.parametrize(
    "bad",
    [{"sha": SHA_A, "images": {}}, {"sha": SHA_B, "images": {"web": ""}}, ["x"], {"sha": SHA_B}],
)
def test_a_kept_manifest_that_does_not_check_removes_nothing(env: Env, bad: Any) -> None:
    three_releases(env)
    env.bucket[f"releases/{SHA_B}.json"] = bad
    assert not env.prune(applied=manifest(SHA_C))
    assert env.docker.rms() == []


def test_a_change_before_the_first_removal_removes_nothing(env: Env) -> None:
    three_releases(env)
    env.docker.hooks["container inspect"] = lambda: env.record(SHA_N, SHA_C)
    assert not env.prune(applied=manifest(SHA_C))
    assert env.docker.rms() == []
    assert "release.json changed during the prune" in env.log()[-1]["detail"]


def test_a_marker_before_the_first_removal_removes_nothing(env: Env) -> None:
    three_releases(env)
    marker = {"release": SHA_N, "only": None, "started_at": "x"}
    env.docker.hooks["container inspect"] = lambda: env.paths.apply_marker.write_text(
        json.dumps(marker)
    )
    assert not env.prune(applied=manifest(SHA_C))
    assert env.docker.rms() == []
    assert "appeared during the prune" in env.log()[-1]["detail"]


def test_a_refused_removal_stops_and_is_masked(env: Env, capsys: Any) -> None:
    ids = three_releases(env)
    first = next(i for i in env.docker.images if i in loom_ids(ids[SHA_A]))
    ref = env.docker.images[first]["RepoDigests"][0]
    env.docker.rm_fail[ref] = (
        f'Error response from daemon: conflict: unable to remove repository reference "{ref}"'
    )
    assert not env.prune(applied=manifest(SHA_C))
    assert len(env.docker.rms()) == 1, "removals went on after a refusal"
    rec = env.log()[-1]
    assert rec["status"] == "failed" and "0 of 6 images removed" in rec["detail"], rec
    assert "5 not tried" in rec["detail"] and "<ecr>/loom/" in rec["detail"], rec
    no_secret_host(json.dumps(env.log()))
    captured = capsys.readouterr()
    no_secret_host(captured.out + captured.err)
    assert "warning: prune failed:" in captured.err


def test_docker_json_of_another_shape_is_a_failure_not_a_raise(env: Env) -> None:
    three_releases(env)
    env.docker.override["image inspect"] = subprocess.CompletedProcess(
        [], 0, json.dumps([{"Id": "sha256:x", "RepoTags": 5, "Size": 1}]), ""
    )
    assert not env.prune(applied=manifest(SHA_C))
    assert env.docker.rms() == [] and env.log()[-1]["status"] == "failed"


def test_null_reference_lists_read_as_empty(env: Env) -> None:
    three_releases(env)
    loose = env.docker.add([])
    env.docker.images[loose]["RepoTags"] = None
    env.docker.images[loose]["RepoDigests"] = None
    assert env.prune(applied=manifest(SHA_C))
    assert loose in env.docker.images, "an image with no reference was removed"


def test_any_exception_is_a_failed_record_never_a_raise(
    env: Env, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    three_releases(env)

    def boom() -> list[Any]:
        raise KeyError(f"{REGISTRY}/loom/x")

    monkeypatch.setattr(d, "read_images", boom)
    assert env.prune(applied=manifest(SHA_C)) is False
    rec = env.log()[-1]
    assert (rec["step"], rec["status"]) == ("prune", "failed") and "KeyError" in rec["detail"]
    no_secret_host(rec["detail"])
    assert "warning: prune failed: KeyError" in capsys.readouterr().err


def test_a_failing_docker_read_removes_nothing(env: Env) -> None:
    three_releases(env)
    env.docker.override["ps -a"] = subprocess.CompletedProcess([], 1, "", "Cannot connect")
    assert not env.prune(applied=manifest(SHA_C))
    assert env.docker.rms() == [] and "docker ps -a exited 1" in env.log()[-1]["detail"]


def test_no_release_json_is_a_failure(env: Env) -> None:
    assert not env.prune(applied=manifest(SHA_C))
    assert env.log()[-1]["status"] == "failed"


def test_the_free_space_is_unknown_when_docker_info_fails(env: Env) -> None:
    three_releases(env)
    env.docker.override["info -f"] = subprocess.CompletedProcess([], 1, "", "no")
    assert env.prune(applied=manifest(SHA_C))
    assert "free on the docker root (unknown): unknown bytes" in env.log()[-1]["detail"]


# ---------------------------------------------------------------- the command


def test_the_command_line_has_prune_and_no_prune() -> None:
    p = d.parser()
    assert p.parse_args(["prune"]).dry_run is False
    assert p.parse_args(["prune", "--dry-run"]).dry_run is True
    assert p.parse_args(["apply", "--release", SHA_A, "--no-prune"]).no_prune is True
    assert p.parse_args(["apply", "--release", SHA_A]).no_prune is False


def refused(env: Env, capsys: Any, *args: str) -> str:
    code = d.main(["prune", *args])
    err = capsys.readouterr().err
    assert code == 2, err
    assert env.log() == [], "a refused prune logged a record"
    assert env.docker.rms() == []
    return str(err)


def test_the_command_is_refused_without_a_release(env: Env, capsys: Any) -> None:
    assert "no release recorded" in refused(env, capsys)


def test_the_command_is_refused_while_the_marker_exists(env: Env, capsys: Any) -> None:
    three_releases(env)
    env.paths.apply_marker.write_text(json.dumps({"release": SHA_N, "only": None,
                                                  "started_at": "x"}))  # fmt: skip
    assert "apply-in-progress.json" in refused(env, capsys, "--dry-run")


@pytest.mark.parametrize("status", ["running", "restarting", "paused"])
def test_the_command_is_refused_while_m4s_driver_runs(
    env: Env, capsys: Any, monkeypatch: pytest.MonkeyPatch, status: str
) -> None:
    three_releases(env)
    names: list[str] = []

    def container_status(name: str) -> str:
        names.append(name)
        return status

    monkeypatch.setattr(d, "container_status", container_status)
    assert "m4-acceptance" in refused(env, capsys)
    assert names == ["loom-m4-acceptance"]


def test_the_command_prunes_and_logs_under_the_recorded_release(
    env: Env, capsys: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = three_releases(env)
    monkeypatch.setattr(d, "container_status", lambda name: "exited")
    monkeypatch.setattr(d, "read_site", lambda: {"releases_bucket": "b"})
    monkeypatch.setattr(d, "validate_site", lambda doc: doc)
    assert d.main(["prune", "--dry-run"]) == 0
    assert env.log() == [] and env.docker.rms() == []
    assert d.main(["prune"]) == 0
    recs = env.log()
    assert [(r["release"], r["step"], r["status"]) for r in recs] == [
        (SHA_C, "prune", "start"),
        (SHA_C, "prune", "ok"),
    ]
    assert not loom_ids(ids[SHA_A]) & set(env.docker.images)
    env.docker.override["ps -a"] = subprocess.CompletedProcess([], 1, "", "down")
    assert d.main(["prune"]) == 1
    capsys.readouterr()


def test_status_shows_the_last_prune(env: Env) -> None:
    assert d.last_prune(env.paths) == "last prune: none recorded"
    log = d.DeployLog(env.paths, SHA_C)
    log.record("apply", "ok")
    assert d.last_prune(env.paths) == "last prune: none recorded"
    log.record("prune", "start")
    assert d.last_prune(env.paths).endswith("start (no ok or failed record after it)")
    log.record("prune", "failed", detail=f"x {REGISTRY}/loom/web")
    line = d.last_prune(env.paths)
    assert " failed: x <ecr>/loom/web" in line, line
    log.record("apply", "ok")
    assert d.last_prune(env.paths) == line


def test_status_shows_a_multi_line_failure_on_one_line(env: Env) -> None:
    """A docker error's stderr tail (kept in the `failed` detail) may hold newlines; the
    `last prune:` line stays one line, each whitespace run one space."""
    three_releases(env)
    env.docker.override["ps -a"] = subprocess.CompletedProcess(
        [], 1, "", f"first line\n\tsecond {REGISTRY}/loom/web\r\nthird  line\n"
    )
    assert not env.prune(applied=manifest(SHA_C))
    assert "\n" in env.log()[-1]["detail"], "the test needs a detail with a newline"
    line = d.last_prune(env.paths)
    assert "\n" not in line and "\r" not in line and "\t" not in line, repr(line)
    assert line.endswith(": first line second <ecr>/loom/web third line"), line
