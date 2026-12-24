"""Mode "profile" of A1: where the released proxy's CPU per relayed chunk goes (README.md).

One job, the 70B shape, direct arm, stamps off (the product's own code). In a repetition the
proxy is read by turns: alone (off1), under py-spy (sampler), alone (off2), under perf (perf).
Its CPU per chunk is computed in each window from /proc schedstat and the stub's chunk counts,
so each profiler's own cost shows. A last repetition runs the proxy under cProfile: its call
counts are exact, its times are distorted and are not used.

- py-spy samples the Python stack by wall time, waiting included (`--idle`): py-spy would
  otherwise drop every sample inside `select`. Samples on `select`'s own poll line are waiting
  or the epoll_wait call and are left out; perf gives epoll_wait's CPU.
- perf samples CPU time only, and splits it into system calls and libraries.

    python a1_profile.py DIR     aggregates a downloaded artifact again
"""

from __future__ import annotations

import gzip
import json
import linecache
import os
import re
import subprocess
import sys
import time
import traceback
from collections import Counter
from pathlib import Path
from typing import Any

Json = dict[str, Any]
now = time.monotonic
FRAME = re.compile(r"^(?P<func>.*) \((?P<file>[^()]*?)(?::(?P<line>\d+))?\)$")
PER_REQUEST = "per-request work"
WAIT = "(select's poll line: waiting or epoll_wait)"

# Which part of a fix would remove each item. 1A: an own network backend for httpcore; 1B: a
# raw asyncio engine client; "stays": the item is there with either.
ITEMS = {
    "TLS write: encrypt (SSL_write)": "stays",
    "TLS write: asyncio sslproto's Python": "stays",
    "client socket send()": "stays",
    "engine socket recv()": "stays",
    "asyncio transport read callback": "stays",
    "epoll_ctl: resume/pause_reading per read": "1A, 1B",
    "timeout per read: fail_after, timer": "1A, 1B",
    "anyio stream read path": "1A, 1B",
    "httpcore's network backend (read wrapper)": "1A, 1B",
    "h11 client side: parse the engine's chunks": "1B",
    "httpcore + httpx generator layers": "1B",
    "h11 server side: framing for the client": "stays",
    "proxy's own code (pump)": "stays",
    "StreamWriter write/drain": "stays",
    "asyncio loop (_run_once, Handle._run)": "stays",
    "select() outside the poll line": "stays",
    "logging": "stays",
    PER_REQUEST: "per request",
    "everything else": "?",
}


# ------------------------------------------------------------------------ one sample -> item


def parse(stack: str) -> list[tuple[str, str, int]]:
    out = []
    for frame in stack.split(";"):
        m = FRAME.match(frame)
        if m:
            out.append((m["func"], m["file"], int(m["line"] or 0)))
        else:
            out.append((frame, "", 0))
    return out


