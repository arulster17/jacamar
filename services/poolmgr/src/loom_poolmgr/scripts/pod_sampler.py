"""The serving pod's 1 s sampler (M4, the user's decision D2 of 2026-12-09: the next 8B
session records on the pod why the engine paused). Two readers decide on it: C10's B
validity (item 28) reads the engine cgroup's `nr_throttled` from its `s` lines, and the
driver's check right after the wake (D) stops a session whose lines hold no such counter.

serve_engine starts it next to the engine, as the engine uid (loomengine), under
`nice -n 19` (and `ionice -c 3` where there is one), in its own session, with
`python3 -I -c <this file>`: the image's own Python, standard library only. Its source
reaches the pod as serve_engine's `SAMPLER_B64` variable (`loom_poolmgr.scripts`).

It writes one JSON object per line to `<out>/podstats.jsonl`:

- a `start` line: the engine pid, the port, the clock tick, the uid and nice value, the
  cgroup files it found, the CPU quota and CPU set (`cpu.max` or v1's quota and period,
  `cpuset.cpus.effective`, the CPUs it may run on); `cgroup_facts` (version 3), how it
  found them (`find_cgroup`: the engine's /proc/<pid>/cgroup mapped through the sampler's
  own mountinfo, a directory taken only when its cgroup.procs lists the engine pid, never
  a bare mount point), the mounts and listing of /sys/fs/cgroup, both cgroup namespace
  links, the kernel release, why a file is missing, and the CPU quota of each visible
  level above the engine's cgroup (`quota_levels`, `quota_nearest_set`), all as the
  engine user sees them, bounded (`CG_FACTS_MAX_BYTES`); when the search itself raised,
  `cgroup_facts` is only `search_err` (the error, cut at `CG_TEXT_MAX`), no cgroup file is
  read and the `s` lines carry `cg_cpu` null; and, for telling hosts apart (part 3
  of the pod fix for the C10 FAIL of 2026-12-10; the diagnosis's fix 8): `gpu_facts`, per
  GPU its `uuid`, `pci.bus_id`, `power.limit`, `enforced.power.limit` and `clocks.max.sm`
  as nvidia-smi names them (one query; when the driver refuses it, one query per field,
  and a field it does not know is null; `gpu_facts_err` says why there are none), `cpu`
  (the host's CPU model and MHz from /proc/cpuinfo: the first model name, how many
  differ, the MHz's lowest, highest and mean over the CPUs listed), and `pod_env`: the
  RunPod variables of `POD_ENV_ALLOW` that serve_engine passed from PID 1's environment
  (the data center, the pod, the host name and the GPU and CPU counts; never a secret).
  The GPU facts wait at most `SMI_PROBE_TIMEOUT_S` for nvidia-smi; facts that come later
  go in the first `s` line after them;
- then a `s` line a second, on the wall clock (`t`, epoch seconds, the pod's clock):
  - `gpu`: every line one long-running `nvidia-smi --query-gpu=... -lms 1000` printed
    since the last `s` line (one process, never a new one a second): per GPU utilisation,
    memory, temperature, power, SM and memory clocks, pstate, and the clock event
    (throttle) reasons bitmask; `smi_age_s` is how old the newest is, so a stalled
    nvidia-smi shows. The first line with GPU data names the fields (`smi_fields`) and
    each GPU's persistence mode (`smi_persistence`);
  - `vllm`: the engine's own `/metrics` (`VLLM_KEEP`: running and waiting requests,
    preemptions, KV cache use, token and step counters, the latency histograms' sums and
    counts), summed over labels; `vllm_t` when that scrape started, `vllm_ms` how long it
    took, `vllm_err` its error, `vllm_wait_ms` how long a scrape still unanswered has
    waited. The scrape runs in its own thread, so an engine whose HTTP side stops
    answering never stops the lines. The first scrape's line names every `vllm:` metric
    the engine exposes (`vllm_names`);
  - `cg_cpu`, `cg_mem`, `psi`: the engine cgroup's `cpu.stat` (`nr_throttled`,
    `throttled_usec`, ...), memory (`memory.current`, `.high`, `.max`, `memory.events`)
    and pressure (cgroup v2; v1's `cpu.stat` and memory files where that is what the pod
    has; `cg_cpu` is null when no checked cpu directory was found, which the readers take
    as not read, never as 0); `host_psi`: `/proc/pressure/{cpu,memory,io}`;
  - `host_cpu` (`/proc/stat`'s `cpu` line: steal and iowait in it), `load`;
  - `procs`: each process of the engine's session (the engine was started with
    `setsid`): `[pid, comm, state, utime+stime ticks, threads, rss kB, major faults]`;
  - `threads`: `[pid, tid, comm, state, utime+stime ticks, ns on CPU, ns waiting to run]`
    (`/proc/<pid>/task/<tid>/stat` and `schedstat`) for each thread of those processes
    that is running or in uninterruptible sleep (R, D), or whose counters moved since the
    last line, or that is new; a thread missing from a line did not move. A busy engine
    thread in a pause (its ticks +1 s a second) points to work on the CPU (a kernel
    compile, a collection); a sleeping one to a wait; a growing wait to CPU starvation;
  - `new_files`: every `WATCH_EVERY_S`, files under the watched directories (the
    engine's home and /tmp: compile caches) written since the last look: their count,
    bytes and the newest `WATCH_LIST` as `[mtime, size, path]`;
  - the sampler's own cost, so a pause can be told apart from it: `self` (its CPU so far,
    its ended children's, and its running nvidia-smi loop's ticks: `self_cost`), `slot`
    (the line's scheduled time, monotonic: `next_slot`), `late_ms` (how late it woke for
    the line: a starved sampler shows here) and `took_ms` (how long the line took to
    gather);
- a `stop` line when the engine is gone (the sampler then exits) or on SIGTERM.

Pausable without a restart, for an on/off comparison of its cost (part 3 of the pod fix):
SIGUSR1 stops all sampling work (its nvidia-smi loop is terminated, not only no longer
read; no scrape, no `/proc` read, no file walk) and writes `{"kind": "pause", "paused":
true, "t": ...}`; SIGUSR2 starts it again (a new nvidia-smi loop) and writes `"paused":
false`. A signal that does not change the state writes nothing. While paused it only
checks, once a `EVERY_S`, that the engine still runs (it exits with a `stop` line when it
does not). The first file walk after a pause names the files written during it. The
signal handlers only set flags: the loop acts on them within `EVERY_S`. serve_engine
writes the sampler's pid to `$LOG_DIR/sampler.pid` (root's); SIGUSR1 kills a process that
has no handler for it, so check `/proc/<pid>/cmdline` before signalling that pid.

Bounded: past `max_bytes` the file becomes `podstats.jsonl.1` (the one before is
dropped) and a new file starts, so the directory never holds more than about 2 x
`max_bytes`. Lines are written whole, one write each, never fsynced. Errors go to
stderr (serve_engine sends it to `sampler.log`), at most one line per kind of error.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, TextIO

# 2: the start line's host facts, the pause and resume lines;
# 3: the cgroup search through mountinfo, its facts in the start line
VERSION = 3
FILE_NAME = "podstats.jsonl"
MAX_BYTES = 32 * 1024 * 1024
EVERY_S = 1.0
SCRAPE_TIMEOUT_S = 5.0
SMI_PROBE_TIMEOUT_S = 30.0
SMI_RESTART_S = 5.0  # the wait before nvidia-smi is tried again, after any failure of it
WATCH_EVERY_S = 5.0
WATCH_LIST = 20
WATCH_MAX_ENTRIES = 50_000  # a walk past this many entries stops and says so
# The field sets tried in order: drivers from 535 on name the reasons
# `clocks_event_reasons`, older ones `clocks_throttle_reasons`; the last set has none.
SMI_BASE = (
    "timestamp",
    "index",
    "utilization.gpu",
    "utilization.memory",
    "memory.used",
    "memory.total",
    "temperature.gpu",
    "power.draw",
    "clocks.sm",
    "clocks.mem",
    "pstate",
)
SMI_FIELD_SETS = (
    (*SMI_BASE, "clocks_event_reasons.active"),
    (*SMI_BASE, "clocks_throttle_reasons.active"),
    SMI_BASE,
)
# The JSON keys of the fields (the reasons column, whatever its name, is `reasons`).
SMI_KEYS = {
    "timestamp": "smi_t",
    "index": "i",
    "utilization.gpu": "util",
    "utilization.memory": "mem_util",
    "memory.used": "mem_mib",
    "memory.total": "mem_total_mib",
    "temperature.gpu": "temp_c",
    "power.draw": "power_w",
    "clocks.sm": "sm_mhz",
    "clocks.mem": "mem_mhz",
    "pstate": "pstate",
    "clocks_event_reasons.active": "reasons",
    "clocks_throttle_reasons.active": "reasons",
}
# The engine's metrics kept (vLLM's names; an older spelling next to the new one). A
# histogram keeps its `_sum` and `_count`. Summed over labels.
VLLM_KEEP = frozenset(
    {
        "vllm:num_requests_running",
        "vllm:num_requests_waiting",
        "vllm:num_requests_swapped",
        "vllm:kv_cache_usage_perc",
        "vllm:gpu_cache_usage_perc",
        "vllm:num_preemptions_total",
        "vllm:num_preemptions",
        "vllm:prompt_tokens_total",
        "vllm:generation_tokens_total",
        "vllm:prefix_cache_queries_total",
        "vllm:prefix_cache_hits_total",
        "vllm:request_success_total",
    }
    | {
        f"vllm:{h}_{part}"
        for h in (
            "time_to_first_token_seconds",
            "inter_token_latency_seconds",
            "time_per_output_token_seconds",
            "e2e_request_latency_seconds",
            "request_queue_time_seconds",
            "request_prefill_time_seconds",
            "request_decode_time_seconds",
            "request_num_preemptions",
            "iteration_tokens_total",
        )
        for part in ("sum", "count")
    }
)
# The GPU facts for the start line (part 3 of the pod fix, the diagnosis's fix 8).
SMI_FACTS = ("uuid", "pci.bus_id", "power.limit", "enforced.power.limit", "clocks.max.sm")
# RunPod's pod variables (docs.runpod.io, "Environment variables") that name the data
# center, the pod and its host, and carry no secret. serve_engine passes these, and only
# these, from PID 1's environment; never RUNPOD_API_KEY, PUBLIC_KEY or the public IP.
POD_ENV_ALLOW = (
    "RUNPOD_DC_ID",
    "RUNPOD_POD_ID",
    "RUNPOD_POD_HOSTNAME",
    "RUNPOD_GPU_COUNT",
    "RUNPOD_CPU_COUNT",
)
_SAMPLE_RE = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(\{[^}]*\})?\s+(\S+)")
_UNAVAILABLE = {"[N/A]", "N/A", "[Not Supported]", "[Unknown Error]", ""}


# ---------------------------------------------------------------------------- parsing


def number(text: str) -> float | int | str | None:
    """An nvidia-smi or kernel value: an int, a float, None when unavailable, else the
    text itself (pstate `P0`, the reasons bitmask `0x0000000000000001`)."""
    s = text.strip()
    if s in _UNAVAILABLE:
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


def parse_smi_line(line: str, fields: Sequence[str]) -> dict[str, Any] | None:
    """One `--format=csv,noheader,nounits` line as {key: value}, or None when it does not
    have one value per field (an error message, a partial line)."""
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != len(fields):
        return None
    out: dict[str, Any] = {}
    for name, raw in zip(fields, parts, strict=True):
        key = SMI_KEYS.get(name, name)
        out[key] = raw if key == "smi_t" else number(raw)
    if not isinstance(out.get("i"), int):
        return None
    return out


def parse_metrics(text: str, keep: Iterable[str] = VLLM_KEEP) -> dict[str, float]:
    """The samples of Prometheus text whose names are in `keep`, summed over labels, keyed
    without the `vllm:` prefix."""
    want = frozenset(keep)
    out: dict[str, float] = {}
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        m = _SAMPLE_RE.match(line)
        if m is None or m.group(1) not in want:
            continue
        try:
            value = float(m.group(3))
        except ValueError:
            continue
        key = m.group(1).removeprefix("vllm:")
        out[key] = out.get(key, 0.0) + value
    return out


def metric_names(text: str) -> list[str]:
    """Every `vllm:` sample name in Prometheus text, sorted."""
    names = set()
    for line in text.splitlines():
        if line.startswith("vllm:"):
            m = _SAMPLE_RE.match(line)
            if m is not None:
                names.add(m.group(1))
    return sorted(names)


def parse_flat(text: str) -> dict[str, int]:
    """`key value` lines (cgroup `cpu.stat`, `memory.events`) as {key: int}."""
    out: dict[str, int] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2:
            try:
                out[parts[0]] = int(parts[1])
            except ValueError:
                continue
    return out


def parse_psi(text: str) -> dict[str, float]:
    """A pressure file (`some avg10=0.12 avg60=... total=123`, then `full ...`) as
    {`some_avg10`, `some_total`, `full_avg10`, `full_total`}."""
    out: dict[str, float] = {}
    for line in text.splitlines():
        kind, _, rest = line.partition(" ")
        for item in rest.split():
            k, _, v = item.partition("=")
            if k in ("avg10", "total"):
                try:
                    out[f"{kind}_{k}"] = float(v)
                except ValueError:
                    continue
    return out


def parse_proc_stat(text: str) -> tuple[str, str, int, int, int, int, int] | None:
    """(comm, state, session, utime+stime ticks, threads, rss pages, major faults) from
    `/proc/<pid>/stat` (comm may hold spaces and parentheses: split after the last `)`)."""
    open_at, close_at = text.find("("), text.rfind(")")
    if open_at < 0 or close_at < open_at:
        return None
    comm = text[open_at + 1 : close_at]
    rest = text[close_at + 2 :].split()
    # rest[0] is field 3 (state); field n is rest[n - 3].
    try:
        state = rest[0]
        session = int(rest[3])
        majflt = int(rest[9])
        ticks = int(rest[11]) + int(rest[12])
        threads = int(rest[17])
        rss = int(rest[21])
    except (IndexError, ValueError):
        return None
    return comm, state, session, ticks, threads, rss, majflt


def parse_schedstat(text: str) -> tuple[int, int] | None:
    """(ns on CPU, ns waiting on a run queue) from `/proc/<pid>/task/<tid>/schedstat`."""
    parts = text.split()
    try:
        return int(parts[0]), int(parts[1])
    except (IndexError, ValueError):
        return None


def cpu_facts(text: str) -> dict[str, Any] | None:
    """The host's CPU model and MHz from `/proc/cpuinfo`: the first `model name`, how many
    distinct ones, and `cpu MHz`'s lowest, highest and mean over the CPUs that list one
    (an arm64 host may list neither: None for each); None when the text has no CPU."""
    models: list[str] = []
    mhz: list[float] = []
    cpus = 0
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key, value = key.strip(), value.strip()
        if key == "processor":
            cpus += 1
        elif key == "model name":
            models.append(value)
        elif key == "cpu MHz":
            try:
                mhz.append(float(value))
            except ValueError:
                continue
    if not cpus and not models:
        return None
    return {
        "model": models[0] if models else None,
        "models": len(set(models)),
        "cpus": cpus,
        "mhz_min": min(mhz) if mhz else None,
        "mhz_max": max(mhz) if mhz else None,
        "mhz_mean": round(sum(mhz) / len(mhz), 1) if mhz else None,
    }


def pod_env(environ: Mapping[str, str]) -> dict[str, str]:
    """The allowed RunPod variables (`POD_ENV_ALLOW`) that are set."""
    return {k: environ[k] for k in POD_ENV_ALLOW if environ.get(k)}


def gpu_facts_rows(
    answers: Mapping[str, str | None], gpus: int | None = None
) -> list[dict[str, Any]] | None:
    """Per GPU {index, field: value} from one nvidia-smi answer per field (`index,<field>`
    lines; None when nvidia-smi refused the field): a field it refused is null. None when
    no answer names a GPU."""
    rows: dict[int, dict[str, Any]] = {}
    for field in SMI_FACTS:
        text = answers.get(field)
        for line in (text or "").splitlines():
            parts = [p.strip() for p in line.split(",", 1)]
            if len(parts) != 2:
                continue
            i = number(parts[0])
            if isinstance(i, int):
                rows.setdefault(i, {"index": i})[field] = number(parts[1])
    if not rows and not gpus:
        return None
    for i in range(gpus or 0):
        rows.setdefault(i, {"index": i})
    return [{"index": i, **{f: rows[i].get(f) for f in SMI_FACTS}} for i in sorted(rows)]


# ---------------------------------------------------------------------------- output


class Output:
    """`podstats.jsonl` in `out`: whole lines, one write each, no fsync; past
    `max_bytes` the file becomes `podstats.jsonl.1` and a new one starts."""

    def __init__(self, out: Path, max_bytes: int = MAX_BYTES) -> None:
        self.path = out / FILE_NAME
        self.max_bytes = max_bytes
        self._f: TextIO | None = None
        self._size = 0

    def _open(self) -> TextIO:
        f = self.path.open("a", encoding="ascii", newline="\n")
        self._size = f.tell()
        return f

    def write(self, obj: dict[str, Any]) -> None:
        line = json.dumps(obj, separators=(",", ":"), default=str) + "\n"
        if self._f is None:
            self._f = self._open()
        if self._size and self._size + len(line) > self.max_bytes:
            self._f.close()
            os.replace(self.path, self.path.with_name(FILE_NAME + ".1"))
            self._f = self._open()
        self._f.write(line)
        self._f.flush()  # one write(2) a line; never fsync
        self._size += len(line)  # json.dumps escapes non-ASCII: characters are bytes

    def close(self) -> None:
        if self._f is not None:
            self._f.close()
            self._f = None


class Complaints:
    """One stderr line per kind of error (the first), so a failing read never floods
    `sampler.log`."""

    def __init__(self, err: TextIO = sys.stderr) -> None:
        self.err = err
        self.seen: set[str] = set()

    def __call__(self, kind: str, e: BaseException | str) -> None:
        if kind in self.seen:
            return
        self.seen.add(kind)
        text = e if isinstance(e, str) else f"{type(e).__name__}: {e}"
        print(f"{time.time():.3f} pod_sampler {kind}: {text}"[:400], file=self.err, flush=True)


# ---------------------------------------------------------------------------- readers


class GpuReader(threading.Thread):
    """One long-running `nvidia-smi --query-gpu=... -lms 1000` (line-buffered by
    `stdbuf -oL` where there is one); the lines since the last `take()`. The field sets
    are tried in order (`SMI_FIELD_SETS`); a failed probe, a loop that cannot start and a
    loop that dies are each tried again after `SMI_RESTART_S`. A hung nvidia-smi holds only
    this thread. First, once, the start line's GPU facts (`facts`, `facts_err`;
    `facts_ready` is set when known).
    `pause()` terminates the running nvidia-smi (the loop or a query) and starts none
    until `resume()`; a probe or the facts cut by a pause are asked again on resume."""

    def __init__(self, complain: Complaints, smi: str = "nvidia-smi") -> None:
        super().__init__(name="gpu", daemon=True)
        self.complain = complain
        self.smi = smi
        self.fields: tuple[str, ...] | None = None
        self.persistence: list[str] | None = None
        self.rows: list[dict[str, Any]] = []
        self.last = 0.0  # time.monotonic() of the newest line
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.running = threading.Event()  # cleared while paused
        self.running.set()
        self.proc_lock = threading.Lock()  # a child starts only while not paused
        self.proc: subprocess.Popen[str] | None = None
        self.child: subprocess.Popen[str] | None = None  # a one-off query's nvidia-smi
        self.facts: list[dict[str, Any]] | None = None
        self.facts_err: str | None = None
        self.facts_ready = threading.Event()

    def _query(self, fields: Sequence[str]) -> subprocess.CompletedProcess[str] | None:
        """One nvidia-smi answer, or None when it could not run, did not answer or was cut
        by a pause (then it says nothing: the question is asked again on resume)."""
        argv = [self.smi, f"--query-gpu={','.join(fields)}", "--format=csv,noheader,nounits"]
        with self.proc_lock:
            if not self.running.is_set() or self.stopping.is_set():
                return None
            try:
                p = subprocess.Popen(
                    argv,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
            except OSError as e:
                self.complain("nvidia-smi", e)
                return None
            self.child = p
        try:
            out, err = p.communicate(timeout=SMI_PROBE_TIMEOUT_S)
        except subprocess.TimeoutExpired as e:
            p.kill()
            p.communicate()
            self.complain("nvidia-smi", e)
            return None
        finally:
            with self.proc_lock:
                self.child = None
        if not self.running.is_set():
            return None
        return subprocess.CompletedProcess(argv, p.returncode, out, err)

    def _probe(self) -> tuple[str, ...] | None:
        for fields in SMI_FIELD_SETS:
            r = self._query(fields)
            if r is None:
                return None
            lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
            if r.returncode == 0 and lines and all(parse_smi_line(ln, fields) for ln in lines):
                return fields
            self.complain(f"nvidia-smi fields {fields[-1]}", (r.stdout + r.stderr).strip()[:200])
        return None

    def _facts(self) -> tuple[list[dict[str, Any]] | None, str | None, bool]:
        """(the GPU facts, why none, whether a pause cut them)."""
        fields = ("index", *SMI_FACTS)
        r = self._query(fields)
        if r is None:
            return None, "nvidia-smi did not answer", not self.running.is_set()
        lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
        if r.returncode == 0 and lines and all(len(ln.split(",")) == len(fields) for ln in lines):
            answers: dict[str, str | None] = {
                f: "\n".join(f"{ln.split(',')[0]},{ln.split(',')[k + 1]}" for ln in lines)
                for k, f in enumerate(SMI_FACTS)
            }
            return gpu_facts_rows(answers), None, False
        # A field this driver does not know fails the whole query: one field at a time.
        answers = {}
        for f in SMI_FACTS:
            one = self._query(("index", f))
            if one is None and not self.running.is_set():
                return None, None, True
            answers[f] = one.stdout if one is not None and one.returncode == 0 else None
        rows = gpu_facts_rows(answers)
        return rows, None if rows is not None else "no field answered", False

    def run(self) -> None:
        while not self.stopping.is_set():
            self.running.wait()
            if self.stopping.is_set():
                return
            if not self.facts_ready.is_set():
                facts, err, cut = self._facts()
                if cut:
                    continue  # paused: asked again on resume
                self.facts, self.facts_err = facts, err
                self.facts_ready.set()
            if self.fields is None:
                fields = self._probe()
                if self.stopping.is_set():
                    return
                if not self.running.is_set():
                    continue  # paused during the probe: probed again on resume
                if fields is None:
                    self.stopping.wait(SMI_RESTART_S)
                    continue  # probed again
                r = self._query(("index", "persistence_mode"))
                if r is not None and r.returncode == 0:
                    self.persistence = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
                self.fields = fields
            fields = self.fields
            argv = [self.smi, f"--query-gpu={','.join(fields)}", "--format=csv,noheader,nounits"]
            argv += ["-lms", str(int(EVERY_S * 1000))]
            stdbuf = "/usr/bin/stdbuf"
            if os.path.exists(stdbuf):
                argv = [stdbuf, "-oL", *argv]
            proc: subprocess.Popen[str] | None = None
            with self.proc_lock:
                if not self.running.is_set() or self.stopping.is_set():
                    continue
                try:
                    proc = subprocess.Popen(
                        argv,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        text=True,
                    )
                except OSError as e:
                    self.complain("nvidia-smi loop", e)
                else:
                    self.proc = proc
            if proc is None:
                self.stopping.wait(SMI_RESTART_S)
                continue  # started again
            assert proc.stdout is not None
            for line in proc.stdout:
                row = parse_smi_line(line, fields)
                if row is None:
                    continue
                with self.lock:
                    self.rows.append(row)
                    del self.rows[:-64]  # never more than a few seconds' worth
                    self.last = time.monotonic()
            try:
                proc.wait(timeout=SMI_RESTART_S)
            except subprocess.TimeoutExpired:
                proc.kill()  # closed its output but did not exit
                proc.wait()
            if self.stopping.is_set():
                return
            if not self.running.is_set():
                continue  # terminated by a pause: started again on resume
            if self.stopping.wait(SMI_RESTART_S):
                return
            self.complain("nvidia-smi loop ended", f"exit {proc.returncode}")

    def take(self) -> tuple[list[dict[str, Any]], float | None]:
        """The lines since the last call, and how old the newest line is."""
        with self.lock:
            rows, self.rows = self.rows, []
            age = round(time.monotonic() - self.last, 3) if self.last else None
        return rows, age

    def _terminate(self) -> None:
        for p in (self.proc, self.child):
            if p is not None and p.poll() is None:
                p.terminate()

    def pause(self) -> None:
        """Stop sampling: terminate the running nvidia-smi and start none until resumed."""
        with self.proc_lock:
            self.running.clear()
            self._terminate()
        with self.lock:
            self.rows = []

    def resume(self) -> None:
        self.running.set()

    def stop(self) -> None:
        with self.proc_lock:
            self.stopping.set()
            self.running.set()  # wakes a paused loop, which then returns
            self._terminate()


class MetricsReader(threading.Thread):
    """`GET http://127.0.0.1:<port>/metrics` once a second (the next starts a second after
    the last one started, or when it ends if it took longer); the latest values, when
    that scrape started, how long it took, and its error. Paused (`pause()`), it scrapes
    nothing and its values are cleared, so a line after the pause never repeats a reading
    from before it."""

    def __init__(self, port: int, complain: Complaints) -> None:
        super().__init__(name="metrics", daemon=True)
        self.url = f"http://127.0.0.1:{port}/metrics"
        self.complain = complain
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.running = threading.Event()  # cleared while paused
        self.running.set()
        self.latest: dict[str, Any] = {"vllm": None, "vllm_t": None, "vllm_ms": None}
        self.in_flight_since: float | None = None
        self.names: list[str] | None = None  # every vllm: name, from the first scrape

    def run(self) -> None:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while not self.stopping.is_set():
            self.running.wait()
            if self.stopping.is_set():
                return
            started, mono = time.time(), time.monotonic()
            with self.lock:
                self.in_flight_since = started
            values: dict[str, float] | None = None
            names: list[str] | None = None
            err = None
            try:
                with opener.open(self.url, timeout=SCRAPE_TIMEOUT_S) as r:
                    text = r.read().decode("utf-8", "replace")
                values = parse_metrics(text)
                if self.names is None:
                    names = metric_names(text)
            except Exception as e:  # recorded per line; the engine may not be up yet
                err = f"{type(e).__name__}: {e}"[:200]
            took = time.monotonic() - mono
            with self.lock:
                self.in_flight_since = None
                if not self.running.is_set():
                    continue  # paused while it ran: not kept
                self.latest = {
                    "vllm": values,
                    "vllm_t": round(started, 3),
                    "vllm_ms": round(took * 1000, 1),
                }
                if err is not None:
                    self.latest["vllm_err"] = err
                if names:
                    self.names = names
            self.stopping.wait(max(0.0, EVERY_S - took))

    def pause(self) -> None:
        with self.lock:
            self.running.clear()
            self.latest = {"vllm": None, "vllm_t": None, "vllm_ms": None}

    def resume(self) -> None:
        self.running.set()

    def stop(self) -> None:
        self.stopping.set()
        self.running.set()

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            out = dict(self.latest)
            if self.in_flight_since is not None:
                # A scrape still waiting: how long so far (a stalled HTTP side shows here).
                out["vllm_wait_ms"] = round((time.time() - self.in_flight_since) * 1000, 1)
        return out


class FileWatch(threading.Thread):
    """Every `WATCH_EVERY_S`, the files under `dirs` written since the last walk (the
    first walk only sets the mark): count, bytes, the newest `WATCH_LIST`. Paused, it walks
    nothing; its mark stays, so the first walk after names what was written meanwhile."""

    def __init__(self, dirs: Sequence[str], complain: Complaints) -> None:
        super().__init__(name="watch", daemon=True)
        self.dirs = [d for d in dirs if d]
        self.complain = complain
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.running = threading.Event()  # cleared while paused
        self.running.set()
        self.pending: dict[str, Any] | None = None

    def walk(self, since: float) -> dict[str, Any]:
        found: list[tuple[float, int, str]] = []
        entries = 0
        truncated = False
        stack = list(self.dirs)
        while stack and not truncated:
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        entries += 1
                        if entries > WATCH_MAX_ENTRIES:
                            truncated = True
                            break
                        try:
                            if e.is_dir(follow_symlinks=False):
                                stack.append(e.path)
                            elif e.is_file(follow_symlinks=False):
                                st = e.stat(follow_symlinks=False)
                                if st.st_mtime > since:
                                    found.append((st.st_mtime, st.st_size, e.path))
                        except OSError:
                            continue
            except OSError:
                continue
        found.sort(reverse=True)
        return {
            "n": len(found),
            "bytes": sum(f[1] for f in found),
            "newest": [[round(m, 3), s, p] for m, s, p in found[:WATCH_LIST]],
            "entries": entries,
            "truncated": truncated,
        }

    def run(self) -> None:
        mark = time.time()
        while True:
            self.running.wait()
            if self.stopping.wait(WATCH_EVERY_S):
                return
            if not self.running.is_set():
                continue
            now = time.time()
            try:
                got = self.walk(mark)
            except Exception as e:  # never stops the sampler
                self.complain("watch", e)
                continue
            mark = now
            if got["n"] or got["truncated"]:
                got["since"] = round(mark, 3)
                with self.lock:
                    self.pending = got

    def take(self) -> dict[str, Any] | None:
        with self.lock:
            out, self.pending = self.pending, None
        return out

    def pause(self) -> None:
        self.running.clear()

    def resume(self) -> None:
        self.running.set()

    def stop(self) -> None:
        self.stopping.set()
        self.running.set()


def read(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


CG_FILES = {
    "cpu.stat": ("cpu.stat",),
    "memory": ("memory.current", "memory.usage_in_bytes"),
    "memory_high": ("memory.high",),
    "memory_max": ("memory.max", "memory.limit_in_bytes"),
    "memory_failcnt": ("memory.failcnt",),
    "memory.events": ("memory.events",),
    "cpu.pressure": ("cpu.pressure",),
    "memory.pressure": ("memory.pressure",),
    "io.pressure": ("io.pressure",),
    # Read once, for the start line.
    "cpu.max": ("cpu.max",),
    "cfs_quota": ("cpu.cfs_quota_us",),
    "cfs_period": ("cpu.cfs_period_us",),
    "cpuset": ("cpuset.cpus.effective", "cpuset.effective_cpus", "cpuset.cpus"),
}
ONCE = ("cpu.max", "cfs_quota", "cfs_period", "cpuset")
# The domain (the directory) each CG_FILES key is read from.
CG_DOMAIN = {
    **dict.fromkeys(("cpu.stat", "cpu.max", "cfs_quota", "cfs_period"), "cpu"),
    **dict.fromkeys(
        ("memory", "memory_high", "memory_max", "memory_failcnt", "memory.events"), "memory"
    ),
    "cpuset": "cpuset",
    **dict.fromkeys(("cpu.pressure", "memory.pressure", "io.pressure"), "pressure"),
}
# Bounds of the cgroup search and of `cgroup_facts`. Each is a bound of this build, chosen
# here, not a rule number: no gate reads it, and changing one changes no pass rule. Who
# needs them: the start line is one bounded JSON line that the driver's check after the
# wake copies over pod-ssh (which cuts stdout at m4_pod_checks.STDOUT_MAX, 512,000
# characters), that the probe reads in 256 KiB tails, that the pod-log fetch copies and that
# people read; with CG_FACTS_MAX_BYTES the start line stays under about 120 kB. Past a
# record bound the facts say so (`*_total`, `*_cut`, `texts_cut`, `facts_cut`). Past a
# search bound (CG_HIERARCHIES_MAX, CG_CANDIDATES_MAX, CG_QUOTA_LEVELS_MAX) what is not
# searched is not read: never a directory taken without its membership check.
#
# The /proc/<pid>/cgroup text recorded (the search reads it whole, up to CG_READ_MAX_BYTES).
# A v1 host has about 12-14 lines, each a path of at most about 200 characters for the usual
# container layouts (Docker /docker/<64 hex>, Kubernetes' four-level kubepods paths), so
# about 3 kB at most: 4096 holds it, and a longer text is cut and marked proc_cgroup_cut.
PROC_CGROUP_MAX_CHARS = 4096
# Mountinfo lines recorded (cgroup mounts, those under /sys/fs/cgroup and their ancestors;
# mounts_total keeps the count). A v1 host shows about 15-20 such lines (one a hierarchy,
# the tmpfs, /sys); 48 leaves room for a host that mounts some twice. Record only.
CG_MOUNTS_MAX = 48
# Names in /sys/fs/cgroup recorded (entries_total keeps the count). A v1 tmpfs there lists
# about 15-20 names; a v2 cgroup directory lists several dozen interface files, so the list
# may be cut there, at no cost: the listing never chooses a directory. Record only.
CG_LIST_MAX = 64
# /proc/<pid>/cgroup lines searched and recorded: a SEARCH bound. Only lines that serve a
# domain count (cpu, memory or cpuset on v1, or the one v2 line); a v1 controller sits on one
# hierarchy only, so a real kernel gives at most 4 such lines, and 16 never cuts one.
CG_HIERARCHIES_MAX = 16
# Directories checked for one line: a SEARCH bound (a further visible mount of the same
# hierarchy whose root prefixes the path is never checked, so it is not read). A controller's
# hierarchy is mounted once, or twice where a host also bind-mounts it; 4 covers both.
CG_CANDIDATES_MAX = 4
# Levels of the quota walk (the engine's own cgroup is level 0): a SEARCH bound, for
# information only (the start line's cpu_quota reads level 0 alone). Container cgroups sit
# 1-2 levels below a mount's root on Docker (/docker/<id>, /system.slice/docker-<id>.scope)
# and 3-4 on Kubernetes (/kubepods/<qos>/pod<uid>/<id>); past 8 the walk stops, and its last
# recorded level then is not the mount point.
CG_QUOTA_LEVELS_MAX = 8
# Characters of each recorded string (the paths the search opens are never cut): above the
# about 200 characters of the longest usual container path, so a usual path is kept whole.
CG_TEXT_MAX = 256
# The facts' JSON with ASCII escapes, in bytes: the real record bound. A usual host's facts
# are well under it; on an odd host bound_facts drops in its named order. 64 KiB keeps the
# start line (with the GPU and CPU facts) under about 120 kB, inside both readers' cuts above.
CG_FACTS_MAX_BYTES = 65536
# One read of mountinfo, cgroup.procs (v1: tasks) or a quota file. A container's are a few
# kB; a busy host's mountinfo or a root cgroup's pid list can reach a few MB. A read past it
# is named "cut at the read bound" and never used (a cut pid list is never taken as "yes").
CG_READ_MAX_BYTES = 4 * 1024 * 1024
SYS_FS_CGROUP = "/sys/fs/cgroup"


class ReadCut(OSError):
    """A bounded read that stopped at its bound."""


def read_bounded(path: str, limit: int = CG_READ_MAX_BYTES) -> str:
    """The text of `path` (errors replaced); OSError as raised, ReadCut past `limit` bytes."""
    with open(path, "rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ReadCut("cut at the read bound")
    return data.decode("utf-8", "replace")


def err_name(e: BaseException) -> str:
    return "cut at the read bound" if isinstance(e, ReadCut) else type(e).__name__


def ascii_int(text: str) -> int | None:
    """`text` as an int when it is ASCII digits only, else None (`str.isdigit` alone also
    accepts digits such as U+00B2 that `int` refuses)."""
    return int(text) if text.isascii() and text.isdigit() else None


def readlink(path: str) -> str:
    """`os.readlink` (a helper, so the tests never read the runner's own links)."""
    return os.readlink(path)


def kernel_release() -> str:
    """`os.uname().release` (a helper, for the same reason)."""
    return os.uname().release


def under(path: str, top: str) -> bool:
    """Whether `path` is `top` or below it, component by component."""
    return top == "/" or path == top or path.startswith(top + "/")


def ancestry(path: str) -> list[str]:
    """`path` and each of its ancestors up to `/`."""
    out = [path]
    while "/" in path and path != "/":
        path = path.rsplit("/", 1)[0] or "/"
        out.append(path)
    return out


def parse_mountinfo(text: str) -> tuple[list[dict[str, Any]], int]:
    """`/proc/self/mountinfo` (`id parent maj:min root mount_point opts [optional...] -
    fstype source super`, octal escapes undone) as a dict a line in file order, and how
    many lines did not parse. `visible` is False for a mount a later line hides (the same
    mount point, or one on an ancestor of it)."""
    mounts: list[dict[str, Any]] = []
    bad = 0

    def unescape(s: str) -> str:
        return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), s)

    for line in text.splitlines():
        f = line.split()
        if not f:
            continue
        try:
            sep = f.index("-", 6)
            mounts.append(
                {
                    "id": int(f[0]),
                    "parent": int(f[1]),
                    "dev": f[2],
                    "root": unescape(f[3]),
                    "mount_point": unescape(f[4]),
                    "fstype": f[sep + 1],
                    "source": unescape(f[sep + 2]),
                    "super": f[sep + 3],
                }
            )
        except (ValueError, IndexError):
            bad += 1
    later: set[str] = set()
    for m in reversed(mounts):
        m["visible"] = not any(a in later for a in ancestry(m["mount_point"]))
        later.add(m["mount_point"])
    return mounts, bad


