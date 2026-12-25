"""loom-m4-requests: M4's prepared request sets (docs/phase1-m4-spec.md §2 P13, §5 C10).

    loom-m4-requests build --out DIR [--phase 8b|70b ...] [--repo DIR]
                     [--dataset FILE | --download [--cache-dir DIR]] [--source-commit SHA]
    loom-m4-requests verify [--dir DIR]

C10 sends the Lab's own requests at the Lab's own times through the gateway, so its figures
compare with the Lab rows (§5): the 8B's `bf16` on `chat-sharegpt` at 2.213 req/s
(`reports/8b-config-sweep-v1/leaderboard.csv`) and the 70B's `vllm-tp2-fp8` on `fixed-1k-1k`
at 2 req/s (`reports/70b-h100-v2/leaderboard.csv`). `build` makes them where the network is
(the `images` workflow): the ShareGPT file is 673 MB and the bench's reader `json.load`s it
whole (`loom_bench/workloads/sharegpt.py`), too much for the box, and the tokenizers come
from the Hub. The box only reads the result (`loom-deploy apply` places it under
`/var/lib/loom/acceptance/requests/`).

Each set is the Lab's run exactly, rebuilt with the bench's own code: the experiment spec
expanded with the registry (`expand`; the cell's config hash must equal the leaderboard
row's, or `build` refuses), the experiment's seed and the workload's profile hash as the
Lab ran them (`Target.seed`, `Target.profile_hash`: a changed seed, profile file or
generator refuses, as `bench reproduce` warns on a changed profile hash), the row's load
value, and per repetition the seed the runner
derives (`derive_seed(exp.seed, workload, value, rep)`, the one `bench reproduce` checks,
`loom_bench/runner.py`), the `LoadJob` the runner builds and `prepare_load` (`loom_bench/
loadgen/base.py`): the same Poisson arrival offsets and the same request bodies, the
model's `chat_template_kwargs` merged as the runner merges them. Every repetition's
requests are kept: warmup (arrivals before `warmup_s`) and the measured window; drain sends
nothing new.

Each phase has a second file, for C10's shared windows (`SHARED_TARGETS`): three more traces
of the same workload, profile and rate (the 8B's: 45 s of warmup and 420 s measured; the
70B's: 30 s and 150 s), with the seeds of the repetitions after the Lab's three. They are not
a Lab run and no other window sends them. `assign_paths` says which path (gateway or direct)
each request takes; `shared_sends` turns a trace into the two paths' request lists.

Files (the interface `loom-m4-acceptance` reads, docs/phase1-m4-spec.md §7 "Layout"):

- `<workload>-<phase>.jsonl` (`chat-sharegpt-8b.jsonl`, `fixed-1k-1k-70b.jsonl`), one line
  per request in send order (repetition, then arrival), `{"rep", "i", "request_id",
  "arrival_s", "warmup", "endpoint", "path", "expected_prompt_tokens", "max_tokens",
  "meta", "body"}`, `body` ready to POST to the gateway (`model` the registry id, `stream`
  and `stream_options.include_usage` as the bench's client sets them);
- `<workload>-<phase>-shared.jsonl` (`chat-sharegpt-8b-shared.jsonl`,
  `fixed-1k-1k-70b-shared.jsonl`): the shared windows' traces, the same lines, `rep` 3 to 5;
- `sets.json`: `{"format", "source_commit", "sets": {<phase>: ...}, "shared": {<phase>:
  ...}}`, each set's sha256, size, counts, seeds, window and sources (experiment, seed,
  profile hash, Lab row, tokenizer and dataset revisions); a shared set's entry also names
  its `assignment` and gives each trace's `path_list_sha256` (`shared` is left out when no
  built phase has a shared set);
- `manifest.json`: a flat `{<file name>: <sha256>}` of every other file (the sets and
  `sets.json`), what the driver's C0 checks.

The output is a function of its inputs: no timestamps, sorted keys.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import httpx

from loom_bench.client.openai_stream import API_PATHS, Endpoint, PreparedRequest
from loom_bench.experiment import Cell, derive_seed, expand, load_experiment
from loom_bench.jobs import LoadJob, TokenizerSpec
from loom_bench.loadgen.base import OpenLoopPlan, prepare_load
from loom_bench.provenance import config_hash
from loom_bench.records import LoadMode
from loom_bench.registry import load_registry
from loom_bench.workloads.profiles import ChatDatasetProfile, DatasetDownload, WorkloadProfile
from loom_devstack import m4_lab

FORMAT = "loom-m4-requests/1"
MANIFEST = "manifest.json"  # {file name: sha256}
SETS = "sets.json"  # the sets' provenance (FORMAT)
SHA256 = re.compile(r"^[0-9a-f]{64}$")
FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
REQUESTS_DIR_ENV = "LOOM_M4_REQUESTS_DIR"
DEFAULT_REQUESTS_DIR = "/var/lib/loom/acceptance/requests"
# The base URL the generator uses on the box (§5: in the compose network, past Caddy).
GATEWAY_BASE_URL = "http://gateway:8080/v1"


@dataclass(frozen=True, slots=True)
class Target:
    """One M4 phase's Lab row: which experiment cell and workload C10 repeats."""

    phase: str
    experiment: str  # repository-relative spec
    variant: str  # the cell (and the leaderboard's `config`)
    workload: str
    leaderboard: str  # repository-relative (loom_devstack.m4_lab)
    # As the Lab ran them: the experiment's seed, and `config_hash` of the resolved workload
    # profile, the `workload.profile_hash` the Lab's stored runs recorded (8B at 8a4bdb15,
    # 70B at 7374a4b6; bench/tests/workloads/test_profile_hashes.py pins the same values).
    seed: int
    profile_hash: str


