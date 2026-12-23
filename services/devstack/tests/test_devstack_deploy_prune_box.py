"""The image prune through `loom-deploy` itself, against the fake tools (M3 spec §6.6 step
6, §6.12; `devstack_m3_kit.py`'s image store).

`loom-deploy` runs as on the box (`python -S -m loom_devstack.deploy`, the deploy root
under /dev/shm, so Linux only); the fake docker's `compose pull` brings a release's images
into its store and `compose up` points each service's container at the release's image.
The in-process checks of the planner and the executor are `test_devstack_deploy_prune.py`.

What is pinned here: a full apply keeps the release it applied and release.json's
`previous` and removes older releases' images; a same-release or a mode-only re-apply keeps
the real previous; a rollback keeps both; a failed apply, an `--only` apply and `apply
--no-prune` make no `image` call; images a container uses (running or stopped), images with
a reference outside the release repositories and images with none are kept; an
unreadable kept manifest, a refused removal or a current image that never arrived
(`pull_skip`, guard (i)) is `prune`/`failed` with exit 0 and no marker; a kept previous
release whose images are not on the box is `keep: absent`, not a failure; never `image rm
-f`, never a `prune` subcommand; no account id or ECR host in any deploy-log record;
`loom-deploy prune [--dry-run]` and its refusals; `status`'s line.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from devstack_m3_kit import LOOM_IMAGES, REGISTRY, Box, deploy_root_base, fake_image, site
from devstack_m4_kit import m4_site, m4_store, publish_m4, set_live_pods

SHA_A = "a7" * 20
SHA_B = "b8" * 20
SHA_C = "c9" * 20
SHA_D = "d0" * 20
ACCOUNT = REGISTRY.split(".")[0]


def ran(proc: Any) -> str:
    out, err = proc.stdout[-3000:], proc.stderr[-3000:]
    return f"exit {proc.returncode}\n--- stdout\n{out}\n--- stderr\n{err}"


def assert_exit(proc: Any, code: int) -> None:
    assert "No module named" not in proc.stderr, ran(proc)
    assert proc.returncode == code, ran(proc)


def apply(box: Box, sha: str, *args: str, code: int = 0, **env: str) -> Any:
    if sha not in box.releases:
        box.publish(sha)
    proc = box.deploy("apply", "--release", sha, *args, **env)
    assert_exit(proc, code)
    return proc


def loom_ids(box: Box, sha: str) -> set[str]:
    """The ids of release `sha`'s Loom images (the third-party ones are shared)."""
    images = box.releases[sha]["images"]
    return {fake_image(images[k])[0] for k in LOOM_IMAGES}


def all_ids(box: Box, sha: str) -> set[str]:
    return {fake_image(v)[0] for v in box.releases[sha]["images"].values()}


def image_calls(box: Box, since: int = 0) -> list[list[str]]:
    return [
        r["argv"]
        for r in box.timeline()[since:]
        if r["tool"] == "docker" and r["argv"][:1] in (["image"], ["ps"], ["info"])
    ]


def prunes(box: Box, since: int = 0) -> list[dict[str, Any]]:
    return [r for r in box.log_records()[since:] if r["step"] == "prune"]


def no_account(box: Box) -> None:
    text = (box.var_lib / "deploy.log").read_text()
    assert ACCOUNT not in text and "dkr.ecr" not in text, "the ECR host is in the deploy log"


def never_forced(box: Box) -> None:
    for argv in box.calls("docker"):
        if argv[:2] == ["image", "rm"]:
            assert "-f" not in argv and "--force" not in argv, argv
        assert "prune" not in argv, f"a docker prune subcommand: {argv}"


@pytest.fixture(scope="session")
def prune_templates() -> Iterator[dict[str, Box]]:
    made: dict[str, Box] = {}
    try:
        yield made
    finally:
        for t in made.values():
            t.close()


At = Callable[[str], Box]


@pytest.fixture
def at(prune_templates: dict[str, Box]) -> Iterator[At]:
    """`at(state)`: a box of its own (`Box.clone`) at `state`, built once per session (per
    xdist worker): "A,B" (A then B applied in full) or "A,B,C" (then C)."""
    clones: list[Box] = []

    def template(state: str) -> Box:
        if state not in prune_templates:
            if state == "A,B":
                t = Box(deploy_root_base(), site_doc=site())
                apply(t, SHA_A)
                apply(t, SHA_B)
            elif state == "A,B,C":
                t = template("A,B").clone()
                apply(t, SHA_C)
            else:
                raise AssertionError(state)
            prune_templates[state] = t
        return prune_templates[state]

    def get(state: str) -> Box:
        c = template(state).clone()
        clones.append(c)
        return c

    try:
        yield get
    finally:
        for c in clones:
            c.close()


