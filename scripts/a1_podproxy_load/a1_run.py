"""One job of A1 (measurement only; see PLAN.md and README.md):

    python a1_run.py --proxy-python <venv>/bin/python --work DIR --out DIR --replica 1

It reads plan.json (mode, matrix, limits), then runs the repetitions one after another. Each
has its own fresh processes: the stub engine, the released pod proxy and the load client,
pinned to the runner's CPUs by its real topology. Linux only.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import platform
import shutil
import signal
import ssl
import subprocess
import sys
import threading
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any

import httpx

import a1_analyze as an
from loom_devstack.devcerts import ensure_dev_certs
from loom_platform.testing_ports import reserved_port

HERE = Path(__file__).resolve().parent
POD = "pod-1"
READY_S = 60.0
STOP_S = 40.0
LEAD_S = 1.0  # from the client's `ready` to the open loop's start
SAMPLE_S = 1.0
Json = dict[str, Any]

now = time.monotonic


# ------------------------------------------------------------------------ the runner


def siblings() -> list[list[int]]:
    """The physical cores, each as its list of logical CPUs."""
    cores = set()
    for f in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/topology/thread_siblings_list"):
        cpus: list[int] = []
        for part in f.read_text().strip().split(","):
            a, _, b = part.partition("-")
            cpus += range(int(a), int(b or a) + 1)
        cores.add(tuple(cpus))
    allowed = os.sched_getaffinity(0)
    return sorted([c for c in core if c in allowed] for core in cores)


def pinning(cores: list[list[int]]) -> Json:
    """The proxy alone on the last physical core (CPU 0 is where a host's own work tends to
    go), its sibling left idle; the stub and the client on other CPUs; this script with the
    client."""
    if len(cores) < 2:
        cpus = [c for core in cores for c in core]
        proxy, rest, idle = cpus[-1], cpus[:-1] or cpus, []
    else:
        proxy, idle = cores[-1][0], cores[-1][1:]
        rest = [c for core in cores[:-1] for c in core]
        if len(cores) > 2:  # one CPU of each other core first
            rest = [core[0] for core in cores[:-1]] + [c for core in cores[:-1] for c in core[1:]]
    stub, client = rest[0], rest[1 % len(rest)]
    return {
        "proxy": proxy, "proxy_sibling_idle": idle, "stub": stub, "client": client,
        "harness": rest[2] if len(rest) > 2 else client,
        "own_core_for_proxy": len(cores) >= 2,
    }  # fmt: skip


def proxy_identity(python: str) -> Json:
    code = (
        "import json,sys,importlib.metadata as m,loom_podproxy.proxy as p\n"
        "print(json.dumps({'python':sys.version.split()[0],'build':sys.version,"
        "'installed':'site-packages' in p.__file__,"
        "'uvloop':any(d.metadata['Name']=='uvloop' for d in m.distributions()),"
        "'versions':{d:m.version(d) for d in "
        "('loom-podproxy','h11','httpx','httpcore','anyio')}}))"
    )
    info: Json = json.loads(subprocess.check_output([python, "-c", code], text=True))
    if not info["python"].startswith("3.12."):
        raise SystemExit(f"the proxy's python is {info['python']}, not 3.12.x as on the pod")
    if not info["installed"]:
        raise SystemExit("loom_podproxy is not the installed bundle")
    return info


def meta(proxy_python: str, cores: list[list[int]], pins: Json) -> Json:
    model = [
        ln.split(":", 1)[1].strip()
        for ln in Path("/proc/cpuinfo").read_text().splitlines()
        if ln.startswith("model name")
    ]
    return {
        "cpu_model": model[0] if model else platform.processor(),
        "machine": platform.machine(),
        "nproc": os.cpu_count(),
        "siblings": cores,
        "pinning": pins,
        "kernel": platform.release(),
        "harness_python": sys.version,
        "proxy": proxy_identity(proxy_python),
        "sha": os.environ.get("GITHUB_SHA"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
    }


# ------------------------------------------------------------------------ processes


def sched(pid: int) -> Json | None:
    """CPU time and wait for a CPU of all threads (ns), and the process's stat ticks."""
    run = wait = 0
    try:
        for t in Path(f"/proc/{pid}/task").iterdir():
            a, b, _ = (t / "schedstat").read_text().split()
            run, wait = run + int(a), wait + int(b)
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except (OSError, ValueError):
        return None
    return {"run_ns": run, "wait_ns": wait, "utime": int(fields[11]), "stime": int(fields[12])}


