"""The serving pod's 1 s sampler (`loom_poolmgr/scripts/pod_sampler.py`; M4 decision D2,
2026-12-09: the next 8B session records on the pod why the engine paused). C10's B
validity (item 28) reads its `nr_throttled`, and the driver's check right after the wake
(D) stops a session whose lines hold none.

- Its parsers: an nvidia-smi CSV line per field set (unavailable values are None, a line
  with the wrong field count is dropped), the engine's Prometheus text (summed over
  labels, only the kept names), cgroup `cpu.stat` and pressure files, `/proc/<pid>/stat`
  with a command name holding spaces and parentheses.
- Its cgroup search (version 3), on fake trees (never the runner's own cgroups): the
  engine's /proc/<pid>/cgroup mapped through mountinfo on v2, v1 and hybrid layouts, with
  and without a cgroup namespace, a directory taken only when its cgroup.procs (v1: or
  tasks) lists the engine pid; never a bare mount point, so a host root's cpu.stat is
  never read (the two false-zero tests); refused mappings, unreadable files, the trial
  pod's likely layout, the quota walk, and the facts' bounds.
- Its output is bounded: past `max_bytes` the file becomes `.1` and a new one starts;
  no file ever grows past the bound.
- serve_engine gets exactly this file's source (`SAMPLER_B64`).
- On Linux, as a process (`python -I -c <source>`, as serve_engine runs it) against a
  stand-in nvidia-smi and a stand-in engine: one line a second with the GPU rows, the
  engine's metrics and the engine session's processes; an nvidia-smi without the newer
  reasons field falls back to the older name; it exits with a `stop` line when the
  engine is gone. As root with the real uids: the podroot test.
- Part 3 of the pod fix (the C10 FAIL of 2026-12-10; the diagnosis's fix 8): the start
  line names the GPU (uuid, PCI bus id, power limits, max SM clock; a field the driver
  refuses is null), the host's CPU model and MHz, and only the allowed RunPod variables;
  SIGUSR1 pauses all sampling (its nvidia-smi child is terminated) with one `pause` line,
  SIGUSR2 resumes it with one more, and the files written meanwhile are named after.
"""

from __future__ import annotations

import base64
import http.server
import io
import itertools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from loom_poolmgr import bootstrap, scripts
from loom_poolmgr.scripts import pod_sampler as ps

LINUX = sys.platform.startswith("linux")
BASH = shutil.which("bash")
WAIT_S = 60.0  # a bound for a broken sampler; each wait ends on what it waits for


# ---------------------------------------------------------------------------- parsers


def test_an_smi_line_per_field_set() -> None:
    fields = ps.SMI_FIELD_SETS[0]
    line = (
        "2026/12/09 00:21:50.123, 0, 100, 42, 41511, 46068, 61, 312.40, 2520, 9001, P0, "
        "0x0000000000000001"
    )
    row = ps.parse_smi_line(line, fields)
    assert row == {
        "smi_t": "2026/12/09 00:21:50.123",
        "i": 0,
        "util": 100,
        "mem_util": 42,
        "mem_mib": 41511,
        "mem_total_mib": 46068,
        "temp_c": 61,
        "power_w": 312.4,
        "sm_mhz": 2520,
        "mem_mhz": 9001,
        "pstate": "P0",
        "reasons": "0x0000000000000001",
    }
    older = ps.parse_smi_line(line, ps.SMI_FIELD_SETS[1])
    assert older is not None and older["reasons"] == "0x0000000000000001"
    na = line.replace("312.40", "[N/A]")
    assert ps.parse_smi_line(na, fields)["power_w"] is None
    assert ps.parse_smi_line("Field is not a valid field to query.", fields) is None
    assert ps.parse_smi_line(line.replace(", 0, 100", ", x, 100"), fields) is None


def test_the_engines_metrics_are_summed_over_labels_and_only_the_kept_ones() -> None:
    text = "\n".join(
        [
            "# HELP vllm:num_requests_running Number of requests.",
            "# TYPE vllm:num_requests_running gauge",
            'vllm:num_requests_running{engine="0",model_name="qwen3-8b"} 3.0',
            'vllm:num_requests_running{engine="1",model_name="qwen3-8b"} 2.0',
            'vllm:num_requests_waiting{model_name="qwen3-8b"} 1.0',
            'vllm:kv_cache_usage_perc{model_name="qwen3-8b"} 0.42',
            'vllm:num_preemptions_total{model_name="qwen3-8b"} 7.0',
            'vllm:time_to_first_token_seconds_bucket{le="0.5"} 9.0',
            "vllm:time_to_first_token_seconds_sum 1.5",
            "vllm:time_to_first_token_seconds_count 9.0",
            "vllm:cache_config_info 1.0",
            "process_cpu_seconds_total 12.0",
            "vllm:num_requests_running{bad} not-a-number",
        ]
    )
    assert ps.parse_metrics(text) == {
        "num_requests_running": 5.0,
        "num_requests_waiting": 1.0,
        "kv_cache_usage_perc": 0.42,
        "num_preemptions_total": 7.0,
        "time_to_first_token_seconds_sum": 1.5,
        "time_to_first_token_seconds_count": 9.0,
    }


def test_cgroup_and_pressure_files() -> None:
    stat = "usage_usec 1000\nuser_usec 600\nnr_periods 50\nnr_throttled 3\nthrottled_usec 1200\n"
    assert ps.parse_flat(stat)["nr_throttled"] == 3
    assert ps.parse_flat(stat)["throttled_usec"] == 1200
    psi = (
        "some avg10=1.50 avg60=0.20 avg300=0.00 total=123456\n"
        "full avg10=0.00 avg60=0.00 avg300=0.00 total=99\n"
    )
    assert ps.parse_psi(psi) == {
        "some_avg10": 1.5,
        "some_total": 123456.0,
        "full_avg10": 0.0,
        "full_total": 99.0,
    }


def test_a_proc_stat_line_with_a_hard_command_name() -> None:
    # Fields: pid (comm) state ppid pgrp session tty tpgid flags minflt cminflt majflt
    # cmajflt utime stime cutime cstime priority nice num_threads itrealvalue starttime
    # vsize rss ...
    line = (
        "4242 (VLLM::Engine (core)) S 1 4200 4200 0 -1 4194560 10 0 3 0 750 125 0 0 39 19 57 0 "
        "100 9999 2048 0"
    )
    assert ps.parse_proc_stat(line) == ("VLLM::Engine (core)", "S", 4200, 875, 57, 2048, 3)
    assert ps.parse_schedstat("123456789 2000000 40\n") == (123456789, 2000000)
    assert ps.parse_schedstat("") is None
    assert ps.parse_proc_stat("garbage") is None


def test_a_zombie_or_missing_engine_is_gone(tmp_path: Path) -> None:
    """The engine's parent may not reap it at once: a zombie counts as gone, so the
    sampler never outlives its engine."""
    for pid, state in ((10, "S"), (11, "Z"), (12, "R")):
        (tmp_path / str(pid)).mkdir()
        (tmp_path / str(pid) / "stat").write_text(
            f"{pid} (vllm) {state} 1 {pid} {pid} 0 -1 0 0 0 0 0 5 5 0 0 20 0 3 0 1 1 1 0\n"
        )
    assert ps.alive(10, proc=str(tmp_path)) and ps.alive(12, proc=str(tmp_path))
    assert not ps.alive(11, proc=str(tmp_path))
    assert not ps.alive(13, proc=str(tmp_path))


def test_numbers_from_the_tools() -> None:
    assert ps.number(" 42 ") == 42
    assert ps.number("312.40") == 312.4
    assert ps.number("[Not Supported]") is None
    assert ps.number("P0") == "P0"


def test_the_output_never_grows_past_its_bound(tmp_path: Path) -> None:
    out = ps.Output(tmp_path, max_bytes=1000)
    for i in range(100):
        out.write({"kind": "s", "t": i, "pad": "x" * 80})
    out.close()
    cur, old = tmp_path / ps.FILE_NAME, tmp_path / (ps.FILE_NAME + ".1")
    assert cur.stat().st_size <= 1000 and old.stat().st_size <= 1000
    lines = [json.loads(x) for x in old.read_text().splitlines() + cur.read_text().splitlines()]
    ts = [x["t"] for x in lines]
    assert ts == list(range(ts[0], 100))  # the newest kept, in order, whole lines
    assert len(list(tmp_path.iterdir())) == 2