# ---------------------------------------------------------------- after a full apply


def test_a_third_release_removes_the_first_and_keeps_two(at: At) -> None:
    box = at("A,B")
    assert loom_ids(box, SHA_A) <= box.image_ids(), "A's images were removed too early"
    n_log = len(box.log_records())
    proc = apply(box, SHA_C)
    have = box.image_ids()
    assert not loom_ids(box, SHA_A) & have, "release A's images are still there"
    assert all_ids(box, SHA_B) | all_ids(box, SHA_C) <= have, "a kept release lost an image"
    recs = prunes(box, n_log)
    assert [(r["release"], r["status"]) for r in recs] == [(SHA_C, "start"), (SHA_C, "ok")]
    assert "removed 6 of 6 images" in recs[-1]["detail"], recs[-1]
    after = box.log_records()[n_log:]
    assert (after[-3]["step"], after[-3]["status"]) == ("apply", "ok"), "prune before apply/ok"
    assert f"keep {SHA_C[:12]}: 9 images" in proc.stdout, ran(proc)
    assert f"keep {SHA_B[:12]}: 9 images" in proc.stdout, ran(proc)
    assert proc.stdout.count("REMOVED ") == 6, ran(proc)
    assert ACCOUNT not in proc.stdout.split('"step": "prune"', 1)[-1]
    never_forced(box)
    no_account(box)
    assert not (box.var_lib / "apply-in-progress.json").exists()


def test_a_same_release_re_apply_keeps_the_real_previous(at: At) -> None:
    box = at("A,B")
    apply(box, SHA_B)
    assert all_ids(box, SHA_A) <= box.image_ids(), "the re-apply removed the previous release"
    assert prunes(box)[-1]["status"] == "ok"


def test_a_mode_only_re_apply_keeps_the_real_previous() -> None:
    box = Box(deploy_root_base(), store=m4_store(), site_doc=m4_site())
    try:
        publish_m4(box, SHA_A)
        publish_m4(box, SHA_B)
        apply(box, SHA_A)
        apply(box, SHA_B)
        set_live_pods(box, [])
        apply(box, SHA_B, "--serving", "m4-8b")
        rec = json.loads((box.var_lib / "release.json").read_text())
        assert (rec["release"], rec["previous"], rec["serving"]) == (SHA_B, SHA_A, "m4-8b")
        assert all_ids(box, SHA_A) <= box.image_ids(), "the mode switch removed the previous"
        assert prunes(box)[-1]["status"] == "ok", prunes(box)[-1]
    finally:
        box.close()


def test_a_rollback_keeps_both_releases(at: At) -> None:
    box = at("A,B,C")
    n_log = len(box.log_records())
    proc = box.deploy("rollback")
    assert_exit(proc, 0)
    rec = json.loads((box.var_lib / "release.json").read_text())
    assert (rec["release"], rec["previous"]) == (SHA_B, SHA_C), rec
    assert all_ids(box, SHA_B) | all_ids(box, SHA_C) <= box.image_ids()
    assert [r["status"] for r in prunes(box, n_log)] == ["start", "ok"]


def test_a_failed_apply_makes_no_image_call(at: At) -> None:
    box = at("A,B")
    box.publish(SHA_C)
    box.docker_cfg = box.load_docker()  # the fake docker rewrites docker.json
    box.docker_cfg["run_exit"] = {"migrate": 3}
    box.save_docker()
    n_tl, n_log = len(box.timeline()), len(box.log_records())
    apply(box, SHA_C, code=1)
    assert image_calls(box, n_tl) == [], image_calls(box, n_tl)
    assert prunes(box, n_log) == []
    assert all_ids(box, SHA_A) <= box.image_ids()


def test_an_only_apply_and_no_prune_make_no_image_call(at: At) -> None:
    box = at("A,B")
    box.publish(SHA_C)
    n_tl, n_log = len(box.timeline()), len(box.log_records())
    proc = apply(box, SHA_C, "--only", "gateway", "--only", "poolmgr")
    assert "prune: skipped (an --only apply" in proc.stderr, ran(proc)
    proc = apply(box, SHA_B, "--no-prune")
    assert "prune: skipped (--no-prune)" in proc.stderr, ran(proc)
    assert image_calls(box, n_tl) == [], image_calls(box, n_tl)
    assert prunes(box, n_log) == []
    assert all_ids(box, SHA_A) <= box.image_ids()