class Sampler(threading.Thread):
    def __init__(self, pids: dict[str, int]) -> None:
        super().__init__(daemon=True)
        self.pids = pids
        self.halt = threading.Event()
        self.samples: list[Json] = []

    def one(self) -> None:
        procs = {n: s for n, p in self.pids.items() if (s := sched(p)) is not None}
        cpus = {}
        for line in Path("/proc/stat").read_text().splitlines():
            if line.startswith("cpu") and line[3:4].isdigit():
                name, *vals = line.split()
                cpus[name] = [int(v) for v in vals[:8]]
        self.samples.append(
            {"t": now(), "hz": os.sysconf("SC_CLK_TCK"), "procs": procs, "cpus": cpus}
        )

    def run(self) -> None:
        while not self.halt.is_set():
            self.one()
            self.halt.wait(SAMPLE_S)


class Procs:
    def __init__(self, raw: Path) -> None:
        self.raw = raw
        self.all: dict[str, tuple[subprocess.Popen[Any], IO[Any]]] = {}

    def start(self, name: str, cpu: int, argv: list[str], **kw: Any) -> subprocess.Popen[Any]:
        log = open(self.raw / f"{name}.log", "wb")  # noqa: SIM115 (closed in stop)
        proc = subprocess.Popen(["taskset", "-c", str(cpu), *argv], stderr=log, **kw)
        self.all[name] = (proc, log)
        return proc

    def stop(self, name: str) -> int | None:
        proc, log = self.all[name]
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(STOP_S)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        log.close()
        return proc.returncode

    def log(self, name: str) -> str:
        return (self.raw / f"{name}.log").read_text(errors="replace")


def wait_ready(url: str, what: str, proc: subprocess.Popen[Any], **kw: Any) -> None:
    deadline = now() + READY_S
    with httpx.Client(trust_env=False, timeout=5, verify=kw.pop("verify", True)) as http:
        while True:
            try:
                if http.get(url, **kw).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            if proc.poll() is not None or now() > deadline:
                raise RuntimeError(f"{what} not ready (exit {proc.poll()})")
            time.sleep(0.2)


# ------------------------------------------------------------------------ one repetition


