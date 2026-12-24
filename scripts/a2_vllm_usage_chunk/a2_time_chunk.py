#!/usr/bin/env python3
"""A2: CPU cost of building one streamed chunk in vLLM v0.30.0, by usage form.

The code timed is vLLM's own, taken by AST from a source checkout (no import of `vllm`, so
no torch) or, with --installed, from the installed package's files: the pydantic classes of
the chunk and the whole method `OpenAIServingCompletion.completion_stream_generator`,
compiled unchanged. Only `self` is a stub. The chat path (the 8B's endpoint) uses vLLM's
classes with the per-chunk statements replayed by hand (`chat_generator` below; no parser).

Forms: none        no stream_options
       end         {"include_usage": true}                                  (the bare arm)
       continuous  {"include_usage": true, "continuous_usage_stats": true}  (direct, gateway)

Parts: micro  the generator alone, driven in a tight loop: ns per chunk (check A2 runs this only)
       http   (NOT run for A2) the same generator behind FastAPI/uvicorn/uvloop on 127.0.0.1, N open streams
              fed one token each per tick, read by a client in another process: CPU of the
              server's one thread, how long one tick's burst takes to go out, and how late a
              new request's first chunk leaves

Not included (same in both forms on the pod): ZMQ receive, msgspec decode, detokenize,
stats, tokenizing the prompt, access log. No GPU, no model.

Run from any directory but the source checkout:
  python -I a2_time_chunk.py --source /path/to/vllm-src [--out result.json]
What each output field means: README.md beside this file. --http was never run for A2.
"""

import __future__

import argparse
import ast
import asyncio
import contextlib
import gc
import importlib.util
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
import typing
from array import array
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from types import SimpleNamespace

import pydantic

FORMS = ("none", "end", "continuous")
OPTIONS = {
    "none": None,
    "end": {"include_usage": True},
    "continuous": {"include_usage": True, "continuous_usage_stats": True},
}
SHAPES = {
    # endpoint, model, prompt tokens, output tokens, open streams, chunks/s
    "70b": ("completions", "llama-3.3-70b-instruct-fp8", 1025, 1024, 55, 2040),
    "8b": ("chat", "qwen3-8b", 1010, 320, 25, 720),
}
PATHS = {
    "70b": "/v1/completions: vLLM's own completion_stream_generator",
    "8b": "/v1/chat/completions: vLLM's classes, per-chunk statements REPLAYED BY HAND, no parser",
}
# Bytes a chunk these forms must have, else the timed code is not what the pod ran. "70b" and
# "8b" continuous were compared with the pod's own proxy log (333.5; 327.0 to 327.4); the other
# figures are what the same vLLM code gave on the first (macOS) run. The tolerance is ours.
EXPECTED_BYTES = {
    "70b": {"none": 258.5, "end": 258.5, "continuous": 333.4},
    "8b": {"none": 220.6, "end": 220.6, "continuous": 328.2},
}
BYTES_TOLERANCE = 2.0
WORDS = (
    " the, of and to in is that for it as was with be by on not he his but at are this have"
    " from or had an they which one you were all her she there would their we him been has"
    " when who will no more if out so what up said about than into them can only other time"
    " new some could these two may first then do any like my now over such our man even most"
    " made after also did many off before must well back through years much where your way"
).split(" ")[1:]

# ------------------------------------------------------------------ vLLM's code, by AST

P = "entrypoints/"
CLASSES = [
    (P + "serve/engine/protocol.py",
     ["_REMOVED_GUIDED_FIELDS", "OpenAIBaseModel", "PromptTokenUsageInfo",
      "CompletionTokenUsageInfo", "UsageInfo"]),
    (P + "generate/base/protocol.py",
     ["SpeculativeDecodingMetrics", "PerRequestMetrics", "StreamOptions", "DeltaFunctionCall",
      "DeltaToolCall", "DeltaMessage"]),
    (P + "openai/completion/protocol.py",
     ["CompletionLogProbs", "CompletionResponseStreamChoice", "CompletionStreamResponse"]),
    (P + "openai/chat_completion/protocol.py",
     ["ChatCompletionLogProb", "ChatCompletionLogProbsContent", "ChatCompletionLogProbs",
      "ChatCompletionResponseStreamChoice", "ChatCompletionStreamResponse"]),
]  # fmt: skip
FUNCTIONS = [
    (P + "serve/utils/api_utils.py", None, "should_include_usage"),
    ("utils/async_utils.py", None, "merge_async_iterators"),
    ("utils/collection_utils.py", None, "as_list"),
    (P + "generate/base/serving.py", None, "build_spec_decoding_metrics"),
    (P + "openai/completion/serving.py", "OpenAIServingCompletion", "completion_stream_generator"),
]


