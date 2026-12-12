"""The bare arm's client (`loom_devstack.m4_c10_bare`): the standard-library copy of the
bench's client pinned to the bench's own code (the body, the SSE timing points, the line
and chunk decoding, the percentiles and the summary), the output framing, the launch
lines, and real repetitions and preflights against a local engine over loopback. The two
clients fed the same stream: `test_devstack_m4_c10_bare_agree.py`; the program as the pod
runs it (the loader, stdin, signals): `test_devstack_m4_c10_bare_proc.py`.

The real-socket runs here check only what the scheduler cannot break: lower bounds (no
client sees a token before the engine sends it), counts, bodies and generous upper
bounds; never a tolerance on wall-clock figures.
"""

from __future__ import annotations

import ast
import asyncio
import base64
import gzip
import hashlib
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from devstack_m4_c10_bare_stub import (
    MODEL,
    RUN_ID,
    SECRET_PROMPT,
    Engine,
    Plan,
    VClock,
    framed,
    index_of,
    request,
)

from loom_bench.client import openai_stream
from loom_bench.client.openai_stream import PreparedRequest
from loom_bench.loadgen import native
from loom_bench.metrics.summary import summarize_run
from loom_bench.records import RequestRecord, RequestStatus
from loom_bench.slo import PERCENTILES
from loom_devstack import m4_c10_bare as bare
from loom_devstack import m4_c10_direct as direct
from loom_devstack import m4_items_load as load
from loom_platform.testing_ports import refused_port

REPO = Path(__file__).resolve().parents[3]
SALT = "fedcba9876543210"
# The engine's sleeps may end up to one tick of the loop's clock early (asyncio runs a timer
# due within the clock's resolution: 15.6 ms on Windows, 1 ns on Linux): the lower bounds
# below allow two ticks and a millisecond.
EARLY_MS = 2000 * time.get_clock_info("monotonic").resolution + 1.0


# ---------------------------------------------------------------------------- pinned copies


def test_the_copied_constants_are_the_bench_and_direct_clients() -> None:
    assert bare.REQUEST_FIELDS == direct.REQUEST_FIELDS
    assert bare.CPU_SLICE_S == direct.CPU_SLICE_S == load.DIRECT_CPU_SLICE_S
    assert bare.MAX_ERRORS == direct.MAX_ERRORS
    assert bare.DEADLINE_SLACK_S == direct.DEADLINE_SLACK_S
    assert bare.LOOP_LAG_TICK_S == native.LOOP_LAG_TICK_S
    assert bare.MAX_ERROR_CHARS == openai_stream.MAX_ERROR_CHARS
    assert bare.API_PATHS == openai_stream.API_PATHS
    assert bare.PERCENTILES == PERCENTILES
    assert tuple(s.value for s in RequestStatus) == bare.STATUSES


def test_the_module_is_standard_library_only_and_parses_on_its_oldest_python() -> None:
    """The pod has no repository and no packages: every import is the standard library's,
    and the text parses with the grammar of `MIN_PYTHON`."""
    src = Path(bare.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src, feature_version=bare.MIN_PYTHON)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import"
            names.add(str(node.module).split(".")[0])
    assert names, "no imports found"
    assert names <= set(sys.stdlib_module_names) | {"__future__"}, names - set(
        sys.stdlib_module_names
    )
    ast.parse(bare.LOADER, feature_version=(3, 7))  # the loader must reach its refusal


def test_the_pods_python_is_new_enough() -> None:
    """The serving pod's interpreter as the repository pins it (the pod proxy bundle's
    `python`, config/serving-artifacts.lock) is at least `MIN_PYTHON`."""
    text = (REPO / "config" / "serving-artifacts.lock").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("python = "))
    pinned = tuple(int(p) for p in line.split('"')[1].split("."))
    assert pinned >= bare.MIN_PYTHON
    # MIN_PYTHON's source (the package's item 28): the proxy bundle's TARGET_PYTHON, the
    # repository's assumption of the pod's interpreter ("vLLM images ship CPython 3.12").
    src = (REPO / "services" / "podproxy" / "src" / "loom_podproxy" / "bundle.py").read_text(
        encoding="utf-8"
    )
    target = next(ln for ln in src.splitlines() if ln.startswith("TARGET_PYTHON = "))
    assert tuple(int(p) for p in target.split('"')[1].split(".")) == bare.MIN_PYTHON == (3, 12)


def test_importing_the_module_runs_nothing() -> None:
    src = Path(bare.__file__).read_text(encoding="utf-8")
    assert 'if __name__ == "__main__":' in src
    assert not hasattr(bare, "M4_DATA")