def item(frames: list[tuple[str, str, int]], text: Any) -> str:
    """The item a stack (root first) belongs to. `text(file, line)` gives the source line."""
    py = [f for f in frames if f[1].endswith(".py")]
    if not py:
        return "everything else"
    func, file, line = py[-1]
    src = text(file, line)
    if file.endswith("/selectors.py") and func == "select":
        return WAIT if ".poll(" in src else "select() outside the poll line"
    names = {f[0] for f in py}
    files = [f[1] for f in py]

    def has(part: str) -> bool:
        return any(part in f for f in files)

    if has("/logging/__init__.py"):
        return "logging"
    own = [f[0] for f in py if f[1].endswith("loom_podproxy/proxy.py")]
    # A request's own work runs in the connection's task or in `watch`; a chunk's in `pump`,
    # in the engine socket's read callback and in the loop.
    if own and "pump" not in own and "watch" not in own and own != ["serve"]:
        if set(own) - {"main", "serve"}:
            return PER_REQUEST
    if "watch" in own and "pump" not in own:
        return PER_REQUEST
    if has("/asyncio/sslproto.py") and "write" not in names:
        return PER_REQUEST  # handshakes and reads of requests
    if names & {"resume_reading", "pause_reading"}:
        return "epoll_ctl: resume/pause_reading per read"
    if func in ("call_at", "call_later") or (
        file.endswith("/asyncio/events.py")
        and any(
            f[0] in ("__init__", "cancel", "__lt__")
            and i
            and py[i - 1][0] in ("call_at", "call_later", "__exit__", "cancel", "_run_once")
            for i, f in enumerate(py)
        )
        and func != "_run"
    ):
        if func != "__init__" or "call_at" in names:
            return "timeout per read: fail_after, timer"
    if has("/anyio/_core/_tasks.py") and not has("/anyio/abc/"):
        return "timeout per read: fail_after, timer"
    if names & {
        "fail_after",
        "__enter__",
        "__exit__",
        "_timeout",
        "_restart_cancellation_in_parent",
    }:
        k = next((f for f in reversed(py) if f[0] in
                  ("fail_after", "__enter__", "__exit__", "_timeout")), None)  # fmt: skip
        if k and ("/anyio/" in k[1]) and "receive" not in names:
            return "timeout per read: fail_after, timer"
    if file.endswith("/contextlib.py"):
        who = py[-2][1] if len(py) > 1 else ""
        call = text(who, py[-2][2]) if len(py) > 1 else ""
        if "fail_after" in call or "fail_after" in "".join(names):
            return "timeout per read: fail_after, timer"
    if file.endswith("/asyncio/base_events.py") and func == "_run_once":
        if "_scheduled" in src or "timer" in src.lower() or "heap" in src:
            return "timeout per read: fail_after, timer"
        return "asyncio loop (_run_once, Handle._run)"
    if has("/asyncio/sslproto.py"):
        if ".send(" in src and file.endswith("/selector_events.py"):
            return "client socket send()"
        if "_sslobj.write(" in src or (file.endswith("/ssl.py") and func == "write"):
            return "TLS write: encrypt (SSL_write)"
        return "TLS write: asyncio sslproto's Python"
    if file.endswith("/asyncio/selector_events.py"):
        if ".recv(" in src:
            return "engine socket recv()"
        return "asyncio transport read callback"
    if has("/h11/"):
        return (
            "h11 client side: parse the engine's chunks" if has("/httpcore/")
            else "h11 server side: framing for the client"
        )  # fmt: skip
    if has("/anyio/"):
        return "anyio stream read path"
    if (
        "/httpcore/_backends/" in file
        or file.endswith("/httpcore/_exceptions.py")
        or (file.endswith("/contextlib.py") and "read" in names)
    ):
        return "httpcore's network backend (read wrapper)"
    if has("/httpcore/") or has("/httpx/"):
        return "httpcore + httpx generator layers"
    if file.endswith("/asyncio/streams.py"):
        return "StreamWriter write/drain"
    if file.endswith("loom_podproxy/proxy.py"):
        return "proxy's own code (pump)"
    if "/asyncio/" in file:
        return "asyncio loop (_run_once, Handle._run)"
    return "everything else"


def aggregate(raw: str, source: dict[str, str] | None = None) -> Json:
    """py-spy's collapsed stacks -> samples per item, and per leaf line with its source."""
    seen: dict[str, str] = dict(source or {})

    def text(file: str, line: int) -> str:
        key = f"{file}:{line}"
        if key not in seen:
            seen[key] = linecache.getline(file, line).strip()
        return seen[key]

    items: Counter[str] = Counter()
    leaves: Counter[tuple[str, str]] = Counter()
    for ln in raw.splitlines():
        stack, _, count = ln.rpartition(" ")
        if not stack:
            continue
        frames = parse(stack)
        for f, p, n in frames:
            if p.endswith(".py"):
                text(p, n)
        name = item(frames, text)
        items[name] += int(count)
        py = [f for f in frames if f[1].endswith(".py")]
        f = py[-1] if py else frames[-1]
        leaves[name, f"{f[0]} ({'/'.join(f[1].split('/')[-2:])}:{f[2]})  {text(f[1], f[2])}"] += (
            int(count)
        )
    return {
        "samples": sum(items.values()),
        "waiting": items.pop(WAIT, 0),
        "items": dict(items.most_common()),
        "leaves": [[a, b, n] for (a, b), n in leaves.most_common(250)],
        "source": seen,
    }


# ------------------------------------------------------------------------ perf