def _name(node):
    if isinstance(node, ast.Assign):
        return getattr(node.targets[0], "id", None)
    return getattr(node, "name", None)


def load(root: Path) -> dict:
    log = SimpleNamespace(
        debug=lambda *a, **k: None, warning_once=lambda *a, **k: None,
        exception=lambda *a, **k: sys.exit(f"vLLM's generator failed: {sys.exc_info()[1]!r}"),
    )  # fmt: skip
    ns = {"__name__": "vllm_extract", "logger": log, "time": time, "asyncio": asyncio}
    ns.update({k: getattr(typing, k) for k in typing.__all__})
    ns.update({k: getattr(pydantic, k) for k in (
        "BaseModel", "ConfigDict", "Field", "SerializeAsAny", "model_validator",
        "model_serializer", "field_validator")})  # fmt: skip
    ns.update(contextlib=contextlib, FIRST_COMPLETED=asyncio.FIRST_COMPLETED,
              GenerationError=type("GenerationError", (Exception,), {}),
              random_uuid=lambda: os.urandom(8).hex(),
              make_tool_call_id=lambda: "call-" + os.urandom(8).hex())  # fmt: skip
    where = {}
    for rel, names in CLASSES:
        path = root / rel
        found = {_name(n): n for n in ast.parse(path.read_text()).body if _name(n) in names}
        for name in names:
            node = found.get(name)
            if node is None:
                sys.exit(f"{rel}: no {name}: not the source this script was written for")
            exec(compile(ast.Module([node], []), str(path), "exec"), ns)
            where[name] = f"{rel}:{node.lineno}"
    for rel, cls, name in FUNCTIONS:
        path = root / rel
        body = ast.parse(path.read_text()).body
        if cls:
            body = next(n for n in body if _name(n) == cls).body
        node = next(n for n in body if _name(n) == name)
        flag = __future__.annotations.compiler_flag
        exec(compile(ast.Module([node], []), str(path), "exec", flag, True), ns)
        where[name] = f"{rel}:{node.lineno}"
    ns["_where"] = where
    return ns


class FakeServing:
    """The `self` completion_stream_generator reads; flags as the pod starts vLLM."""

    enable_force_include_usage = False
    enable_prompt_tokens_details = True  # --enable-prompt-tokens-details
    enable_per_request_metrics = False
    system_fingerprint = "vllm-0.30.0-tp2-00000000"

    def _raise_if_error(self, finish_reason, request_id):  # generate/base/serving.py:204
        if finish_reason == "error":
            raise RuntimeError(request_id)


