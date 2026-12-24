"""The traces of C10's shared windows (`loom_devstack.m4_requests`): the assignment of each
request to a path, the built file, what `verify`, `load_shared_set` and C0 refuse, and the
rehearsal's stand-in.

The 8B's stand-in set is built once for the module, as `loom-m4-acceptance rehearse --local`
builds it; the 70B's (since 2026-12-24, spec §9 item 41) with the bench's `SimpleTokenizer`, as
its workload needs no dataset. Whether the real ShareGPT file has enough usable
conversations for the 8B's traces is what the `network` test of
test_devstack_m4_plumbing_requests.py reads.
"""

from __future__ import annotations

import dataclasses
import hashlib
import itertools
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from devstack_m4_shared_kit import add_shared_set, shared_rows

from loom_bench.experiment import derive_seed, load_experiment
from loom_bench.jobs import TokenizerSpec
from loom_bench.loadgen.arrivals import poisson
from loom_bench.tokenize import SimpleTokenizer
from loom_bench.workloads import build_requests
from loom_devstack import m4_acceptance as m4
from loom_devstack import m4_lab, m4_local
from loom_devstack import m4_requests as mr

REPO = m4_lab.REPO_ROOT
TARGET = mr.SHARED_TARGETS["8b"]
TARGET_70B = mr.SHARED_TARGETS["70b"]
SIMPLE = TokenizerSpec(kind="simple")
# seed: (warmup requests, measured requests, the path list's sha256). The counts follow from
# the seed, the rate and the window alone, so these are the real set's too.
PINNED = {
    1125582137: (104, 905, "167005211b66ba546882df9846c7f4c7e1ad29bae0c4b3198ea166258958af8f"),
    26932932: (100, 961, "abb816357bf73bc1c653de99b948d25a59a1107ebf53b5cdbe7c1e4de779134a"),
    883457933: (87, 892, "4d34e01884a391c6bcaaeed2c4ccf0a6ab27b8bf3ff83b679fc864469533da64"),
}
PINNED_70B = {
    1435412897: (49, 295, "d7dcb91054bef4f2764fc401c4e48053494f71f298007e4faf25669751138ad4"),
    851590322: (61, 301, "a00d4d4fdcebf6dd87a91e89ee09d6e07311685d90aa4e06eb7bbf365070ff83"),
    18418030: (61, 283, "fdd1962b2850bb2cd1f6814ba5fc7665f331813b731eeb36959c174be46c6a41"),
}
PINS = {"8b": PINNED, "70b": PINNED_70B}


@pytest.fixture(scope="module")
def standin(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, Any]]:
    d = tmp_path_factory.mktemp("standin") / "requests"
    return d, m4_local.ensure_request_set(d, REPO)


@pytest.fixture(scope="module")
def shared(standin: tuple[Path, dict[str, Any]]) -> mr.SharedSet:
    got = mr.load_shared_set(standin[0], "8b")
    assert got is not None
    return got


@pytest.fixture(scope="module")
def built_70b(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("built-70b") / "requests"
    mr.build(REPO, d, ["70b"], tokenizer=SIMPLE)
    return d


@pytest.fixture(scope="module")
def shared_70b(built_70b: Path) -> mr.SharedSet:
    got = mr.load_shared_set(built_70b, "70b")
    assert got is not None
    return got


# ---------------------------------------------------------------------------- the assignment


def by_the_text(seed: int, part: str, i: int) -> str:
    """Request i's path in pass 1 (or warmup), written again from the design's text."""
    text = "loom-m4-c10-shared/1:" + str(seed) + ":" + part + ":" + str(i // 2)
    bit = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:2], 16) % 2
    return ("gateway", "direct")[(bit + i % 2) % 2]


@pytest.mark.parametrize(("phase", "seed"), [(p, s) for p, pins in PINS.items() for s in pins])
def test_the_assignment_is_the_designs_and_its_path_list_is_pinned(phase: str, seed: int) -> None:
    target = mr.SHARED_TARGETS[phase]
    warmup, measured, sha = PINS[phase][seed]
    arrivals = poisson(target.rate_req_s, target.duration_s, np.random.default_rng(seed))
    assert int((arrivals < target.warmup_s).sum()) == warmup
    assert len(arrivals) == warmup + measured
    a = mr.assign_paths(seed, warmup, measured)
    assert list(a.warmup) == [by_the_text(seed, "warmup", i) for i in range(warmup)]
    assert list(a.pass1) == [by_the_text(seed, "measured", i) for i in range(measured)]
    assert mr.path_list_sha256(seed, a) == sha
    assert mr.assign_paths(seed, warmup, measured) == a


