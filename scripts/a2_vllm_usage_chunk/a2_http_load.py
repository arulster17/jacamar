#!/usr/bin/env python3
"""A2, loaded server: does usage in every chunk delay NEW requests when 55 streams are open?

vLLM v0.30.0's own stream generator, output collector and cancellation wrapper (by AST, see
a2_time_chunk.py) behind FastAPI + uvicorn + uvloop + httptools on 127.0.0.1, fed by a fake
engine. Linux only. README.md beside this file says what is measured and what is left out.

Four processes, each pinned to its own CPU (server and client on different cores):
  driver  starts the others, joins their stamps, writes the result
  server  the stand-in API server: one thread, one uvloop loop
  engine  one clock: a step message to the server every 27 ms (one token per open stream),
          an "arrive" message to the client at 2/s (Poisson), and pings at random times to both
  client  sends the requests, reads every stream, stamps heads and chunks

All stamps are CLOCK_MONOTONIC nanoseconds, one clock for all processes of the machine.

Cells (each in fresh processes, all four in random order in every pass, same traffic in a pass):
  A = usage in every chunk, B = usage at the end only; each at
  plain   nothing but this code on the server's thread
  padded  plus a busy loop per token, before the token is handed over, sized once per job so
          that B costs --target-us of CPU a chunk, what the 70B pod's API thread cost in its
          bare windows. It stands for the detokenizer, statistics and ZMQ work left out here.
"""

import argparse
import asyncio
import functools
import gc
import gzip
import json
import os
import random
import resource
import socket
import statistics
import struct
import subprocess
import sys
import time
from array import array
from bisect import bisect_right
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I leaves it out
import a2_time_chunk as micro

clock = time.perf_counter_ns
MODEL, N_PROMPT, N_OUT, STREAMS, RATE = "llama-3.3-70b-instruct-fp8", 1025, 1024, 55, 2040
PERIOD_NS = round(1e9 * STREAMS / RATE)  # one decode step, about 27 ms
ARRIVALS_PER_S = 2.0
PINGS_PER_S = 100.0
PREFILL_NS = 160_000_000  # head to first token, bare arm p50 on the pod: 161-163 ms
PROMPT_CHARS = 4800  # a body of about 5.1 kB (the pod's mean: 5,094); A's is 32 bytes longer
TAIL_S = 0.7  # the engine keeps stepping after the window, so late arrivals get a token
FORMS = {"A": "continuous", "B": "end"}
# vLLM's chunk text (a2_time_chunk.EXPECTED_BYTES) plus 7 bytes of HTTP chunk framing.
WIRE_BYTES = {"A": 333.4 + 7, "B": 258.5 + 7}
MSG = struct.Struct("<cxxxiq")  # kind, index, engine's stamp


def udp(port=None):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if port is None:
        s.bind(("127.0.0.1", 0))
        s.setblocking(False)
    else:
        s.connect(("127.0.0.1", port))
    return s


def drain(sock, handle):
    while True:
        try:
            data = sock.recv(64)
        except BlockingIOError:
            return
        handle(*MSG.unpack(data))


def usage_now():
    """This thread's CPU, ns waited for a CPU, involuntary switches, the clock."""
    waited = int(Path("/proc/self/schedstat").read_text().split()[1])
    return (time.thread_time_ns(), waited,
            resource.getrusage(resource.RUSAGE_SELF).ru_nivcsw, clock())  # fmt: skip


def usage_between(a, b):
    cpu, waited, switched, wall = (y - x for x, y in zip(a, b, strict=True))
    return {"cpu_ns": cpu, "waited_ns": waited, "involuntary_switches": switched, "wall_ns": wall}


# ------------------------------------------------------------------ engine