SYSCALL = re.compile(r"(?:__x64_sys_|__do_sys_|__se_sys_)(\w+)")


def aggregate_perf(script: str) -> Json:
    """`perf script -F ip,sym,dso` -> samples per system call, and per library in user mode."""
    groups: Counter[str] = Counter()
    symbols: Counter[str] = Counter()
    kernel_leaves: Counter[str] = Counter()
    for block in re.split(r"\n\s*\n", script):
        rows = [r.strip() for r in block.splitlines() if r.strip()]
        rows = [r for r in rows if re.match(r"^[0-9a-f]+ ", r)]
        if not rows:
            continue
        call = next((m[1] for r in rows if (m := SYSCALL.search(r))), None)
        leaf = rows[0].split(" ", 1)[1]
        dso = leaf.rsplit("(", 1)[-1].rstrip(")")
        in_kernel = "kernel" in dso or dso.startswith("[") and "vdso" not in dso
        if call:
            groups[f"syscall {call}"] += 1
        elif in_kernel:
            groups["kernel, no syscall found (entry, interrupts, faults)"] += 1
        else:
            groups[f"user {dso.split('/')[-1]}"] += 1
        (kernel_leaves if in_kernel else symbols)[leaf] += 1
    return {
        "samples": sum(groups.values()),
        "groups": dict(groups.most_common()),
        "user_symbols": symbols.most_common(40),
        "kernel_symbols": kernel_leaves.most_common(40),
    }


# ------------------------------------------------------------------------ the job


class Watch:
    """The windows of one repetition, run in a thread beside the load."""

    def __init__(self, job: Any, out: Path, native: bool) -> None:
        self.p = job.plan["profile"]
        self.cpu = str(job.pins["harness"])
        self.spy = os.environ.get("A1_PY_SPY") or str(
            Path(os.environ["RUNNER_TEMP"]) / "py-spy/bin/py-spy"
        )
        self.out, self.native = out, native
        self.edges: dict[str, Json] = {}
        self.errors: list[str] = []
        self.done = False

    def edge(self, name: str, at: str, pid: int) -> None:
        import a1_run

        t = now()
        self.edges.setdefault(name, {})[at] = {"t": t, **(a1_run.sched(pid) or {})}

    def tool(self, name: str, argv: list[str]) -> subprocess.Popen[bytes]:
        log = open(self.out / f"{name}.log", "wb")  # noqa: SIM115
        return subprocess.Popen(
            ["sudo", "taskset", "-c", self.cpu, *argv], stdout=log, stderr=subprocess.STDOUT
        )

    def __call__(self, pid: int, start: float) -> None:
        try:
            for name, (lo, hi) in self.p["schedule_s"].items():
                time.sleep(max(0.0, start + lo - now()))
                proc = None
                if name == "sampler":
                    proc = self.tool("py-spy", [
                        self.spy, "record", "--pid", str(pid), "--rate", str(self.p["sampler_hz"]),
                        "--duration", str(hi - lo - 4), "--format", "raw", "--full-filenames",
                        "--idle", *(["--native"] if self.native else []),
                        "--output", str(self.out / "py-spy.raw.txt"),
                    ])  # fmt: skip
                elif name == "perf":
                    proc = self.tool("perf-record", [
                        "perf", "record", "-e", "cpu-clock", "-F", str(self.p["perf_hz"]), "-g",
                        "-p", str(pid), "-o", str(self.out / "perf.data"),
                        "--", "sleep", str(hi - lo - 3),
                    ])  # fmt: skip
                if proc:  # inside the tool's own window: it needs a moment to start
                    time.sleep(2)
                self.edge(name, "from", pid)
                end = start + hi - (4 if name == "sampler" else 3 if name == "perf" else 0)
                time.sleep(max(0.0, end - now()))
                self.edge(name, "to", pid)
                if proc and proc.wait(60) != 0:
                    self.errors.append(f"{name}: exit {proc.returncode}")
            self.done = True
        except Exception:
            self.errors.append(traceback.format_exc())