async def chat_generator(ns, stream_options, result_generator, rid, created, model):
    """chat_completion/serving.py:509-901, the statements a plain content stream runs."""
    Chunk, Choice = ns["ChatCompletionStreamResponse"], ns["ChatCompletionResponseStreamChoice"]
    Delta, Usage = ns["DeltaMessage"], ns["UsageInfo"]
    include_usage, continuous = ns["should_include_usage"](stream_options, False)
    done, first, text_so_far = 0, True, ""
    async for res in result_generator:
        prompt = len(res.prompt_token_ids)
        if first:
            chunk = Chunk(id=rid, object="chat.completion.chunk", created=created, choices=[
                Choice(index=0, delta=Delta(role="assistant", content=""), logprobs=None,
                       finish_reason=None)], model=model, prompt_token_ids=None, prompt_text=None)
            if continuous:
                chunk.usage = Usage(prompt_tokens=prompt, completion_tokens=0,
                                    total_tokens=prompt, completion_tokens_details=None)
            yield f"data: {chunk.model_dump_json(exclude_unset=True)}\n\n"
            first = False
        for output in res.outputs:
            delta = Delta(content=output.text)
            text_so_far += output.text
            done += len(output.token_ids)
            if output.finish_reason is None:
                choice = Choice(index=0, delta=delta, logprobs=None, finish_reason=None,
                                token_ids=None)
            else:
                choice = Choice(index=0, delta=delta, logprobs=None,
                                finish_reason=output.finish_reason,
                                stop_reason=output.stop_reason, token_ids=None)
            chunk = Chunk(id=rid, object="chat.completion.chunk", created=created,
                          choices=[choice], model=model)
            if continuous:
                chunk.usage = Usage(prompt_tokens=prompt, completion_tokens=done,
                                    total_tokens=prompt + done, completion_tokens_details=None)
            data = chunk.model_dump_json(exclude_unset=True)
            yield f"data: {data}\n\n"
    if include_usage:
        chunk = Chunk(id=rid, object="chat.completion.chunk", created=created, choices=[],
                      model=model, usage=Usage(prompt_tokens=prompt, completion_tokens=done,
                                               total_tokens=prompt + done))
        yield f"data: {chunk.model_dump_json(exclude_unset=True, exclude_none=True)}\n\n"
    yield "data: [DONE]\n\n"


def outputs(prompt_ids, n_out, seed=0):
    """One stream's RequestOutput objects: one token each, a finish reason on the last."""
    rng = random.Random(seed)
    out = []
    for i in range(n_out):
        o = SimpleNamespace(index=0, text=" " + rng.choice(WORDS), token_ids=[i], logprobs=None,
                            finish_reason="length" if i == n_out - 1 else None, stop_reason=None,
                            spec_decode_metrics=None)
        out.append(SimpleNamespace(prompt="x", prompt_token_ids=prompt_ids, prompt_logprobs=None,
                                   num_cached_tokens=0, outputs=[o], metrics=None,
                                   finished=i == n_out - 1, spec_decode_metrics=None))
    return out


def make_stream(ns, endpoint, model, form, n_out, source):
    """vLLM's stream generator over `source`, an async iterator of RequestOutput objects."""
    opts = OPTIONS[form]
    so = ns["StreamOptions"](**opts) if opts is not None else None
    created, rid = int(time.time()), ns["random_uuid"]()  # 16 hex, as vllm.utils.random_uuid
    if endpoint == "chat":
        return chat_generator(ns, so, source, "chatcmpl-" + rid, created, model)
    req = SimpleNamespace(n=1, stream_options=so, max_tokens=n_out, echo=False, logprobs=None,
                          return_token_ids=None, return_tokens_as_token_ids=None,
                          logprob_token_ids=None)  # fmt: skip
    return ns["completion_stream_generator"](
        FakeServing(), req, [None], ns["merge_async_iterators"](source), "cmpl-" + rid, created,
        model, num_prompts=1, tokenizer=None, request_metadata=SimpleNamespace())  # fmt: skip


# ------------------------------------------------------------------ part 1: micro


async def _source(items):
    for item in items:
        yield item


def _next(gen):
    """`anext(gen)` with no event loop: nothing in the generator really waits here."""
    try:
        gen.__anext__().send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("the generator waited")


def one_stream(ns, shape, form, items):
    """CPU ns of the whole stream, a time stamp after each chunk, the chunks, the bytes after them."""
    endpoint, model, _, n_out, _, _ = SHAPES[shape]
    gen = make_stream(ns, endpoint, model, form, n_out, _source(items))
    stamps, pieces, tail = [0] * (n_out + 1), [], []
    clock = time.perf_counter_ns
    if endpoint == "chat":
        _next(gen)  # the role chunk and the first token are two yields of one output
    cpu0 = time.thread_time_ns()
    stamps[0] = clock()
    for i in range(n_out):
        pieces.append(_next(gen))
        stamps[i + 1] = clock()
    cpu = time.thread_time_ns() - cpu0
    with contextlib.suppress(StopAsyncIteration):
        while True:
            tail.append(_next(gen))  # not timed: the final usage chunk and [DONE]
    return cpu, stamps, pieces, tail