def role_engine(a):
    rng = random.Random(f"{a.seed}-engine")
    end = a.warm_s + a.window_s
    total = end + TAIL_S
    events = [(k * PERIOD_NS, b"S", k) for k in range(int(total * 1e9 / PERIOD_NS))]
    events += [(round(a.warm_s * 1e9), b"W", 0), (round(end * 1e9), b"E", 0)]
    for kind, per_s, until in ((b"A", ARRIVALS_PER_S, end), (b"P", PINGS_PER_S, end)):
        t, i = rng.expovariate(per_s), 0
        while t < until:
            events.append((round(t * 1e9), kind, i))
            t, i = t + rng.expovariate(per_s), i + 1
    events.append((round(total * 1e9), b"X", 0))
    to_server, to_client = udp(a.server_udp), udp(a.client_udp)
    targets = {b"S": (to_server,), b"A": (to_client,)}
    late = []
    for at, kind, i in sorted(events):
        due = a.t0 + at
        while (left := due - clock()) > 0:
            if left > 150_000:
                time.sleep((left - 100_000) / 1e9)
        now = clock()
        late.append(now - due)
        for s in targets.get(kind, (to_server, to_client)):
            s.send(MSG.pack(kind, i, now))
    print(json.dumps({"late_p99_ns": micro.pct(late, 99), "late_max_ns": max(late)}))


# ------------------------------------------------------------------ server


class Out(SimpleNamespace):
    """vllm.outputs.RequestOutput: the fields the generator reads, and `add` for one choice."""

    def add(self, nxt, aggregate):
        self.finished |= nxt.finished
        mine, new = self.outputs[0], nxt.outputs[0]
        mine.text += new.text
        mine.token_ids.extend(new.token_ids)
        mine.finish_reason, mine.stop_reason = new.finish_reason, new.stop_reason


def load_more(ns, root):
    """vLLM's RequestOutputCollector and with_cancellation, compiled unchanged."""
    import __future__

    import ast

    ns.update(functools=functools, RequestOutput=Out, PoolingRequestOutput=type("Pooling", (), {}),
              RequestOutputKind=SimpleNamespace(DELTA=1))  # fmt: skip
    for rel, names in (
        ("v1/engine/output_processor.py", ["RequestOutputCollector"]),
        ("entrypoints/serve/utils/api_utils.py", ["listen_for_disconnect", "with_cancellation"]),
    ):
        body = {getattr(n, "name", None): n for n in ast.parse((root / rel).read_text()).body}
        for name in names:
            code = compile(ast.Module([body[name]], []), str(root / rel), "exec",
                           __future__.annotations.compiler_flag, True)  # fmt: skip
            exec(code, ns)
    return ns