@pytest.mark.parametrize("seed", [*TARGET.seeds, *TARGET_70B.seeds, 0, 7])
@pytest.mark.parametrize("n", [0, 1, 2, 905, 961])
def test_no_path_gets_more_than_two_in_a_row(seed: int, n: int) -> None:
    a = mr.assign_paths(seed, n, n)
    for paths in (a.warmup, a.pass1, [mr.other_path(p) for p in a.pass1]):
        assert len(paths) == n
        assert max((len(list(g)) for _, g in itertools.groupby(paths)), default=0) <= 2
        for k in range(n // 2):
            assert {paths[2 * k], paths[2 * k + 1]} == {"gateway", "direct"}


def test_an_unpaired_last_request_is_the_first_of_its_pair() -> None:
    for seed in TARGET.seeds:
        odd, even = mr.assign_paths(seed, 7, 9), mr.assign_paths(seed, 8, 10)
        assert odd.warmup == even.warmup[:7] and odd.pass1 == even.pass1[:9]


def test_the_path_list_hash_reads_every_path_and_the_seed() -> None:
    a = mr.assign_paths(1, 3, 4)
    shas = {mr.path_list_sha256(1, a), mr.path_list_sha256(2, a)}
    for i in range(4):
        pass1 = tuple(mr.other_path(p) if j == i else p for j, p in enumerate(a.pass1))
        shas.add(mr.path_list_sha256(1, mr.Assignment(a.warmup, pass1)))
    for i in range(3):
        warmup = tuple(mr.other_path(p) if j == i else p for j, p in enumerate(a.warmup))
        shas.add(mr.path_list_sha256(1, mr.Assignment(warmup, a.pass1)))
    assert len(shas) == 9


def test_each_measured_request_goes_once_by_each_path(
    shared: mr.SharedSet, shared_70b: mr.SharedSet
) -> None:
    # (a trace, its pass length, where pass 2 begins, where it ends)
    cases = [(t, 420.0, 465.0, 885.0) for t in shared.traces]
    cases += [(t, 150.0, 180.0, 330.0) for t in shared_70b.traces]
    for t, pass_s, split, end in cases:
        sends = mr.shared_sends(t)
        assert set(sends) == {"gateway", "direct"}
        n_warmup = sum(t.trace.warmup)
        measured = list(range(n_warmup, len(t.trace.requests)))
        warmup = [s.index for p in sends.values() for s in p if s.part == "warmup"]
        assert sorted(warmup) == list(range(n_warmup)), "warmup requests are sent once"
        both: dict[str, dict[int, str]] = {"pass1": {}, "pass2": {}}
        for path, got in sends.items():
            assert [s.arrival_s for s in got] == sorted(s.arrival_s for s in got)
            assert sorted(s.index for s in got if s.part != "warmup") == measured
            for s in got:
                assert s.request is t.trace.requests[s.index]
                shift = pass_s if s.part == "pass2" else 0.0
                assert s.arrival_s == t.trace.arrivals[s.index] + shift
                if s.part != "warmup":
                    both[s.part][s.index] = path
        assert [both["pass1"][i] for i in measured] == list(t.paths.pass1)
        assert all(both["pass2"][i] == mr.other_path(both["pass1"][i]) for i in measured)
        in_pass2 = [s.arrival_s for p in sends.values() for s in p if s.part == "pass2"]
        assert min(in_pass2) >= split and max(in_pass2) < end


# ---------------------------------------------------------------------------- the built file


@pytest.mark.parametrize(
    ("phase", "warmup_s", "lab_duration_s", "pass_s"),
    [("8b", 45, 255, 2 * 210), ("70b", 30, 180, 150)],
)
def test_the_pins_are_the_benchs_seeds_at_the_lab_rows_rate_and_warmup(
    phase: str, warmup_s: int, lab_duration_s: int, pass_s: int
) -> None:
    """The seeds from the bench's own `derive_seed`; the rate and the warm-up the Lab's. The
    8B's pass is twice the Lab's measured window, the 70B's as long as it."""
    target, want = mr.TARGETS[phase], mr.SHARED_TARGETS[phase]
    exp = load_experiment(REPO / target.experiment)
    entry = next(w for w in exp.workloads if w.name == target.workload)
    row = m4_lab.find_row(REPO / target.leaderboard, workload=entry.name, config=target.variant)
    assert float(row["goodput_load"]) == want.rate_req_s
    assert (entry.load.warmup_s, entry.load.duration_s) == (warmup_s, lab_duration_s)
    assert (want.warmup_s, want.pass_s, want.duration_s) == (warmup_s, pass_s, warmup_s + pass_s)
    seeds = [derive_seed(exp.seed, entry.name, want.rate_req_s, r) for r in range(6)]
    assert want.reps == (3, 4, 5) and tuple(seeds[3:]) == want.seeds == tuple(PINS[phase])
    assert len(set(seeds)) == 6, "no other window's trace"


def test_the_built_set_is_three_new_traces_of_the_8bs_workload(
    standin: tuple[Path, dict[str, Any]], shared: mr.SharedSet, tmp_path: Path
) -> None:
    d, report = standin
    doc = mr.verify(d)
    info, s8 = doc["shared"]["8b"], doc["sets"]["8b"]
    assert info == shared.info and info["file"] == "chat-sharegpt-8b-shared.jsonl"
    data = (d / info["file"]).read_bytes()
    manifest = json.loads((d / "manifest.json").read_text())
    assert info["sha256"] == manifest[info["file"]] == hashlib.sha256(data).hexdigest()
    assert (info["duration_s"], info["warmup_s"]) == (465, 45)
    assert info["rate_req_s"] == s8["rate_req_s"] == TARGET.rate_req_s
    assert info["assignment"] == "loom-m4-c10-shared/1" and info["repetitions"] == 3
    # Everything but its window, traces and file is the 8B set's.
    own = {"file", "sha256", "bytes", "duration_s", "reps", "requests", "assignment"}
    assert {k: v for k, v in info.items() if k not in own} == {
        k: v for k, v in s8.items() if k not in own
    }
    assert report["standin"] is True and report["shared"] == {
        k: info[k] for k in ("file", "sha256", "requests")
    }
    # The requests and arrivals, rebuilt from the bench's primitives.
    sharegpt = tmp_path / "sg.json"
    sharegpt.write_bytes(m4_local.standin_sharegpt())
    exp = load_experiment(REPO / mr.TARGETS["8b"].experiment)
    entry = next(w for w in exp.workloads if w.name == "chat-sharegpt")
    profile = entry.resolve().model_copy(update={"path": str(sharegpt)})
    for t, meta, seed in zip(shared.traces, info["reps"], PINNED, strict=True):
        warmup, measured, sha = PINNED[seed]
        assert t.trace.seed == meta["seed"] == seed
        assert (meta["requests"], meta["measured"]) == (warmup + measured, measured)
        assert meta["path_list_sha256"] == t.path_list_sha256 == sha
        want = poisson(TARGET.rate_req_s, 465, np.random.default_rng(seed))
        assert t.trace.arrivals == [float(a) for a in want]
        assert t.trace.warmup == [a < 45 for a in t.trace.arrivals]
        reqs = build_requests(profile, SimpleTokenizer(), len(want), rng_seed=seed)
        for r, w in zip(t.trace.requests, reqs, strict=True):
            assert (r.request_id, r.max_tokens) == (w.request_id, w.max_tokens)
            assert r.payload["max_tokens"] == r.max_tokens
            assert r.payload["messages"] == w.payload["messages"]


def test_the_70bs_built_set_is_three_new_traces_of_its_workload(
    built_70b: Path, shared_70b: mr.SharedSet
) -> None:
    doc = mr.verify(built_70b)
    info, own_set = doc["shared"]["70b"], doc["sets"]["70b"]
    assert info == shared_70b.info and info["file"] == "fixed-1k-1k-70b-shared.jsonl"
    data = (built_70b / info["file"]).read_bytes()
    manifest = json.loads((built_70b / "manifest.json").read_text())
    assert info["sha256"] == manifest[info["file"]] == hashlib.sha256(data).hexdigest()
    assert (info["duration_s"], info["warmup_s"], info["drain_timeout_s"]) == (180, 30, 90)
    assert info["rate_req_s"] == own_set["rate_req_s"] == 2.0
    assert info["assignment"] == "loom-m4-c10-shared/1" and info["repetitions"] == 3
    # Its window is as long as the 70B set's, so only the traces and the file differ.
    own = {"file", "sha256", "bytes", "reps", "requests", "assignment"}
    assert {k: v for k, v in info.items() if k not in own} == {
        k: v for k, v in own_set.items() if k not in own
    }
    exp = load_experiment(REPO / mr.TARGETS["70b"].experiment)
    profile = next(w for w in exp.workloads if w.name == "fixed-1k-1k").resolve()
    for t, meta, seed in zip(shared_70b.traces, info["reps"], PINNED_70B, strict=True):
        warmup, measured, sha = PINNED_70B[seed]
        assert t.trace.seed == meta["seed"] == seed and t.pass_s == 150.0
        assert (meta["requests"], meta["measured"]) == (warmup + measured, measured)
        assert meta["path_list_sha256"] == t.path_list_sha256 == sha
        want = poisson(2.0, 180, np.random.default_rng(seed))
        assert t.trace.arrivals == [float(a) for a in want]
        assert t.trace.warmup == [a < 30 for a in t.trace.arrivals]
        reqs = build_requests(profile, SimpleTokenizer(), len(want), rng_seed=seed)
        for r, w in zip(t.trace.requests, reqs, strict=True):
            assert (r.request_id, r.max_tokens, r.endpoint) == (w.request_id, 1024, "completions")
            assert r.payload["max_tokens"] == 1024 and r.payload["prompt"] == w.payload["prompt"]


def test_build_refuses_other_70b_seeds_or_another_rate_than_the_pinned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for k, change in enumerate(({"seeds": (1, 2, 3)}, {"rate_req_s": 2.213363839400643})):
        moved = dataclasses.replace(TARGET_70B, **change)  # type: ignore[arg-type]
        monkeypatch.setitem(mr.SHARED_TARGETS, "70b", moved)
        with pytest.raises(mr.RequestSetError, match="not the pinned"):
            mr.build(REPO, tmp_path / f"out{k}", ["70b"], tokenizer=SIMPLE)


def test_build_refuses_other_seeds_or_another_rate_than_the_pinned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sharegpt = tmp_path / "sg.json"
    sharegpt.write_bytes(m4_local.standin_sharegpt())
    for k, change in enumerate(({"seeds": (1, 2, 3)}, {"rate_req_s": 2.0})):
        moved = dataclasses.replace(TARGET, **change)  # type: ignore[arg-type]
        monkeypatch.setitem(mr.SHARED_TARGETS, "8b", moved)
        with pytest.raises(mr.RequestSetError, match="not the pinned"):
            mr.build(
                REPO,
                tmp_path / f"out{k}",
                ["8b"],
                dataset=sharegpt,
                dataset_sha256=mr.sha256_file(sharegpt),
                tokenizer=SIMPLE,
            )


def test_the_standin_fails_clearly_one_conversation_below_the_need(tmp_path: Path) -> None:
    n = m4_local.STANDIN_CONVERSATIONS
    assert n == max(warmup + measured for warmup, measured, _ in PINNED.values())
    sharegpt = tmp_path / "sg.json"
    sharegpt.write_bytes(m4_local.standin_sharegpt(n - 1))
    with pytest.raises(ValueError, match=f"only {n - 1} usable conversations .* need {n}"):
        mr.build(
            REPO,
            tmp_path / "out",
            ["8b"],
            dataset=sharegpt,
            dataset_sha256=mr.sha256_file(sharegpt),
            tokenizer=SIMPLE,
        )


def test_the_balance_table_is_printed_from_the_set(shared: mr.SharedSet) -> None:
    lines = mr.balance_table(shared).splitlines()
    assert len(lines) == 1 + 3 * 2
    rows = [ln.split() for ln in lines[1:]]
    for (seed, (warmup, measured, _)), g, d in zip(
        PINNED.items(), rows[::2], rows[1::2], strict=True
    ):
        assert (g[0], g[1], d[0], d[1]) == (str(seed), "gateway", str(seed), "direct")
        assert int(g[2]) + int(d[2]) == warmup and int(g[3]) + int(d[3]) == measured
        assert g[6:] == d[6:] == ["2", "2"]


# ---------------------------------------------------------------------------- what is refused


def base(d: Path, phase: str = "8b") -> Path:
    """A directory with a phase's ordinary set and no shared one."""
    d.mkdir()
    data = b"{}\n"
    name = mr.set_file(phase)
    (d / name).write_bytes(data)
    info = {"file": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    doc = json.dumps({"format": mr.FORMAT, "source_commit": None, "sets": {phase: info}}).encode()
    (d / mr.SETS).write_bytes(doc)
    manifest = {name: info["sha256"], mr.SETS: hashlib.sha256(doc).hexdigest()}
    (d / mr.MANIFEST).write_text(json.dumps(manifest))
    return d


def refused(d: Path, match: str) -> None:
    """`verify`, the reader and C0 (the 8B's and the rehearsal's) all refuse."""
    with pytest.raises(mr.RequestSetError, match=match):
        mr.verify(d)
    with pytest.raises(mr.RequestSetError, match=match):
        mr.load_shared_set(d, "8b")
    for phase in ("8b", "rehearse"):
        assert len(m4.check_request_sets(d, phase, None)) == 1


def test_a_valid_shared_set_is_accepted(tmp_path: Path) -> None:
    d = base(tmp_path / "r")
    add_shared_set(d)
    mr.verify(d)
    got = mr.load_shared_set(d, "8b")
    assert got is not None and [t.trace.rep for t in got.traces] == [3, 4, 5]
    assert m4.check_request_sets(d, "8b", None) == []
    assert m4.check_request_sets(d, "rehearse", None) == []


def test_a_valid_70b_shared_set_is_accepted_by_its_c0(tmp_path: Path) -> None:
    d = base(tmp_path / "r", "70b")
    add_shared_set(d, "70b")
    mr.verify(d)
    got = mr.load_shared_set(d, "70b")
    assert got is not None and [t.trace.rep for t in got.traces] == [3, 4, 5]
    assert m4.check_request_sets(d, "70b", None) == []


def drop(field: str) -> Callable[[dict[str, Any]], None]:
    def edit(info: dict[str, Any]) -> None:
        del info[field]

    return edit


def rep_field(field: str, value: Any) -> Callable[[dict[str, Any]], None]:
    def edit(info: dict[str, Any]) -> None:
        info["reps"][1][field] = value

    return edit


@pytest.mark.parametrize(
    ("edit", "match"),
    [
        (lambda i: i.update(duration_s=255.0), "window"),
        (lambda i: i.update(warmup_s=30.0), "window"),
        (lambda i: i.update(rate_req_s=2.0), "rate"),
        (lambda i: i.update(assignment="loom-m4-c10-shared/2"), "assignment"),
        (lambda i: i["reps"].pop(), "traces"),
        (lambda i: i["reps"].append({**i["reps"][0], "rep": 6}), "traces"),
        (rep_field("rep", 3), "traces"),
        (rep_field("seed", 26932933), "seeds"),
        (rep_field("requests", 7), "8 requests, the manifest says 7"),
        (rep_field("path_list_sha256", "0" * 64), "path list sha256"),
        (lambda i: i["reps"][2].pop("path_list_sha256"), "malformed"),
        (drop("rate_req_s"), "malformed"),
        (drop("reps"), "malformed"),
        (lambda i: i.update(file="chat-sharegpt-8b.jsonl"), "names file"),
        (lambda i: i.update(bytes=1), "bytes"),
    ],
)
def test_a_wrong_entry_is_refused(
    tmp_path: Path, edit: Callable[[dict[str, Any]], Any], match: str
) -> None:
    d = base(tmp_path / "r")
    add_shared_set(d, edit=edit)
    refused(d, match)


@pytest.mark.parametrize(
    ("edit", "match"),
    [
        (lambda i: i.update(duration_s=465.0), "window"),  # the 8B's
        (lambda i: i.update(warmup_s=45.0), "window"),
        (lambda i: i.update(rate_req_s=TARGET.rate_req_s), "rate"),
        (lambda i: i.update(assignment="loom-m4-c10-shared/2"), "assignment"),
        (lambda i: i["reps"].pop(), "traces"),
        (rep_field("seed", TARGET.seeds[1]), "seeds"),
        (rep_field("path_list_sha256", "0" * 64), "path list sha256"),
        (lambda i: i.update(file="chat-sharegpt-8b-shared.jsonl"), "names file"),
        (lambda i: i.update(sha256="0" * 64), "sha256"),
    ],
)
def test_the_70bs_c0_refuses_a_wrong_entry(
    tmp_path: Path, edit: Callable[[dict[str, Any]], Any], match: str
) -> None:
    d = base(tmp_path / "r", "70b")
    add_shared_set(d, "70b", edit=edit)
    with pytest.raises(mr.RequestSetError, match=match):
        mr.load_shared_set(d, "70b")
    (why,) = m4.check_request_sets(d, "70b", None)
    assert "(P13)" in why


def rows_with(i: int, **change: Any) -> list[dict[str, Any]]:
    rows = shared_rows()
    rows[i] = {**rows[i], **change}
    return rows


def without_body_max_tokens() -> list[dict[str, Any]]:
    rows = shared_rows()
    del rows[9]["body"]["max_tokens"]
    return rows


@pytest.mark.parametrize(
    ("rows", "match"),
    [
        ([r for r in shared_rows() if r["rep"] != 5], "traces"),
        (shared_rows() + [{**r, "rep": 6} for r in shared_rows()[:8]], "traces"),
        (shared_rows()[:-1], "7 requests, the manifest says 8"),
        (rows_with(9, max_tokens=None), "no max_tokens"),
        (rows_with(9, max_tokens=0), "no max_tokens"),
        (without_body_max_tokens(), "no max_tokens"),
        # The window as the requests have it, whatever `sets.json` says.
        (rows_with(7, arrival_s=465.0), "arrivals"),
        (rows_with(3, warmup=True), "arrivals"),
        (rows_with(0, arrival_s=3.0), "arrivals"),
    ],
)
def test_a_wrong_file_is_refused_though_its_sha256_is_right(
    tmp_path: Path, rows: list[dict[str, Any]], match: str
) -> None:
    d = base(tmp_path / "r")
    add_shared_set(d, rows=rows)
    refused(d, match)


def test_a_changed_byte_and_a_missing_file_are_refused(
    tmp_path: Path, standin: tuple[Path, dict[str, Any]]
) -> None:
    d = tmp_path / "r"
    shutil.copytree(standin[0], d)
    p = d / mr.shared_file("8b")
    data = bytearray(p.read_bytes())
    data[len(data) // 2] ^= 1
    p.write_bytes(bytes(data))
    refused(d, "sha256")
    assert mr.load_set(d, "8b").reps, "the 8B's own set is read as before"
    assert mr.main(["verify", "--dir", str(d)]) == 1
    p.unlink()
    refused(d, "missing")


def test_c0_refuses_a_start_of_either_phase_without_its_shared_set(tmp_path: Path) -> None:
    d = base(tmp_path / "8b")
    mr.verify(d)  # its files are right: that the shared set is there is C0's to ask
    with pytest.raises(mr.RequestSetError, match="no shared set for phase '8b'"):
        mr.load_shared_set(d, "8b")
    for phase in ("8b", "rehearse"):
        assert m4.check_request_sets(d, phase, None) == [
            "no chat-sharegpt-8b-shared.jsonl request set (P13)"
        ]
    d70 = base(tmp_path / "70b", "70b")
    mr.verify(d70)
    with pytest.raises(mr.RequestSetError, match="no shared set for phase '70b'"):
        mr.load_shared_set(d70, "70b")
    assert m4.check_request_sets(d70, "70b", None) == [
        "no fixed-1k-1k-70b-shared.jsonl request set (P13)"
    ]
    with pytest.raises(mr.RequestSetError, match="no phase '13b'"):
        mr.load_shared_set(d70, "13b")


def test_verify_refuses_a_shared_set_for_an_unknown_phase_and_a_malformed_map(
    tmp_path: Path,
) -> None:
    for k, (shared_doc, match) in enumerate(
        (({"13b": {}}, "shared set for phase '13b'"), ([], "not a map"))
    ):
        d = base(tmp_path / str(k), "70b")
        doc = {**json.loads((d / mr.SETS).read_text()), "shared": shared_doc}
        (d / mr.SETS).write_text(json.dumps(doc))
        manifest = json.loads((d / mr.MANIFEST).read_text())
        manifest[mr.SETS] = mr.sha256_file(d / mr.SETS)
        (d / mr.MANIFEST).write_text(json.dumps(manifest))
        with pytest.raises(mr.RequestSetError, match=match):
            mr.verify(d)


def test_the_standin_leaves_an_older_directory_as_it_is_and_says_so(tmp_path: Path) -> None:
    """A directory built before the shared windows: not rebuilt, not added to, and C0
    refuses (`local_prepare` records the error)."""
    d = base(tmp_path / "r")
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    with pytest.raises(mr.RequestSetError, match=r"no shared set .* remove it"):
        m4_local.ensure_request_set(d, REPO)
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before
    assert m4.check_request_sets(d, "rehearse", None) != []
