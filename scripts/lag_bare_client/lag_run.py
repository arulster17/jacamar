"""One job of the in-pod client's loop-lag check (measurement only; PLAN.md). Standard
library only:

    python3 lag_run.py --replica 1 --out DIR [--smoke]

Each run has a fresh stub engine and fresh client process(es). The client is started as the
driver starts it on the pod: `python3 -I -B -c <LOADER> c10-bare <run id>`, the frame on
stdin, stdin held open until it has ended.
"""

from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
import os
import platform
import select
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
from pathlib import Path
from typing import Any

import lag_analyze as an

HERE = Path(__file__).resolve().parent
BARE = HERE.parents[1] / "services/devstack/src/loom_devstack/m4_c10_bare.py"
CLIENTS = {"today": BARE, "lean": HERE / "bare_lean.py"}
MAIN_LINE = '\nif __name__ == "__main__":\n'
MODEL = "stub"
FILLER = "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor "
LEAD_S = 1.5
now = time.monotonic
Json = dict[str, Any]

_spec = importlib.util.spec_from_file_location("m4_c10_bare", BARE)
assert _spec is not None and _spec.loader is not None
bare = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bare)


def client_source(kind: str) -> bytes:
    text = CLIENTS[kind].read_text()
    if text.count(MAIN_LINE) != 1:
        raise SystemExit(f"{CLIENTS[kind].name}: no single main line")
    return text.replace(MAIN_LINE, "\n" + (HERE / "lag_probe.py").read_text() + MAIN_LINE).encode()


def pins() -> Json:
    """The client alone on the last physical core (option 2's second process on that core's
    other thread), the stub on the first core, this script on the stub's other thread."""
    cores = set()
    for f in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/topology/thread_siblings_list"):
        cpus: list[int] = []
        for part in f.read_text().strip().split(","):
            a, _, b = part.partition("-")
            cpus += range(int(a), int(b or a) + 1)
        cores.add(tuple(cpus))
    if not cores or shutil.which("taskset") is None:
        return {}
    order = sorted(cores)
    if len(order) < 2:
        raise SystemExit(f"one physical core only: {order}")
    client, stub = order[-1], order[0]
    second = client[1] if len(client) > 1 else order[1][0]
    return {"clients": [client[0], second], "stub": stub[0], "harness": stub[-1], "cores": order}


def on(cpu: int | None, argv: list[str]) -> list[str]:
    return argv if cpu is None else ["taskset", "-c", str(cpu), *argv]