def cgroup_map(proc_cgroup: str, mounts: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The `/proc/<pid>/cgroup` lines that serve a domain (v2: cpu, memory, cpuset and
    pressure; v1: those of cpu, memory and cpuset its controllers name; never cpuacct
    alone), at most CG_HIERARCHIES_MAX, each with the directories the path rule maps it
    to: `cands` [(mount, dir)] for each visible mount of its hierarchy (v2: cgroup2; v1:
    cgroup whose options hold every controller of the line) whose root R is the path P or
    a component-wise prefix of it, dir = mount point + (P - R), longest R first, at most
    CG_CANDIDATES_MAX; `refused` why there are none. Pure: nothing is read."""
    out: list[dict[str, Any]] = []
    for line in proc_cgroup.splitlines():
        parts = line.split(":", 2)
        if len(parts) != 3:
            continue
        controllers, path = parts[1], parts[2]
        cs = set(controllers.split(",")) if controllers else set()
        domains: list[str] = [d for d in ("cpu", "memory", "cpuset") if d in cs]
        if not cs:
            domains = ["cpu", "memory", "cpuset", "pressure"]
        if not domains:
            continue
        if len(out) == CG_HIERARCHIES_MAX:
            break
        h: dict[str, Any] = {"line": line, "domains": domains, "v2": not cs, "cands": []}
        out.append(h)
        if not path.startswith("/") or {".", ".."} & set(path.split("/")):
            h["refused"] = "the engine's path is outside this reader's cgroup namespace root"
            continue
        if cs:
            mine = [
                m
                for m in mounts
                if m["visible"] and m["fstype"] == "cgroup" and cs <= set(m["super"].split(","))
            ]
        else:
            mine = [m for m in mounts if m["visible"] and m["fstype"] == "cgroup2"]
        for m in sorted(mine, key=lambda m: -len(m["root"])):  # stable: then file order
            r, mp = m["root"], m["mount_point"]
            if not r.startswith("/") or ".." in r.split("/") or not under(path, r):
                continue
            d = mp if path == r else mp.rstrip("/") + (path if r == "/" else path[len(r) :])
            h["cands"].append((m, d))
            if len(h["cands"]) == CG_CANDIDATES_MAX:
                break
        h["refused"] = None
        if not mine:
            h["refused"] = f"no visible {'cgroup ' + controllers if cs else 'cgroup2'} mount"
        elif not h["cands"]:
            h["refused"] = "the engine's path is not under any visible mount's root"
    return out


def member(d: str, pid: int, v2: bool) -> str:
    """Whether directory `d` is the cgroup of `pid`: "yes" when its `cgroup.procs` (v1:
    `tasks` when there is no `cgroup.procs`) lists the pid, "no" when it was read and does
    not, else the error's name (the check could not be made)."""
    try:
        text = read_bounded(f"{d}/cgroup.procs")
    except FileNotFoundError as e:
        if v2:
            return err_name(e)
        try:
            text = read_bounded(f"{d}/tasks")
        except OSError as e2:
            return err_name(e2)
    except OSError as e:
        return err_name(e)
    return "yes" if str(pid) in text.split() else "no"


NOT_LISTED = "no checked directory lists the engine pid"


def not_taken(members: Sequence[str]) -> str:
    """Why none of a line's checked directories was taken, from their `member` results:
    every one read and not listing the pid (NOT_LISTED), or a membership check that could
    not be made (its error names), so an unreadable or cut cgroup.procs never reads as a
    directory that was read and does not list the pid."""
    failed = [m for m in members if m != "no"]
    if not failed:
        return NOT_LISTED
    names = ", ".join(sorted(set(failed)))
    if len(failed) == len(members):
        return f"the membership check could not be made ({names})"
    return (
        f"the membership check could not be made for {len(failed)} of {len(members)}"
        f" checked directories ({names}); every other one was read and does not list the"
        " engine pid"
    )


def _cut_texts(obj: Any, cut: list[int]) -> Any:
    """`obj` with every string cut at CG_TEXT_MAX characters; `cut[0]` counts them."""
    if isinstance(obj, str) and len(obj) > CG_TEXT_MAX:
        cut[0] += 1
        return obj[:CG_TEXT_MAX]
    if isinstance(obj, list):
        return [_cut_texts(x, cut) for x in obj]
    if isinstance(obj, dict):
        return {k: _cut_texts(v, cut) for k, v in obj.items()}
    return obj


def bound_facts(facts: dict[str, Any]) -> None:
    """While the facts' JSON (as Output writes it) is over CG_FACTS_MAX_BYTES, drop from the
    end, in this order: mounts, the /sys/fs/cgroup names, the hierarchies' candidates (each
    keeps its chosen dir), the quota levels above level 0, then cut proc_cgroup further;
    last, whole hierarchies and files_err entries (dirs keeps every chosen directory). Each
    drop is named in facts_cut."""
    # The facts_cut entries (at most 7, each under 64 characters) are named after the size
    # that decided them was read: 512 bytes are kept for them.
    room = CG_FACTS_MAX_BYTES - 512

    def over() -> bool:
        return len(json.dumps(facts, separators=(",", ":"), default=str)) > room

    def drop(name: str, seqs: Sequence[Any], keep: int = 0) -> None:
        n = 0
        for seq in seqs:
            while len(seq) > keep and over():
                seq.popitem() if isinstance(seq, dict) else seq.pop()
                n += 1
        if n:
            facts["facts_cut"].append(f"{name}: {n} dropped from the end")

    hs = facts["hierarchies"]
    drop("mounts", [facts["mounts"]])
    drop("sys_fs_cgroup.entries", [facts["sys_fs_cgroup"]["entries"]])
    drop("hierarchies' candidates", [h["candidates"] for h in reversed(hs)])
    drop("quota_levels above level 0", [facts["quota_levels"]], keep=1)
    text = facts["proc_cgroup"] or ""
    if text and over():
        while text and over():
            text = facts["proc_cgroup"] = text[: len(text) // 2]
        facts["proc_cgroup_cut"] = True
        facts["facts_cut"].append(f"proc_cgroup: cut to {len(text)} characters")
    drop("hierarchies", [hs])
    drop("files_err", [facts["files_err"]])


def find_cgroup(engine_pid: int, fs_root: str = "") -> tuple[dict[str, str], dict[str, Any]]:
    """The engine's cgroup files (`CG_FILES`: {key: path}) and the search's facts (the start
    line's `cgroup_facts`). The search reads, as the sampler (the engine's uid), T =
    /proc/<pid>/cgroup and its own /proc/self/mountinfo: both name cgroup paths from the
    reader's cgroup namespace root, and it resolves paths in its own mount namespace. Each
    line of T maps to directories by the path rule (`cgroup_map`), and a directory is taken
    only when its cgroup.procs (v1: or tasks) lists the engine pid. Nothing else is ever
    taken: no bare mount point, no /sys/fs/cgroup default, so a host's root cgroup (whose
    nr_throttled never rises) is never read as the engine's. On a host with a v1 cpu
    hierarchy the cpu files come only from it. Then, for information only, the quota of
    each level above the engine's cpu directory up to its mount point. Every path opened is
    `fs_root` + path (the tests' fake trees)."""
    facts: dict[str, Any] = {"proc_cgroup": None, "proc_cgroup_cut": False}
    errs: dict[str, str | None] = {"proc_cgroup_err": None, "mountinfo_err": None}
    text = None
    try:
        text = read_bounded(f"{fs_root}/proc/{engine_pid}/cgroup")
        facts["proc_cgroup"] = text[:PROC_CGROUP_MAX_CHARS]
        facts["proc_cgroup_cut"] = len(text) > PROC_CGROUP_MAX_CHARS
    except OSError as e:
        errs["proc_cgroup_err"] = err_name(e)
    mounts: list[dict[str, Any]] = []
    bad = 0
    try:
        mounts, bad = parse_mountinfo(read_bounded(f"{fs_root}/proc/self/mountinfo"))
    except OSError as e:
        errs["mountinfo_err"] = err_name(e)
    facts.update(errs)
    # The view's facts (never used to choose a directory).
    points = [m["mount_point"] for m in mounts if m["fstype"] in ("cgroup", "cgroup2")]
    tops = {a for p in (SYS_FS_CGROUP, *points) for a in ancestry(p)}
    scope = [
        m
        for m in mounts
        if m["fstype"] in ("cgroup", "cgroup2")
        or under(m["mount_point"], SYS_FS_CGROUP)
        or m["mount_point"] in tops
    ]
    facts["mounts_total"], facts["mounts_bad"] = len(scope), bad
    facts["mounts"] = scope[:CG_MOUNTS_MAX]  # copied by _cut_texts below
    at = [m for m in mounts if m["visible"] and under(SYS_FS_CGROUP, m["mount_point"])]
    top = max(at, key=lambda m: len(m["mount_point"]), default=None)
    sfc: dict[str, Any] = {"mount_id": None, "fstype": None}
    if top is not None:
        sfc = {"mount_id": top["id"], "fstype": top["fstype"]}
    sfc.update(entries=[], entries_total=None, entries_err=None)
    try:
        listed = sorted(os.listdir(fs_root + SYS_FS_CGROUP))
        sfc["entries"], sfc["entries_total"] = listed[:CG_LIST_MAX], len(listed)
    except OSError as e:
        sfc["entries_err"] = err_name(e)
    facts["sys_fs_cgroup"] = sfc
    for key, pid in (("cgroup_ns_self", "self"), ("cgroup_ns_engine", str(engine_pid))):
        facts[key] = facts[key + "_err"] = None
        try:
            facts[key] = readlink(f"{fs_root}/proc/{pid}/ns/cgroup")
        except OSError as e:
            facts[key + "_err"] = err_name(e)
    try:
        facts["kernel"] = kernel_release()
    except OSError:
        facts["kernel"] = None
    facts["view"] = f"uid {os.getuid()}: the engine user's view; root's view is not recorded"
    # The search.
    hier = cgroup_map(text, mounts) if text is not None and errs["mountinfo_err"] is None else []
    recorded = []
    for h in hier:
        h["dir"] = h["mount"] = None
        checked = []
        for m, d in h["cands"]:
            got = member(fs_root + d, engine_pid, h["v2"])
            checked.append({"mount_id": m["id"], "dir": d, "member": got})
            if got == "yes":
                h["dir"], h["mount"] = d, m
                break
        if h["dir"] is None and h["refused"] is None:
            h["refused"] = not_taken([c["member"] for c in checked])
        controllers = None
        if h["v2"] and h["dir"] is not None:
            try:
                controllers = read_bounded(f"{fs_root}{h['dir']}/cgroup.controllers").strip()
            except OSError as e:
                controllers = err_name(e)
        recorded.append(
            {
                "line": h["line"],
                "domains": h["domains"],
                "candidates": checked,
                "dir": h["dir"],
                "refused": h["refused"],
                "controllers_file": controllers,
            }
        )
    if errs["proc_cgroup_err"]:
        none_why = f"/proc/{engine_pid}/cgroup not read: {errs['proc_cgroup_err']}"
    elif errs["mountinfo_err"]:
        none_why = f"/proc/self/mountinfo not read: {errs['mountinfo_err']}"
    else:
        none_why = f"no line of /proc/{engine_pid}/cgroup serves it"
    chosen: dict[str, dict[str, Any] | None] = {}
    why: dict[str, str] = {}
    for dom in ("cpu", "memory", "cpuset"):
        hs = [h for h in hier if not h["v2"] and dom in h["domains"]]
        hs = hs or [h for h in hier if h["v2"]]
        chosen[dom] = hs[0] if hs and hs[0]["dir"] is not None else None
        why[dom] = hs[0]["refused"] if hs else none_why
    v2 = [h for h in hier if h["v2"]]
    pressure = [h for h in (*v2, chosen["cpu"], chosen["memory"]) if h and h["dir"]]
    chosen["pressure"] = pressure[0] if pressure else None
    why["pressure"] = (v2[0]["refused"] if v2 else why["cpu"]) or none_why
    dirs = {dom: h["dir"] if h else None for dom, h in chosen.items()}
    cg: dict[str, str] = {}
    files_err: dict[str, str] = {}
    for key, names in CG_FILES.items():
        dom = CG_DOMAIN[key]
        if dirs[dom] is None:
            files_err[key] = f"no checked directory for {dom}: {why[dom]}"
            continue
        tried = []
        for name in names:
            path = f"{fs_root}{dirs[dom]}/{name}"
            try:
                with open(path, "rb"):
                    pass
            except OSError as e:
                tried.append(f"{name}: {err_name(e)}")
                continue
            cg[key] = path
            break
        else:
            files_err[key] = "; ".join(tried)
    # Where the CPU quota sits (information only): from the engine's cpu directory up, one
    # component at a time, never above the mount point of the mount it was found in.
    levels: list[dict[str, Any]] = []
    nearest: dict[str, Any] | None = None
    above: str | None = None
    hc = chosen["cpu"]
    if hc is not None:
        m, d = hc["mount"], hc["dir"]
        files: tuple[tuple[str, str], ...] = (("cpu.max", "cpu.max"),)
        if not hc["v2"]:
            files = (("cfs_quota", "cpu.cfs_quota_us"), ("cfs_period", "cpu.cfs_period_us"))
        for up in range(CG_QUOTA_LEVELS_MAX):
            level: dict[str, Any] = {"levels_up": up, "dir": d, "cpu.max": None}
            level.update(cfs_quota=None, cfs_period=None, err=None)
            failed = []
            for key, name in files:
                try:
                    level[key] = read_bounded(f"{fs_root}{d}/{name}").strip()
                except OSError as e:
                    failed.append(f"{name}: {err_name(e)}")
            level["err"] = "; ".join(failed) or None
            levels.append(level)
            quota = (level["cpu.max"] or level["cfs_quota"] or "").split()
            q = ascii_int(quota[0]) if quota else None
            if nearest is None and q is not None and q > 0:
                text_ = level["cpu.max"]
                if not hc["v2"]:
                    text_ = f"cfs_quota_us {quota[0]}, cfs_period_us {level['cfs_period']}"
                nearest = {"levels_up": up, "dir": d, "text": text_}
            if d == m["mount_point"] or not under(d, m["mount_point"]):
                break
            d = d.rsplit("/", 1)[0] or "/"
        mp = m["mount_point"]
        above = f"the mount's root is cgroup {m['root']}: nothing above {mp} is visible"
        if m["root"] == "/":
            above = (
                f"{mp} shows the root of this view's hierarchy"
                " (with cgroup_ns_self naming the namespace)"
            )
    proc_cgroup = facts.pop("proc_cgroup")  # its own bound, PROC_CGROUP_MAX_CHARS
    facts.update(hierarchies=recorded, dirs=dirs, files_err=files_err, quota_levels=levels)
    facts.update(quota_above=above, quota_nearest_set=nearest)
    cut = [0]
    facts = _cut_texts(facts, cut)
    facts = {"proc_cgroup": proc_cgroup, **facts, "texts_cut": cut[0], "facts_cut": []}
    bound_facts(facts)
    return cg, facts


def search_cgroup(engine_pid: int, complain: Complaints) -> tuple[dict[str, str], dict[str, Any]]:
    """`find_cgroup`, never raising: an exception it did not expect (a bug, an odd host)
    must not end the sampler before its start line. Then no cgroup file is read (`cg` {},
    so every `s` line carries `cg_cpu` null: not found, never 0), the facts are only
    `search_err` (the error, cut at CG_TEXT_MAX), and sampler.log gets one line."""
    try:
        return find_cgroup(engine_pid)
    except Exception as e:
        complain("cgroup", e)
        return {}, {"search_err": f"{type(e).__name__}: {e}"[:CG_TEXT_MAX]}


class Procs:
    """The engine session's processes and the threads that moved (`threads` in the
    module docstring), from `/proc`."""

    def __init__(self, session: int, proc: str = "/proc") -> None:
        self.session = session
        self.proc = proc
        self.page_kb = os.sysconf("SC_PAGE_SIZE") // 1024
        self.prev: dict[int, tuple[int, int, int]] = {}

    def sample(self) -> tuple[list[list[Any]], list[list[Any]]]:
        procs: list[list[Any]] = []
        threads: list[list[Any]] = []
        seen: dict[int, tuple[int, int, int]] = {}
        try:
            pids = [p for p in os.listdir(self.proc) if p.isdigit()]
        except OSError:
            return procs, threads
        for pid in pids:
            text = read(f"{self.proc}/{pid}/stat")
            got = None if text is None else parse_proc_stat(text)
            if got is None or got[2] != self.session:
                continue
            comm, state, _, ticks, n, rss, majflt = got
            procs.append([int(pid), comm, state, ticks, n, rss * self.page_kb, majflt])
            try:
                tids = os.listdir(f"{self.proc}/{pid}/task")
            except OSError:
                continue
            for tid in tids:
                t_text = read(f"{self.proc}/{pid}/task/{tid}/stat")
                t = None if t_text is None else parse_proc_stat(t_text)
                if t is None:
                    continue
                sched = parse_schedstat(read(f"{self.proc}/{pid}/task/{tid}/schedstat") or "")
                run_ns, wait_ns = sched if sched is not None else (-1, -1)
                key = (t[3], run_ns, wait_ns)
                seen[int(tid)] = key
                if t[1] in ("R", "D") or self.prev.get(int(tid)) != key:
                    threads.append([int(pid), int(tid), t[0], t[1], t[3], run_ns, wait_ns])
        self.prev = seen
        procs.sort()
        threads.sort()
        return procs, threads


def alive(pid: int, proc: str = "/proc") -> bool:
    """Whether `pid` runs: listed and neither a zombie nor dead (a dead engine whose
    parent has not reaped it yet is gone too)."""
    text = read(f"{proc}/{pid}/stat")
    if text is None:
        return False
    got = parse_proc_stat(text)
    return got is None or got[1] not in ("Z", "X", "x")


# ---------------------------------------------------------------------------- the loop


def psi_of(files: dict[str, str]) -> dict[str, Any] | None:
    out: dict[str, Any] = {}
    for key, path in files.items():
        raw = read(path)
        if raw is not None:
            out[key] = parse_psi(raw)
    return out or None


HOST_PSI = {k: f"/proc/pressure/{k}" for k in ("cpu", "memory", "io")}


def sample(
    cg: dict[str, str],
    gpu: GpuReader,
    metrics: MetricsReader,
    procs: Procs,
    watch: FileWatch,
) -> dict[str, Any]:
    line: dict[str, Any] = {"kind": "s", "t": round(time.time(), 3)}
    rows, age = gpu.take()
    line["gpu"] = rows
    line["smi_age_s"] = age
    line.update(metrics.snapshot())
    cpu = read(cg["cpu.stat"]) if "cpu.stat" in cg else None
    line["cg_cpu"] = None if cpu is None else parse_flat(cpu)
    mem: dict[str, Any] = {}
    for key in ("memory", "memory_high", "memory_max", "memory_failcnt"):
        raw = read(cg[key]) if key in cg else None
        if raw is not None:
            mem[key] = number(raw)
    events = read(cg["memory.events"]) if "memory.events" in cg else None
    if events is not None:
        mem["events"] = parse_flat(events)
    line["cg_mem"] = mem or None
    line["psi"] = psi_of(
        {
            k.split(".")[0]: cg[k]
            for k in ("cpu.pressure", "memory.pressure", "io.pressure")
            if k in cg
        }
    )
    line["host_psi"] = psi_of(HOST_PSI)
    stat = read("/proc/stat") or ""
    first = stat.split("\n", 1)[0].split()
    line["host_cpu"] = [int(x) for x in first[1:] if x.isdigit()] if first[:1] == ["cpu"] else None
    load = (read("/proc/loadavg") or "").split()
    line["load"] = [number(x) for x in load[:3]] or None
    line["procs"], line["threads"] = procs.sample()
    files = watch.take()
    if files is not None:
        line["new_files"] = files
    line["self"] = self_cost(gpu)
    return line


def self_cost(gpu: GpuReader, proc: str = "/proc") -> dict[str, Any]:
    """The sampler's own CPU so far, so its share of the pod's CPU (and of the cgroup's
    quota, `cg_cpu`) can be told apart from the engine's: `cpu_s` its own threads (user +
    system), `children_cpu_s` its ended children (the field-set probes, nvidia-smi loops
    that were restarted), `smi_ticks` the running nvidia-smi loop's utime + stime (clock
    ticks, `clk_tck` in the start line; None when none runs)."""
    t = os.times()
    smi_ticks = None
    p = gpu.proc
    if p is not None:
        text = read(f"{proc}/{p.pid}/stat")
        got = None if text is None else parse_proc_stat(text)
        if got is not None:
            smi_ticks = got[3]
    return {
        "cpu_s": round(t.user + t.system, 3),
        "children_cpu_s": round(t.children_user + t.children_system, 3),
        "smi_ticks": smi_ticks,
    }


def next_slot(slot: float, now: float, every: float = EVERY_S) -> float:
    """The next line's scheduled time (monotonic) after the line scheduled at `slot`,
    written at `now`: a second on; when that is already past, a second from `now`. So two
    lines are always scheduled at least `every` apart: never a burst after a late line."""
    nxt = slot + every
    return nxt if nxt > now else now + every


def start_line(
    engine_pid: int,
    port: int,
    cg: dict[str, str],
    max_bytes: int,
    gpu: GpuReader | None = None,
    environ: Mapping[str, str] | None = None,
    facts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:
        nice: int | None = os.nice(0)
    except OSError:
        nice = None
    try:
        cpus: int | None = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cpus = None
    return {
        "kind": "start",
        "t": round(time.time(), 3),
        "version": VERSION,
        "engine_pid": engine_pid,
        "port": port,
        "uid": os.getuid(),
        "nice": nice,
        "clk_tck": os.sysconf("SC_CLK_TCK"),
        "cpus_allowed": cpus,
        "cpu_count": os.cpu_count(),
        "cgroup": cg,
        "cpu_quota": {k: (read(cg[k]) or "").strip() for k in ONCE if k in cg},
        "cgroup_facts": facts,  # find_cgroup's facts (version 3)
        "every_s": EVERY_S,
        "max_bytes": max_bytes,
        # Part 3 of the pod fix (the diagnosis's fix 8): which GPU, host CPU and RunPod host.
        "gpu_facts": None if gpu is None else gpu.facts,
        "gpu_facts_err": gpu_facts_err(gpu),
        "cpu": cpu_facts(read("/proc/cpuinfo") or ""),
        "pod_env": pod_env(os.environ if environ is None else environ),
    }


def gpu_facts_err(gpu: GpuReader | None) -> str | None:
    if gpu is None:
        return "no GPU reader"
    if not gpu.facts_ready.is_set():
        return f"nvidia-smi did not answer within {SMI_PROBE_TIMEOUT_S:g}s"
    return gpu.facts_err


def run(
    engine_pid: int,
    port: int,
    out_dir: Path,
    *,
    max_bytes: int = MAX_BYTES,
    smi: str = "nvidia-smi",
    watch_dirs: Sequence[str] = (),
) -> int:
    complain = Complaints()
    out = Output(out_dir, max_bytes)
    # The handlers only set flags (an Event set from a handler can deadlock with the main
    # thread's own wait on it); the loop reads them at least once an EVERY_S.
    flags = {"stop": False, "paused": False}

    def on_term(*_: Any) -> None:
        flags["stop"] = True

    def on_pause(*_: Any) -> None:
        flags["paused"] = True

    def on_resume(*_: Any) -> None:
        flags["paused"] = False

    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGUSR1, on_pause)
    signal.signal(signal.SIGUSR2, on_resume)
    gpu = GpuReader(complain, smi)
    metrics = MetricsReader(port, complain)
    watch = FileWatch(watch_dirs, complain)
    for t in (gpu, metrics, watch):
        t.start()
    # Once: a process's cgroup is set at fork and the layout is fixed for the host's life,
    # so every `s` line of one run reads the same files (the driver's check relies on it).
    cg, facts = search_cgroup(engine_pid, complain)
    procs = Procs(engine_pid)  # the engine leads its session (setsid)
    gpu.facts_ready.wait(SMI_PROBE_TIMEOUT_S)
    out.write(start_line(engine_pid, port, cg, max_bytes, gpu, facts=facts))
    facts_said = gpu.facts_ready.is_set()
    why = "stopped"
    slot = time.monotonic()
    fields_said = names_said = paused = False
    try:
        while not flags["stop"]:
            if not alive(engine_pid):
                why = "the engine is gone"
                break
            if flags["paused"] != paused:
                paused = flags["paused"]
                for part in (gpu, metrics, watch):
                    if paused:
                        part.pause()
                    else:
                        part.resume()
                try:
                    out.write({"kind": "pause", "paused": paused, "t": round(time.time(), 3)})
                except OSError as e:
                    complain("write", e)
                slot = time.monotonic()
            if paused:
                time.sleep(EVERY_S)
                continue
            woke = time.monotonic()
            try:
                line = sample(cg, gpu, metrics, procs, watch)
                # The line's scheduled time (monotonic), how late the sampler woke for it
                # (a starved sampler shows here) and how long the line took to gather.
                line["slot"] = round(slot, 3)
                line["late_ms"] = round((woke - slot) * 1000, 1)
                line["took_ms"] = round((time.monotonic() - woke) * 1000, 1)
                if not fields_said and gpu.fields is not None and line["gpu"]:
                    line["smi_fields"] = list(gpu.fields)
                    line["smi_persistence"] = gpu.persistence
                    fields_said = True
                if not names_said and metrics.names is not None:
                    line["vllm_names"] = metrics.names
                    names_said = True
                if not facts_said and gpu.facts_ready.is_set():
                    line["gpu_facts"] = gpu.facts  # late for the start line
                    line["gpu_facts_err"] = gpu.facts_err
                    facts_said = True
                out.write(line)
            except OSError as e:
                complain("write", e)
            now = time.monotonic()
            slot = next_slot(slot, now)
            time.sleep(max(0.0, slot - now))
    finally:
        gpu.stop()
        metrics.stop()
        watch.stop()
        try:
            out.write({"kind": "stop", "t": round(time.time(), 3), "why": why})
        except OSError as e:
            complain("write", e)
        out.close()
    return 0


def main(argv: Sequence[str]) -> int:
    args = dict(zip(argv[::2], argv[1::2], strict=False))
    try:
        engine_pid = int(args["--engine-pid"])
        port = int(args["--port"])
        out_dir = Path(args["--out"])
        max_bytes = int(args.get("--max-bytes", MAX_BYTES))
    except (KeyError, ValueError):
        print(
            "pod_sampler: --engine-pid N --port N --out DIR [--watch D1,D2] [--max-bytes N]",
            file=sys.stderr,
        )
        return 2
    return run(
        engine_pid,
        port,
        out_dir,
        max_bytes=max_bytes,
        smi=args.get("--smi", "nvidia-smi"),
        watch_dirs=[d for d in args.get("--watch", "").split(",") if d],
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