# ---------------------------------------------------------------------------- the request


async def _bench_request(payload: dict[str, Any], endpoint: str) -> httpx.Request:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=b"data: [DONE]\n\n"
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        prep = PreparedRequest(request_id="r", endpoint=endpoint, payload=payload)  # type: ignore[arg-type]
        await openai_stream.send(http, "http://e/v1", prep, 0.0, timeout_s=5, model=MODEL)
    return seen[0]


@pytest.mark.parametrize("endpoint", ["chat", "completions"])
def test_the_body_is_the_bench_clients_bytes_with_the_salt(endpoint: str) -> None:
    """The bytes the bench's client sends for the set's payload with the salt in it (as
    `m4_c10_direct.prepared` puts it there), non-ASCII text included."""
    payload = request(3, endpoint)["payload"]
    sent = asyncio.run(_bench_request(dict(payload, cache_salt=SALT), endpoint))
    assert bare.request_body(payload, MODEL, SALT) == sent.content
    body = json.loads(sent.content)
    assert body["stream_options"] == {"include_usage": True}  # usage once, at the end
    assert body["cache_salt"] == SALT
    head = bare.request_head(endpoint, 8000, len(sent.content)).decode()
    assert head.startswith(f"POST {sent.url.path} HTTP/1.1\r\n")
    hdrs = dict(line.split(": ", 1) for line in head.split("\r\n")[1:] if line)
    for name in ("Accept", "Accept-Encoding", "Content-Type", "Content-Length"):
        assert hdrs[name] == sent.headers[name], name
    assert "Authorization" not in hdrs and "Connection" not in hdrs
    assert hdrs["Host"] == "127.0.0.1:8000"


def test_a_body_without_the_salt_is_the_bench_clients() -> None:
    payload = request(1)["payload"]
    sent = asyncio.run(_bench_request(dict(payload), "chat"))
    assert bare.request_body(payload, MODEL, None) == sent.content


# ---------------------------------------------------------------------------- decoding


def test_the_line_decoder_is_httpx_s() -> None:
    from httpx._decoders import LineDecoder

    rnd = random.Random(7)
    text = "data: a\r\n\r\ndata: b\n\n: keepalive\rdata: c x\r\n\x85data: é\n" * 20
    for _ in range(200):
        mine, theirs = bare.LineDecoder(), LineDecoder()
        cuts = sorted(rnd.sample(range(1, len(text)), 30))
        pieces = [text[a:b] for a, b in zip([0, *cuts], [*cuts, len(text)], strict=True)]
        got = [ln for p in pieces for ln in mine.decode(p)] + mine.flush()
        want = [ln for p in pieces for ln in theirs.decode(p)] + theirs.flush()
        assert got == want


def test_the_chunked_decoder_reads_any_split() -> None:
    rnd = random.Random(11)
    parts = [b"data: one\n\n", b"x" * 300, b"data: \xc3\xa9\n\n", b"z"]
    wire = b"".join(framed(p) for p in parts[:2])
    wire += b"%x;ext=1\r\n" % len(parts[2]) + parts[2] + b"\r\n" + framed(parts[3])
    wire += b"0\r\ntrailer: 1\r\n\r\nGARBAGE"
    for _ in range(200):
        dec = bare.ChunkedDecoder()
        cuts = sorted(rnd.sample(range(1, len(wire)), 15))
        out = b""
        for a, b in zip([0, *cuts], [*cuts, len(wire)], strict=True):
            out += dec.feed(wire[a:b])
        assert dec.done
        assert out == b"".join(parts)


@pytest.mark.parametrize(
    "wire", [b"zz\r\n", b"3\r\nabcXY", b"\r\n", b"5" * 2000], ids=["size", "crlf", "empty", "long"]
)
def test_a_malformed_chunked_body_raises(wire: bytes) -> None:
    with pytest.raises(ValueError):
        bare.ChunkedDecoder().feed(wire)


def test_the_charset_is_the_content_types_or_utf8() -> None:
    assert bare.charset_of("text/event-stream; charset=latin-1") == "latin-1"
    assert bare.charset_of("text/event-stream") == "utf-8"
    assert bare.charset_of("text/event-stream; charset=nonesuch") == "utf-8"


# A stream's raw body as (virtual time, bytes) pieces, and its end time.
CHAT = {"model": MODEL, "messages": [{"role": "user", "content": "x 1"}],
        "stream_options": {"include_usage": True}}  # fmt: skip