def cpu_per_chunk(edge: Json, stub: Json) -> Json:
    import a1_analyze as an

    a, b = edge["from"], edge["to"]
    chunks = an.chunks_between(stub, a["t"], b["t"])
    wall, cpu = b["t"] - a["t"], (b["run_ns"] - a["run_ns"]) / 1e9
    ticks = b["utime"] + b["stime"] - a["utime"] - a["stime"]
    return {
        "seconds": wall, "cpu_s": cpu, "cpu_pct": 100 * cpu / wall, "chunks": chunks,
        "us_per_chunk": 1e6 * cpu / chunks,
        "system_share_ticks": (b["stime"] - a["stime"]) / ticks if ticks else None,
    }  # fmt: skip


def finish(windows: Json, spy: Json, perf: Json) -> Json:
    """COMPUTED figures: shares of the proxy's CPU, and us per chunk = share x the CPU per
    chunk of the unprofiled windows. epoll_wait's share is perf's; py-spy's items share the
    rest in proportion to their samples."""
    off = [windows["off1"], windows["off2"]]
    base = 1e6 * sum(w["cpu_s"] for w in off) / sum(w["chunks"] for w in off)
    wait = perf["groups"].get("syscall epoll_wait", 0) / perf["samples"]
    n = sum(spy["items"].values())
    rows = {"epoll_wait (perf)": {"share": wait, "us": wait * base, "goes_with": "stays"}}
    for name in ITEMS:
        share = (1 - wait) * spy["items"].get(name, 0) / n
        rows[name] = {
            "samples": spy["items"].get(name, 0), "share": share, "us": share * base,
            "goes_with": ITEMS[name],
        }  # fmt: skip
    by: Counter[str] = Counter()
    for r in rows.values():
        by[r["goes_with"]] += r["share"]
    return {
        "unprofiled_us_per_chunk": base,
        "items": rows,
        "by_fix_share": dict(by),
        "by_fix_us": {k: v * base for k, v in by.items()},
        "perf_share": {k: v / perf["samples"] for k, v in perf["groups"].items()},
        "perf_us": {k: base * v / perf["samples"] for k, v in perf["groups"].items()},
    }


def table(name: str, d: Json) -> str:
    out = [f"\n### {name}\n", "| window | seconds | CPU % | us per chunk |", "|---|---|---|---|"]
    for w, x in d["windows"].items():
        out.append(f"| {w} | {x['seconds']:.1f} | {x['cpu_pct']:.2f} | {x['us_per_chunk']:.1f} |")
    f = d["figures"]
    out += [
        f"\npy-spy{' --native' if d['native'] else ''}: {d['spy']['samples']} samples, "
        f"{d['spy']['waiting']} on the poll line; perf: {d['perf']['samples']} samples; "
        f"invalid: {d['invalid']}\n",
        "| item | samples | share of CPU % | us per chunk | goes with |", "|---|---|---|---|---|",
    ]  # fmt: skip
    for k, r in sorted(f["items"].items(), key=lambda kv: -kv[1]["share"]):
        out.append(
            f"| {k} | {r.get('samples', '')} | {100 * r['share']:.1f} | {r['us']:.2f} "
            f"| {r['goes_with']} |"
        )
    out.append(f"\nby fix, us per chunk: { {k: round(v, 1) for k, v in f['by_fix_us'].items()} }")
    out += ["\n| perf group | share % | us per chunk |", "|---|---|---|"]
    for k, v in list(f["perf_share"].items())[:20]:
        out.append(f"| {k} | {100 * v:.1f} | {f['perf_us'][k]:.2f} |")
    return "\n".join(out) + "\n"


def counts(calls: list[list[Any]], chunks: float) -> str:
    """cProfile: exact calls per chunk; its times are distorted."""
    out = [
        "\n### cProfile (exact call counts; its times are inflated by its own cost)\n",
        "| function | calls per chunk | tottime us per chunk, distorted |", "|---|---|---|",
    ]  # fmt: skip
    for file, line, func, n, tot, _ in sorted(calls, key=lambda c: -c[3])[:130]:
        if n / chunks >= 0.05:
            where = f"{'/'.join(file.split('/')[-2:])}:{line} " if line else ""
            out.append(
                f"| {where}{func.replace('|', '')} | {n / chunks:.3f} | {1e6 * tot / chunks:.2f} |"
            )
    return "\n".join(out) + "\n"