TARGETS = {
    "8b": Target(
        "8b",
        "bench/experiments/qwen3-8b-config-sweep-runpod.yaml",
        "bf16",
        "chat-sharegpt",
        m4_lab.LEADERBOARD_8B,
        seed=0,
        profile_hash="334a484887e52c9dfe1c416f715a192d7b186c8eec10550b867f82fe4fb457b4",
    ),
    "70b": Target(
        "70b",
        "bench/experiments/llama-3.3-70b-h100-tp2-runpod.yaml",
        "vllm-tp2-fp8",
        "fixed-1k-1k",
        m4_lab.LEADERBOARD_70B,
        seed=0,
        profile_hash="75c5407fe717f2ffcdc83872292afe7dc5bacb51b585f4ea0948f62c8a20500f",
    ),
}


@dataclass(frozen=True, slots=True)
class SharedTarget:
    """One phase's traces for C10's shared windows: the workload and cell of
    `TARGETS[phase]`, more repetitions, a longer window. In a shared window the measured
    part is sent twice (two passes of `pass_s`), so a pass is as long as a trace's measured
    part."""

    reps: tuple[int, ...]
    seeds: tuple[int, ...]  # `derive_seed(exp.seed, workload, rate, rep)` for `reps`
    rate_req_s: float
    warmup_s: float
    pass_s: float

    @property
    def duration_s(self) -> float:
        return self.warmup_s + self.pass_s


# Each number: who needs it, why, and where it comes from (the design of C10's shared
# windows, 2026-12-24; the 70B's: M4 spec §9 item 41).
SHARED_TARGETS = {
    "8b": SharedTarget(
        # Rule (b) reads three figures, one per trace, as the Lab's 3 repetitions. 0 to 2 are
        # the Lab's own, which C10's other windows send: these are the next three.
        reps=(3, 4, 5),
        # The bench's own per-repetition seeds for them; `build_set` derives them again and
        # refuses others.
        seeds=(1125582137, 26932932, 883457933),
        # For the engine to be loaded as in the other windows: copied from the Lab row's
        # goodput_load (the 8B set's rate); `build_set` refuses another.
        rate_req_s=2.213363839400643,
        # For the engine to be in the same state as in the other windows: copied from the
        # Lab's window.
        warmup_s=45.0,
        # The owner needs it: it brings rule (b)'s estimated noise to 3.0 to 3.9 ms. From
        # the design study: twice the Lab's 210 s measured window.
        pass_s=420.0,
    ),
    "70b": SharedTarget(
        # As the 8B's: rule (b) reads three figures, and 0 to 2 are the Lab's own.
        reps=(3, 4, 5),
        # The bench's own per-repetition seeds for them; `build_set` derives them again and
        # refuses others.
        seeds=(1435412897, 851590322, 18418030),
        # For the engine to be loaded as in the other windows: copied from the Lab row's
        # goodput_load (the 70B set's rate), for both paths together; `build_set` refuses
        # another.
        rate_req_s=2.0,
        # For the engine to be in the same state as in the other windows: copied from the
        # Lab's window.
        warmup_s=30.0,
        # The owner needs it: it sets rule (b)'s noise (5.6 to 5.9 ms, 7.9 by the engine
        # model: ESTIMATES from the one stored 70B session) against the plan's money. The
        # owner's answer of 2026-12-24, exact in part: "150 s passes, three windows, 10 ms
        # unchanged, cap $43.00", from the design's three lengths (150, 240 and 420 s). It is
        # as long as the Lab's 150 s measured window.
        pass_s=150.0,
    ),
}


class RequestSetError(Exception):
    """A request set cannot be built, or one on disk does not verify."""


def set_file(phase: str) -> str:
    """`<workload>-<phase>.jsonl`: the driver finds a phase's set by its workload's name."""
    return f"{TARGETS[phase].workload}-{phase}.jsonl"


def shared_file(phase: str) -> str:
    """`<workload>-<phase>-shared.jsonl`: the phase's traces for the shared windows."""
    return f"{TARGETS[phase].workload}-{phase}-shared.jsonl"


# ---------------------------------------------------------------------------- the assignment

# The rule that gives each request of a shared window its path. The name is part of what is
# hashed, so another rule needs another name.
ASSIGNMENT = "loom-m4-c10-shared/1"
SendPath = Literal["gateway", "direct"]
Part = Literal["warmup", "pass1", "pass2"]
GATEWAY: SendPath = "gateway"
DIRECT: SendPath = "direct"