def pct(xs, q):
    s = sorted(xs)
    return s[min(len(s) - 1, int(q / 100 * len(s)))]


def spread(xs):
    return {"mean": round(statistics.mean(xs)), "min": round(min(xs)), "max": round(max(xs)),
            "sd": round(statistics.stdev(xs))}  # fmt: skip


def wall_stats(xs):
    return {"mean": round(statistics.mean(xs)), "p50": pct(xs, 50), "p99": pct(xs, 99)}


def one_pass(ns, shape, items, streams, warmup, rng):
    """One pass: `warmup` streams per form left out, then `streams` per form, interleaved."""
    n_out = SHAPES[shape][3]
    cpu = {f: [] for f in FORMS}  # one figure per stream: its CPU ns / its chunks
    lat = {f: array("q") for f in FORMS}  # one figure per chunk; no objects for the GC to walk
    size, after, example = {}, {}, {}
    for r in range(warmup + streams):
        for form in rng.sample(FORMS, len(FORMS)):  # interleaved: drift hits every form alike
            c, st, pieces, tail = one_stream(ns, shape, form, items)
            if r == 0:
                size[form] = statistics.mean(len(t.encode()) for t in pieces)
                after[form] = [len(t.encode()) for t in tail]
                example[form] = pieces[-2].strip()
            if r >= warmup:
                cpu[form].append(c / n_out)
                lat[form].extend(b - a for a, b in zip(st, st[1:], strict=False))
    return cpu, lat, size, after, example


def micro(ns, shape, passes, streams, warmup):
    _, _, n_prompt, n_out, _, rate = SHAPES[shape]
    items = outputs(list(range(n_prompt)), n_out)
    rng = random.Random(1)
    per_pass, raw = [], []
    pooled = {f: array("q") for f in FORMS}
    gc.collect()
    gc.freeze()
    for _ in range(passes):
        cpu, lat, size, after, example = one_pass(ns, shape, items, streams, warmup, rng)
        mean = {f: statistics.mean(cpu[f]) for f in FORMS}
        median = {f: statistics.median(cpu[f]) for f in FORMS}
        per_pass.append({
            "cpu_ns_per_chunk_mean": {f: round(mean[f]) for f in FORMS},
            "cpu_ns_per_chunk_median_of_streams": {f: round(median[f]) for f in FORMS},
            "wall_ns_per_chunk": {f: wall_stats(lat[f]) for f in FORMS},
            "bytes_per_chunk_mean": {f: round(size[f], 1) for f in FORMS},
            "continuous_minus_end_cpu_ns": round(mean["continuous"] - mean["end"]),
            "continuous_minus_end_cpu_ns_of_medians": round(median["continuous"] - median["end"]),
            "end_minus_none_cpu_ns": round(mean["end"] - mean["none"]),
        })  # fmt: skip
        raw.append({f: [round(x) for x in cpu[f]] for f in FORMS})
        for f in FORMS:
            pooled[f].extend(lat[f])
    forms = {
        f: {
            "chunks_timed": len(pooled[f]),
            "cpu_ns_per_chunk": spread([p["cpu_ns_per_chunk_mean"][f] for p in per_pass]),
            "wall_ns_per_chunk": wall_stats(pooled[f]),
            "bytes_per_chunk_mean": per_pass[0]["bytes_per_chunk_mean"][f],
            "bytes_of_untimed_chunks_after_the_last_token": after[f],
            "example": example[f],
        }
        for f in FORMS
    }
    # O(n)? the first and last tenth of the stream, continuous form
    tenth, every = n_out // 10, pooled["continuous"]
    per = [every[i : i + n_out] for i in range(0, len(every), n_out)]
    first = statistics.median(x for p in per for x in p[5 : 5 + tenth])
    last = statistics.median(x for p in per for x in p[-tenth - 1 : -1])
    extra = spread([p["continuous_minus_end_cpu_ns"] for p in per_pass])
    bad = [
        f"{shape} {f} pass {i}: {p['bytes_per_chunk_mean'][f]} bytes a chunk, expected {EXPECTED_BYTES[shape][f]}"
        for i, p in enumerate(per_pass) for f in FORMS
        if abs(p["bytes_per_chunk_mean"][f] - EXPECTED_BYTES[shape][f]) > BYTES_TOLERANCE
    ]  # fmt: skip
    return {
        "path": PATHS[shape],
        "forms": forms,
        "continuous_minus_end_cpu_ns_over_passes": extra,
        "cpu_points_at_shape_rate": round(extra["mean"] * rate / 1e7, 2),
        "rate_chunks_per_s": rate,
        "continuous_wall_p50_ns_first_tenth_vs_last_tenth": [first, last],
        "bytes_check": bad or "ok",
        "passes": per_pass,
        "cpu_ns_per_chunk_of_every_stream": raw,
    }