def test_serve_engine_gets_this_files_source() -> None:
    source = (Path(ps.__file__)).read_text().replace("\r\n", "\n")
    assert base64.b64decode(scripts.sampler_b64()).decode() == source
    assert "\n" not in scripts.sampler_b64()
    rendered = bootstrap.engine_script(
        _deployment(), stall_s=600, ready_timeout_s=1800, start_timeout_s=1080
    )
    assert scripts.script_var(rendered, "SAMPLER_B64") == scripts.sampler_b64()
    # serve_engine passes the source as one argument (`python3 -I -c "$src"`): Linux
    # refuses one longer than MAX_ARG_STRLEN, 32 pages of 4 KiB (include/uapi/linux/binfmts.h).
    assert len(source.encode()) < 32 * 4096


def _deployment() -> bootstrap.Deployment:
    from poolmgr_fakes import deployment, serving_config

    config = serving_config(["qwen3-8b"])
    return deployment(config, "qwen3-8b")


# ---------------------------------------------------------------------------- as a process

FAKE_SMI = r"""#!/bin/bash
q=""; loop=0
for a in "$@"; do
  case "$a" in
    --query-gpu=*) q="${a#--query-gpu=}" ;;
    -lms) loop=1 ;;
  esac
done
case ",$q," in *",@REFUSE@,"*)
  echo "Field \"@REFUSE@\" is not a valid field to query." >&2; exit 2 ;;
esac
row() {
  local f out=() i=$1
  IFS=, read -ra f <<<"$q"
  for x in "${f[@]}"; do
    case "$x" in
      timestamp) out+=("2026/12/09 00:21:50.123") ;;
      index) out+=("$i") ;;
      pstate) out+=("P0") ;;
      clocks_*reasons.active) out+=("0x0000000000000004") ;;
      power.draw) out+=("[N/A]") ;;
      *) out+=("4$i") ;;
    esac
  done
  local IFS=,
  echo "${out[*]}"
}
if [ "$loop" = 1 ]; then
  while :; do row 0; row 1; sleep 0.25; done
fi
row 0
row 1
"""

METRICS = (
    'vllm:num_requests_running{model_name="qwen3-8b"} 4.0\n'
    'vllm:num_requests_waiting{model_name="qwen3-8b"} 0.0\n'
    'vllm:kv_cache_usage_perc{model_name="qwen3-8b"} 0.25\n'
)


class _Metrics(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = METRICS.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a: object) -> None:
        pass


@pytest.fixture
def engine_http() -> Iterator[int]:
    """A stand-in engine's /metrics; the server holds its port while the test runs."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Metrics)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield int(server.server_address[1])
    finally:
        server.shutdown()
        server.server_close()


def _lines(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text()
    except FileNotFoundError:
        return []
    return [json.loads(x) for x in text.splitlines() if x.endswith("}")]


def _run_sampler(
    tmp_path: Path,
    port: int,
    refuse: str,
    env: dict[str, str] | None = None,
    source: str | None = None,
) -> list[dict[str, Any]]:
    smi = tmp_path / "nvidia-smi"
    smi.write_text(FAKE_SMI.replace("@REFUSE@", refuse))
    smi.chmod(0o755)
    out = tmp_path / "out"
    out.mkdir()
    engine = subprocess.Popen(["sleep", "600"], start_new_session=True)
    argv = [sys.executable, "-I", "-c", source or scripts.sampler_source()]
    argv += ["--engine-pid", str(engine.pid), "--port", str(port), "--out", str(out)]
    home = tmp_path / "engine-home"  # a watched directory (compile caches)
    home.mkdir()
    argv += ["--smi", str(smi), "--watch", f"{home},{tmp_path / 'absent'}"]
    sampler = subprocess.Popen(argv, stderr=subprocess.PIPE, text=True, env=env)
    path = out / ps.FILE_NAME
    written = False
    try:
        deadline = time.monotonic() + WAIT_S
        while True:
            lines = _lines(path)
            got = [x for x in lines if x.get("kind") == "s" and x.get("gpu") and x.get("vllm")]
            if got and not written:
                (home / "triton").mkdir()
                (home / "triton" / "compiled.bin").write_bytes(b"x" * 10)
                written = True
            if len(got) >= 3 and any("new_files" in x for x in lines):
                break
            assert sampler.poll() is None, sampler.stderr.read() if sampler.stderr else ""
            assert time.monotonic() < deadline, f"no 3 full lines in {WAIT_S} s: {_lines(path)}"
            time.sleep(0.2)
    finally:
        os.killpg(engine.pid, signal.SIGKILL)
        engine.wait(10)
    assert sampler.wait(WAIT_S) == 0  # it noticed the engine is gone
    return _lines(path)


@pytest.mark.skipif(not LINUX or BASH is None, reason="Linux: /proc, cgroups, process groups")
def test_the_sampler_writes_a_line_a_second_and_stops_with_the_engine(
    tmp_path: Path, engine_http: int
) -> None:
    lines = _run_sampler(tmp_path, engine_http, refuse="none.such")
    start, stop = lines[0], lines[-1]
    assert start["kind"] == "start" and start["version"] == ps.VERSION
    assert start["uid"] == os.getuid() and isinstance(start["clk_tck"], int)
    # The search's facts (their values depend on the runner: only the keys).
    assert set(start["cgroup_facts"]) == FACT_KEYS
    assert stop == {"kind": "stop", "t": stop["t"], "why": "the engine is gone"}
    samples = [x for x in lines if x.get("kind") == "s"]
    full = [x for x in samples if x.get("gpu") and x.get("vllm")]
    first = full[0]
    assert {g["i"] for g in first["gpu"]} == {0, 1}  # every line nvidia-smi printed since
    gpu0 = first["gpu"][0]
    assert gpu0["reasons"] == "0x0000000000000004" and gpu0["power_w"] is None
    assert gpu0["sm_mhz"] == 40 and gpu0["pstate"] == "P0"
    assert first["vllm"] == {
        "num_requests_running": 4.0,
        "num_requests_waiting": 0.0,
        "kv_cache_usage_perc": 0.25,
    }
    assert isinstance(first["vllm_ms"], float) and first["smi_age_s"] is not None
    assert any("smi_fields" in x for x in samples)
    # The engine's session: the stand-in `sleep` is its only process.
    assert [p[1] for p in first["procs"]] == ["sleep"]
    # Its one thread: listed the first time (new), with its run-queue counters.
    [thread] = [t for t in samples[0]["threads"] if t[1] == first["procs"][0][0]]
    assert thread[2] == "sleep" and thread[5] >= 0 and thread[6] >= 0
    # A file written under a watched directory is named in a later line.
    files = [x["new_files"] for x in samples if "new_files" in x]
    assert files and any(p.endswith("compiled.bin") for f in files for _, _, p in f["newest"])
    assert "vllm:num_requests_running" in next(
        x["vllm_names"] for x in samples if "vllm_names" in x
    )
    assert isinstance(first["host_cpu"], list) and isinstance(first["load"], list)
    # Its own cost: its CPU so far, its ended children's (the field-set probes), and the
    # running nvidia-smi loop's ticks once it runs.
    last = samples[-1]["self"]
    assert last["cpu_s"] >= 0 and last["children_cpu_s"] >= 0
    assert isinstance(last["smi_ticks"], int)
    # (A timed wait may end a hair before its deadline: late_ms is then -0.0 or so.)
    assert all(x["late_ms"] > -1.0 and x["took_ms"] >= 0 for x in samples)
    # One line per scheduled slot, the slots at least a second apart (never a burst),
    # whatever the load on the machine: the schedule, not the wall clock's gaps.
    slots = [float(x["slot"]) for x in samples]
    gaps = [b - a for a, b in itertools.pairwise(slots)]
    assert gaps and min(gaps) >= ps.EVERY_S - 0.002, gaps


@pytest.mark.skipif(not LINUX or BASH is None, reason="Linux: /proc, cgroups, process groups")
def test_a_cgroup_search_that_raises_still_writes_the_lines_with_no_counter(
    tmp_path: Path, engine_http: int
) -> None:
    """As a process, with find_cgroup made to raise on its first line: the start line and
    the `s` lines are still written, the start line names the error in
    cgroup_facts.search_err, and every `s` line's cg_cpu is null (not found, never 0)."""
    first = '    facts: dict[str, Any] = {"proc_cgroup": None, "proc_cgroup_cut": False}\n'
    source = scripts.sampler_source()
    assert source.count(first) == 1
    planted = source.replace(first, '    raise ValueError("planted")\n' + first)
    lines = _run_sampler(tmp_path, engine_http, refuse="none.such", source=planted)
    start, stop = lines[0], lines[-1]
    assert start["kind"] == "start" and start["cgroup"] == {} and start["cpu_quota"] == {}
    assert start["cgroup_facts"] == {"search_err": "ValueError: planted"}
    samples = [x for x in lines if x.get("kind") == "s"]
    assert len(samples) >= 3 and all(x["cg_cpu"] is None for x in samples)
    assert all(x["cg_mem"] is None and x["psi"] is None for x in samples)
    assert stop["kind"] == "stop" and stop["why"] == "the engine is gone"