def _sse(obj: Any) -> bytes:
    return f"data: {obj if isinstance(obj, str) else json.dumps(obj)}\n\n".encode()


def _tok(text: str, finish: str | None = None, **delta: Any) -> dict[str, Any]:
    return {"choices": [{"index": 0, "delta": {"content": text, **delta},
                         "finish_reason": finish}]}  # fmt: skip


USAGE = {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 3,
                                  "prompt_tokens_details": {"cached_tokens": 2}}}  # fmt: skip
STREAMS: dict[str, list[tuple[float, bytes]]] = {
    "chat": [(0.01, _sse(_tok(""))), (0.05, _sse(_tok("a"))), (0.07, _sse(_tok("b"))),
             (0.10, _sse(_tok("c", "length")) + _sse(USAGE) + _sse("[DONE]"))],
    "completions": [(0.04, _sse({"choices": [{"index": 0, "text": "a"}]})),
                    (0.09, _sse({"choices": [{"index": 0, "text": "b", "finish_reason": "stop"}],
                                 "usage": {"prompt_tokens": 3, "completion_tokens": 2}})),
                    (0.09, _sse("[DONE]"))],
    "reasoning first": [(0.03, _sse(_tok("", reasoning_content="r"))), (0.06, _sse(_tok("a"))),
                        (0.08, _sse("[DONE]"))],
    "tool calls": [(0.02, _sse(_tok("", tool_calls=[{"id": "t"}]))), (0.03, _sse("[DONE]"))],
    "error chunk": [(0.02, _sse(_tok("a"))), (0.04, _sse({"error": {"message": "boom"}})),
                    (0.05, _sse(_tok("b")))],
    "malformed": [(0.02, _sse(_tok("a"))), (0.03, b"data: {not json\n\n")],
    "not a dict": [(0.02, b"data: [1, 2]\n\n")],
    "no done, finished": [(0.02, _sse(_tok("a"))), (0.04, _sse(_tok("b", "stop")))],
    "no done, cut": [(0.02, _sse(_tok("a"))), (0.04, _sse(_tok("b")))],
    "no newline at the end": [(0.02, _sse(_tok("a"))), (0.03, b'data: {"choices": []}')],
    "comments, CRLF, splits": [
        (0.01, b": keepalive\r\n\r\nevent: x\r\nid: 1\r\n"),
        (0.02, b'data: {"choices": [{"index": 0, "delta": {"content": "\xc3'),
        (0.03, b'\xa9"}}]}\r\n\r\ndata: {"choices": [{"index": 0, "delta": {"conte'),
        (0.05, b'nt": "b"}}]}\n\n'
               b'data: {"choices": [{"index": 0, "delta": {"content": "c"}}]}\n\n'),
        (0.06, b"data: [DONE]\n\n"),
    ],
}  # fmt: skip
END_AT = 0.2


class _VReader:
    """A chunked body for the bare client's `Body`: each piece at its virtual time."""

    def __init__(self, clock: VClock, pieces: list[tuple[float, bytes]]) -> None:
        self.clock = clock
        self.reads = [(t, framed(b)) for t, b in pieces] + [(END_AT, b"0\r\n\r\n")]

    async def read(self, n: int) -> bytes:
        if not self.reads:
            return b""
        t, data = self.reads.pop(0)
        self.clock.t = t
        return data


class _VStream(httpx.AsyncByteStream):
    def __init__(self, clock: VClock, pieces: list[tuple[float, bytes]]) -> None:
        self.clock = clock
        self.pieces = pieces

    async def __aiter__(self) -> Any:
        for t, b in self.pieces:
            self.clock.t = t
            yield b
        self.clock.t = END_AT

    async def aclose(self) -> None:
        return None