def other_path(path: SendPath) -> SendPath:
    return DIRECT if path == GATEWAY else GATEWAY


@dataclass(frozen=True, slots=True)
class Assignment:
    """The path of each request of one trace, in arrival order. In pass 2 every measured
    request takes the other path than in `pass1`."""

    warmup: tuple[SendPath, ...]
    pass1: tuple[SendPath, ...]


def assign_paths(seed: int, warmup: int, measured: int) -> Assignment:
    """`ASSIGNMENT`, for a trace of `seed` with that many warmup and measured requests.

    Warmup and measured requests are numbered apart, each from 0, in arrival order; pair k
    holds requests 2k and 2k + 1. The low bit of the first byte of
    sha256("<ASSIGNMENT>:<seed>:<warmup|measured>:<k>") decides: 0, the first of the pair
    goes by the gateway and the second direct; 1, the other way round. An unpaired last
    request is the first of its pair. So no path gets more than two requests in a row within
    warmup or within a pass. The rule was fixed before any trace's balance was seen and is
    not changed after seeing one."""

    def paths(part: str, n: int) -> tuple[SendPath, ...]:
        out: list[SendPath] = []
        for k in range((n + 1) // 2):
            bit = hashlib.sha256(f"{ASSIGNMENT}:{seed}:{part}:{k}".encode()).digest()[0] & 1
            first = DIRECT if bit else GATEWAY
            out += [first, other_path(first)]
        return tuple(out[:n])

    return Assignment(warmup=paths("warmup", warmup), pass1=paths("measured", measured))


def path_list_sha256(seed: int, a: Assignment) -> str:
    """The sha256 of a trace's path list: a line `<ASSIGNMENT> <seed>`, then one line
    `<warmup|pass1> <number> <path>` per request, in arrival order (pass 2 is pass 1 with the
    paths swapped, so it is not listed)."""
    lines = [f"{ASSIGNMENT} {seed}"]
    lines += [f"warmup {i} {p}" for i, p in enumerate(a.warmup)]
    lines += [f"pass1 {i} {p}" for i, p in enumerate(a.pass1)]
    return hashlib.sha256("".join(f"{x}\n" for x in lines).encode()).hexdigest()


# ---------------------------------------------------------------------------- building


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _line(obj: dict[str, Any]) -> bytes:
    return (
        json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        + "\n"
    ).encode()


def _cell(cells: Sequence[Cell], variant: str, spec: str) -> Cell:
    found = [c for c in cells if c.variant == variant]
    if len(found) != 1:
        raise RequestSetError(f"{spec}: {len(found)} cells of variant {variant!r}, not 1")
    return found[0]


def _extra_body(cell: Cell, profile: WorkloadProfile) -> dict[str, Any]:
    # The runner's own rule (loom_bench/runner.py `_extra_body`), imported where it lives.
    from loom_bench.runner import _extra_body as runner_extra_body

    return runner_extra_body(cell, profile)


def build_set(
    repo: Path,
    target: Target,
    *,
    dataset: Path | None = None,
    dataset_sha256: str | None = None,
    tokenizer: TokenizerSpec | None = None,
    shared: SharedTarget | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """One phase's JSONL and its manifest entry (without the file's own sha256 and size):
    the Lab's repetitions, or with `shared` the shared windows' traces of the same cell,
    workload and rate.

    `dataset`: the ShareGPT file for a `chat_dataset` workload, checked against
    `dataset_sha256` (default: the profile's pinned sha256). `tokenizer`: tests only, in
    place of the cell's (the model's tokenizer at its registry revision)."""
    spec_path = repo / target.experiment
    exp = load_experiment(spec_path)
    registry = load_registry(repo / "config" / "models.yaml")
    # Without its quality gate: `expand` only checks the suite (bench/evals, which the
    # devstack image does not carry), and no cell's config hash depends on it.
    cells = expand(exp.model_copy(update={"quality": None}), registry)
    cell = _cell(cells, target.variant, target.experiment)
    entries = [w for w in exp.workloads if w.name == target.workload]
    if len(entries) != 1:
        raise RequestSetError(f"{target.experiment}: no single workload {target.workload!r}")
    entry = entries[0]
    if exp.seed != target.seed:
        raise RequestSetError(
            f"{target.experiment}: seed {exp.seed}, the Lab ran seed {target.seed}: the "
            "requests would not be the Lab's"
        )
    profile_hash = config_hash(entry.resolve())
    if profile_hash != target.profile_hash:
        raise RequestSetError(
            f"{target.workload} resolves to profile hash {profile_hash[:12]}, the Lab ran "
            f"{target.profile_hash[:12]}: the profile changed since the Lab and its requests "
            "would not be the Lab's"
        )
    load = entry.load
    if load.mode is not LoadMode.OPEN_LOOP or load.duration_s is None:
        raise RequestSetError(f"{target.experiment}: {target.workload} is not an open-loop load")
    row = m4_lab.find_row(repo / target.leaderboard, workload=entry.name, config=target.variant)
    if row.get("config_hash") != cell.config_hash:
        raise RequestSetError(
            f"{target.experiment} expands {target.variant} to config hash "
            f"{cell.config_hash[:12]}, the Lab row in {target.leaderboard} is "
            f"{str(row.get('config_hash'))[:12]}: the spec or the registry no longer describes "
            "the Lab's cell"
        )
    try:
        value = float(row["goodput_load"])
    except (KeyError, ValueError):
        raise RequestSetError(f"{target.leaderboard}: the row has no goodput_load") from None
    rep_numbers: Sequence[int] = range(exp.repetitions)
    duration_s, warmup_s = load.duration_s, load.warmup_s or 0.0
    if shared is not None:
        rep_numbers, duration_s, warmup_s = shared.reps, shared.duration_s, shared.warmup_s
        derived = tuple(derive_seed(exp.seed, entry.name, value, rep) for rep in shared.reps)
        if value != shared.rate_req_s or derived != shared.seeds:
            raise RequestSetError(
                f"{target.workload}: the shared traces' rate and seeds would be {value} and "
                f"{derived}, not the pinned {shared.rate_req_s} and {shared.seeds}"
            )

    profile = entry.resolve()
    dataset_doc: dict[str, Any] | None = None
    if isinstance(profile, ChatDatasetProfile):
        if dataset is None:
            raise RequestSetError(
                f"{target.workload} reads a dataset: give --dataset or --download"
            )
        want = dataset_sha256 or (profile.download.sha256 if profile.download else None)
        if want is None:
            raise RequestSetError(f"{target.workload}: no pinned sha256 for its dataset")
        got = sha256_file(dataset)
        if got != want:
            raise RequestSetError(f"{dataset}: sha256 {got} is not the pinned {want}")
        profile = profile.model_copy(update={"path": str(dataset)})
        dl = profile.download
        dataset_doc = {
            "sha256": got,
            "hf_dataset": dl.hf_dataset if dl else None,
            "revision": dl.revision if dl else None,
            "filename": dl.filename if dl else None,
        }
    tok = tokenizer if tokenizer is not None else cell.tokenizer
    extra = _extra_body(cell, profile)

    lines: list[bytes] = []
    reps: list[dict[str, Any]] = []
    endpoints: set[Endpoint] = set()
    for rep in rep_numbers:
        seed = derive_seed(exp.seed, entry.name, value, rep)
        job = LoadJob(
            run_id=f"m4-{target.phase}-rep{rep}",
            base_url=GATEWAY_BASE_URL,
            engine=cell.launch.engine,
            served_model=cell.spec.id,
            workload=profile.model_dump(mode="json"),
            tokenizer=tok,
            mode=load.mode,
            load_value=value,
            arrival=load.arrival_for(value),
            duration_s=duration_s,
            warmup_s=warmup_s,
            request_timeout_s=load.request_timeout_s,
            drain_timeout_s=load.drain_timeout_s,
            max_inflight=load.max_inflight,
            seed=seed,
            extra_body=extra,
        )
        ctx = prepare_load(job)
        plan = ctx.plan
        if not isinstance(plan, OpenLoopPlan):
            raise RequestSetError("prepare_load did not plan an open loop")
        measured = 0
        for i, (req, offset) in enumerate(zip(ctx.requests, plan.arrivals, strict=True)):
            body = dict(req.payload)
            body["model"] = cell.spec.id
            body["stream"] = True
            body["stream_options"] = {**body.get("stream_options", {}), "include_usage": True}
            in_warmup = bool(offset < warmup_s)
            measured += not in_warmup
            endpoints.add(req.endpoint)
            lines.append(
                _line(
                    {
                        "rep": rep,
                        "i": i,
                        "request_id": req.request_id,
                        "arrival_s": float(offset),
                        "warmup": in_warmup,
                        "endpoint": req.endpoint,
                        "path": "/v1" + API_PATHS[req.endpoint],
                        "expected_prompt_tokens": req.expected_prompt_tokens,
                        "max_tokens": req.max_tokens,
                        "meta": req.meta,
                        "body": body,
                    }
                )
            )
        n = len(plan.arrivals)
        meta: dict[str, Any] = {"rep": rep, "seed": seed, "requests": n, "measured": measured}
        if shared is not None:
            paths = assign_paths(seed, n - measured, measured)
            meta["path_list_sha256"] = path_list_sha256(seed, paths)
        reps.append(meta)
    if len(endpoints) != 1:
        raise RequestSetError(f"{target.workload}: requests to {sorted(endpoints)}, not one")
    endpoint = endpoints.pop()
    info: dict[str, Any] = {
        "phase": target.phase,
        "file": set_file(target.phase) if shared is None else shared_file(target.phase),
        "model": cell.spec.id,
        "endpoint": endpoint,
        "path": "/v1" + API_PATHS[endpoint],
        "workload": entry.name,
        "rate_req_s": value,
        "duration_s": duration_s,
        "warmup_s": warmup_s,
        "drain_timeout_s": load.drain_timeout_s,
        "request_timeout_s": load.request_timeout_s,
        "max_inflight": load.max_inflight,
        "repetitions": len(reps),
        "reps": reps,
        "requests": sum(r["requests"] for r in reps),
        "tokenizer": tok.model_dump(mode="json", exclude={"local_dir"}),
        "dataset": dataset_doc,
        "experiment": {
            "name": exp.name,
            "spec": target.experiment,
            "spec_sha256": sha256_file(spec_path),
            "seed": exp.seed,
            "variant": target.variant,
            "config_hash": cell.config_hash,
            "profile_hash": profile_hash,
        },
        "lab": {
            "leaderboard": target.leaderboard,
            "config": target.variant,
            "goodput_load": row["goodput_load"],
            "reproduce_command": row.get("reproduce_command") or None,
        },
    }
    if shared is not None:
        info["assignment"] = ASSIGNMENT
    return b"".join(lines), info


def build(
    repo: Path,
    out: Path,
    phases: Sequence[str],
    *,
    dataset: Path | None = None,
    dataset_sha256: str | None = None,
    tokenizer: TokenizerSpec | None = None,
    source_commit: str | None = None,
) -> dict[str, Any]:
    """Write each phase's `<workload>-<phase>.jsonl`, its shared traces
    (`<workload>-<phase>-shared.jsonl`, a phase of `SHARED_TARGETS`), `sets.json` and
    `manifest.json` into `out` (absent or empty). Returns the sets document (`sets.json`)."""
    if out.exists() and any(out.iterdir()):
        raise RequestSetError(f"{out} is not empty")
    unknown = [p for p in phases if p not in TARGETS]
    if unknown or not phases:
        raise RequestSetError(f"phases must be some of {sorted(TARGETS)}, not {list(phases)}")
    out.mkdir(parents=True, exist_ok=True)

    def write(phase: str, shared: SharedTarget | None) -> dict[str, Any]:
        data, info = build_set(
            repo,
            TARGETS[phase],
            dataset=dataset,
            dataset_sha256=dataset_sha256,
            tokenizer=tokenizer,
            shared=shared,
        )
        (out / info["file"]).write_bytes(data)
        info["sha256"] = hashlib.sha256(data).hexdigest()
        info["bytes"] = len(data)
        return info

    chosen = list(dict.fromkeys(phases))
    sets = {phase: write(phase, None) for phase in chosen}
    shared_sets = {p: write(p, SHARED_TARGETS[p]) for p in chosen if p in SHARED_TARGETS}
    doc: dict[str, Any] = {"format": FORMAT, "source_commit": source_commit, "sets": sets}
    if shared_sets:
        doc["shared"] = shared_sets
    sets_bytes = _line(doc)
    (out / SETS).write_bytes(sets_bytes)
    files = {info["file"]: info["sha256"] for info in [*sets.values(), *shared_sets.values()]}
    files[SETS] = hashlib.sha256(sets_bytes).hexdigest()
    (out / MANIFEST).write_bytes(_line(files))
    return doc


# ---------------------------------------------------------------------------- reading (the box)


def requests_dir() -> Path:
    """`LOOM_M4_REQUESTS_DIR`, else where `loom-deploy apply` places the sets."""
    return Path(os.environ.get(REQUESTS_DIR_ENV) or DEFAULT_REQUESTS_DIR)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise RequestSetError(f"{path}: {e}") from None


def read_manifest(d: Path) -> dict[str, str]:
    """`manifest.json`: `{<file name>: <sha256>}`, naming `sets.json` and at least one set."""
    doc = _read_json(d / MANIFEST)
    if (
        not isinstance(doc, dict)
        or not all(isinstance(v, str) and SHA256.match(v) for v in doc.values())
        or not all(FILE_NAME.match(k) and k != MANIFEST for k in doc)
    ):
        raise RequestSetError(f"{d / MANIFEST} is not a {{file name: sha256}} map")
    if SETS not in doc or len(doc) < 2:
        raise RequestSetError(f"{d / MANIFEST} names no {SETS} or no set")
    return doc


def _check(d: Path, name: str, want: str) -> None:
    path = d / name
    if not path.is_file():
        raise RequestSetError(f"{path} is missing")
    if sha256_file(path) != want:
        raise RequestSetError(f"{path} does not match the manifest's sha256")


def _read_sets(d: Path) -> tuple[dict[str, str], dict[str, Any]]:
    """`manifest.json` and `sets.json`, the second checked against the first."""
    manifest = read_manifest(d)
    _check(d, SETS, manifest[SETS])
    doc = _read_json(d / SETS)
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise RequestSetError(f"{d / SETS} is not a {FORMAT} document")
    if not isinstance(doc.get("sets"), dict) or not doc["sets"]:
        raise RequestSetError(f"{d / SETS} names no sets")
    if not isinstance(doc.get("shared", {}), dict):
        raise RequestSetError(f"{d / SETS}: its shared sets are not a map")
    return manifest, doc


def _check_entry(
    d: Path, manifest: dict[str, str], info: dict[str, Any], label: str, want_name: str
) -> None:
    """A set's entry in `sets.json` against its file and `manifest.json`."""
    name = str(info.get("file"))
    if name != want_name:
        raise RequestSetError(f"{label} names file {name!r}, not {want_name}")
    if manifest.get(name) != info.get("sha256"):
        raise RequestSetError(f"{d / MANIFEST} and {SETS} disagree on {name}'s sha256")
    _check(d, name, manifest[name])
    if (d / name).stat().st_size != info.get("bytes"):
        raise RequestSetError(f"{d / name} is not the {info.get('bytes')} bytes {SETS} says")


def verify(d: Path, phases: Sequence[str] | None = None) -> dict[str, Any]:
    """The sets document (`sets.json`), after checking each file `manifest.json` names (with
    `phases`: `sets.json` and those phases' sets) against its sha256, and each checked set
    against its entry in `sets.json` (C0: "the request sets match their sha256"). Without
    `phases`, each shared set `sets.json` names is checked as `load_shared_set` checks it; a
    missing one is not refused here but by C0 and by `load_shared_set`."""
    manifest, doc = _read_sets(d)
    if phases is None:
        for name, want in sorted(manifest.items()):
            _check(d, name, want)
    for phase in phases if phases is not None else list(doc["sets"]):
        info = doc["sets"].get(phase)
        if phase not in TARGETS or not isinstance(info, dict):
            raise RequestSetError(f"{d / SETS} has no set for phase {phase!r}")
        _check_entry(d, manifest, info, f"set {phase}", set_file(phase))
    if phases is None:
        for phase in doc.get("shared", {}):
            if phase not in SHARED_TARGETS:
                raise RequestSetError(f"{d / SETS} names a shared set for phase {phase!r}")
            _shared_set(d, manifest, doc, phase)
    return doc


@dataclass(frozen=True, slots=True)
class Repetition:
    rep: int
    seed: int
    arrivals: list[float]  # seconds from the window's start, one per request
    requests: list[PreparedRequest]  # `payload` is the ready-to-send body
    warmup: list[bool]


@dataclass(frozen=True, slots=True)
class RequestSet:
    phase: str
    info: dict[str, Any]  # the manifest's entry: window, rate, model, sources
    reps: list[Repetition]


def _rows(path: Path) -> dict[int, list[dict[str, Any]]]:
    """A set file's lines by repetition, in send order."""
    rows: dict[int, list[dict[str, Any]]] = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            rows.setdefault(int(row["rep"]), []).append(row)
    return rows


def _repetition(meta: dict[str, Any], got: list[dict[str, Any]], label: str) -> Repetition:
    if len(got) != meta["requests"]:
        raise RequestSetError(
            f"{label} rep {meta['rep']}: {len(got)} requests, the manifest says {meta['requests']}"
        )
    return Repetition(
        rep=int(meta["rep"]),
        seed=int(meta["seed"]),
        arrivals=[float(r["arrival_s"]) for r in got],
        requests=[
            PreparedRequest(
                request_id=r["request_id"],
                endpoint=r["endpoint"],
                payload=r["body"],
                expected_prompt_tokens=r["expected_prompt_tokens"],
                max_tokens=r["max_tokens"],
                meta=r["meta"],
            )
            for r in got
        ],
        warmup=[bool(r["warmup"]) for r in got],
    )


def load_set(d: Path, phase: str) -> RequestSet:
    """One phase's set, verified, as `Repetition`s in send order: `arrivals` and `requests`
    go to `loom_bench.loadgen.native.run_open_loop` as they are."""
    info = verify(d, [phase])["sets"][phase]
    rows = _rows(d / info["file"])
    reps = [_repetition(m, rows.get(int(m["rep"]), []), f"set {phase}") for m in info["reps"]]
    return RequestSet(phase=phase, info=info, reps=reps)


# ---------------------------------------------------------------------------- the shared windows


@dataclass(frozen=True, slots=True)
class SharedTrace:
    """One shared window's trace: its requests once, and the path of each."""

    trace: Repetition
    paths: Assignment
    path_list_sha256: str
    pass_s: float


@dataclass(frozen=True, slots=True)
class SharedSet:
    phase: str
    info: dict[str, Any]  # its entry in `sets.json`: window, rate, model, sources
    traces: list[SharedTrace]


@dataclass(frozen=True, slots=True)
class SharedSend:
    """One send of a shared window on one path."""

    part: Part
    index: int  # the request's place in the trace (`Repetition.requests`)
    arrival_s: float  # from the window's start
    request: PreparedRequest  # the same object, so the same `request_id`, in both passes


def shared_sends(t: SharedTrace) -> dict[SendPath, list[SharedSend]]:
    """What each path sends in one shared window, in time order: its warmup requests, its
    pass-1 requests, then in pass 2, `pass_s` later, the ones the other path sent in
    pass 1."""
    warmup = [i for i, w in enumerate(t.trace.warmup) if w]
    measured = [i for i, w in enumerate(t.trace.warmup) if not w]
    swapped = [other_path(p) for p in t.paths.pass1]
    out: dict[SendPath, list[SharedSend]] = {GATEWAY: [], DIRECT: []}

    def add(part: Part, indexes: list[int], paths: Iterable[SendPath], shift_s: float) -> None:
        for i, path in zip(indexes, paths, strict=True):
            at = t.trace.arrivals[i] + shift_s
            out[path].append(SharedSend(part, i, at, t.trace.requests[i]))

    add("warmup", warmup, t.paths.warmup, 0.0)
    add("pass1", measured, t.paths.pass1, 0.0)
    add("pass2", measured, swapped, t.pass_s)
    return out


def load_shared_set(d: Path, phase: str) -> SharedSet | None:
    """The phase's traces for C10's shared windows, checked; None for a phase that has none in
    `SHARED_TARGETS` (both paid phases do). `RequestSetError` when the phase must have them
    and they are missing or wrong."""
    if phase not in SHARED_TARGETS:
        if phase not in TARGETS:
            raise RequestSetError(f"no phase {phase!r}")
        return None
    manifest, doc = _read_sets(d)
    return _shared_set(d, manifest, doc, phase)


def _shared_set(d: Path, manifest: dict[str, str], doc: dict[str, Any], phase: str) -> SharedSet:
    info = doc.get("shared", {}).get(phase)
    if not isinstance(info, dict):
        raise RequestSetError(f"{d / SETS} has no shared set for phase {phase!r}")
    label = f"shared set {phase}"
    _check_entry(d, manifest, info, label, shared_file(phase))
    try:
        return _parse_shared(d, info, phase, label)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise RequestSetError(f"{label}: malformed ({type(e).__name__}: {e})") from None


def _parse_shared(d: Path, info: dict[str, Any], phase: str, label: str) -> SharedSet:
    """The set's window, rate, traces and seeds are `SHARED_TARGETS`'s, every request has
    `max_tokens`, and each trace's path list has the sha256 recorded at the build."""
    want = SHARED_TARGETS[phase]
    window = (info["duration_s"], info["warmup_s"])
    if window != (want.duration_s, want.warmup_s):
        raise RequestSetError(
            f"{label}: window (duration, warmup) {window}, not {(want.duration_s, want.warmup_s)}"
        )
    if info["rate_req_s"] != want.rate_req_s:
        raise RequestSetError(f"{label}: rate {info['rate_req_s']}, not {want.rate_req_s}")
    if info["assignment"] != ASSIGNMENT:
        raise RequestSetError(f"{label}: assignment {info['assignment']!r}, not {ASSIGNMENT}")
    rows = _rows(d / info["file"])
    numbers = [m["rep"] for m in info["reps"]]
    if numbers != list(want.reps) or sorted(rows) != sorted(want.reps):
        raise RequestSetError(
            f"{label}: traces {numbers} in {SETS} and {sorted(rows)} in the file, not "
            f"{list(want.reps)}"
        )
    seeds = [m["seed"] for m in info["reps"]]
    if seeds != list(want.seeds):
        raise RequestSetError(f"{label}: seeds {seeds}, not {list(want.seeds)}")
    traces = []
    for meta in info["reps"]:
        trace = _repetition(meta, rows[meta["rep"]], label)
        where = f"{label} rep {trace.rep}"
        # The window above is what `sets.json` says; this is what the requests do.
        if (
            trace.arrivals != sorted(trace.arrivals)
            or not all(0 <= a < want.duration_s for a in trace.arrivals)
            or trace.warmup != [a < want.warmup_s for a in trace.arrivals]
        ):
            raise RequestSetError(
                f"{where}: its arrivals are not in order within {want.duration_s} s with the "
                f"first {want.warmup_s} s as warmup"
            )
        for i, r in enumerate(trace.requests):
            n = r.max_tokens
            if type(n) is not int or n < 1 or r.payload.get("max_tokens") != n:
                raise RequestSetError(f"{where}: request {i} has no max_tokens")
        paths = assign_paths(trace.seed, sum(trace.warmup), trace.warmup.count(False))
        sha = path_list_sha256(trace.seed, paths)
        if meta["path_list_sha256"] != sha:
            raise RequestSetError(
                f"{where}: path list sha256 {meta['path_list_sha256']}, {ASSIGNMENT} gives {sha}"
            )
        traces.append(SharedTrace(trace, paths, sha, want.pass_s))
    return SharedSet(phase=phase, info=info, traces=traces)


def balance_table(s: SharedSet) -> str:
    """Per trace and path: requests in warmup and in pass 1, their prompt tokens, and the
    longest run of requests on one path. Information only: no check reads it, and the
    assignment is not changed after seeing it."""

    def longest_run(paths: Sequence[SendPath]) -> int:
        return max((len(list(g)) for _, g in itertools.groupby(paths)), default=0)

    out = [
        f"{'seed':>10} {'path':<7} {'warmup':>6} {'pass1':>6} {'warmup_prompt_tok':>17} "
        f"{'pass1_prompt_tok':>16} {'longest_run_warmup':>18} {'longest_run_pass1':>17}"
    ]
    for t in s.traces:
        sends = shared_sends(t)
        for path in (GATEWAY, DIRECT):
            n = {part: 0 for part in ("warmup", "pass1")}
            tokens = dict(n)
            for x in sends[path]:
                if x.part != "pass2":
                    n[x.part] += 1
                    tokens[x.part] += x.request.expected_prompt_tokens or 0
            out.append(
                f"{t.trace.seed:>10} {path:<7} {n['warmup']:>6} {n['pass1']:>6} "
                f"{tokens['warmup']:>17} {tokens['pass1']:>16} "
                f"{longest_run(t.paths.warmup):>18} {longest_run(t.paths.pass1):>17}"
            )
    return "\n".join(out)


# ---------------------------------------------------------------------------- the dataset


def fetch_dataset(
    download: DatasetDownload, cache: Path, *, transport: httpx.BaseTransport | None = None
) -> Path:
    """The pinned dataset file under `cache` (`<revision>/<filename>`), downloaded when it
    is not there with its sha256, and checked: size and sha256 or nothing is kept.
    `transport`: tests only."""
    dest = cache / download.revision / download.filename
    if dest.is_file() and sha256_file(dest) == download.sha256:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    h = hashlib.sha256()
    size = 0
    timeout = httpx.Timeout(60.0, read=300.0)
    try:
        with (
            httpx.Client(transport=transport, follow_redirects=True, timeout=timeout) as http,
            http.stream("GET", download.url) as r,
            part.open("wb") as f,
        ):
            r.raise_for_status()
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
                h.update(chunk)
                size += len(chunk)
    except httpx.HTTPError as e:
        part.unlink(missing_ok=True)
        raise RequestSetError(f"{download.url}: {e}") from None
    if size != download.size_bytes or h.hexdigest() != download.sha256:
        part.unlink(missing_ok=True)
        raise RequestSetError(
            f"{download.url}: {size} bytes, sha256 {h.hexdigest()}; pinned "
            f"{download.size_bytes} bytes, {download.sha256}"
        )
    os.replace(part, dest)
    return dest


def pinned_download(repo: Path, phases: Sequence[str]) -> DatasetDownload | None:
    """The one pinned dataset the phases' workloads read (None: none reads one)."""
    found: dict[str, DatasetDownload] = {}
    for phase in phases:
        target = TARGETS[phase]
        exp = load_experiment(repo / target.experiment)
        for w in exp.workloads:
            if w.name != target.workload:
                continue
            profile = w.resolve()
            if isinstance(profile, ChatDatasetProfile):
                if profile.download is None:
                    raise RequestSetError(f"{w.name}: its dataset has no pinned download")
                found[profile.download.sha256] = profile.download
    if len(found) > 1:
        raise RequestSetError("the phases read more than one dataset")
    return next(iter(found.values()), None)


# ---------------------------------------------------------------------------- the command line


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="loom-m4-requests",
        description="M4's prepared request sets (docs/phase1-m4-spec.md §2 P13).",
    )
    sub = p.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="build the request sets (needs the network)")
    b.add_argument("--out", required=True, type=Path, help="output directory (absent or empty)")
    b.add_argument(
        "--phase",
        action="append",
        choices=sorted(TARGETS),
        help="a phase to build (repeatable; default: all)",
    )
    b.add_argument(
        "--repo",
        type=Path,
        default=m4_lab.REPO_ROOT,
        help="the repository checkout (experiment specs, registry, Lab leaderboards)",
    )
    src = b.add_mutually_exclusive_group()
    src.add_argument("--dataset", type=Path, help="the pinned ShareGPT file, already here")
    src.add_argument("--download", action="store_true", help="download the pinned ShareGPT file")
    b.add_argument(
        "--cache-dir",
        type=Path,
        default=Path(os.environ.get("LOOM_DATA_DIR") or ".cache/loom-m4-requests"),
        help="where --download keeps the dataset (default $LOOM_DATA_DIR)",
    )
    b.add_argument("--source-commit", help="the commit the sets are built from (recorded)")
    v = sub.add_parser("verify", help="check a directory's sets against its manifest")
    v.add_argument("--dir", type=Path, default=None, help=f"default ${REQUESTS_DIR_ENV} or "
                   f"{DEFAULT_REQUESTS_DIR}")  # fmt: skip
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "verify":
            d = args.dir or requests_dir()
            doc = verify(d)
            for phase, info in doc["sets"].items():
                print(f"{phase}: {info['file']} {info['requests']} requests, sha256 ok")
            for phase, info in doc.get("shared", {}).items():
                print(f"{phase} shared: {info['file']} {info['requests']} requests, checked")
            return 0
        phases = args.phase or sorted(TARGETS)
        dataset = args.dataset
        if args.download:
            pin = pinned_download(args.repo, phases)
            if pin is not None:
                dataset = fetch_dataset(pin, args.cache_dir)
        doc = build(args.repo, args.out, phases, dataset=dataset, source_commit=args.source_commit)
        for phase, info in doc["sets"].items():
            print(
                f"{phase}: {info['file']} {info['requests']} requests, {info['bytes']} bytes, "
                f"sha256 {info['sha256']}"
            )
        for phase, info in doc.get("shared", {}).items():
            print(
                f"{phase} shared: {info['file']} {info['requests']} requests, "
                f"{info['bytes']} bytes, sha256 {info['sha256']}"
            )
            built = load_shared_set(args.out, phase)
            if built is not None:
                print(f"{phase} shared, {ASSIGNMENT} (information only):\n{balance_table(built)}")
        return 0
    except (RequestSetError, FileNotFoundError, ValueError) as e:
        print(f"loom-m4-requests: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