def role_server(a):
    import uvicorn
    import uvloop
    from fastapi import FastAPI, Request
    from fastapi.responses import StreamingResponse
    from starlette.middleware.cors import CORSMiddleware

    ns = load_more(micro.load(a.root), a.root)
    prompt_ids = list(range(N_PROMPT))
    rng = random.Random(1)
    words = [" " + rng.choice(micro.WORDS) for _ in range(4096)]
    running, rows = {}, {}
    steps, pings = [], []  # (engine's stamp, stamp here)
    marks, count = [], {"tokens": 0, "merged": 0}

    class Body(micro.pydantic.BaseModel):
        model_config = micro.pydantic.ConfigDict(extra="allow")
        model: str
        prompt: str
        max_tokens: int
        request_id: str
        stream: bool
        stream_options: ns["StreamOptions"]  # noqa: F821

    async def generate(rid, max_tokens):
        """AsyncLLM.generate(): it runs, and so registers the request, at the first `anext`."""
        q = ns["RequestOutputCollector"](1, rid)
        running[rid] = SimpleNamespace(q=q, left=max_tokens, registered=clock(), started=False)
        rows[rid]["registered"] = running[rid].registered
        finished = False
        while not finished:
            out = q.get_nowait() or await q.get()
            finished = out.finished
            yield out

    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False,
                       allow_methods=["*"], allow_headers=["*"])  # fmt: skip

    @app.post("/v1/completions")
    @ns["with_cancellation"]
    async def create_completion(request: Body, raw_request: Request):
        rid = request.request_id
        rows[rid] = {"handler": clock()}
        req = SimpleNamespace(
            n=1, stream_options=request.stream_options, max_tokens=request.max_tokens, echo=False,
            logprobs=None, return_token_ids=None, return_tokens_as_token_ids=None,
            logprob_token_ids=None)  # fmt: skip
        gen = ns["completion_stream_generator"](
            micro.FakeServing(), req, [None],
            ns["merge_async_iterators"](generate(rid, request.max_tokens)),
            "cmpl-" + ns["random_uuid"](), int(time.time()), MODEL, num_prompts=1, tokenizer=None,
            request_metadata=SimpleNamespace())  # fmt: skip
        return StreamingResponse(content=gen, media_type="text/event-stream")

    def step(k, stamp):
        """output_handler: every output of the step is handed over before any stream runs."""
        here = clock()
        steps.append((stamp, here))
        for rid, s in list(running.items()):
            if not s.started:
                if s.registered + PREFILL_NS > stamp:
                    continue
                s.started = True
                rows[rid].update(step_sent=stamp, step_here=here)
            if a.pad_ns:
                until = clock() + a.pad_ns
                while clock() < until:
                    pass
            s.left -= 1
            last = s.left == 0
            one = SimpleNamespace(index=0, text=words[(k * 31 + s.left) % 4096], token_ids=[k],
                                  logprobs=None, finish_reason="length" if last else None,
                                  stop_reason=None, spec_decode_metrics=None)  # fmt: skip
            count["merged"] += s.q.output is not None
            s.q.put(Out(prompt="x", prompt_token_ids=prompt_ids, prompt_logprobs=None,
                        num_cached_tokens=0, outputs=[one], metrics=None, finished=last,
                        spec_decode_metrics=None))  # fmt: skip
            count["tokens"] += 1
            if last:
                del running[rid]

    def handle(kind, i, stamp):
        if kind == b"S":
            step(i, stamp)
        elif kind == b"P":
            pings.append((stamp, clock()))
        elif kind == b"X":
            a.out.write_text(json.dumps({
                "rows": rows, "steps": steps, "pings": pings,
                "use": usage_between(marks[0][0], marks[1][0]),
                "tokens": marks[1][1]["tokens"] - marks[0][1]["tokens"],
                "merged": marks[1][1]["merged"] - marks[0][1]["merged"],
            }))  # fmt: skip
            os._exit(0)
        else:  # window start, window end
            marks.append((usage_now(), dict(count)))

    async def main():
        listen = socket.socket()
        listen.bind(("127.0.0.1", 0))
        control = udp()
        config = uvicorn.Config(app, log_level="warning", access_log=False, http="httptools")
        server = uvicorn.Server(config)
        task = asyncio.create_task(server.serve(sockets=[listen]))
        while not server.started:  # noqa: ASYNC110
            await asyncio.sleep(0.01)
        asyncio.get_running_loop().add_reader(control.fileno(), drain, control, handle)
        gc.collect()
        gc.freeze()
        print(listen.getsockname()[1], control.getsockname()[1], flush=True)
        await task

    uvloop.run(main())


# ------------------------------------------------------------------ client