def load(path: Path) -> Any:
    return json.loads(gzip.decompress(path.read_bytes()))


def report(out: Path) -> str:
    """Everything again from the files in the artifact."""
    text = ["## A1 profile: the released pod proxy at the 70B shape, direct arm, stamps off\n"]
    summary = json.loads((out / "summary.json").read_text())
    text.append(
        f"CPU: {summary['meta']['cpu_model']}; {json.dumps(summary['meta']['proxy']['versions'])}\n"
    )
    result: Json = {}
    for d in sorted((out / "profile").iterdir()):
        stub = load(out / "raw" / d.name / "stub.json.gz")
        run_ = summary["runs"][d.name]
        info = json.loads((d / "windows.json").read_text())
        source = info.get("source")
        spy = aggregate(gzip.decompress((d / "py-spy.raw.txt.gz").read_bytes()).decode(), source)
        perf = aggregate_perf(gzip.decompress((d / "perf.script.gz").read_bytes()).decode())
        if source is None:  # on the runner: keep the source lines beside the raw stacks
            (d / "windows.json").write_text(json.dumps({**info, "source": spy["source"]}))
        spy.pop("source")
        windows = {k: cpu_per_chunk(v, stub) for k, v in info["edges"].items()}
        one = {
            "windows": windows, "native": info["native"], "invalid": run_["invalid"],
            "spy": spy, "perf": perf, "figures": finish(windows, spy, perf),
        }  # fmt: skip
        result[d.name] = one
        text.append(table(d.name, one))
    calls = out / "raw/70b-burst-r0-cprofile/proxy-cprofile.json"
    if calls.exists():
        chunks = sum(load(calls.parent / "stub.json.gz")["steps"]["chunks"])
        text.append(counts(json.loads(calls.read_text()), chunks))
    (out / "profile.json").write_text(json.dumps(result, indent=1))
    (out / "profile.md").write_text("\n".join(text))
    return "\n".join(text)


def run(job: Any) -> int:
    job.doc["stamps_control"] = []
    bad: list[str] = []
    for shape, mode, rep, native in (
        ("70b", "burst", 0, False), ("70b", "spread", 0, False), ("70b", "burst", 1, True),
    ):  # fmt: skip
        name = f"{shape}-{mode}-r{rep}-{'native' if native else 'plain'}"
        d = job.out / "profile" / name
        d.mkdir(parents=True)
        watch = job.during = Watch(job, d, native)
        job.one(name, shape, mode, "direct", rep, stamps=False)
        if "failed" in job.doc["runs"][name] or not watch.done or watch.errors:
            bad.append(f"{name}: {watch.errors or 'failed'}")
            for log in d.glob("*.log"):
                print(log.name, log.read_text(errors="replace")[-3000:])
        with open(d / "perf.script", "wb") as f, open(d / "perf-script.log", "wb") as err:
            subprocess.run(
                ["sudo", "perf", "script", "-i", str(d / "perf.data"), "-F", "ip,sym,dso"],
                stdout=f, stderr=err, check=False,
            )  # fmt: skip
        subprocess.run(["sudo", "rm", "-f", str(d / "perf.data")], check=False)
        (d / "windows.json").write_text(json.dumps({"edges": watch.edges, "native": native}))
        for f_ in ("perf.script", "py-spy.raw.txt"):
            if (d / f_).exists():
                (d / f"{f_}.gz").write_bytes(gzip.compress((d / f_).read_bytes()))
                subprocess.run(["sudo", "rm", "-f", str(d / f_)], check=False)
    job.during, job.proxy_env = None, {"A1_CPROFILE": "1"}
    job.m = {**job.m, "windows": job.m["cprofile_windows"]}
    job.one("70b-burst-r0-cprofile", "70b", "burst", "direct", 0, stamps=False)
    if "failed" in job.doc["runs"]["70b-burst-r0-cprofile"]:
        bad.append("cprofile failed")
    try:
        text = report(job.out)
    except Exception:
        text = traceback.format_exc()
        bad.append("report failed")
    (job.out / "summary.md").write_text(text)
    print(text)
    if bad:
        print("FAILED:", *bad, sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    print(report(Path(sys.argv[1])))