def cpu_times() -> list[int] | None:
    try:
        return [int(v) for v in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
    except OSError:
        return None


def items(shape: Json, rep: int, window_s: float) -> list[Json]:
    """The stored arrivals of the shape's window, and before them the streams that are
    already open when the warm-up starts: sent 20 ms apart from t0 with the tokens they have
    left, so that the window opens at the shape's own number of open streams."""
    doc = json.loads((HERE / shape["file"]).read_text())
    base = shape["window_from_s"] - shape["warmup_s"]  # the shape's time at this run's t0
    step_s = shape["step_ms"][rep] / 1000
    primed, later = [], []
    for row in doc["reps"][str(rep)]:
        d = dict(zip(doc["fields"], row, strict=True))
        at = d["arrival_ms"] / 1000 - base
        h, f = d["engine_head_ms"], d["head_to_first_token_ms"]
        item = {"at": at, "p": int(d["prompt_tokens"]), "n": int(d["completion_tokens"]),
                "h": h, "f": f}  # fmt: skip
        if at >= 0:
            if at < shape["warmup_s"] + window_s:
                later.append(item)
            continue
        left = item["n"] - max(0, round((-at - (h + f) / 1000) / step_s))
        if left > 0:
            primed.append({**item, "at": 0.02 * len(primed), "n": left})
    return sorted(primed + later, key=lambda x: x["at"])


def request(item: Json, i: int, shape: Json) -> Json:
    size = shape["body_fixed"] + shape["body_per_token"] * item["p"]
    marker = f"[[a1 i={i} p={item['p']} n={item['n']} h={item['h']} f={item['f']}]] "

    def build(text: str) -> Json:
        rest: Json = {"max_tokens": item["n"], "temperature": 0, "ignore_eos": True}
        if shape["endpoint"] == "chat":
            return {"messages": [{"role": "user", "content": text}], **rest}
        return {"prompt": text, **rest}

    more = max(0, round(size) - len(bare.request_body(build(marker), MODEL, "0" * 32)))
    return {
        "request_id": f"r-{i}", "endpoint": shape["endpoint"],
        "payload": build(marker + (FILLER * (more // len(FILLER) + 1))[:more]),
        "expected_prompt_tokens": item["p"], "max_tokens": item["n"],
    }  # fmt: skip


def one_run(plan: Json, pin: Json, shape_name: str, rep: int, arm: str, window_s: float) -> Json:
    shape, a = plan["shapes"][shape_name], plan["arms"][arm]
    step_s, warmup = shape["step_ms"][rep] / 1000, shape["warmup_s"]
    duration = warmup + window_s
    life = int(duration + 60)
    requests = [(x["at"], request(x, i, shape)) for i, x in enumerate(items(shape, rep, window_s))]
    epoch = now()
    procs: list[subprocess.Popen[Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        try:
            stub = subprocess.Popen(
                on(pin.get("stub"), [
                    sys.executable, str(HERE / "lag_stub.py"), "--epoch", repr(epoch),
                    "--step-ms", str(shape["step_ms"][rep]),
                    "--gap-us", str(plan["stub_gap_us"][a["stub"]]),
                    "--chunk-bytes", str(shape["chunk_bytes"]),
                    "--life-s", str(life), "--out", str(work / "stub.json"),
                ]), stdout=subprocess.PIPE, text=True,
            )  # fmt: skip
            procs.append(stub)
            assert stub.stdout is not None
            if not select.select([stub.stdout], [], [], 20)[0]:
                raise RuntimeError("the stub printed no port")
            port = int(stub.stdout.readline())
            source = client_source(a["client"])
            # On the step clock, so every arm's requests meet the same step times.
            start = epoch + (int((now() + LEAD_S - epoch) / step_s) + 1) * step_s
            start_unix = time.time() + (start - now())
            clients = []
            for k in range(a["processes"]):
                mine = requests[k :: a["processes"]]
                data = {
                    "requests": [r for _, r in mine], "arrivals": [at for at, _ in mine],
                    "duration_s": duration, "warmup_s": warmup, "drain_timeout_s": plan["drain_s"],
                    "max_inflight": 4096, "request_timeout_s": 600.0, "model": MODEL, "gpus": 1,
                    "cache_salt": uuid.uuid4().hex, "engine_port": port,
                    "start_at_unix": start_unix,
                }  # fmt: skip
                run_id = f"lag-{uuid.uuid4().hex[:12]}"
                out = work / f"client{k}.out"
                with open(out, "wb") as f:
                    proc = subprocess.Popen(
                        on(pin["clients"][k] if pin else None, [
                            sys.executable, "-I", "-B", "-c", bare.LOADER, "c10-bare", run_id,
                        ]), stdin=subprocess.PIPE, stdout=f, cwd="/",
                    )  # fmt: skip
                procs.append(proc)
                assert proc.stdin is not None
                proc.stdin.write(bare.frame_input(source, data))
                proc.stdin.flush()
                clients.append((proc, out, run_id))
            time.sleep(max(0.0, start + warmup - now()))
            cpu0 = cpu_times()
            time.sleep(max(0.0, start + duration - now()))
            cpu1 = cpu_times()
            results = []
            for proc, out, run_id in clients:
                code = proc.wait(45)
                read = bare.read_output(out.read_text(), run_id)
                if code != 0 or read["result"] is None or read["result"].get("stopped"):
                    raise RuntimeError(
                        f"client exit {code}: {read['refused']} {read['problem']}"
                        f" {(read['result'] or {}).get('why')}"
                    )
                results.append(read["result"])
            stub.terminate()
            if stub.wait(20) != 0:
                raise RuntimeError(f"the stub ended {stub.returncode}")
            stub_doc = json.loads((work / "stub.json").read_text())
        finally:
            for p in procs:
                if p.poll() is None:
                    p.kill()
                    p.wait()
                for pipe in (p.stdin, p.stdout):
                    if pipe is not None:
                        pipe.close()
    return {
        "shape": shape_name, "rep": rep, "arm": arm, "stub_mode": a["stub"],
        "warmup_s": warmup, "window_s": window_s, "step_ms": shape["step_ms"][rep],
        "planned": len(requests), "cpu_times": [cpu0, cpu1], "clients": results, "stub": stub_doc,
    }  # fmt: skip


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--replica", type=int, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--smoke", action="store_true", help="short windows, first repetition only")
    args = p.parse_args()
    if sys.version_info[:2] != (3, 12):
        raise SystemExit(f"python {sys.version.split()[0]}, not 3.12 as on the pod")
    plan = json.loads((HERE / "plan.json").read_text())
    pin = pins()
    if pin:
        os.sched_setaffinity(0, {pin["harness"]})
    cpu = [ln.split(":", 1)[1].strip() for ln in (
        Path("/proc/cpuinfo").read_text().splitlines() if Path("/proc/cpuinfo").exists() else []
    ) if ln.startswith("model name")]  # fmt: skip
    args.out.mkdir(parents=True, exist_ok=True)
    meta = {
        "replica": args.replica, "smoke": args.smoke, "cpu": cpu[0] if cpu else platform.machine(),
        "kernel": platform.release(), "python": sys.version, "pins": pin,
        "sha": os.environ.get("GITHUB_SHA"), "run_id": os.environ.get("GITHUB_RUN_ID"),
    }  # fmt: skip
    (args.out / "job.json").write_text(json.dumps(meta, indent=1))
    arms, failed = list(plan["arms"]), []
    schedule = plan["schedule"][str(args.replica)]
    if args.smoke:
        schedule = schedule[:2]
    for k, (shape, rep) in enumerate(schedule):
        turn = ((args.replica - 1) * 3 + k) % len(arms)
        for position, arm in enumerate(arms[turn:] + arms[:turn]):
            name = f"j{args.replica}-{k}-{shape}-r{rep}-{arm}"
            window = 4 if args.smoke else plan["shapes"][shape]["window_s"]
            head = {"job": args.replica, "slot": k, "position": position, "name": name}
            try:
                doc = {**head, **one_run(plan, pin, shape, rep, arm, window)}
            except Exception:
                failed.append(name)
                doc = {**head, "shape": shape, "rep": rep, "arm": arm,
                       "failed": traceback.format_exc()}  # fmt: skip
            with gzip.open(args.out / f"{name}.json.gz", "wt", compresslevel=5) as f:
                json.dump(doc, f, separators=(",", ":"))
            print(doc.get("failed") or an.line(an.figures(doc, plan)), flush=True)
    print(f"FAILED: {failed}" if failed else "every run ended")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