def role_client(a):
    import uvloop

    # Two generators: nothing of the form may change the traffic, so A and B get the same.
    rng, life = random.Random(f"{a.seed}-text"), random.Random(f"{a.seed}-life")
    stamps, counts, sizes = array("q"), array("q"), array("q")
    rows, pings, marks = {}, [], []
    pool, state = [], {"heads": 0, "bad": 0}
    options = micro.OPTIONS[FORMS[a.form]]

    def request(rid, max_tokens):
        body = {"model": MODEL, "prompt": "", "max_tokens": max_tokens, "temperature": 0,
                "ignore_eos": True, "stream": True, "stream_options": options,
                "cache_salt": "0123456789abcdef", "request_id": rid}  # fmt: skip
        text = "".join(" " + rng.choice(micro.WORDS) for _ in range(PROMPT_CHARS // 2))
        body["prompt"] = text[:PROMPT_CHARS]
        raw = json.dumps(body).encode()
        return (b"POST /v1/completions HTTP/1.1\r\nHost: 127.0.0.1\r\nAccept: text/event-stream\r\n"
                b"Accept-Encoding: identity\r\nContent-Type: application/json\r\n"
                b"Content-Length: %d\r\n\r\n" % len(raw)) + raw  # fmt: skip

    class Stream(asyncio.Protocol):
        def __init__(self):
            self.row, self.head, self.buffer = None, False, b""

        def connection_made(self, transport):
            self.transport = transport

        def send(self, rid, raw):
            self.row = rows[rid] = {}
            fd = self.transport.get_extra_info("socket").fileno()
            self.row["wire"] = clock()
            if os.write(fd, raw) != len(raw):  # at once, not at the end of the loop's turn
                state["bad"] += 1

        def data_received(self, data):
            now = clock()
            if not self.head:
                self.buffer += data
                at = self.buffer.find(b"\r\n\r\n")
                if at < 0:
                    return
                self.head, self.row["head"] = True, now
                state["heads"] += 1
                state["bad"] += not self.buffer.startswith(b"HTTP/1.1 200")
                data = self.buffer[at + 4 :]
            n = data.count(b"data: {")
            if n:
                stamps.append(now)
                counts.append(n)
                sizes.append(len(data))
                if "first" not in self.row:
                    self.row["first"] = now
            if data.endswith(b"0\r\n\r\n"):
                self.row["done"] = now
                self.transport.close()

        def connection_lost(self, exc):
            if self.row is None or "done" not in self.row:
                state["bad"] += 1

    # The new requests' bytes are made before the run: 60 s of arrivals at most.
    ready = [request(f"new-{i}", N_OUT) for i in range(int(ARRIVALS_PER_S * 60))]

    async def main():
        loop = asyncio.get_running_loop()
        control = udp()

        async def refill():
            pool.append((await loop.create_connection(Stream, "127.0.0.1", a.port))[1])

        def handle(kind, i, stamp):
            if kind == b"A":
                pool.pop(0).send(f"new-{i}", ready[i])
                rows[f"new-{i}"]["due"] = stamp
                loop.call_later(0.05, lambda: tasks.append(loop.create_task(refill())))
            elif kind == b"P":
                pings.append((stamp, clock()))
            elif kind == b"X":
                a.out.write_text(json.dumps({
                    "rows": rows, "pings": pings, "bad": state["bad"],
                    "use": usage_between(*marks), "stamps": stamps.tolist(),
                    "counts": counts.tolist(), "sizes": sizes.tolist(),
                }))  # fmt: skip
                os._exit(0)
            else:
                marks.append(usage_now())

        tasks = []
        for _ in range(STREAMS + 10):
            await refill()
        for i in range(STREAMS):  # already running at t0, each somewhere in its 1,024 tokens
            pool.pop(0).send(f"seed-{i}", request(f"seed-{i}", life.randint(1, N_OUT)))
        while state["heads"] < STREAMS:  # noqa: ASYNC110
            await asyncio.sleep(0.01)
        gc.collect()
        gc.freeze()
        loop.add_reader(control.fileno(), drain, control, handle)
        print(control.getsockname()[1], flush=True)
        await asyncio.Event().wait()

    uvloop.run(main())


# ------------------------------------------------------------------ driver


def cpus():
    """CPUs for server, client, engine: server and client on different physical cores."""
    cores = {}
    for d in Path("/sys/devices/system/cpu").glob("cpu[0-9]*"):
        n = int(d.name[3:])
        if n in os.sched_getaffinity(0):
            key = [
                int((d / "topology" / f).read_text()) for f in ("physical_package_id", "core_id")
            ]
            cores.setdefault(tuple(key), []).append(n)
    groups = [sorted(v) for _, v in sorted(cores.items())]
    if len(groups) < 2 or sum(map(len, groups)) < 3:
        sys.exit(f"needs two cores and three CPUs, found {groups}")
    client, server = groups[0], groups[-1]
    engine = groups[1][0] if len(groups) > 2 else (client[1:] or server[1:])[0]
    return {"server": server[0], "client": client[0], "engine": engine, "cores": groups}


def steal(cpu):
    for line in Path("/proc/stat").read_text().splitlines():
        if line.startswith(f"cpu{cpu} "):
            f = [int(x) for x in line.split()[1:9]]
            return f[7], sum(f)
    return 0, 1


def stats(xs):
    return {"n": len(xs), "mean": round(statistics.mean(xs), 4), "p50": round(micro.pct(xs, 50), 4),
            "p95": round(micro.pct(xs, 95), 4), "max": round(max(xs), 4)}  # fmt: skip


def cell(a, pin, tmp, form, pad_ns, seed, warm_s, window_s):
    def start(role, *more):
        cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "--source", str(a.source),
               "--role", role, "--cpu", str(pin[role]), "--form", form, "--seed", seed,
               "--warm-s", str(warm_s), "--window-s", str(window_s), "--out", str(tmp / role),
               *map(str, more)]  # fmt: skip
        return subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)

    before = {r: steal(pin[r]) for r in ("server", "client")}
    server = start("server", "--pad-ns", pad_ns)
    procs = [server]
    try:
        port, server_udp = server.stdout.readline().split()
        client = start("client", "--port", port)
        procs.append(client)
        client_udp = client.stdout.readline().strip()
        t0 = clock() + 500_000_000
        engine = start("engine", "--server-udp", server_udp, "--client-udp", client_udp, "--t0", t0)
        procs.append(engine)
        said = engine.communicate(timeout=warm_s + window_s + 30)[0]
        for p in procs:
            if p.wait(timeout=20):
                raise RuntimeError(f"{p.args}: exit {p.returncode}")
    finally:
        for p in procs:
            p.kill()
    after = {r: steal(pin[r]) for r in before}
    s, c = (json.loads((tmp / r).read_text()) for r in ("server", "client"))
    lost = {
        r: round(100 * (after[r][0] - x) / (after[r][1] - y), 3) for r, (x, y) in before.items()
    }
    return measure(form, pad_ns, t0, warm_s, window_s, s, c, json.loads(said), lost)


