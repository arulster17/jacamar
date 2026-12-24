"""A small shared set (`m4_requests.SHARED_TARGETS`) for a requests directory a test wrote by
hand: the pinned traces, window, rate and seeds, a few requests a trace. C0 reads the layout,
not the load."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from loom_devstack import m4_requests as mr


def arrivals(target: mr.SharedTarget) -> list[float]:
    """8 arrivals over the target's trace: 3 in the warmup, 5 measured."""
    w, p = target.warmup_s, target.pass_s
    return [w / 45, 2 * w / 45, 0.998 * w, w, w + p / 10, w + p / 4, w + p / 2, w + 0.999 * p]


def shared_rows(phase: str = "8b") -> list[dict[str, Any]]:
    target = mr.SHARED_TARGETS[phase]
    return [
        {
            "rep": rep,
            "i": i,
            "request_id": f"s{rep}-{i}",
            "arrival_s": at,
            "warmup": at < target.warmup_s,
            "endpoint": "chat",
            "path": "/v1/chat/completions",
            "expected_prompt_tokens": 1,
            "max_tokens": 16,
            "meta": {},
            "body": {
                "model": "m",
                "messages": [{"role": "user", "content": "x"}],
                "max_tokens": 16,
            },
        }
        for rep in target.reps
        for i, at in enumerate(arrivals(target))
    ]


def add_shared_set(
    d: Path,
    phase: str = "8b",
    *,
    rows: list[dict[str, Any]] | None = None,
    edit: Callable[[dict[str, Any]], None] | None = None,
) -> None:
    """Add the phase's shared set to `d`'s `sets.json` and `manifest.json`, every sha256
    right. `rows` replaces its requests and `edit` changes its entry, so that what is
    refused is the change itself and not a stale sha256."""
    target = mr.SHARED_TARGETS[phase]
    data = "".join(json.dumps(r) + "\n" for r in rows or shared_rows(phase)).encode()
    name = mr.shared_file(phase)
    (d / name).write_bytes(data)
    reps = [
        {
            "rep": rep,
            "seed": seed,
            "requests": len(arrivals(target)),
            "measured": 5,
            "path_list_sha256": mr.path_list_sha256(seed, mr.assign_paths(seed, 3, 5)),
        }
        for rep, seed in zip(target.reps, target.seeds, strict=True)
    ]
    info: dict[str, Any] = {
        "file": name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "rate_req_s": target.rate_req_s,
        "duration_s": target.duration_s,
        "warmup_s": target.warmup_s,
        "assignment": mr.ASSIGNMENT,
        "reps": reps,
    }
    if edit is not None:
        edit(info)
    doc = json.loads((d / mr.SETS).read_text())
    doc.setdefault("shared", {})[phase] = info
    sets = json.dumps(doc).encode()
    (d / mr.SETS).write_bytes(sets)
    manifest = json.loads((d / mr.MANIFEST).read_text())
    manifest |= {name: info["sha256"], mr.SETS: hashlib.sha256(sets).hexdigest()}
    (d / mr.MANIFEST).write_text(json.dumps(manifest))