def clock_cost():
    """What one time stamp adds to every chunk's figure, in every form alike."""
    xs = [time.perf_counter_ns() for _ in range(100_001)]
    return {"perf_counter_ns_median": statistics.median(b - a for a, b in zip(xs, xs[1:], strict=False))}


def table(result):
    host = result["host"]
    lines = [f"CPU: {host['cpu']}, {host['cpus']} vCPU, Python {host['python']}, "
             f"pydantic {result['versions'].get('pydantic')}", ""]  # fmt: skip
    for shape, m in result["micro"].items():
        lines += [f"**{shape}**, {m['path']}", "",
                  "| form | CPU ns/chunk, mean (min-max of passes) | wall mean | wall p50 | wall p99 | bytes/chunk |",
                  "|---|---|---|---|---|---|"]  # fmt: skip
        for f, x in m["forms"].items():
            c, w = x["cpu_ns_per_chunk"], x["wall_ns_per_chunk"]
            lines.append(f"| {f} | {c['mean']} ({c['min']}-{c['max']}) | {w['mean']} | {w['p50']} "
                         f"| {w['p99']} | {x['bytes_per_chunk_mean']} |")  # fmt: skip
        e = m["continuous_minus_end_cpu_ns_over_passes"]
        lines += ["", f"continuous - end: {e['mean']} ns CPU a chunk (passes {e['min']} to {e['max']}, "
                  f"sd {e['sd']}); x {m['rate_chunks_per_s']} chunks/s = {m['cpu_points_at_shape_rate']} "
                  f"points of one CPU. Bytes check: {m['bytes_check']}", ""]  # fmt: skip
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ part 2: http


class Queue:
    """output_processor.RequestOutputCollector + AsyncLLM.generate()'s loop, for one stream."""

    def __init__(self, items, limit):
        self.items, self.limit, self.i = items, limit, 0
        self.output, self.ready, self.put_at, self.sent_at = None, asyncio.Event(), 0, 0

    def put(self, now):
        if self.i >= self.limit or self.output is not None:
            return False
        self.output, self.put_at = self.items[self.i % len(self.items)], now
        self.i += 1
        self.ready.set()
        return True

    async def __aiter__(self):
        while True:
            if self.i and self.output is None:
                # asked again: StreamingResponse has handed the last chunk to the transport
                self.sent_at = time.perf_counter_ns()
                if self.i >= self.limit:
                    return
            while self.output is None:
                await self.ready.wait()
            out, self.output = self.output, None
            self.ready.clear()
            yield out