def measure(form, pad_ns, t0, warm_s, window_s, s, c, engine, steal_pct):
    lo, hi = t0 + round(warm_s * 1e9), t0 + round((warm_s + window_s) * 1e9)
    # New requests that arrived in the window. All in ms.
    new, rows = [], []
    for rid, k in c["rows"].items():
        if rid.startswith("new-") and lo <= k["due"] < hi:
            j = s["rows"][rid]
            new.append(rid)
            ms = lambda x, y: round((y - x) / 1e6, 4)  # noqa: E731
            rows.append({
                "wire_to_head": ms(k["wire"], k["head"]),
                "head_to_first": ms(k["head"], k["first"]),
                "wire_to_first": ms(k["wire"], k["first"]),
                "wire_to_handler": ms(k["wire"], j["handler"]),
                "handler_to_head": ms(j["handler"], k["head"]),
                "handler_to_first_step_handled": ms(j["handler"], j["step_here"]),
                "first_step_sent_to_first": ms(j["step_sent"], k["first"]),
            })  # fmt: skip
    # Each chunk belongs to the last step sent before it arrived.
    sent = [x for x, _ in s["steps"]]
    spans, chunks, size = {}, 0, 0
    for t, n, b in zip(c["stamps"], c["counts"], c["sizes"], strict=True):
        if lo <= t < hi:
            chunks, size = chunks + n, size + b
            spans.setdefault(bisect_right(sent, t) - 1, []).append(t)
    inside = [(k, v) for k, v in spans.items() if lo <= sent[k] < hi - PERIOD_NS]
    lag = lambda xs: stats([(y - x) / 1e6 for x, y in xs if lo <= x < hi])  # noqa: E731
    use, cuse = s["use"], c["use"]
    names = list(rows[0])
    return {
        "form": form, "pad_ns": pad_ns, "requests": dict(zip(new, rows, strict=True)),
        "chunks_per_s": round(s["tokens"] / use["wall_ns"] * 1e9, 1),
        "chunks_per_step": round(s["tokens"] / (use["wall_ns"] / PERIOD_NS), 2),
        "client_chunks": chunks, "server_tokens": s["tokens"], "tokens_merged": s["merged"],
        "wire_bytes_per_chunk": round(size / chunks, 1), "bad": c["bad"],
        "server_cpu_pct": round(100 * use["cpu_ns"] / use["wall_ns"], 3),
        "server_cpu_us_per_chunk": round(use["cpu_ns"] / s["tokens"] / 1e3, 3),
        "server_waited_for_cpu_pct": round(100 * use["waited_ns"] / use["wall_ns"], 4),
        "client_cpu_pct": round(100 * cuse["cpu_ns"] / cuse["wall_ns"], 3),
        "client_waited_for_cpu_pct": round(100 * cuse["waited_ns"] / cuse["wall_ns"], 4),
        "steal_pct": steal_pct, "engine": engine,
        "new": {n: stats([r[n] for r in rows]) for n in names},
        "burst": {
            "step_sent_to_first_chunk": stats([(min(v) - sent[k]) / 1e6 for k, v in inside]),
            "step_sent_to_last_chunk": stats([(max(v) - sent[k]) / 1e6 for k, v in inside]),
            "first_to_last_chunk": stats([(max(v) - min(v)) / 1e6 for _, v in inside]),
        },
        "lag": {"server_ping": lag(s["pings"]), "server_step": lag(s["steps"]),
                "client_ping": lag(c["pings"])},
    }  # fmt: skip