def test_images_in_use_are_kept(at: At) -> None:
    box = at("A,B")
    a = box.releases[SHA_A]["images"]
    stopped, running = fake_image(a["migrate"])[0], fake_image(a["billing"])[0]
    box.plant_container("loom-m4-acceptance", stopped, running=False)
    box.plant_container("hand-run", running, running=True)
    proc = apply(box, SHA_C)
    have = box.image_ids()
    assert {stopped, running} <= have, "an image a container uses was removed"
    assert not (loom_ids(box, SHA_A) - {stopped, running}) & have
    assert f"in use by stopped container loom-m4-acceptance: {stopped[7:19]}" in proc.stdout
    assert prunes(box)[-1]["status"] == "ok"


def test_other_and_dangling_images_are_left_alone(at: At) -> None:
    box = at("A,B")
    planted = {
        "outside": box.plant_image(["nginx:1.27"]),
        "dangling": box.plant_image([]),
        "mixed": box.plant_image([f"{REGISTRY}/loom/gateway:hand", "mine/gateway:1"]),
        "stale": box.plant_image([f"{REGISTRY}/loom/gateway:stale"]),
    }
    proc = apply(box, SHA_C)
    have = box.image_ids()
    assert {planted["outside"], planted["dangling"], planted["mixed"]} <= have
    assert planted["stale"] not in have, "a stale image in a release repository was kept"
    assert "left alone: 3 images" in proc.stdout, ran(proc)
    assert prunes(box)[-1]["status"] == "ok"


def test_an_unreadable_previous_manifest_removes_nothing(at: At) -> None:
    box = at("A,B")
    (box.state / "s3" / "loom-test-releases" / "releases" / f"{SHA_B}.json").unlink()
    before = box.image_ids()
    proc = apply(box, SHA_C)  # exit 0: the apply succeeded
    rec = prunes(box)[-1]
    assert rec["status"] == "failed", rec
    assert f"manifest of {SHA_B} cannot be read: nothing removed" in rec["detail"], rec
    assert "warning: prune failed:" in proc.stderr, ran(proc)
    assert before <= box.image_ids()
    assert not (box.var_lib / "apply-in-progress.json").exists(), "a prune left a marker"
    assert box.log_records()[-3]["step"] == "apply" and box.log_records()[-3]["status"] == "ok"
    no_account(box)


def test_a_refused_removal_is_a_failed_prune_and_exit_0(at: At) -> None:
    box = at("A,B")
    ref = fake_image(box.releases[SHA_A]["images"]["gateway"])[2]
    assert REGISTRY in ref
    box.docker_cfg = box.load_docker()
    box.docker_cfg["rm_fail"] = [ref]
    box.save_docker()
    proc = apply(box, SHA_C)
    rec = prunes(box)[-1]
    assert rec["status"] == "failed" and "not removed" in rec["detail"], rec
    assert "<ecr>/loom/gateway" in rec["detail"], rec
    assert "FAILED " in proc.stdout, ran(proc)
    assert not (box.var_lib / "apply-in-progress.json").exists()
    never_forced(box)
    no_account(box)
    status = box.deploy("status")
    assert_exit(status, 0)
    assert "last prune: " in status.stdout and " failed: " in status.stdout, ran(status)
    assert ACCOUNT not in status.stdout.split("last prune: ", 1)[1].splitlines()[0]


def test_a_current_image_not_on_the_box_removes_nothing(at: At) -> None:
    """Guard (i) through `loom-deploy`: C's web image never arrives (`pull_skip`), so a
    value of the current manifest matches no local image: `prune`/`failed`, exit 0, no
    `image rm`, no marker, and A's images stay."""
    box = at("A,B")
    box.publish(SHA_C)
    web = fake_image(box.releases[SHA_C]["images"]["web"])[0]
    assert web not in box.image_ids()
    box.docker_cfg = box.load_docker()
    box.docker_cfg["pull_skip"] = ["web"]
    box.save_docker()
    before = box.image_ids()
    n_tl, n_log = len(box.timeline()), len(box.log_records())
    proc = apply(box, SHA_C)  # exit 0: the apply succeeded
    assert web not in box.image_ids(), "the fake pulled the skipped image"
    recs = prunes(box, n_log)
    assert [r["status"] for r in recs] == ["start", "failed"], recs
    detail = recs[-1]["detail"]
    assert "the current release's web image (<ecr>/loom/web@" in detail, detail
    assert "matches no local image" in detail and "nothing removed" in detail, detail
    assert "warning: prune failed:" in proc.stderr, ran(proc)
    assert not [c for c in image_calls(box, n_tl) if c[:2] == ["image", "rm"]]
    assert before <= box.image_ids(), "an image was removed"
    assert loom_ids(box, SHA_A) <= box.image_ids()
    assert not (box.var_lib / "apply-in-progress.json").exists(), "a prune left a marker"
    no_account(box)