def test_the_schedule_never_bursts_after_a_late_line() -> None:
    """`next_slot`: on time, a second on; late by under a second, still the old schedule
    (the next slot is a second after the last one, not after the wake); late by a second
    or more, a second from now. Every two slots are at least a second apart."""
    assert ps.next_slot(10.0, 10.2) == 11.0
    assert ps.next_slot(10.0, 10.9) == 11.0
    assert ps.next_slot(10.0, 11.0) == 12.0
    assert ps.next_slot(10.0, 13.5) == 14.5
    slot, now = 0.0, 0.0
    for late in (0.0, 0.6, 0.0, 2.5, 0.99, 0.0, 1.0):
        now = max(now, slot) + late
        nxt = ps.next_slot(slot, now)
        assert nxt - slot >= ps.EVERY_S and nxt > now
        slot = nxt


@pytest.mark.skipif(not LINUX or BASH is None, reason="Linux: /proc, cgroups, process groups")
def test_an_older_driver_falls_back_to_the_throttle_reasons_name(
    tmp_path: Path, engine_http: int
) -> None:
    lines = _run_sampler(tmp_path, engine_http, refuse="clocks_event_reasons.active")
    named = [x["smi_fields"] for x in lines if "smi_fields" in x]
    assert named and named[0][-1] == "clocks_throttle_reasons.active"
    full = [x for x in lines if x.get("kind") == "s" and x.get("gpu")]
    assert full[0]["gpu"][0]["reasons"] == "0x0000000000000004"


# ---------------------------------------------------------------------------- part 3: host facts

CPUINFO_X86 = """processor\t: 0
vendor_id\t: AuthenticAMD
model name\t: AMD EPYC 9354 32-Core Processor
cpu MHz\t\t: 3249.998

processor\t: 1
vendor_id\t: AuthenticAMD
model name\t: AMD EPYC 9354 32-Core Processor
cpu MHz\t\t: 1500.000
"""

CPUINFO_ARM = """processor\t: 0
BogoMIPS\t: 2000.00
CPU part\t: 0xd4f

processor\t: 1
BogoMIPS\t: 2000.00
CPU part\t: 0xd4f
"""


def test_the_hosts_cpu_model_and_mhz() -> None:
    assert ps.cpu_facts(CPUINFO_X86) == {
        "model": "AMD EPYC 9354 32-Core Processor",
        "models": 1,
        "cpus": 2,
        "mhz_min": 1500.0,
        "mhz_max": 3249.998,
        "mhz_mean": 2375.0,
    }
    # An arm64 host names no model and no MHz: null, never a guess.
    assert ps.cpu_facts(CPUINFO_ARM) == {
        "model": None,
        "models": 0,
        "cpus": 2,
        "mhz_min": None,
        "mhz_max": None,
        "mhz_mean": None,
    }
    assert ps.cpu_facts("") is None


def test_only_the_allowed_runpod_variables_reach_the_start_line() -> None:
    environ = {
        "RUNPOD_DC_ID": "US-TX-3",
        "RUNPOD_POD_ID": "fakepod000001",
        "RUNPOD_POD_HOSTNAME": "fakepod000001-64410b5e",
        "RUNPOD_GPU_COUNT": "1",
        "RUNPOD_CPU_COUNT": "16",
        "RUNPOD_API_KEY": "rpa_SECRETSECRETSECRET",
        "RUNPOD_PUBLIC_IP": "203.0.113.9",
        "RUNPOD_TCP_PORT_22": "22022",
        "PUBLIC_KEY": "ssh-ed25519 AAAA",
        "RUNPOD_VOLUME_ID": "",
    }
    assert ps.pod_env(environ) == {
        "RUNPOD_DC_ID": "US-TX-3",
        "RUNPOD_POD_ID": "fakepod000001",
        "RUNPOD_POD_HOSTNAME": "fakepod000001-64410b5e",
        "RUNPOD_GPU_COUNT": "1",
        "RUNPOD_CPU_COUNT": "16",
    }


def test_serve_engine_passes_exactly_the_allowed_names() -> None:
    """serve_engine (root) reads the allowed names from PID 1's environment and hands them
    to the sampler; its list is the sampler's own."""
    text = (Path(ps.__file__).parent / "serve_engine.sh").read_text()
    m = re.search(r"^  for name in ((?:RUNPOD_\w+ ?)+); do$", text, re.M)
    assert m, "serve_engine's allow-list loop"
    assert tuple(m.group(1).split()) == ps.POD_ENV_ALLOW


def test_gpu_facts_name_each_gpu_and_null_a_refused_field() -> None:
    answers: dict[str, str | None] = {
        "uuid": "0, GPU-1b2c\n1, GPU-3d4e\n",
        "pci.bus_id": "0, 00000000:01:00.0\n1, 00000000:41:00.0\n",
        "power.limit": "0, 350.00\n1, [N/A]\n",
        "enforced.power.limit": "0, 350.00\n1, 300.00\n",
        "clocks.max.sm": None,  # the driver refused the field
    }
    assert ps.gpu_facts_rows(answers) == [
        {
            "index": 0,
            "uuid": "GPU-1b2c",
            "pci.bus_id": "00000000:01:00.0",
            "power.limit": 350.0,
            "enforced.power.limit": 350.0,
            "clocks.max.sm": None,
        },
        {
            "index": 1,
            "uuid": "GPU-3d4e",
            "pci.bus_id": "00000000:41:00.0",
            "power.limit": None,
            "enforced.power.limit": 300.0,
            "clocks.max.sm": None,
        },
    ]
    assert ps.gpu_facts_rows({f: None for f in ps.SMI_FACTS}) is None


@pytest.mark.skipif(not LINUX or BASH is None, reason="Linux: /proc, cgroups, process groups")
def test_the_start_line_names_the_gpu_the_cpu_and_the_pod(tmp_path: Path, engine_http: int) -> None:
    env = {
        "PATH": "/usr/bin:/bin",
        "RUNPOD_DC_ID": "EU-RO-1",
        "RUNPOD_POD_ID": "fakepod000002",
        "RUNPOD_API_KEY": "rpa_NEVERWRITTENNEVERWRITTEN",
    }
    # This driver does not know clocks.max.sm: the one query fails, then each field alone.
    lines = _run_sampler(tmp_path, engine_http, refuse="clocks.max.sm", env=env)
    start = lines[0]
    assert start["kind"] == "start" and start["version"] == ps.VERSION == 3
    assert set(start["cgroup_facts"]) == FACT_KEYS
    assert start["gpu_facts"] == [
        {
            "index": i,
            "uuid": 40 + i,  # the stand-in prints numbers; a real uuid is text
            "pci.bus_id": 40 + i,
            "power.limit": 40 + i,
            "enforced.power.limit": 40 + i,
            "clocks.max.sm": None,
        }
        for i in (0, 1)
    ]
    assert start["gpu_facts_err"] is None
    assert start["pod_env"] == {"RUNPOD_DC_ID": "EU-RO-1", "RUNPOD_POD_ID": "fakepod000002"}
    assert start["cpu"] is not None and start["cpu"]["cpus"] >= 1
    assert "rpa_NEVER" not in json.dumps(lines)
    # The loop still runs: the facts never take the place of the samples.
    assert [x for x in lines if x.get("kind") == "s" and x.get("gpu")]


# ---------------------------------------------------------------------------- part 3: pause


def _children(pid: int) -> dict[int, str]:
    """pid -> command name of the processes whose parent is `pid`."""
    out: dict[int, str] = {}
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            text = Path(f"/proc/{p}/stat").read_text()
        except OSError:
            continue
        comm = text[text.find("(") + 1 : text.rfind(")")]
        rest = text[text.rfind(")") + 2 :].split()
        if int(rest[1]) == pid and rest[0] not in ("Z", "X"):
            out[int(p)] = comm
    return out


def _wait_for(what: str, check: Any, deadline: float) -> Any:
    while True:
        got = check()
        if got:
            return got
        assert time.monotonic() < deadline, f"not seen in {WAIT_S} s: {what}"
        time.sleep(0.1)