def flat(x):
    """The figures of one cell that are compared, by name."""
    out = {k: x[k] for k in ("server_cpu_pct", "server_cpu_us_per_chunk", "client_cpu_pct")}
    for group in ("burst", "new", "lag"):
        for name, st in x[group].items():
            for q in ("mean", "p50", "p95"):
                out[f"{group}.{name}.{q}"] = st[q]
    return out


def over(xs):
    sd = statistics.stdev(xs) if len(xs) > 1 else 0.0
    figures = {"mean": statistics.mean(xs), "min": min(xs), "max": max(xs), "sd": sd}
    return {k: round(v, 4) for k, v in figures.items()}


def compare(passes):
    """Per load level: each form's figures over the passes, and A minus B pass by pass."""
    out = {}
    for level in ("plain", "padded"):
        a, b = ([flat(p[f"{f} {level}"]) for p in passes] for f in "AB")
        out[level] = {
            k: {"A": over([x[k] for x in a]), "B": over([x[k] for x in b]),
                "A-B": over([x[k] - y[k] for x, y in zip(a, b, strict=True)]),
                "A-B by pass": [round(x[k] - y[k], 4) for x, y in zip(a, b, strict=True)]}
            for k in a[0]
        }  # fmt: skip
        pair = []  # the same request (same arrival time and body) in A and in B
        for p in passes:
            ra, rb = (p[f"{f} {level}"]["requests"] for f in "AB")
            pair += [{n: ra[r][n] - rb[r][n] for n in ra[r]} for r in ra if r in rb]
        out[level]["paired requests, A-B"] = {
            n: {"n": len(pair), "mean": round(statistics.mean(d[n] for d in pair), 4),
                "median": round(statistics.median(d[n] for d in pair), 4),
                "se": round(statistics.stdev(d[n] for d in pair) / len(pair) ** 0.5, 4)}
            for n in pair[0]
        }  # fmt: skip
    return out


def table(host, pad_ns, natural, cmp):
    lines = [f"CPU: {host['cpu']}, {host['cpus']} vCPU, pins {host['pins']}. Pad {pad_ns} ns "
             f"a token (calibration cell: {natural} us a chunk without it).", ""]  # fmt: skip
    for level, rows in cmp.items():
        lines += [f"**{level}**, means over passes; A = usage in every chunk, B = at the end", "",
                  "| figure (ms unless named) | A | B | A-B mean (min to max; sd) |",
                  "|---|---|---|---|"]  # fmt: skip
        for k, v in rows.items():
            if k != "paired requests, A-B":
                d = v["A-B"]
                lines.append(f"| {k} | {v['A']['mean']} | {v['B']['mean']} | {d['mean']} "
                             f"({d['min']} to {d['max']}; {d['sd']}) |")  # fmt: skip
        lines += ["", "Paired requests, A-B: " + "; ".join(
            f"{n} {v['mean']} (se {v['se']}, median {v['median']}, n {v['n']})"
            for n, v in rows["paired requests, A-B"].items()), ""]  # fmt: skip
    return "\n".join(lines) + "\n"