class Job:
    def __init__(self, args: argparse.Namespace) -> None:
        self.plan: Json = json.loads((HERE / "plan.json").read_text())
        self.mode = self.plan["mode"]
        if self.mode not in ("smoke", "counted", "profile"):
            raise SystemExit(f"plan.json mode {self.mode!r}")
        self.m: Json = self.plan[self.mode]
        if self.mode == "counted" and self.plan["limits"] is None:
            raise SystemExit("a counted run needs the validity limits (PLAN.md)")
        self.args = args
        self.out: Path = args.out
        self.certs: Path = args.work / "certs"
        ensure_dev_certs(self.certs, (POD,))
        (self.certs / "allow").write_text("127.0.0.1/32\n")
        cores = siblings()
        self.pins = pinning(cores)
        self.doc: Json = {
            "mode": self.mode, "replica": args.replica, "plan": self.plan,
            "meta": meta(args.proxy_python, cores, self.pins), "runs": {}, "pairs": [],
            "pairs_failed": {}, "planned_windows": {},
        }  # fmt: skip
        self.joined: dict[str, list[Json]] = {}
        # Mode "profile" only (a1_profile.py): called in a thread with the proxy's pid and
        # the open loop's start; extra environment for the proxy.
        self.during: Callable[[int, float], None] | None = None
        self.proxy_env: dict[str, str] = {}
        os.sched_setaffinity(0, {self.pins["harness"]})

    def one(
        self, name: str, shape: str, stub_mode: str, arm: str, rep: int,
        stamps: bool = True, idle: int = 0,
    ) -> None:  # fmt: skip
        print(f"--- {name}", flush=True)
        try:
            self.doc["runs"][name] = self.repetition(name, shape, stub_mode, arm, rep, stamps, idle)
        except Exception:
            self.doc["runs"][name] = {"failed": traceback.format_exc()}
            print(self.doc["runs"][name]["failed"], flush=True)
        self.save()

    def repetition(
        self, name: str, shape: str, stub_mode: str, arm: str, rep: int, stamps: bool, idle: int
    ) -> Json:
        sh = self.plan["shapes"][shape]
        win = self.m["windows"][shape]
        if idle:
            win = {"duration": 0.4 * idle + 0.6, "warmup": 0.5, "drain": 10}
        raw = self.args.work / "raw" / name
        raw.mkdir(parents=True)
        step_s = sh["step_ms"][rep] / 1000
        epoch = now()
        stub_port, proxy_port = reserved_port(), reserved_port()
        procs = Procs(raw)
        sampler: Sampler | None = None
        try:
            stub = procs.start("stub", self.pins["stub"], [
                sys.executable, str(HERE / "a1_stub.py"), "--port", str(stub_port),
                "--epoch", repr(epoch), "--step-ms", str(sh["step_ms"][rep]),
                "--gap-us", str(self.plan["stub_gap_us"][stub_mode]),
                "--chunk-bytes", str(sh["chunk_bytes"]), "--out", str(raw / "stub.json"),
            ])  # fmt: skip
            wait_ready(f"http://127.0.0.1:{stub_port}/health", "stub", stub)
            # The pod's flags and its empty environment (serve_bootstrap.sh).
            proxy = procs.start("proxy", self.pins["proxy"], [
                self.args.proxy_python, str(HERE / "a1_proxy_entry.py"),
                "--host", "0.0.0.0", "--port", str(proxy_port),
                "--upstream", f"http://127.0.0.1:{stub_port}",
                "--cert", str(self.certs / f"{POD}.crt"), "--key", str(self.certs / f"{POD}.key"),
                "--client-ca", str(self.certs / "ca.crt"),
                "--token-file", str(self.certs / f"{POD}.token"),
                "--allow-ip-file", str(self.certs / "allow"),
            ], env={
                "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": "/nonexistent",
                "PYTHONDONTWRITEBYTECODE": "1",
                "A1_OUT": str(raw), "A1_STAMPS": "1" if stamps else "0", **self.proxy_env,
            })  # fmt: skip
            ctx = ssl.create_default_context(cafile=str(self.certs / "ca.crt"))
            ctx.load_cert_chain(str(self.certs / "gateway.crt"), str(self.certs / "gateway.key"))
            token = (self.certs / f"{POD}.token").read_text().strip()
            wait_ready(
                f"https://127.0.0.1:{proxy_port}/health", "proxy", proxy, verify=ctx,
                headers={"X-Loom-Pod-Token": token}, extensions={"sni_hostname": POD},
            )  # fmt: skip
            url = (
                f"https://127.0.0.1:{proxy_port}"
                if arm == "direct"
                else f"http://127.0.0.1:{stub_port}"
            )
            client = procs.start("client", self.pins["client"], [
                sys.executable, str(HERE / "a1_client.py"), "--arm", arm, "--url", url,
                "--shape", str(HERE / sh["file"]), "--rep", str(rep), "--idle", str(idle),
                "--endpoint", sh["endpoint"], "--body-fixed", str(sh["body_fixed"]),
                "--body-per-token", str(sh["body_per_token"]),
                "--duration", str(win["duration"]), "--warmup", str(win["warmup"]),
                "--drain", str(win["drain"]), "--certs", str(self.certs), "--pod", POD,
                "--out", str(raw / "client.json"),
            ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)  # fmt: skip
            assert client.stdin is not None and client.stdout is not None
            if client.stdout.readline().strip() != "ready":
                raise RuntimeError(f"the client did not start: {procs.log('client')[-1500:]}")
            # On the step clock, so both arms' requests meet the same step times.
            start = epoch + (int((now() + LEAD_S - epoch) / step_s) + 1) * step_s
            sampler = Sampler({"proxy": proxy.pid, "stub": stub.pid, "client": client.pid})
            sampler.start()
            client.stdin.write(f"{start!r}\n")
            client.stdin.flush()
            if self.during is not None:
                threading.Thread(target=self.during, args=(proxy.pid, start), daemon=True).start()
            code = client.wait(LEAD_S + win["duration"] + win["drain"] + 60)
            if code != 0:
                raise RuntimeError(f"the client ended {code}: {procs.log('client')[-1500:]}")
        finally:
            if sampler is not None:
                sampler.halt.set()
                sampler.join()
            for n in reversed(list(procs.all)):
                procs.stop(n)
        exits = {n: p.returncode for n, (p, _) in procs.all.items()}
        if any(exits.values()):
            tails = {n: procs.log(n)[-1500:] for n, c in exits.items() if c}
            raise RuntimeError(f"exit codes {exits}: {tails}")
        docs = {n: json.loads((raw / f"{n}.json").read_text()) for n in ("client", "stub", "proxy")}
        result = an.analyze_run(raw, docs["client"], docs["stub"], docs["proxy"], sampler.samples)
        result |= {
            "shape": "idle" if idle else shape, "stub_mode": stub_mode, "rep": rep,
            "t0_after_start_ms": docs["client"]["t0_after_start_ms"],
            "perf_minus_monotonic_ms": docs["client"]["perf_minus_monotonic_ms"],
            "proxy_warnings": [
                ln[24:300] for ln in procs.log("proxy").splitlines()
                if " WARNING " in ln or " ERROR " in ln
            ][:20],
        }  # fmt: skip
        if idle:  # a few requests' fixed cost, not a cost per chunk
            result["proxy"].pop("cpu_us_per_chunk", None)
            result["expected_load"] = None
        else:
            result["expected_load"] = an.expected_load(
                json.loads((HERE / sh["file"]).read_text()), rep, sh["step_ms"][rep],
                win["warmup"], win["duration"],
            )  # fmt: skip
        result["invalid"] = an.check(result, self.plan["limits"])
        if arm == "bare" or stamps:
            use = docs["proxy"] if arm == "direct" else None
            self.joined[name] = an.join(docs["client"], docs["stub"], use)
        self.keep(name, raw, docs, sampler.samples)
        shutil.rmtree(raw)
        return result

    def keep(self, name: str, raw: Path, docs: Json, samples: list[Json]) -> None:
        """The artifact's raw files: every request's stamps, every step, every second."""
        d = self.out / "raw" / name
        d.mkdir(parents=True, exist_ok=True)
        for n, doc in {**docs, "samples": samples}.items():
            with gzip.open(d / f"{n}.json.gz", "wt") as f:
                json.dump(doc, f, separators=(",", ":"))
        for f64 in raw.glob("proxy-lag_*.f64"):
            (d / f"{f64.name}.gz").write_bytes(gzip.compress(f64.read_bytes()))
        if (raw / "proxy-cprofile.json").exists():
            shutil.copy(raw / "proxy-cprofile.json", d)
        turns = {k: raw / f"proxy-turn_{k}.f64" for k in ("at", "wall", "cpu")}
        np = an.np
        at, wall, cpu = (np.fromfile(turns[k], dtype=np.float64) for k in ("at", "wall", "cpu"))
        long = wall >= 0.001  # every turn of 1 ms or more; the short ones as a histogram
        edges = np.arange(0, 1001, 10) / 1e6
        with gzip.open(d / "proxy-turns.json.gz", "wt") as f:
            json.dump({
                "long_turn_fields": ["at", "wall_ms", "cpu_ms"],
                "long_turns": [
                    [round(float(a), 6), round(float(w) * 1000, 4), round(float(c) * 1000, 4)]
                    for a, w, c in zip(at[long], wall[long], cpu[long], strict=True)
                ],
                "short_turn_us_bin": 10,
                "short_turns": [int(v) for v in np.histogram(wall[~long], bins=edges)[0]],
            }, f, separators=(",", ":"))  # fmt: skip

    def pair(self, condition: str, direct: str, bare: str) -> None:
        d, b = self.doc["runs"][direct], self.doc["runs"][bare]
        if "failed" in d or "failed" in b:
            return  # the failed run is in the table
        try:
            found = an.analyze_pair(d, b, self.joined.pop(direct), self.joined.pop(bare))
        except Exception:  # the next conditions still run; the job ends red
            self.doc["pairs_failed"][condition] = traceback.format_exc()
            print(self.doc["pairs_failed"][condition], flush=True)
            return
        self.doc["pairs"].append({"condition": condition, "direct": direct, "bare": bare, **found})
        self.save()

    def save(self) -> None:
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "summary.json").write_text(json.dumps(self.doc, indent=1))
        (self.out / "summary.md").write_text(an.markdown(self.doc))

    # -------------------------------------------------------------------- the matrix

    def planned(self) -> None:
        """The load of the counted windows, by arithmetic from the shapes: printed in every
        run, beside the pod's own figures in README.md."""
        for shape, sh in self.plan["shapes"].items():
            win = self.plan["counted"]["windows"][shape]
            doc = json.loads((HERE / sh["file"]).read_text())
            for rep in self.plan["counted"]["reps"]:
                self.doc["planned_windows"][f"{shape}-r{rep}"] = an.expected_load(
                    doc, rep, sh["step_ms"][rep], win["warmup"], win["duration"]
                )
        print("counted windows, expected load:", json.dumps(self.doc["planned_windows"]))

    def run(self) -> int:
        self.planned()
        n = self.m["idle_requests"]
        for arm in ("direct", "bare"):
            self.one(f"idle-{arm}", "70b", "burst", arm, 0, idle=n)
        self.pair("idle", "idle-direct", "idle-bare")
        self.doc["stamps_control"] = []
        for shape in self.plan["shapes"]:
            for rep in self.m["reps"]:
                for k, stub_mode in enumerate(self.plan["stub_gap_us"]):
                    condition = f"{shape}-{stub_mode}-r{rep}"
                    names = {a: f"{condition}-{a}" for a in ("direct", "bare")}
                    # Direct first, then bare first, so neither arm always follows the other.
                    order = ("direct", "bare") if (rep + k) % 2 == 0 else ("bare", "direct")
                    # The stamps-off control sits next to the same repetition with stamps:
                    # before it in burst, after it in spread (where direct runs last).
                    off = f"{condition}-direct-nostamps"
                    control = rep == self.m["reps"][0]
                    if control and order[0] == "direct":
                        self.one(off, shape, stub_mode, "direct", rep, stamps=False)
                    for arm in order:
                        self.one(names[arm], shape, stub_mode, arm, rep)
                    self.pair(condition, names["direct"], names["bare"])
                    if control and order[0] == "bare":
                        self.one(off, shape, stub_mode, "direct", rep, stamps=False)
                    if control:
                        self.control(off, names["direct"], names["bare"])
        failed = [name for name, r in self.doc["runs"].items() if "failed" in r]
        failed += [f"pair {c}" for c in self.doc["pairs_failed"]]
        print((self.out / "summary.md").read_text())
        if failed:
            print(f"FAILED repetitions: {failed}")
        return 1 if failed else 0

    def control(self, off: str, on: str, bare: str) -> None:
        a, b, c = (self.doc["runs"][n] for n in (off, on, bare))
        if any("failed" in r for r in (a, b, c)):
            return
        # What the stamps cost with no request at all: the proxy beside the bare arm (its
        # lag sampler's 100 wake-ups a second). A cost per second, not per chunk.
        fixed = c["proxy"]["cpu"]["cpu_pct"]
        px, py = a["proxy"]["cpu"]["cpu_pct"], b["proxy"]["cpu"]["cpu_pct"]
        x, y = a["proxy"]["cpu_us_per_chunk"], b["proxy"]["cpu_us_per_chunk"]
        tx, ty = a["ttft_from_wire_ms"], b["ttft_from_wire_ms"]
        self.doc["stamps_control"].append(
            f"{on}: off {x:.1f}, on {y:.1f} ({100 * (y / x - 1):+.1f}%); CPU off "
            f"{px:.2f}%, on {py:.2f}% ({py - px:+.2f} points; the idle proxy with stamps uses "
            f"{fixed:.2f}); direct TTFT mean / p95 "
            f"off {tx['mean']:.2f} / {tx['p95']:.2f}, on {ty['mean']:.2f} / {ty['p95']:.2f} ms"
        )
        self.save()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--proxy-python", required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--replica", type=int, default=1)
    args = p.parse_args()
    job = Job(args)
    if job.mode == "profile":
        import a1_profile

        raise SystemExit(a1_profile.run(job))
    raise SystemExit(job.run())


if __name__ == "__main__":
    main()