@pytest.mark.skipif(not LINUX or BASH is None, reason="Linux: /proc, signals, process groups")
def test_sigusr1_pauses_all_sampling_and_sigusr2_resumes_it(
    tmp_path: Path, engine_http: int
) -> None:
    smi = tmp_path / "nvidia-smi"
    smi.write_text(FAKE_SMI.replace("@REFUSE@", "none.such"))
    smi.chmod(0o755)
    out = tmp_path / "out"
    out.mkdir()
    home = tmp_path / "engine-home"
    home.mkdir()
    engine = subprocess.Popen(["sleep", "600"], start_new_session=True)
    argv = [sys.executable, "-I", "-c", scripts.sampler_source()]
    argv += ["--engine-pid", str(engine.pid), "--port", str(engine_http), "--out", str(out)]
    argv += ["--smi", str(smi), "--watch", str(home)]
    sampler = subprocess.Popen(argv, stderr=subprocess.PIPE, text=True)
    path = out / ps.FILE_NAME
    deadline = time.monotonic() + WAIT_S

    def full() -> list[dict[str, Any]]:
        return [x for x in _lines(path) if x.get("kind") == "s" and x.get("gpu") and x.get("vllm")]

    def smi_child() -> list[int]:
        return [p for p, comm in _children(sampler.pid).items() if comm == "nvidia-smi"]

    try:
        _wait_for("two full lines", lambda: len(full()) >= 2, deadline)
        [before] = _wait_for("the nvidia-smi loop", smi_child, deadline)
        sampler.send_signal(signal.SIGUSR1)
        sampler.send_signal(signal.SIGUSR1)  # no change: no second line
        _wait_for(
            "the pause line", lambda: any(x.get("kind") == "pause" for x in _lines(path)), deadline
        )
        # Its nvidia-smi is terminated, not only no longer read.
        _wait_for("the nvidia-smi loop gone", lambda: not smi_child(), deadline)
        written = home / "during-the-pause.bin"
        written.write_bytes(b"x")
        # Nothing is sampled while paused: watched for two of its seconds and more.
        paused_at = time.monotonic()
        while time.monotonic() - paused_at < 2.5 * ps.EVERY_S:
            lines = _lines(path)
            i = next(k for k, x in enumerate(lines) if x.get("kind") == "pause")
            assert not [x for x in lines[i + 1 :] if x.get("kind") == "s"], lines[i:]
            assert not smi_child()
            time.sleep(0.1)
        sampler.send_signal(signal.SIGUSR2)
        [after] = _wait_for("a new nvidia-smi loop", smi_child, deadline)
        assert after != before

        def resumed() -> bool:
            lines = _lines(path)
            k = next((n for n, x in enumerate(lines) if x.get("paused") is False), None)
            return k is not None and any(
                x.get("kind") == "s" and x.get("gpu") and x.get("vllm") for x in lines[k:]
            )

        _wait_for("full lines after the resume", resumed, deadline)
        _wait_for(
            "the file written in the pause, named after it",
            lambda: any(
                p.endswith("during-the-pause.bin")
                for x in _lines(path)
                for _, _, p in x.get("new_files", {}).get("newest", [])
            ),
            deadline,
        )
        assert sampler.poll() is None
    finally:
        os.killpg(engine.pid, signal.SIGKILL)
        engine.wait(10)
    assert sampler.wait(WAIT_S) == 0
    lines = _lines(path)
    pauses = [x for x in lines if x.get("kind") == "pause"]
    assert [x["paused"] for x in pauses] == [True, False]
    assert all(set(x) == {"kind", "paused", "t"} for x in pauses)
    i, j = (lines.index(x) for x in pauses)
    assert not [x for x in lines[i:j] if x.get("kind") == "s"]
    # The first line after the resume repeats no reading from before the pause.
    first = next(x for x in lines[j:] if x.get("kind") == "s")
    assert first["vllm_t"] is None or first["vllm_t"] > pauses[0]["t"]
    assert lines[-1]["kind"] == "stop" and lines[-1]["why"] == "the engine is gone"


# ---------------------------------------------------------------------------- the cgroup search

PID = 4242
FACT_KEYS = {
    "proc_cgroup",
    "proc_cgroup_cut",
    "proc_cgroup_err",
    "mountinfo_err",
    "mounts_total",
    "mounts_bad",
    "mounts",
    "sys_fs_cgroup",
    "cgroup_ns_self",
    "cgroup_ns_self_err",
    "cgroup_ns_engine",
    "cgroup_ns_engine_err",
    "kernel",
    "view",
    "hierarchies",
    "dirs",
    "files_err",
    "quota_levels",
    "quota_above",
    "quota_nearest_set",
    "texts_cut",
    "facts_cut",
}
ROOT_MOUNT = "1 0 0:31 / / rw,relatime master:1 - overlay overlay rw,lowerdir=/l"
CPU_STAT = "nr_periods 10\nnr_throttled 3\nthrottled_time 900\n"
# A host root cgroup's cpu.stat: its nr_throttled never rises (the false-zero hazard).
HOST_ROOT_STAT = "nr_periods 0\nnr_throttled 0\nthrottled_time 0\n"
V1_TRIAL = (
    "12:cpuset:/docker/x\n5:memory:/docker/x\n4:cpu,cpuacct:/docker/x\n1:name=systemd:/docker/x\n"
)
NO_DIR = "no checked directory lists the engine pid"


def _mount(i: int, mp: str, fstype: str, super_: str, root: str = "/") -> str:
    """One mountinfo line (id `i`, parent 1)."""
    return f"{i} 1 0:{i} {root} {mp} rw,nosuid,relatime shared:{i} - {fstype} {fstype} {super_}"


class Tree:
    """A fake /proc and /sys/fs/cgroup under a test's tmp_path (LF line endings)."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def put(self, path: str, text: str) -> None:
        p = self.root / path.lstrip("/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())

    def cgroup(self, text: str) -> None:
        self.put(f"/proc/{PID}/cgroup", text)

    def mountinfo(self, *lines: str) -> None:
        self.put("/proc/self/mountinfo", "\n".join((ROOT_MOUNT, *lines)) + "\n")

    def cg_dir(self, d: str, files: dict[str, str], procs: str | None = f"1\n{PID}\n77\n") -> None:
        """A cgroup directory: its files, and a cgroup.procs listing the engine (None: none)."""
        if procs is not None:
            self.put(f"{d}/cgroup.procs", procs)
        for name, text in files.items():
            self.put(f"{d}/{name}", text)

    def path(self, p: str) -> str:
        return str(self.root) + p


@pytest.fixture
def tree(tmp_path: Path) -> Tree:
    return Tree(tmp_path)


def _find(
    monkeypatch: pytest.MonkeyPatch, tree: Tree, kernel: Any = lambda: "6.8.0-fake"
) -> tuple[dict[str, str], dict[str, Any]]:
    """find_cgroup on the fake tree, as uid 10003; the kernel release from `kernel`."""
    monkeypatch.setattr(ps, "kernel_release", kernel)
    monkeypatch.setattr(os, "getuid", lambda: 10003, raising=False)
    cg, facts = ps.find_cgroup(PID, fs_root=str(tree.root))
    assert set(facts) == FACT_KEYS
    assert json.dumps(facts).isascii()
    return cg, facts


def _v2_ns(tree: Tree, files: dict[str, str] | None = None) -> None:
    """cgroup v2 with a cgroup namespace: the engine at the view's root."""
    tree.cgroup("0::/\n")
    tree.mountinfo(_mount(30, "/sys/fs/cgroup", "cgroup2", "rw,nsdelegate"))
    tree.cg_dir(
        "/sys/fs/cgroup",
        files
        if files is not None
        else {
            "cpu.stat": CPU_STAT,
            "cpu.max": "1360000 100000\n",
            "cgroup.controllers": "cpuset cpu io memory pids\n",
            "memory.current": "1000\n",
            "cpu.pressure": "some avg10=0.00 avg60=0.00 avg300=0.00 total=1\n",
        },
    )