def test_a_previous_release_not_on_the_box_is_absent_not_a_failure(at: At) -> None:
    """B's Loom images are gone from the store before C is applied: each prints `keep:
    absent <B12> <key>`, the prune is `ok`, and A's images are still removed."""
    box = at("A,B")
    doc = box.image_state()
    gone = loom_ids(box, SHA_B)
    for iid in gone:
        doc["images"].pop(iid)
    box.save_image_state(doc)
    n_log = len(box.log_records())
    proc = apply(box, SHA_C)
    for key in sorted(LOOM_IMAGES):
        assert f"keep: absent {SHA_B[:12]} {key}" in proc.stdout, ran(proc)
    keep_b = [x for x in proc.stdout.splitlines() if x.startswith(f"keep {SHA_B[:12]}: ")]
    assert len(keep_b) == 1, ran(proc)
    # The three third-party images are shared with C and still on the box.
    assert keep_b[0].startswith(f"keep {SHA_B[:12]}: 3 images, "), keep_b
    assert keep_b[0].endswith(f", {len(LOOM_IMAGES)} absent"), keep_b
    assert f"keep: absent {SHA_C[:12]}" not in proc.stdout, ran(proc)
    recs = prunes(box, n_log)
    assert [r["status"] for r in recs] == ["start", "ok"], recs
    assert "removed 6 of 6 images" in recs[-1]["detail"], recs[-1]
    have = box.image_ids()
    assert not loom_ids(box, SHA_A) & have, "release A's images are still there"
    assert all_ids(box, SHA_C) <= have
    never_forced(box)
    no_account(box)


# ---------------------------------------------------------------- loom-deploy prune


def test_the_command_dry_run_then_prune(at: At) -> None:
    box = at("A,B")
    apply(box, SHA_C, "--no-prune")
    n_log = len(box.log_records())
    n_tl = len(box.timeline())
    dry = box.deploy("prune", "--dry-run")
    assert_exit(dry, 0)
    assert "dry run: nothing removed (6 images would be)" in dry.stdout, ran(dry)
    assert box.log_records()[n_log:] == [], "a dry run logged a record"
    assert not [c for c in image_calls(box, n_tl) if c[:2] == ["image", "rm"]]
    assert loom_ids(box, SHA_A) <= box.image_ids()
    real = box.deploy("prune")
    assert_exit(real, 0)
    assert [(r["release"], r["status"]) for r in prunes(box, n_log)] == [
        (SHA_C, "start"),
        (SHA_C, "ok"),
    ]
    assert not loom_ids(box, SHA_A) & box.image_ids()
    status = box.deploy("status")
    assert_exit(status, 0)
    assert " ok: removed 6 of 6 images" in status.stdout, ran(status)
    never_forced(box)


def test_the_command_keeps_an_only_release(at: At) -> None:
    """After `apply --only gateway --only poolmgr` of D, `services` names D: the prune keeps
    all of D's images (the next full apply of D needs them)."""
    box = at("A,B,C")
    apply(box, SHA_D, "--only", "gateway", "--only", "poolmgr")
    assert_exit(box.deploy("prune"), 0)
    have = box.image_ids()
    assert all_ids(box, SHA_D) | all_ids(box, SHA_C) | all_ids(box, SHA_B) <= have


def test_the_command_is_refused_while_the_marker_exists(at: At) -> None:
    box = at("A,B")
    marker = box.var_lib / "apply-in-progress.json"
    marker.write_text(json.dumps({"release": SHA_C, "only": None, "started_at": "x"}))
    n_log, n_tl = len(box.log_records()), len(box.timeline())
    proc = box.deploy("prune")
    assert_exit(proc, 2)
    assert str(marker) in proc.stderr, ran(proc)
    assert box.log_records()[n_log:] == [] and image_calls(box, n_tl) == []


def test_the_command_is_refused_with_no_release() -> None:
    box = Box(deploy_root_base(), site_doc=site())
    try:
        proc = box.deploy("prune")
        assert_exit(proc, 2)
        assert "no release recorded" in proc.stderr, ran(proc)
        assert box.log_records() == [] and image_calls(box) == []
    finally:
        box.close()


def test_the_command_is_refused_while_m4s_driver_runs(at: At) -> None:
    box = at("A,B")
    box.docker_cfg = box.load_docker()
    box.docker_cfg["containers"] = {
        "loom-m4-acceptance": {"service": "acceptance", "status": "running"}
    }
    box.save_docker()
    n_log, n_tl = len(box.log_records()), len(box.timeline())
    proc = box.deploy("prune", "--dry-run")
    assert_exit(proc, 2)
    assert "loom-m4-acceptance" in proc.stderr, ran(proc)
    assert box.log_records()[n_log:] == [] and image_calls(box, n_tl) == []