def serve(args):
    import uvicorn
    import uvloop
    from fastapi import FastAPI, Request
    from fastapi.responses import StreamingResponse
    from starlette.middleware.cors import CORSMiddleware

    ns = load(args.root)
    endpoint, model, n_prompt, n_out, n_streams, rate = SHAPES[args.shape]
    items = outputs(list(range(n_prompt)), n_out)[:-1]  # never the finishing one
    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False,
                       allow_methods=["*"], allow_headers=["*"])  # fmt: skip
    streams, probes = [], []

    @app.post("/v1/stream")
    async def stream(raw: Request):
        body = await raw.json()
        probe = body["probe"]
        q = Queue(items, 5 if probe else 1 << 60)
        (probes if probe else streams).append(q)
        gen = make_stream(ns, endpoint, model, args.form, n_out, q)
        return StreamingResponse(content=gen, media_type="text/event-stream")

    async def main():
        config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning",
                                access_log=False)  # fmt: skip
        server = uvicorn.Server(config)
        task = asyncio.create_task(server.serve())
        while not server.started:
            await asyncio.sleep(0.01)
        print(server.servers[0].sockets[0].getsockname()[1], flush=True)
        while len(streams) < n_streams:
            await asyncio.sleep(0.01)
        period = n_streams / rate
        loop = asyncio.get_running_loop()
        start = loop.time()
        warm, total = int(args.warm_s / period), int((args.warm_s + args.window_s) / period)
        chunks, bursts, first, watched = 0, [], [], []
        behind = 0
        cpu0 = wall0 = last_put = 0
        for k in range(total):
            await asyncio.sleep(max(0.0, start + k * period - loop.time()))
            if k == warm:
                cpu0, wall0, chunks, behind = time.thread_time_ns(), time.perf_counter_ns(), 0, 0
            if k > warm:
                bursts.append((max(q.sent_at for q in streams) - last_put) / 1e6)
            for q in [q for q in watched if q.sent_at]:
                if k > warm:
                    first.append((q.sent_at - q.first_put) / 1e6)
                watched.remove(q)
            last_put = time.perf_counter_ns()
            for q in streams:  # one engine step: every running request gets a token
                ok = q.put(last_put)
                chunks += ok
                behind += not ok
            for q in list(probes):  # a new request's first token comes last in the batch
                if q.i == 0:
                    q.first_put = last_put
                    watched.append(q)
                if q.i >= q.limit:
                    probes.remove(q)
                else:
                    chunks += q.put(last_put)
        cpu, wall = time.thread_time_ns() - cpu0, time.perf_counter_ns() - wall0
        print(json.dumps({
            "chunks_per_s": round(chunks / wall * 1e9),
            "server_thread_cpu_percent": round(100 * cpu / wall, 3),
            "cpu_us_per_chunk": round(cpu / chunks / 1e3, 3),
            "burst_ms": {"mean": round(statistics.mean(bursts), 3), "p95": round(pct(bursts, 95), 3)},
            "first_chunk_after_token_ms": {
                "n": len(first), "mean": round(statistics.mean(first), 3),
                "p95": round(pct(first, 95), 3)},
            "chunks_not_sent_before_next_tick": behind,
        }), flush=True)  # fmt: skip
        task.cancel()
        os._exit(0)

    uvloop.run(main())