def test_v2_with_a_namespace_reads_the_engines_cgroup_at_the_mount_point(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    _v2_ns(tree)
    cg, facts = _find(monkeypatch, tree)
    assert cg["cpu.stat"] == tree.path("/sys/fs/cgroup/cpu.stat")
    assert cg["memory"] == tree.path("/sys/fs/cgroup/memory.current")
    assert cg["cpu.pressure"] == tree.path("/sys/fs/cgroup/cpu.pressure")
    assert (ps.read(cg["cpu.max"]) or "").strip() == "1360000 100000"  # the start's cpu_quota
    assert facts["dirs"] == dict.fromkeys(("cpu", "memory", "cpuset", "pressure"), "/sys/fs/cgroup")
    assert facts["hierarchies"] == [
        {
            "line": "0::/",
            "domains": ["cpu", "memory", "cpuset", "pressure"],
            "candidates": [{"mount_id": 30, "dir": "/sys/fs/cgroup", "member": "yes"}],
            "dir": "/sys/fs/cgroup",
            "refused": None,
            "controllers_file": "cpuset cpu io memory pids",
        }
    ]
    assert facts["quota_levels"] == [
        {
            "levels_up": 0,
            "dir": "/sys/fs/cgroup",
            "cpu.max": "1360000 100000",
            "cfs_quota": None,
            "cfs_period": None,
            "err": None,
        }
    ]
    assert facts["quota_nearest_set"] == {
        "levels_up": 0,
        "dir": "/sys/fs/cgroup",
        "text": "1360000 100000",
    }
    assert facts["quota_above"] == (
        "/sys/fs/cgroup shows the root of this view's hierarchy"
        " (with cgroup_ns_self naming the namespace)"
    )
    assert facts["files_err"]["cpuset"] == (
        "cpuset.cpus.effective: FileNotFoundError; cpuset.effective_cpus: FileNotFoundError;"
        " cpuset.cpus: FileNotFoundError"
    )
    assert "cfs_quota" not in cg and facts["files_err"]["cfs_quota"].endswith("FileNotFoundError")
    assert facts["sys_fs_cgroup"]["mount_id"] == 30
    assert facts["sys_fs_cgroup"]["fstype"] == "cgroup2"
    assert facts["proc_cgroup"] == "0::/\n" and facts["proc_cgroup_err"] is None
    assert facts["mountinfo_err"] is None and facts["mounts_bad"] == 0
    assert [m["id"] for m in facts["mounts"]] == [1, 30] and facts["mounts_total"] == 2
    assert facts["mounts"][1] == {
        "id": 30,
        "parent": 1,
        "dev": "0:30",
        "root": "/",
        "mount_point": "/sys/fs/cgroup",
        "fstype": "cgroup2",
        "source": "cgroup2",
        "super": "rw,nsdelegate",
        "visible": True,
    }
    assert facts["view"] == "uid 10003: the engine user's view; root's view is not recorded"
    assert facts["kernel"] == "6.8.0-fake"
    assert facts["texts_cut"] == 0 and facts["facts_cut"] == []


SCOPE = "/system.slice/docker-x.scope"


def _v2_whole_tree(tree: Tree, scope_dir: bool) -> None:
    """cgroup v2 without a namespace, the whole tree visible: the host root at the mount
    point (its cgroup.procs even lists the engine pid, as a root's list may in a fake)."""
    tree.cgroup(f"0::{SCOPE}\n")
    tree.mountinfo(_mount(30, "/sys/fs/cgroup", "cgroup2", "rw"))
    tree.cg_dir("/sys/fs/cgroup", {"cpu.stat": HOST_ROOT_STAT, "memory.current": "9\n"})
    if scope_dir:
        tree.cg_dir(f"/sys/fs/cgroup{SCOPE}", {"cpu.stat": CPU_STAT, "cpu.max": "max 100000\n"})


def test_v2_without_a_namespace_reads_the_scope_never_the_host_root(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    _v2_whole_tree(tree, scope_dir=True)
    cg, facts = _find(monkeypatch, tree)
    assert cg["cpu.stat"] == tree.path(f"/sys/fs/cgroup{SCOPE}/cpu.stat")
    assert ps.parse_flat(ps.read(cg["cpu.stat"]) or "")["nr_throttled"] == 3
    assert facts["dirs"]["cpu"] == f"/sys/fs/cgroup{SCOPE}"
    assert "memory" not in cg  # the scope has none; the host root's is never taken
    assert [x["dir"] for x in facts["quota_levels"]] == [
        f"/sys/fs/cgroup{SCOPE}",
        "/sys/fs/cgroup/system.slice",
        "/sys/fs/cgroup",
    ]


def test_v2_false_zero_the_scope_missing_from_the_view_is_not_read(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    """THE FALSE-ZERO TEST (v2): the engine's directory is absent from the view, and the
    host root's cpu.stat (nr_throttled 0, never rising) sits at the mount point: nothing
    is read, so the s lines carry cg_cpu null (not read), never a zero rise."""
    _v2_whole_tree(tree, scope_dir=False)
    cg, facts = _find(monkeypatch, tree)
    assert cg == {}
    assert facts["dirs"] == dict.fromkeys(("cpu", "memory", "cpuset", "pressure"))
    [h] = facts["hierarchies"]
    assert h["candidates"] == [
        {"mount_id": 30, "dir": f"/sys/fs/cgroup{SCOPE}", "member": "FileNotFoundError"}
    ]
    # The directory is not there: a check that could not be made, never "read, not listed".
    absent = "the membership check could not be made (FileNotFoundError)"
    assert h["dir"] is None and h["refused"] == absent
    assert facts["files_err"]["cpu.stat"] == f"no checked directory for cpu: {absent}"
    assert facts["quota_levels"] == [] and facts["quota_nearest_set"] is None
    assert facts["quota_above"] is None


def test_v2_without_a_namespace_a_bind_mounted_subtree_is_the_mount_point(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree.cgroup(f"0::{SCOPE}\n")
    tree.mountinfo(_mount(30, "/sys/fs/cgroup", "cgroup2", "rw", root=SCOPE))
    tree.cg_dir("/sys/fs/cgroup", {"cpu.stat": CPU_STAT})
    cg, facts = _find(monkeypatch, tree)
    assert cg["cpu.stat"] == tree.path("/sys/fs/cgroup/cpu.stat")
    assert facts["quota_above"] == (
        f"the mount's root is cgroup {SCOPE}: nothing above /sys/fs/cgroup is visible"
    )


def _v1_trial(tree: Tree, hybrid: bool) -> None:
    """The trial pod's likely layout: cgroup v1 (Docker) without a cgroup namespace, a tmpfs
    at /sys/fs/cgroup, each hierarchy mounted with root /docker/x."""
    tree.cgroup(V1_TRIAL + ("0::/\n" if hybrid else ""))
    tree.mountinfo(
        _mount(20, "/sys/fs/cgroup", "tmpfs", "rw,mode=755"),
        _mount(21, "/sys/fs/cgroup/systemd", "cgroup", "rw,xattr,name=systemd", "/docker/x"),
        _mount(22, "/sys/fs/cgroup/cpu,cpuacct", "cgroup", "rw,cpu,cpuacct", "/docker/x"),
        _mount(23, "/sys/fs/cgroup/memory", "cgroup", "rw,memory", "/docker/x"),
        _mount(24, "/sys/fs/cgroup/cpuset", "cgroup", "rw,cpuset", "/docker/x"),
    )
    tree.cg_dir(
        "/sys/fs/cgroup/cpu,cpuacct",
        {
            "cpu.stat": CPU_STAT,
            "cpu.cfs_quota_us": "1600000\n",
            "cpu.cfs_period_us": "100000\n",
        },
    )
    tree.cg_dir(
        "/sys/fs/cgroup/memory",
        {"memory.usage_in_bytes": "5\n", "memory.limit_in_bytes": "9\n", "memory.failcnt": "0\n"},
    )
    tree.cg_dir(
        "/sys/fs/cgroup/cpuset", {"cpuset.effective_cpus": "0-15\n", "cpuset.cpus": "0-15\n"}
    )
    tree.cg_dir("/sys/fs/cgroup/systemd", {})


@pytest.mark.parametrize("hybrid", [False, True], ids=["v1", "v1-and-0::/"])
def test_v1_without_a_namespace_the_trial_pods_likely_layout(
    tree: Tree, monkeypatch: pytest.MonkeyPatch, hybrid: bool
) -> None:
    _v1_trial(tree, hybrid)
    cg, facts = _find(monkeypatch, tree)
    cpu = "/sys/fs/cgroup/cpu,cpuacct"
    assert cg["cpu.stat"] == tree.path(f"{cpu}/cpu.stat")
    assert (ps.read(cg["cfs_quota"]) or "").strip() == "1600000"
    assert cg["memory"] == tree.path("/sys/fs/cgroup/memory/memory.usage_in_bytes")
    assert cg["memory_max"] == tree.path("/sys/fs/cgroup/memory/memory.limit_in_bytes")
    assert cg["cpuset"] == tree.path("/sys/fs/cgroup/cpuset/cpuset.effective_cpus")
    assert facts["dirs"] == {
        "cpu": cpu,
        "memory": "/sys/fs/cgroup/memory",
        "cpuset": "/sys/fs/cgroup/cpuset",
        "pressure": cpu,
    }
    lines = [h["line"] for h in facts["hierarchies"]]
    assert lines == ["12:cpuset:/docker/x", "5:memory:/docker/x", "4:cpu,cpuacct:/docker/x"] + (
        ["0::/"] if hybrid else []
    )
    if hybrid:
        assert facts["hierarchies"][-1]["refused"] == "no visible cgroup2 mount"
    assert facts["quota_levels"] == [
        {
            "levels_up": 0,
            "dir": cpu,
            "cpu.max": None,
            "cfs_quota": "1600000",
            "cfs_period": "100000",
            "err": None,
        }
    ]
    assert facts["quota_above"] == (
        f"the mount's root is cgroup /docker/x: nothing above {cpu} is visible"
    )
    assert facts["quota_nearest_set"] == {
        "levels_up": 0,
        "dir": cpu,
        "text": "cfs_quota_us 1600000, cfs_period_us 100000",
    }
    assert facts["sys_fs_cgroup"] == {
        "mount_id": 20,
        "fstype": "tmpfs",
        "entries": ["cpu,cpuacct", "cpuset", "memory", "systemd"],
        "entries_total": 4,
        "entries_err": None,
    }
    assert [m["id"] for m in facts["mounts"]] == [1, 20, 21, 22, 23, 24]
    # The old search's candidates are not there and not needed.
    assert not (tree.root / "sys/fs/cgroup/cpu,cpuacct/docker/x").exists()


@pytest.mark.parametrize("sub_dir", [True, False], ids=["sub-dir", "sub-dir-absent"])
def test_v1_whole_tree_visible_reads_the_docker_dir_never_the_host_root(
    tree: Tree, monkeypatch: pytest.MonkeyPatch, sub_dir: bool
) -> None:
    """v1 with the whole tree visible (mount root /): the engine's sub-directory is
    chosen; without it nothing is read (THE SECOND FALSE-ZERO TEST: the host root's
    cpu.stat at the mount point, nr_throttled 0, is never used)."""
    mp = "/sys/fs/cgroup/cpu,cpuacct"
    tree.cgroup("4:cpu,cpuacct:/docker/x\n")
    tree.mountinfo(_mount(22, mp, "cgroup", "rw,cpu,cpuacct"))
    tree.cg_dir(mp, {"cpu.stat": HOST_ROOT_STAT, "cpu.cfs_quota_us": "-1\n"})
    tree.cg_dir(f"{mp}/docker", {"cpu.cfs_quota_us": "-1\n"}, procs=None)
    if sub_dir:
        tree.cg_dir(f"{mp}/docker/x", {"cpu.stat": CPU_STAT, "cpu.cfs_quota_us": "-1\n"})
    cg, facts = _find(monkeypatch, tree)
    [h] = facts["hierarchies"]
    if sub_dir:
        assert cg["cpu.stat"] == tree.path(f"{mp}/docker/x/cpu.stat")
        assert [x["dir"] for x in facts["quota_levels"]] == [f"{mp}/docker/x", f"{mp}/docker", mp]
        assert [x["cfs_quota"] for x in facts["quota_levels"]] == ["-1", "-1", "-1"]
        assert facts["quota_nearest_set"] is None
        assert facts["quota_above"].startswith(f"{mp} shows the root of this view's hierarchy")
    else:
        assert cg == {}
        assert h["candidates"] == [
            {"mount_id": 22, "dir": f"{mp}/docker/x", "member": "FileNotFoundError"}
        ]
        assert facts["dirs"]["cpu"] is None and facts["quota_levels"] == []


def test_v1_with_a_namespace_reads_the_mount_point(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    mp = "/sys/fs/cgroup/cpu,cpuacct"
    tree.cgroup("4:cpu,cpuacct:/\n")
    tree.mountinfo(_mount(22, mp, "cgroup", "rw,cpu,cpuacct"))
    tree.cg_dir(mp, {"cpu.stat": CPU_STAT})
    cg, facts = _find(monkeypatch, tree)
    assert cg["cpu.stat"] == tree.path(f"{mp}/cpu.stat") and facts["dirs"]["cpu"] == mp


@pytest.mark.parametrize("v1_member", [True, False], ids=["v1-cpu-checked", "v1-cpu-refused"])
def test_hybrid_takes_cpu_from_v1_never_from_the_unified_dir(
    tree: Tree, monkeypatch: pytest.MonkeyPatch, v1_member: bool
) -> None:
    """On a hybrid host the cpu controller sits on v1: cpu.stat comes from that hierarchy
    only (the unified cpu.stat has no nr_throttled), even when v1's is refused: then no
    counter rather than a wrong one. Pressure comes from the unified directory."""
    v1, uni = "/sys/fs/cgroup/cpu,cpuacct", "/sys/fs/cgroup/unified"
    tree.cgroup("4:cpu,cpuacct:/docker/x\n0::/docker/x\n")
    tree.mountinfo(
        _mount(20, "/sys/fs/cgroup", "tmpfs", "rw,mode=755"),
        _mount(22, v1, "cgroup", "rw,cpu,cpuacct", "/docker/x"),
        _mount(25, uni, "cgroup2", "rw,nsdelegate", "/docker/x"),
    )
    tree.cg_dir(v1, {"cpu.stat": CPU_STAT}, procs=f"{PID}\n" if v1_member else "1\n")
    tree.cg_dir(
        uni,
        {
            "cpu.stat": "usage_usec 5\nuser_usec 3\nsystem_usec 2\n",
            "cpu.pressure": "some avg10=0.00 avg60=0.00 avg300=0.00 total=1\n",
        },
    )
    cg, facts = _find(monkeypatch, tree)
    assert cg["cpu.pressure"] == tree.path(f"{uni}/cpu.pressure")
    assert facts["dirs"]["pressure"] == uni
    if v1_member:
        assert cg["cpu.stat"] == tree.path(f"{v1}/cpu.stat")
    else:
        assert "cpu.stat" not in cg and facts["dirs"]["cpu"] is None
        assert facts["files_err"]["cpu.stat"] == f"no checked directory for cpu: {NO_DIR}"
        assert facts["hierarchies"][0]["candidates"][0]["member"] == "no"


def test_separate_cpu_and_cpuacct_hierarchies_read_cpu_stat_from_cpu(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree.cgroup("3:cpuacct:/\n4:cpu:/\n")
    tree.mountinfo(
        _mount(26, "/sys/fs/cgroup/cpuacct", "cgroup", "rw,cpuacct"),
        _mount(27, "/sys/fs/cgroup/cpu", "cgroup", "rw,cpu"),
    )
    tree.cg_dir("/sys/fs/cgroup/cpuacct", {"cpu.stat": HOST_ROOT_STAT})
    tree.cg_dir("/sys/fs/cgroup/cpu", {"cpu.stat": CPU_STAT})
    cg, facts = _find(monkeypatch, tree)
    assert cg["cpu.stat"] == tree.path("/sys/fs/cgroup/cpu/cpu.stat")
    assert [h["line"] for h in facts["hierarchies"]] == ["4:cpu:/"]  # cpuacct alone: no domain


def test_membership_no_or_unreadable_is_refused_and_v1_tasks_count(
    tree: Tree, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Read, and the pid is not listed (4242 is not 42420).
    _v2_ns(tree)
    tree.put("/sys/fs/cgroup/cgroup.procs", "1\n42420\n")
    cg, facts = _find(monkeypatch, tree)
    assert cg == {} and facts["hierarchies"][0]["candidates"][0]["member"] == "no"
    assert facts["hierarchies"][0]["refused"] == NO_DIR
    # Not readable by the engine uid (the read helper refuses that one path; never a
    # chmod, so the test holds as root too): refused, not taken on the path rule alone.
    tree.put("/sys/fs/cgroup/cgroup.procs", f"{PID}\n")
    real = ps.read_bounded

    def refusing(path: str, limit: int = ps.CG_READ_MAX_BYTES) -> str:
        if path.endswith("/sys/fs/cgroup/cgroup.procs"):
            raise PermissionError(13, "Permission denied", path)
        return real(path, limit)

    monkeypatch.setattr(ps, "read_bounded", refusing)
    cg, facts = _find(monkeypatch, tree)
    assert cg == {} and facts["hierarchies"][0]["candidates"][0]["member"] == "PermissionError"
    could_not = "the membership check could not be made (PermissionError)"
    assert facts["hierarchies"][0]["refused"] == could_not
    assert facts["files_err"]["cpu.stat"] == f"no checked directory for cpu: {could_not}"
    monkeypatch.setattr(ps, "read_bounded", real)
    # v1 with no cgroup.procs, and tasks listing the pid: accepted.
    v1 = Tree(tmp_path / "v1")
    v1.cgroup("4:cpu,cpuacct:/\n")
    v1.mountinfo(_mount(22, "/sys/fs/cgroup/cpu,cpuacct", "cgroup", "rw,cpu,cpuacct"))
    v1.cg_dir("/sys/fs/cgroup/cpu,cpuacct", {"cpu.stat": CPU_STAT, "tasks": f"{PID}\n"}, None)
    cg, _ = _find(monkeypatch, v1)
    assert cg["cpu.stat"] == v1.path("/sys/fs/cgroup/cpu,cpuacct/cpu.stat")


def test_a_read_past_its_bound_is_named(tmp_path: Path) -> None:
    (tmp_path / "f").write_bytes(b"12345")
    assert ps.read_bounded(str(tmp_path / "f"), limit=5) == "12345"
    with pytest.raises(ps.ReadCut) as e:
        ps.read_bounded(str(tmp_path / "f"), limit=4)
    assert ps.err_name(e.value) == "cut at the read bound"


def test_a_membership_check_not_made_is_never_read_as_not_listed(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A cut cgroup.procs, or one check of two refused, is named as a check that could not
    be made, never as a directory that was read and does not list the engine pid."""
    _v2_ns(tree)
    real = ps.read_bounded
    fail: dict[str, OSError] = {}

    def reading(path: str, limit: int = ps.CG_READ_MAX_BYTES) -> str:
        for end, e in fail.items():
            if path.endswith(end):
                raise e
        return real(path, limit)

    monkeypatch.setattr(ps, "read_bounded", reading)
    fail["/sys/fs/cgroup/cgroup.procs"] = ps.ReadCut("cut at the read bound")
    cg, facts = _find(monkeypatch, tree)
    [h] = facts["hierarchies"]
    assert cg == {} and h["candidates"][0]["member"] == "cut at the read bound"
    cut = "the membership check could not be made (cut at the read bound)"
    assert h["refused"] == cut
    assert facts["files_err"]["cpu.stat"] == f"no checked directory for cpu: {cut}"
    # Two candidates for the line: one read and not listing the pid, one refused.
    tree.mountinfo(
        _mount(30, "/sys/fs/cgroup", "cgroup2", "rw"), _mount(31, "/mnt/cg", "cgroup2", "rw")
    )
    tree.put("/sys/fs/cgroup/cgroup.procs", "1\n")
    fail.clear()
    fail["/mnt/cg/cgroup.procs"] = PermissionError(13, "Permission denied")
    cg, facts = _find(monkeypatch, tree)
    [h] = facts["hierarchies"]
    assert cg == {} and [c["member"] for c in h["candidates"]] == ["no", "PermissionError"]
    assert h["refused"] == (
        "the membership check could not be made for 1 of 2 checked directories"
        " (PermissionError); every other one was read and does not list the engine pid"
    )
    # Every check made, none listing the pid: the plain "no".
    assert ps.not_taken(["no", "no"]) == NO_DIR == ps.NOT_LISTED


def test_a_quota_with_a_digit_int_refuses_is_not_a_quota(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    """cpu.max holding U+00B2 (`str.isdigit` True, `int` refuses): the search goes on and
    names no quota, instead of raising."""
    _v2_ns(tree)
    tree.put("/sys/fs/cgroup/cpu.max", "² 100000\n")
    cg, facts = _find(monkeypatch, tree)
    assert cg["cpu.stat"] == tree.path("/sys/fs/cgroup/cpu.stat")
    assert facts["quota_levels"][0]["cpu.max"] == "² 100000"
    assert facts["quota_nearest_set"] is None
    assert [ps.ascii_int(x) for x in ("1360000", "²", "-1", "max", "")] == [
        1360000,
        None,
        None,
        None,
        None,
    ]


def test_a_search_that_raises_gives_no_cgroup_and_names_the_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An exception find_cgroup did not expect never ends the sampler: no cgroup file
    (so `cg_cpu` null, not found), the facts only `search_err`, one sampler.log line."""

    def boom(engine_pid: int, fs_root: str = "") -> Any:
        raise ValueError("odd host " + "x" * 400)

    monkeypatch.setattr(ps, "find_cgroup", boom)
    err = io.StringIO()
    cg, facts = ps.search_cgroup(PID, ps.Complaints(err))
    assert cg == {}
    assert facts == {"search_err": ("ValueError: odd host " + "x" * 400)[: ps.CG_TEXT_MAX]}
    assert len(facts["search_err"]) == ps.CG_TEXT_MAX
    assert " pod_sampler cgroup: ValueError: odd host x" in err.getvalue()


@pytest.mark.parametrize(
    ("proc_cgroup", "mounts", "refused"),
    [
        (  # the mount's root is not a component-wise prefix of the path
            "4:cpu,cpuacct:/docker/xy\n",
            [_mount(22, "/sys/fs/cgroup", "cgroup", "rw,cpu,cpuacct", "/docker/x")],
            "the engine's path is not under any visible mount's root",
        ),
        (  # outside the reader's cgroup namespace root
            "0::/../../system.slice/x.scope\n",
            [_mount(30, "/sys/fs/cgroup", "cgroup2", "rw")],
            "the engine's path is outside this reader's cgroup namespace root",
        ),
        (  # `..` in the mount's root
            "0::/\n",
            [_mount(30, "/sys/fs/cgroup", "cgroup2", "rw", "/../..")],
            "the engine's path is not under any visible mount's root",
        ),
        ("0::/\n", [], "no visible cgroup2 mount"),
        (  # shadowed: the same mount point mounted again later
            "0::/\n",
            [
                _mount(30, "/sys/fs/cgroup", "cgroup2", "rw"),
                _mount(31, "/sys/fs/cgroup", "tmpfs", "rw"),
            ],
            "no visible cgroup2 mount",
        ),
        (  # shadowed: a later mount on an ancestor
            "4:cpu,cpuacct:/\n",
            [
                _mount(22, "/sys/fs/cgroup", "cgroup", "rw,cpu,cpuacct"),
                _mount(31, "/sys/fs", "tmpfs", "rw"),
            ],
            "no visible cgroup cpu,cpuacct mount",
        ),
    ],
    ids=["not-a-prefix", "dotdot-in-path", "dotdot-in-root", "no-mount", "same-point", "ancestor"],
)
def test_refused_mappings_read_nothing(
    tree: Tree,
    monkeypatch: pytest.MonkeyPatch,
    proc_cgroup: str,
    mounts: list[str],
    refused: str,
) -> None:
    tree.cgroup(proc_cgroup)
    tree.mountinfo(*mounts)
    # Files at every place a fallback could read, the engine pid listed.
    tree.cg_dir("/sys/fs/cgroup", {"cpu.stat": HOST_ROOT_STAT})
    tree.cg_dir("/sys/fs/cgroup/docker/x", {"cpu.stat": HOST_ROOT_STAT})
    cg, facts = _find(monkeypatch, tree)
    assert cg == {}
    [h] = facts["hierarchies"]
    assert h["refused"] == refused and h["candidates"] == [] and h["dir"] is None
    if len(mounts) == 2:
        assert [m["visible"] for m in facts["mounts"][1:]] == [False, True]


def test_a_path_with_a_colon_maps_whole() -> None:
    mounts, bad = ps.parse_mountinfo(
        _mount(30, "/sys/fs/cgroup", "cgroup2", "rw") + "\nnot a line\n"
    )
    assert bad == 1
    [h] = ps.cgroup_map("0::/a:b\n", mounts)
    assert [d for _, d in h["cands"]] == ["/sys/fs/cgroup/a:b"] and h["refused"] is None


def test_an_octal_escaped_mount_point(tree: Tree, monkeypatch: pytest.MonkeyPatch) -> None:
    tree.cgroup("4:cpu,cpuacct:/\n")
    tree.mountinfo(_mount(22, "/sys/fs/cgroup/my\\040cg", "cgroup", "rw,cpu,cpuacct"))
    tree.cg_dir("/sys/fs/cgroup/my cg", {"cpu.stat": CPU_STAT})
    cg, facts = _find(monkeypatch, tree)
    assert cg["cpu.stat"] == tree.path("/sys/fs/cgroup/my cg/cpu.stat")
    assert facts["mounts"][1]["mount_point"] == "/sys/fs/cgroup/my cg"


def test_unreadable_proc_cgroup_or_mountinfo_reads_nothing(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    _v2_ns(tree)
    (tree.root / "proc" / str(PID) / "cgroup").unlink()
    cg, facts = _find(monkeypatch, tree)
    assert cg == {} and facts["hierarchies"] == []
    assert facts["proc_cgroup"] is None and facts["proc_cgroup_err"] == "FileNotFoundError"
    why = f"/proc/{PID}/cgroup not read: FileNotFoundError"
    assert facts["files_err"]["cpu.stat"] == f"no checked directory for cpu: {why}"
    _v2_ns(tree)
    (tree.root / "proc" / "self" / "mountinfo").unlink()
    cg, facts = _find(monkeypatch, tree)
    assert cg == {} and facts["mountinfo_err"] == "FileNotFoundError"
    assert facts["mounts"] == [] and facts["mounts_total"] == 0
    why = "/proc/self/mountinfo not read: FileNotFoundError"
    assert facts["files_err"]["cpu.stat"] == f"no checked directory for cpu: {why}"


@pytest.mark.parametrize("fstype", ["tmpfs", "fuse.lxcfs"])
def test_no_cgroup_mount_reads_nothing_and_records_what_is_there(
    tree: Tree, monkeypatch: pytest.MonkeyPatch, fstype: str
) -> None:
    """No fallback: with no cgroup mount visible, the engine-listing cpu.stat at
    /sys/fs/cgroup is never read; the mount that is there is on record."""
    tree.cgroup("4:cpu,cpuacct:/\n0::/\n")
    tree.mountinfo(_mount(20, "/sys/fs/cgroup", fstype, "rw"))
    tree.cg_dir("/sys/fs/cgroup", {"cpu.stat": HOST_ROOT_STAT})
    cg, facts = _find(monkeypatch, tree)
    assert cg == {}
    assert [h["refused"] for h in facts["hierarchies"]] == [
        "no visible cgroup cpu,cpuacct mount",
        "no visible cgroup2 mount",
    ]
    assert facts["mounts"][1]["fstype"] == fstype
    assert facts["sys_fs_cgroup"]["fstype"] == fstype and facts["sys_fs_cgroup"]["mount_id"] == 20
    assert facts["sys_fs_cgroup"]["entries"] == ["cgroup.procs", "cpu.stat"]


def test_the_quota_walk_names_the_nearest_quota_and_stays_in_the_mount(
    tree: Tree, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # The engine in /child; the quota one level up (the view's root).
    tree.cgroup("0::/child\n")
    tree.mountinfo(_mount(30, "/sys/fs/cgroup", "cgroup2", "rw"))
    tree.cg_dir("/sys/fs/cgroup", {"cpu.max": "1360000 100000\n"}, procs=None)
    tree.cg_dir("/sys/fs/cgroup/child", {"cpu.stat": CPU_STAT, "cpu.max": "max 100000\n"})
    _, facts = _find(monkeypatch, tree)
    assert [(x["dir"], x["cpu.max"]) for x in facts["quota_levels"]] == [
        ("/sys/fs/cgroup/child", "max 100000"),
        ("/sys/fs/cgroup", "1360000 100000"),
    ]
    assert facts["quota_nearest_set"] == {
        "levels_up": 1,
        "dir": "/sys/fs/cgroup",
        "text": "1360000 100000",
    }
    # No level has one.
    tree.put("/sys/fs/cgroup/cpu.max", "max 100000\n")
    _, facts = _find(monkeypatch, tree)
    assert facts["quota_nearest_set"] is None
    # Never above the mount point: a cpu.max above it is not read.
    t2 = Tree(tmp_path / "t2")
    t2.cgroup("0::/\n")
    t2.mountinfo(_mount(25, "/sys/fs/cgroup/unified", "cgroup2", "rw"))
    t2.cg_dir("/sys/fs/cgroup/unified", {"cpu.stat": CPU_STAT})
    t2.put("/sys/fs/cgroup/cpu.max", "5 100000\n")
    _, facts = _find(monkeypatch, t2)
    assert facts["quota_levels"] == [
        {
            "levels_up": 0,
            "dir": "/sys/fs/cgroup/unified",
            "cpu.max": None,
            "cfs_quota": None,
            "cfs_period": None,
            "err": "cpu.max: FileNotFoundError",
        }
    ]
    assert facts["quota_nearest_set"] is None
    # At most CG_QUOTA_LEVELS_MAX levels.
    t3 = Tree(tmp_path / "t3")
    deep = "/a/b/c/d/e/f/g/h/i"
    t3.cgroup(f"0::{deep}\n")
    t3.mountinfo(_mount(30, "/sys/fs/cgroup", "cgroup2", "rw"))
    t3.cg_dir(f"/sys/fs/cgroup{deep}", {"cpu.stat": CPU_STAT})
    t3.put("/sys/fs/cgroup/cpu.max", "7 100000\n")
    _, facts = _find(monkeypatch, t3)
    assert len(facts["quota_levels"]) == ps.CG_QUOTA_LEVELS_MAX == 8
    assert facts["quota_levels"][-1]["dir"] == "/sys/fs/cgroup/a/b"
    assert facts["quota_nearest_set"] is None


def test_namespace_and_kernel_facts_come_from_the_helpers(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    _v2_ns(tree)

    def links(path: str) -> str:
        if path.endswith("/proc/self/ns/cgroup"):
            return "cgroup:[4026531835]"
        raise PermissionError(13, "Permission denied", path)

    def no_kernel() -> str:
        raise OSError("no uname")

    monkeypatch.setattr(ps, "readlink", links)
    _, facts = _find(monkeypatch, tree, kernel=no_kernel)
    assert facts["cgroup_ns_self"] == "cgroup:[4026531835]" and facts["cgroup_ns_self_err"] is None
    assert facts["cgroup_ns_engine"] is None
    assert facts["cgroup_ns_engine_err"] == "PermissionError"
    assert facts["kernel"] is None


def test_the_facts_are_bounded(tree: Tree, monkeypatch: pytest.MonkeyPatch) -> None:
    # /proc/<pid>/cgroup over PROC_CGROUP_MAX_CHARS; more mounts than CG_MOUNTS_MAX; a
    # string over CG_TEXT_MAX.
    tree.cgroup("0::/" + "a" * 5000 + "\n")
    many = [_mount(100 + i, f"/sys/fs/cgroup/m{i}", "cgroup2", "rw") for i in range(60)]
    tree.mountinfo(*many, _mount(99, "/sys/fs/cgroup/long", "cgroup2", "rw," + "o" * 300))
    _, facts = _find(monkeypatch, tree)
    assert len(facts["proc_cgroup"]) == ps.PROC_CGROUP_MAX_CHARS and facts["proc_cgroup_cut"]
    assert facts["mounts_total"] == 62 and len(facts["mounts"]) == ps.CG_MOUNTS_MAX
    assert facts["texts_cut"] >= 1
    # Non-ASCII text escaped to 6 bytes a character: the byte bound, not the cut, holds.
    odd = "�" * 300
    tree.mountinfo(
        *[
            _mount(100 + i, f"/sys/fs/cgroup/{i}{odd}", "cgroup2", f"rw,{odd}", odd)
            for i in range(48)
        ]
    )
    _, facts = _find(monkeypatch, tree)
    size = len(json.dumps(facts, separators=(",", ":"), default=str))
    assert size <= ps.CG_FACTS_MAX_BYTES
    assert facts["facts_cut"] and facts["facts_cut"][0].startswith("mounts: ")
    assert all(len(m["root"]) == ps.CG_TEXT_MAX for m in facts["mounts"][1:])


def test_the_byte_bound_drops_in_its_order() -> None:
    big = "�" * ps.CG_TEXT_MAX  # 1,536 bytes once escaped
    facts: dict[str, Any] = {
        "proc_cgroup": big * 16,
        "proc_cgroup_cut": False,
        "mounts": [{"source": big} for _ in range(ps.CG_MOUNTS_MAX)],
        "sys_fs_cgroup": {"entries": [big] * ps.CG_LIST_MAX},
        "hierarchies": [
            {
                "line": big,
                "candidates": [{"dir": big} for _ in range(ps.CG_CANDIDATES_MAX)],
                "dir": big,
                "refused": big,
                "controllers_file": big,
            }
            for _ in range(ps.CG_HIERARCHIES_MAX)
        ],
        "dirs": dict.fromkeys(("cpu", "memory", "cpuset", "pressure"), big),
        "files_err": dict.fromkeys(ps.CG_FILES, big),
        "quota_levels": [{"dir": big, "cpu.max": big} for _ in range(ps.CG_QUOTA_LEVELS_MAX)],
        "facts_cut": [],
    }
    ps.bound_facts(facts)
    assert len(json.dumps(facts, separators=(",", ":"))) <= ps.CG_FACTS_MAX_BYTES
    assert [x.split(":")[0] for x in facts["facts_cut"]] == [
        "mounts",
        "sys_fs_cgroup.entries",
        "hierarchies' candidates",
        "quota_levels above level 0",
        "proc_cgroup",
        "hierarchies",
    ]
    assert facts["mounts"] == [] and len(facts["quota_levels"]) == 1
    assert facts["proc_cgroup_cut"] and facts["dirs"]["cpu"] == big


@pytest.mark.skipif(not LINUX, reason="Linux: start_line calls os.nice and os.sysconf")
def test_the_start_line_carries_the_facts_as_ascii_json_version_3(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    _v2_ns(tree)
    cg, facts = _find(monkeypatch, tree)
    line = ps.start_line(PID, 8000, cg, 1000, None, environ={}, facts=facts)
    text = json.dumps(line, separators=(",", ":"), default=str)
    assert text.isascii() and text.startswith('{"kind":"start"')
    assert line["version"] == ps.VERSION == 3
    assert line["cgroup_facts"] == facts
    assert line["cpu_quota"] == {"cpu.max": "1360000 100000"}