@pytest.mark.parametrize("name", list(STREAMS))
def test_the_stream_records_what_the_bench_client_records(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same body at the same virtual times through the bench client's `_consume` and
    the bare client's: the same status, error, first token, gaps, end, tokens."""
    clock = VClock()
    monkeypatch.setattr(time, "perf_counter", clock)
    pieces = STREAMS[name]

    async def bench() -> RequestRecord:
        rec = RequestRecord(request_id="r", status=RequestStatus.ABORTED, sent_at_s=0.0)
        resp = httpx.Response(200, stream=_VStream(clock, pieces))
        await openai_stream._consume(resp, rec, 0.0, False)
        return rec

    async def mine() -> bare.Record:
        rec = bare.Record("r", 0.0)
        client = bare.Client(1, MODEL, None, 10.0)
        client.t0 = 0.0
        body = bare.Body(_VReader(clock, pieces), {"transfer-encoding": "chunked"})  # type: ignore[arg-type]
        await client._consume(body, rec, "utf-8")
        return rec

    want, got = asyncio.run(bench()), asyncio.run(mine())
    for f in ("first_token_at_s", "finished_at_s", "prompt_tokens", "completion_tokens",
              "cached_prompt_tokens", "finish_reason", "error"):  # fmt: skip
        assert getattr(got, f) == getattr(want, f), f
    assert got.status == want.status.value
    assert got.itl_s == pytest.approx(want.itl_s, abs=1e-12)


# ---------------------------------------------------------------------------- figures


def test_the_percentile_is_numpys_linear_to_the_bit() -> None:
    rnd = random.Random(3)
    for n in range(1, 40):
        xs = [rnd.uniform(0, 500) for _ in range(n)]
        for q in (0, 1, 37.5, 50, 90, 95, 99, 100):
            assert bare.percentile(xs, q) == float(np.percentile(xs, q, method="linear"))


def _records(seed: int) -> tuple[list[RequestRecord], list[bare.Record]]:
    rnd = random.Random(seed)
    theirs, mine = [], []
    for i in range(60):
        status = rnd.choice(["ok"] * 6 + ["error", "timeout", "aborted"])
        sent = rnd.uniform(0, 10)
        first = sent + rnd.uniform(0.05, 0.5) if status == "ok" or rnd.random() < 0.3 else None
        itl = [rnd.uniform(0.01, 0.05) for _ in range(rnd.randint(0, 6))] if first else []
        fin = (first or sent) + sum(itl) + rnd.uniform(0, 0.01)
        tokens = rnd.choice([None, len(itl) + 1, 0, 1])
        prompt = rnd.choice([None, 0, rnd.randint(1, 900)])
        cached = rnd.choice([None, 0, rnd.randint(0, 50)])
        kw = dict(scheduled_at_s=sent - rnd.uniform(0, 0.01), first_token_at_s=first,
                  finished_at_s=fin, itl_s=list(itl), prompt_tokens=prompt,
                  completion_tokens=tokens, cached_prompt_tokens=cached,
                  warmup=rnd.random() < 0.15)  # fmt: skip
        theirs.append(RequestRecord(request_id=f"r{i}", status=RequestStatus(status),
                                    sent_at_s=sent, **kw))  # type: ignore[arg-type]  # fmt: skip
        r = bare.Record(f"r{i}", sent)
        r.status = status
        for k, v in kw.items():
            setattr(r, k, v)
        mine.append(r)
    return theirs, mine


def _close(a: Any, b: Any, path: str = "") -> None:
    if isinstance(a, dict):
        assert isinstance(b, dict) and list(a) == list(b), path
        for k in a:
            _close(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, float) and isinstance(b, float):
        assert b == pytest.approx(a, rel=1e-12, abs=1e-12), path
    else:
        assert a == b, path


@pytest.mark.parametrize("seed", range(5))
def test_the_summary_is_the_benchs(seed: int) -> None:
    theirs, mine = _records(seed)
    want = summarize_run(theirs, window_s=210.0, gpus=1).model_dump(mode="json")
    _close(want, bare.summarize(mine, 210.0, 1))


def test_the_summary_of_nothing_is_the_benchs() -> None:
    want = summarize_run([], window_s=1.0, gpus=2).model_dump(mode="json")
    _close(want, bare.summarize([], 1.0, 2))


def test_the_lag_summary_is_the_benchs() -> None:
    rnd = random.Random(5)
    lags = [rnd.uniform(0, 0.02) for _ in range(500)]
    assert bare.lag_summary_ms(lags) == native.lag_summary_ms(lags)
    assert bare.lag_summary_ms([]) == native.lag_summary_ms([])


# ---------------------------------------------------------------------------- framing


def test_a_result_round_trips() -> None:
    out = {"summary": {"ttft_ms": {"p95": 1.5}}, "rows": list(range(5000)), "é": None}
    text = f"noise\n{bare.READY} {RUN_ID} 3.12.3 abc\n" + bare.pack_result(RUN_ID, out)
    got = bare.read_output(text, RUN_ID)
    assert got == {"ready": {"python": "3.12.3", "sha256": "abc"}, "refused": None,
                   "result": out, "problem": None}  # fmt: skip
    body = text.splitlines()[3:-1]
    assert body and max(len(ln) for ln in body) <= bare.OUT_LINE


def test_a_damaged_result_is_never_read() -> None:
    block = bare.pack_result(RUN_ID, {"a": 1}).splitlines()
    head, body, end = block[0], block[1:-1], block[-1]
    flipped = body[0][:-1] + ("A" if body[0][-1] != "A" else "B")
    cases = {
        "": "no result block",
        "\n".join([head, *body]): "a result block without its end line",
        "\n".join([head, flipped, *body[1:], end]): "length or sha256",
        "\n".join([head, "!!!", end]): "not base64",
        "\n".join([head.rsplit(" ", 2)[0] + " x y", *body, end]): "without its length",
        bare.pack_result("c10-otherrun00", {"a": 1}): "no result block",
    }
    for text, why in cases.items():
        got = bare.read_output(text, RUN_ID)
        assert got["result"] is None and why in str(got["problem"]), (why, got)


def test_a_result_that_is_not_an_object_or_not_gzip_is_never_read() -> None:
    for packed in (gzip.compress(b"[1]", mtime=0), b"plain"):
        b64 = base64.b64encode(packed).decode()
        sha = hashlib.sha256(packed).hexdigest()
        text = f"{bare.BEGIN} {RUN_ID} {len(packed)} {sha}\n{b64}\n{bare.END} {RUN_ID}\n"
        got = bare.read_output(text, RUN_ID)
        assert got["result"] is None and got["problem"]


def test_a_refusal_is_read() -> None:
    got = bare.read_output(f"{bare.REFUSED} python 3.8.10 is older than 3.10\n", RUN_ID)
    assert got["refused"] == "python 3.8.10 is older than 3.10"
    assert got["result"] is None


def test_the_input_frame_and_the_launch_lines() -> None:
    src = b"print(1)\n"
    frame = bare.frame_input(src, {"k": "v"})
    head, _, rest = frame.partition(b"\n")
    parts = head.decode().split()
    assert parts[:2] == [bare.FRAME_IN, bare.PROTOCOL]
    assert int(parts[2]) == len(src) and parts[3] == hashlib.sha256(src).hexdigest()
    assert rest[: len(src)] == src and json.loads(rest[len(src) :]) == {"k": "v"}
    script = bare.ssh_script("c10-bare", RUN_ID)
    assert script.endswith(f"exec \"$py\" -I -B -c '{bare.LOADER}' c10-bare {RUN_ID}\n")
    assert "'" not in bare.LOADER
    for bad in (("c10-other", RUN_ID), ("c10-bare", "X; rm -rf /"), ("c10-bare", "short")):
        with pytest.raises(ValueError):
            bare.ssh_script(*bad)


def test_main_refuses_a_run_without_the_lifeline(capsys: pytest.CaptureFixture[str]) -> None:
    assert bare.main(["c10-bare", RUN_ID], {}, "abc", lifeline=False) == 2
    assert bare.main(["c10-nope", RUN_ID], {}, "abc", lifeline=True) == 2
    out = capsys.readouterr().out
    assert out.count(bare.REFUSED) == 2 and bare.READY not in out


# ---------------------------------------------------------------------------- real runs


def rep_data(port: int, n: int = 8, **over: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "engine_port": port,
        "model": MODEL,
        "requests": [request(i) for i in range(n)],
        "arrivals": [0.05 * i for i in range(n)],
        "duration_s": 0.05 * n + 0.05,
        "warmup_s": 0.1,
        "drain_timeout_s": 5.0,
        "request_timeout_s": 10.0,
        "max_inflight": 16,
        "rate_req_s": 20.0,
        "gpus": 1,
        "cache_salt": SALT,
        "start_at_unix": time.time() + 0.2,
    }
    d.update(over)
    return d


def _rows(out: dict[str, Any]) -> list[dict[str, Any]]:
    t = out["requests"]
    assert t["fields"] == list(bare.REQUEST_FIELDS)
    return [dict(zip(t["fields"], r, strict=True)) for r in t["rows"]]


def scripted(body: dict[str, Any], i: int) -> Plan:
    return Plan(first_s=0.03 + 0.01 * i, gaps=[0.004] * 3, prompt_tokens=50 + i)


def test_a_repetition_over_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    with Engine(scripted) as eng:
        out = bare.run_mode("c10-bare", rep_data(eng.port), sha256="abc")
    rows = _rows(out)
    assert [r["request_id"] for r in rows] == [f"r{i}" for i in range(8)]
    assert all(r["status"] == "ok" and r["http_status"] == 200 for r in rows)
    assert [r["warmup"] for r in rows] == [True, True] + [False] * 6
    for i, r in enumerate(rows):
        # No client sees the first token before the engine sends it; generous above.
        ttft = r["first_token_ms"] - r["sent_ms"]
        assert 1000 * (0.03 + 0.01 * i) - EARLY_MS <= ttft < 1000 * (0.03 + 0.01 * i) + 5000
        assert r["sent_ms"] <= r["wire_ms"] <= r["headers_ms"] <= r["first_byte_ms"]
        assert r["first_byte_ms"] <= r["first_token_ms"] <= r["last_token_ms"] <= r["done_ms"]
        assert r["scheduled_ms"] == pytest.approx(50.0 * i, abs=0.001)
        assert (r["completion_tokens"], r["prompt_tokens"], r["cached_tokens"]) == (4, 50 + i, 0)
        assert r["new_conn"] is True and r["conn"] == i and r["x_request_id"] is None
        assert r["min_rtt_ms"] is None
    s = out["summary"]
    assert s["counts"] == {"ok": 6, "error": 0, "timeout": 0, "aborted": 0}
    assert s["ttft_ms"]["p95"] >= 1000 * (0.03 + 0.01 * 6) - EARLY_MS
    assert s["throughput"]["output_tok_s"] == pytest.approx(6 * 4 / (0.45 - 0.1))
    assert out["connections"]["new_total"] == 8 and out["requests"]["joined"] == 8
    assert out["path"] == "bare" and out["python"] == bare.python_version()
    assert out["sha256"] == "abc" and out["send_lag_samples"] == 6
    assert out["loop_lag_ms"]["n"] > 0 and isinstance(out["send_lag_p99_ms"], float)
    assert set(out["cgroup_cpu_stat"]) == {"start", "end"}
    assert isinstance(out["longest_chunk_gap_ms"], float) and out["longest_chunk_gap_ms"] >= 0
    assert out["client_saturated_count"] == 0 and out["unsent"] == 0
    # One request per connection, the set's body with the salt, as the bench sends it.
    assert eng.per_connection == [1] * 8
    for i, (raw, hdrs) in enumerate(zip(eng.raw_bodies, eng.headers, strict=True)):
        assert raw == bare.request_body(request(i)["payload"], MODEL, SALT)
        assert hdrs["accept"] == "text/event-stream" and "connection" not in hdrs
    assert all(h == "POST /v1/chat/completions HTTP/1.1" for h in eng.heads)
    # Nothing secret in what it prints: no prompt, no salt.
    text = json.dumps(out)
    assert SECRET_PROMPT not in text and SALT not in text


# ---------------------------------------------------------------------------- the chunk gap

GAP_FNS = [bare.longest_chunk_gap_ms, direct.longest_chunk_gap_ms]


@pytest.mark.parametrize("gap", GAP_FNS)
def test_the_longest_all_stream_chunk_gap(gap: Any) -> None:
    """The longest time in the window when no measured stream got a chunk while at least
    one had its first token and was not done (s from t0 in, ms out)."""
    # A: chunks at 0, 0.1, 0.2, done 0.2; B: chunks at 0.5, 0.6, done 0.65. Between 0.2
    # and 0.5 nobody waits (A done, B not begun); the longest wait is 0.1 s.
    two = [(0.0, [0.1, 0.1], 0.2), (0.5, [0.1], 0.65)]
    assert gap(two, (0.0, 10.0)) == pytest.approx(100.0)
    # A waits from 0 to 2.0 for its second chunk; B streams 0.5 to 0.8: the longest quiet
    # time while A waits is 0.8 to 2.0.
    stall = [(0.0, [2.0], 2.0), (0.5, [0.1, 0.1, 0.1], 0.8)]
    assert gap(stall, (0.0, 10.0)) == pytest.approx(1200.0)
    assert gap(stall, (1.0, 1.5)) == pytest.approx(500.0)  # only the window's part
    # The wait after the last chunk up to the stream's end counts.
    assert gap([(0.0, [0.01], 0.31)], (0.0, 10.0)) == pytest.approx(300.0)
    # No stream with a first token: no figure; one chunk and done at once: 0.
    assert gap([(None, [], 0.5)], (0.0, 10.0)) is None and gap([], (0.0, 1.0)) is None
    assert gap([(0.2, [], 0.2)], (0.0, 1.0)) == 0.0
    # A stream begun before the window and still waiting in it counts from the start.
    assert gap([(-1.0, [3.0], 2.0)], (0.0, 1.0)) == pytest.approx(1000.0)


def test_b_s_chunk_gap_runs_over_its_window_and_its_drain(monkeypatch: pytest.MonkeyPatch) -> None:
    """P3 (iii): B's measured requests keep streaming into the drain, so B's longest
    all-stream chunk gap is taken from the end of its warm-up to the end of its drain (a
    pause there is seen), not only over its measured window; the direct client's call is
    unchanged (its figure stays over its measured window)."""
    assert bare.chunk_gap_window(2.0, 10.0, 3.0) == (2.0, 13.0)
    # A stream that waits 1.5 s in the drain (10.5 to 12.0): seen only with the drain.
    paused = [(8.0, [0.1] * 25, 12.0), (9.0, [0.05] * 10, 9.5)]
    assert bare.longest_chunk_gap_ms(paused, (2.0, 10.0)) < 600.0
    assert bare.longest_chunk_gap_ms(paused, bare.chunk_gap_window(2.0, 10.0, 3.0)) == (
        pytest.approx(1500.0)
    )
    seen: list[tuple[float, float]] = []
    real = bare.longest_chunk_gap_ms

    def spy(streams: Any, window: tuple[float, float]) -> float | None:
        seen.append(window)
        return real(streams, window)

    monkeypatch.setattr(bare, "longest_chunk_gap_ms", spy)
    with Engine(scripted) as eng:
        d = rep_data(eng.port)
        bare.run_mode("c10-bare", d, sha256="abc")
    assert seen == [(d["warmup_s"], d["duration_s"] + d["drain_timeout_s"])]


def test_both_clients_chunk_gap_functions_are_the_same() -> None:
    """`m4_c10_bare` cannot import `m4_c10_direct` (nor the other way round): the copies
    give the same figure on the same streams."""
    rng = random.Random(20261212)
    for _ in range(200):
        streams = []
        for _ in range(rng.randint(0, 12)):
            first = None if rng.random() < 0.1 else rng.uniform(-1.0, 8.0)
            itl = [rng.expovariate(20.0) for _ in range(rng.randint(0, 30))]
            if rng.random() < 0.1:
                itl.append(rng.uniform(0.2, 2.0))  # a pause
            end = None if first is None else first + sum(itl) + rng.uniform(0.0, 0.05)
            streams.append((first, itl, end))
        window = (rng.uniform(0.0, 2.0), rng.uniform(4.0, 9.0))
        assert bare.longest_chunk_gap_ms(streams, window) == direct.longest_chunk_gap_ms(
            streams, window
        )


def test_a_completions_repetition_over_loopback() -> None:
    reqs = [request(i, "completions") for i in range(4)]
    with Engine() as eng:
        out = bare.run_mode("c10-bare", rep_data(eng.port, 4, requests=reqs, warmup_s=0.0))
    assert out["summary"]["counts"]["ok"] == 4
    assert all(h == "POST /v1/completions HTTP/1.1" for h in eng.heads)


def test_the_preflight_sees_the_salt_accepted_and_the_cache_read() -> None:
    with Engine() as eng:
        out = bare.run_mode(
            "c10-bare-preflight",
            {
                "engine_port": eng.port,
                "model": MODEL,
                "cache_salt": SALT,
                "requests": [request(i) for i in range(3)],
                "request_timeout_s": 10.0,
            },
            sha256="abc",
        )
    assert out["statuses"] == [200, 200, 200] and out["ok"] == 3
    assert out["first_token_read"] == 3 and out["cached_read"] == 3
    assert out["cache_salt"] == "accepted" and out["new_connections"] == 3
    assert out["python"] == bare.python_version() and out["sha256"] == "abc"
    assert all(b["cache_salt"] == SALT for b in eng.bodies)
    assert eng.per_connection == [1, 1, 1]


def test_the_preflight_tells_a_refused_salt() -> None:
    with Engine(refuse_salt=True) as eng:
        out = bare.run_mode(
            "c10-bare-preflight",
            {
                "engine_port": eng.port,
                "model": MODEL,
                "cache_salt": SALT,
                "requests": [request(i) for i in range(3)],
                "request_timeout_s": 10.0,
            },
        )
    assert out["statuses"] == [400, 400, 400] and out["cache_salt"] == "refused"
    assert len(eng.bodies) == 4 and "cache_salt" not in eng.bodies[-1]


def test_failures_are_recorded_by_kind() -> None:
    def plan(body: dict[str, Any], i: int) -> Plan:
        return [
            Plan(),
            Plan(status=503),
            Plan(cut_after=2, finish=None),
            Plan(error_after=1),
            Plan(first_s=30.0),  # past the request timeout
        ][i]

    reqs = [request(i) for i in range(5)]
    with Engine(plan) as eng:
        out = bare.run_mode(
            "c10-bare",
            rep_data(
                eng.port,
                5,
                requests=reqs,
                arrivals=[0.0] * 5,
                warmup_s=0.0,
                duration_s=0.5,
                request_timeout_s=1.0,
            ),
        )
    rows = _rows(out)
    assert [r["status"] for r in rows] == ["ok", "error", "error", "error", "timeout"]
    assert rows[1]["http_status"] == 503
    assert out["summary"]["counts"] == {"ok": 1, "error": 3, "timeout": 1, "aborted": 0}
    assert out["failed_by_status"] == {"error 200": 2, "error 503": 1, "timeout 200": 1}
    assert "overloaded" in out["errors"]
    # A chunked body cut short is a transport error, as httpx's RemoteProtocolError is.
    assert any(e.startswith("IncompleteReadError") for e in out["errors"])
    assert "engine failed" in out["errors"]
    assert any(e == "no complete response within 1s" for e in out["errors"])


def test_a_refused_connection_is_an_error_row() -> None:
    port = refused_port()
    out = bare.run_mode("c10-bare", rep_data(port, 2, warmup_s=0.0, duration_s=0.2))
    rows = _rows(out)
    assert [r["status"] for r in rows] == ["error", "error"]
    assert all(r["http_status"] is None and r["conn"] is None for r in rows)
    assert out["requests"]["joined"] == 0 and out["connections"]["new_total"] == 0


def test_a_full_client_counts_saturation_and_send_lag() -> None:
    with Engine(lambda b, i: Plan(first_s=0.2, gaps=[0.01])) as eng:
        out = bare.run_mode(
            "c10-bare",
            rep_data(
                eng.port, 3, arrivals=[0.0, 0.0, 0.0], warmup_s=0.0, duration_s=2.0, max_inflight=1
            ),
        )
    assert out["client_saturated_count"] == 2
    rows = _rows(out)
    assert all(r["status"] == "ok" for r in rows)
    # Each waited for the one before it: sent at least its stream's length after it.
    assert rows[2]["sent_ms"] - rows[0]["sent_ms"] >= 2 * (210.0 - EARLY_MS)
    assert out["send_lag_p99_ms"] >= 210.0 - EARLY_MS


def test_what_outlasts_the_drain_is_aborted() -> None:
    with Engine(lambda b, i: Plan(first_s=0.01, gaps=[5.0])) as eng:
        out = bare.run_mode(
            "c10-bare",
            rep_data(
                eng.port, 1, arrivals=[0.0], warmup_s=0.0, duration_s=0.1, drain_timeout_s=0.3
            ),
        )
    rows = _rows(out)
    assert rows[0]["status"] == "aborted" and rows[0]["first_token_ms"] is not None
    assert out["summary"]["counts"]["aborted"] == 1 and out["summary"]["error_rate"] is None


def test_nothing_is_sent_after_the_window() -> None:
    """The first stream holds the only slot past the window's end: the other two are
    never sent (unsent), as the bench's open loop."""
    with Engine(lambda b, i: Plan(first_s=0.5)) as eng:
        out = bare.run_mode(
            "c10-bare",
            rep_data(
                eng.port,
                3,
                arrivals=[0.0, 0.05, 0.05],
                warmup_s=0.0,
                duration_s=0.1,
                max_inflight=1,
            ),
        )
    assert out["unsent"] == 2 and len(eng.bodies) == 1


def test_the_loop_deadline_stops_a_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """Past start + duration + drain + slack the run is cancelled: stopped, no result."""
    monkeypatch.setattr(bare, "DEADLINE_SLACK_S", -2.8)
    with Engine(lambda b, i: Plan(first_s=0.01, gaps=[5.0])) as eng:
        out = bare.run_mode(
            "c10-bare",
            rep_data(
                eng.port, 1, arrivals=[0.0], warmup_s=0.0, duration_s=0.1, drain_timeout_s=3.0
            ),
        )
    assert out["stopped"] is True and out["why"] == "deadline" and "summary" not in out


def test_a_start_too_far_ahead_is_refused() -> None:
    with pytest.raises(ValueError, match="too far ahead"):
        bare.run_mode("c10-bare", rep_data(1, start_at_unix=time.time() + 1000))


def test_the_engine_port_must_be_a_port() -> None:
    for port in (0, 70000, True, "8000"):
        with pytest.raises(ValueError):
            bare.run_mode("c10-bare", rep_data(1, engine_port=port))


def test_the_stub_requests_carry_their_index() -> None:
    assert index_of(request(17)["payload"]) == 17
    assert index_of(request(4, "completions")["payload"]) == 4