def problems(name, x):
    """Reasons a cell is not what it says it measures."""
    bad = []
    if x["bad"]:
        bad.append(f"{x['bad']} failed or short requests")
    if abs(x["wire_bytes_per_chunk"] - WIRE_BYTES[x["form"]]) > 4:
        bad.append(f"{x['wire_bytes_per_chunk']} bytes a chunk, expected {WIRE_BYTES[x['form']]}")
    if abs(x["client_chunks"] - x["server_tokens"]) > 0.01 * x["server_tokens"]:
        bad.append(
            f"client read {x['client_chunks']} chunks, server made {x['server_tokens']} tokens"
        )
    return [f"{name}: {b}" for b in bad]


def role_main(a):
    import tempfile

    pin = cpus()
    host = {"cpu": micro.cpu_model(), "cpus": os.cpu_count(), "pins": pin,
            "kernel": os.uname().release, "python": sys.version.split()[0]}  # fmt: skip
    print(json.dumps(host), flush=True)
    versions = {p: micro.version(p) for p in ("pydantic", "pydantic-core", "fastapi", "starlette",
                                              "uvicorn", "uvloop", "httptools")}  # fmt: skip
    rng = random.Random(a.seed)
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        calibration = cell(a, pin, tmp, "B", 0, f"{a.seed}-calibration", 2, 8)
        natural = calibration["server_cpu_us_per_chunk"]
        pad_ns = max(0, round((a.target_us - natural) * 1000))
        passes, bad = [], []
        for i in range(a.passes):
            names = [f"{f} {level}" for level in ("plain", "padded") for f in "AB"]
            done = {}
            for name in rng.sample(names, 4):
                x = cell(a, pin, tmp, name[0], pad_ns if name.endswith("padded") else 0,
                         f"{a.seed}-{i}", a.warm_s, a.window_s)  # fmt: skip
                done[name] = x
                bad += problems(f"pass {i} {name}", x)
                print(f"pass {i} {name}: server {x['server_cpu_pct']}% = "
                      f"{x['server_cpu_us_per_chunk']} us/chunk, client {x['client_cpu_pct']}%, "
                      f"{x['chunks_per_s']} chunks/s, steal {x['steal_pct']}, "
                      f"wire to head {x['new']['wire_to_head']}, step sent to last chunk "
                      f"{x['burst']['step_sent_to_last_chunk']}", flush=True)  # fmt: skip
            passes.append(done)
    cmp = compare(passes)
    result = {"host": host, "versions": versions, "seed": a.seed, "period_ns": PERIOD_NS,
              "warm_s": a.warm_s, "window_s": a.window_s, "target_us": a.target_us,
              "pad_ns": pad_ns, "calibration": calibration, "problems": bad, "comparison": cmp,
              "passes": passes}  # fmt: skip
    with gzip.open(a.out, "wt") as f:
        json.dump(result, f)
    short = table(host, pad_ns, natural, cmp)
    print(short)
    if a.summary:
        with a.summary.open("a") as f:
            f.write(short)
    if bad:
        sys.exit("\n".join(bad))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True, help="a vLLM v0.30.0 checkout")
    ap.add_argument("--passes", type=int, default=5)
    ap.add_argument("--warm-s", type=float, default=3)
    ap.add_argument("--window-s", type=float, default=30)
    ap.add_argument("--target-us", type=float, default=144,
                    help="B's CPU a chunk, padded; the pod: 29.2%% / 2,033 a second")  # fmt: skip
    ap.add_argument("--seed", default="1", help="traffic; give every job its own")
    ap.add_argument("--out", type=Path, required=True, help="gzipped JSON")
    ap.add_argument("--summary", type=Path)
    ap.add_argument("--role", choices=("main", "server", "client", "engine"), default="main")
    ap.add_argument("--cpu", type=int)
    ap.add_argument("--form", choices=tuple(FORMS))
    ap.add_argument("--pad-ns", type=int, default=0)
    for name in ("--port", "--server-udp", "--client-udp", "--t0"):
        ap.add_argument(name, type=int)
    a = ap.parse_args()
    a.source = a.source.resolve()
    a.root = a.source / "vllm"
    if a.cpu is not None:
        os.sched_setaffinity(0, {a.cpu})
    {"main": role_main, "server": role_server, "client": role_client, "engine": role_engine}[
        a.role
    ](a)


if __name__ == "__main__":
    main()