def client(args):
    """Open the streams, then 2 probe requests a second (~5 kB); read and drop everything."""
    n_streams = SHAPES[args.shape][4]
    pad = "x" * 5000

    async def one(probe):
        body = json.dumps({"probe": probe, "prompt": pad}).encode()
        r, w = await asyncio.open_connection("127.0.0.1", args.port)
        w.write(b"POST /v1/stream HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)  # fmt: skip
        with contextlib.suppress(ConnectionError):
            while await r.read(65536):
                pass
        w.close()

    async def main():
        tasks = [asyncio.create_task(one(False)) for _ in range(n_streams)]
        while not tasks[0].done():
            await asyncio.sleep(0.5)
            tasks.append(asyncio.create_task(one(True)))

    with contextlib.suppress(Exception):
        asyncio.run(main())


def http_cell(args, shape, form):
    base = [sys.executable, "-I", os.path.abspath(__file__), "--source", str(args.root),
            "--shape", shape, "--form", form]  # fmt: skip
    times = ["--warm-s", str(args.warm_s), "--window-s", str(args.window_s)]
    srv = subprocess.Popen([*base, *times, "--role", "server"], stdout=subprocess.PIPE, text=True)
    port = srv.stdout.readline().strip()
    cli = subprocess.Popen([*base, "--role", "client", "--port", port])
    try:
        line = srv.stdout.readline()
        return json.loads(line)
    finally:
        srv.wait(timeout=30)
        cli.kill()
        cli.wait()


def http(args, shape):
    cells = {f: [] for f in ("end", "continuous")}
    for r in range(args.http_reps):
        order = ("end", "continuous") if r % 2 == 0 else ("continuous", "end")
        for form in order:
            cells[form].append(http_cell(args, shape, form))
    pairs = zip(cells["end"], cells["continuous"], strict=True)
    delta = [
        {"cpu_points": round(c["server_thread_cpu_percent"] - e["server_thread_cpu_percent"], 3),
         "cpu_us_per_chunk": round(c["cpu_us_per_chunk"] - e["cpu_us_per_chunk"], 3),
         "burst_mean_ms": round(c["burst_ms"]["mean"] - e["burst_ms"]["mean"], 3),
         "first_chunk_mean_ms": round(c["first_chunk_after_token_ms"]["mean"]
                                      - e["first_chunk_after_token_ms"]["mean"], 3)}
        for e, c in pairs
    ]  # fmt: skip
    return {"cells": cells, "continuous_minus_end_by_rep": delta}


# ------------------------------------------------------------------ main


def cpu_model():
    with contextlib.suppress(OSError):
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, help="a vLLM v0.30.0 checkout")
    ap.add_argument("--installed", action="store_true", help="read the installed vllm's files")
    ap.add_argument("--passes", type=int, default=10, help="micro: repeated passes")
    ap.add_argument("--streams", type=int, default=100, help="micro: timed streams per form and pass")
    ap.add_argument("--warmup", type=int, default=10, help="micro: streams per form and pass left out")
    ap.add_argument("--http", action="store_true")
    ap.add_argument("--http-reps", type=int, default=5)
    ap.add_argument("--warm-s", type=float, default=3)
    ap.add_argument("--window-s", type=float, default=15)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--summary", type=Path, help="append the short table to this file")
    ap.add_argument("--role", choices=("main", "server", "client"), default="main")
    ap.add_argument("--shape", choices=tuple(SHAPES), default="70b")
    ap.add_argument("--form", choices=FORMS, default="end")
    ap.add_argument("--port", type=int)
    args = ap.parse_args()
    if args.installed:
        spec = importlib.util.find_spec("vllm")  # finds it, does not import it
        args.root = Path(spec.origin).parent
    elif args.source:
        args.root = args.source.resolve()
        if (args.root / "vllm").is_dir():
            args.root /= "vllm"
    else:
        ap.error("--source or --installed")
    if Path.cwd().resolve().is_relative_to(args.root.parent) and args.source:
        ap.error("do not run from inside the source checkout")
    if args.role != "main":
        return serve(args) if args.role == "server" else client(args)

    ns = load(args.root)
    versions = {}
    for p in ("vllm", "pydantic", "pydantic-core", "fastapi", "starlette", "uvicorn", "uvloop", "httptools"):
        with contextlib.suppress(PackageNotFoundError):
            versions[p] = version(p)
    result = {
        "host": {"cpu": cpu_model(), "cpus": os.cpu_count(), "platform": platform.platform(),
                 "python": platform.python_version()},
        "versions": versions,
        "clock": clock_cost(),
        "settings": {"passes": args.passes, "streams": args.streams, "warmup": args.warmup},
        "vllm_code": ns["_where"],
        "micro": {s: micro(ns, s, args.passes, args.streams, args.warmup) for s in SHAPES},
    }  # fmt: skip
    if args.http:
        result["http"] = {s: http(args, s) for s in SHAPES}
    if args.out:
        args.out.write_text(json.dumps(result) + "\n")
    short = table(result)
    print(short)
    if args.summary:
        with args.summary.open("a") as f:
            f.write(short)
    for m in result["micro"].values():
        del m["cpu_ns_per_chunk_of_every_stream"]  # in --out only
    print(json.dumps(result, indent=1))
    bad = [m["bytes_check"] for m in result["micro"].values() if m["bytes_check"] != "ok"]
    if bad:
        sys.exit(f"chunk bytes are not the pod's: {bad}")


if __name__ == "__main__":
    main()
