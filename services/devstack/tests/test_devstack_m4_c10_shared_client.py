"""C10's shared window (`loom_devstack.m4_c10_direct`, modes `c10-shared` and
`c10-shared-preflight`): one process and one event loop loading the gateway and the pod at
once, each path with its own address, credential, connection pool and request list. Against
the local SSE servers of the single-path tests (real sockets) where the wire matters, and
against stand-in connections where a request must hang, fail or be cancelled.
"""

from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from test_devstack_m4_load_c10_direct import KEY, SECRET_PROMPT, TOKEN, Server, request

from loom_bench.loadgen import native
from loom_bench.records import RequestRecord, RequestStatus
from loom_bench.stats import percentile
from loom_devstack import m4_c10_direct as direct
from loom_devstack.m4_session import with_data

SALT = "saltsaltsaltsalt"
SECRETS = (KEY, TOKEN, SALT, SECRET_PROMPT)
N = 12  # requests per path
GATEWAY_IDS = [f"r{i}" for i in range(N)]
DIRECT_IDS = [f"r{100 + i}" for i in range(N)]
NEW_KEYS = {"pass_ttft_p95_ms", "not_ok_by_status"}


def shared_data(
    gateway_url: str = "http://gateway.test", pod_url: str = "http://pod.test", **over: Any
) -> dict[str, Any]:
    """`N` requests per path, 50 ms apart, both paths at the same times: 3 of warm-up, 4
    measured in pass 1 and 5 in pass 2."""
    arrivals = [0.05 * i for i in range(N)]
    load = {"model": "qwen3-8b", "arrivals": arrivals, "max_inflight": 16, "rate_req_s": 20.0}
    d: dict[str, Any] = {
        "gateway": {"base_url": gateway_url + "/v1", "api_key": KEY, **load,
                    "requests": [request(i) for i in range(N)]},
        "direct": {"url": pod_url, "server_name": "pod1", "token": TOKEN, "cache_salt": SALT,
                   **load, "requests": [request(100 + i) for i in range(N)]},
        "duration_s": 0.6, "warmup_s": 0.14, "drain_timeout_s": 10.0,
        "request_timeout_s": 30.0, "gpus": 1, "start_at_unix": time.time(),
        "pass_split_s": 0.34,
    }  # fmt: skip
    return {**d, **over}


def preflight_data(gateway_url: str, pod_url: str) -> dict[str, Any]:
    d = shared_data(gateway_url, pod_url)
    keep = ("base_url", "api_key", "url", "server_name", "token", "cache_salt", "model")
    return {
        path: {k: d[path][k] for k in keep if k in d[path]}
        | {"requests": d[path]["requests"][:1], "request_timeout_s": 30.0}
        for path in ("gateway", "direct")
    }


def new_run_id() -> str:
    return f"c10-{uuid.uuid4().hex}"


def rows_of(block: dict[str, Any]) -> list[dict[str, Any]]:
    table = block["requests"]
    assert table["fields"] == list(direct.REQUEST_FIELDS)
    return [dict(zip(table["fields"], r, strict=True)) for r in table["rows"]]


def assert_no_secret_crossed(gateway: Server, pod: Server) -> None:
    """The key reached only the gateway, the token and the salt only the pod: in no header
    and no body of the other side."""
    assert gateway.bodies and pod.bodies
    at_gateway = json.dumps([gateway.headers, gateway.bodies])
    at_pod = json.dumps([pod.headers, pod.bodies])
    assert KEY not in at_pod
    assert TOKEN not in at_gateway and SALT not in at_gateway and "cache_salt" not in at_gateway
    assert all(h["authorization"] == f"Bearer {KEY}" for h in gateway.headers)
    assert all("authorization" not in h for h in pod.headers)
    assert all(h["x-loom-pod-token"] == TOKEN for h in pod.headers)


# ---------------------------------------------------------------------------- stand-ins


def _sse(obj: Any) -> bytes:
    return b"data: " + json.dumps(obj).encode() + b"\n\n"


TOKEN_CHUNK = _sse({"choices": [{"delta": {"content": "x"}}]})
END = (
    _sse({"choices": [{"delta": {"content": "y"}, "finish_reason": "stop"}],
          "usage": {"prompt_tokens": 5, "completion_tokens": 2}})
    + b"data: [DONE]\n\n"
)  # fmt: skip


class HangingStream(httpx.AsyncByteStream):
    """A first token, then nothing."""

    async def __aiter__(self) -> Any:
        yield TOKEN_CHUNK
        await asyncio.Event().wait()


class Fake(httpx.AsyncBaseTransport):
    """One path's connections: answers at once, unless the nth request (from 0) is in
    `hang` (no headers ever), `half` (a first token, then nothing) or `fail` (raises what
    is no HTTP error, so the open loop itself fails)."""

    def __init__(self, hang: Any = (), half: Any = (), fail: Any = ()) -> None:
        self.hang, self.half, self.fail = hang, half, fail
        self.seen = self.cancelled = 0
        self.closed = False
        self.on_request: Callable[[], None] = lambda: None

    async def handle_async_request(self, req: httpx.Request) -> httpx.Response:
        n = self.seen
        self.seen += 1
        self.on_request()
        if n in self.fail:
            raise RuntimeError(SECRET_PROMPT)
        if n in self.hang:
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                self.cancelled += 1
                raise
        if n in self.half:
            return httpx.Response(200, stream=HangingStream())
        return httpx.Response(200, content=TOKEN_CHUNK + END)

    async def aclose(self) -> None:
        self.closed = True


def use_fakes(monkeypatch: pytest.MonkeyPatch, gateway: Fake, pod: Fake) -> list[str]:
    """The module's timing transport over the stand-ins, by path; returns the paths built."""
    built: list[str] = []

    def build(d: dict[str, Any], max_conns: int, ssl_context: Any = None) -> Any:
        path = direct.path_of(d)
        built.append(path)
        timing = direct._transport_classes()[1]
        if path == "gateway":
            return timing(gateway, None, None)
        return timing(pod, d["server_name"], d["token"])

    monkeypatch.setattr(direct, "build_transport", build)
    return built


ALWAYS = range(10_000)


# ---------------------------------------------------------------------------- a window


def test_a_shared_window_loads_both_paths_apart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Over real sockets: each path's own requests, in its own form, to its own address
    with its own credential on its own pool, and a whole repetition's figures per path."""
    built: list[Any] = []
    real = direct.build_transport

    def build(*args: Any, **kw: Any) -> Any:
        built.append(real(*args, **kw))
        return built[-1]

    monkeypatch.setattr(direct, "build_transport", build)
    run_id = new_run_id()
    with Server(request_ids=True) as gateway, Server() as pod:
        data = shared_data(gateway.url, pod.url, start_at_unix=time.time() + 0.3)
        out = direct.run_shared(run_id, data, pid_dir=str(tmp_path))
    assert out["shared"] is True and "stopped" not in out
    assert_no_secret_crossed(gateway, pod)
    assert all(b["cache_salt"] == SALT for b in pod.bodies)
    # Each side got exactly its own list (the gateway the set's bodies, the pod the
    # gateway's upstream form of them), at its own address.
    for srv, first in ((gateway, 0), (pod, 100)):
        sent = sorted(json.dumps(b["messages"]) for b in srv.bodies)
        own = [request(first + i)["payload"]["messages"] for i in range(N)]
        assert sent == sorted(json.dumps(m) for m in own)
        assert {h["host"] for h in srv.headers} == {f"127.0.0.1:{srv.port}"}
    assert all("continuous_usage_stats" not in b["stream_options"] for b in gateway.bodies)
    assert all(b["stream_options"]["continuous_usage_stats"] for b in pod.bodies)
    # Two pools, each path's connections counted from its own.
    assert len(built) == 2 and built[0].inner is not built[1].inner
    for path, srv, ids in (("gateway", gateway, GATEWAY_IDS), ("direct", pod, DIRECT_IDS)):
        block = out[path]
        assert block["path"] == path
        assert block["connections"]["new_total"] == srv.accepted >= 1
        rows = rows_of(block)
        assert [r["request_id"] for r in rows] == ids and block["requests"]["joined"] == N
        assert all(r["status"] == "ok" for r in rows)
        assert block["requests_in_window"] == block["summary"]["counts"]["ok"] == 9
        assert block["loop_lag_ms"]["n"] > 0 and block["not_ok_by_status"] == {}
        assert block["cached_prompt_fraction"] == 0.0
        # Each pass's p95 over its own rows (the rows are rounded to the µs).
        ttft = [(r["scheduled_ms"], r["first_token_ms"] - r["sent_ms"])
                for r in rows if not r["warmup"]]  # fmt: skip
        passes = [[t for at, t in ttft if at < 340.0], [t for at, t in ttft if at >= 340.0]]
        assert [len(p) for p in passes] == [4, 5]
        want = [percentile(p, 95) for p in passes]
        assert block["pass_ttft_p95_ms"] == pytest.approx(want, abs=0.002)
    # The gateway's ids are its answers', the pod's the ones this client sent.
    assert {r["x_request_id"] for r in rows_of(out["gateway"])} == {
        f"gw-{i}" for i in range(1, N + 1)
    }
    assert {r["x_request_id"] for r in rows_of(out["direct"])} == {
        h["x-loom-request-id"] for h in pod.headers
    }
    # Together: loops run one after the other would be at least the window's 600 ms apart.
    t0 = out["t0_ms"]
    assert out["t0_gap_ms"] == pytest.approx(abs(t0["gateway"] - t0["direct"]), abs=0.002)
    assert 0 <= out["t0_gap_ms"] < 500 and all(v >= 0 for v in t0.values())
    assert out["t0_unix"] >= round(data["start_at_unix"], 3) and out["start_late_s"] >= 0
    text = json.dumps(out)
    assert not [s for s in SECRETS if s in text]
    assert list(tmp_path.iterdir()) == []  # no pid file or marker left


def test_a_block_is_a_single_path_outcome_plus_the_new_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both blocks hold every key a repetition of that path prints and the two new ones;
    a repetition itself prints what it did before. The CPU slices are the process's."""
    use_fakes(monkeypatch, Fake(), Fake())
    monkeypatch.setattr(direct, "CPU_SLICE_S", 0.05)
    data = shared_data(warmup_s=0.0)
    out = direct.run_shared(new_run_id(), data, pid_dir=str(tmp_path))
    assert set(out) == {
        "shared", "gateway", "direct", "t0_ms", "t0_gap_ms", "t0_unix", "start_late_s",
        "cpu_pct", "cpu_t",
    }  # fmt: skip
    assert out["cpu_t"] and len(out["cpu_t"]) == len(out["cpu_pct"])
    for path in ("gateway", "direct"):
        single = {**data, **data[path]}
        rep = direct.run_rep(new_run_id(), single, pid_dir=str(tmp_path))
        assert set(rep) == {
            "summary", "client_saturated_count", "unsent", "send_lag_p99_ms",
            "send_lag_samples", "failed_by_status", "connections",
            "new_connection_requests_in_window", "requests_in_window", "peak_inflight_window",
            "loop_lag_ms", "cpu_pct", "cpu_t", "cached_prompt_fraction",
            "longest_chunk_gap_ms", "errors", "path", "requests", "rtt_per_request_ms",
            "rtt_per_connection_ms", "headers_ms", "first_byte_ms", "t0_unix", "start_late_s",
        }  # fmt: skip
        assert set(out[path]) == (set(rep) - {"t0_unix", "start_late_s"}) | NEW_KEYS
        assert out[path]["cpu_t"] == out["cpu_t"] and out[path]["cpu_pct"] == out["cpu_pct"]


def test_the_starts_are_the_rows_own_bound_and_none_when_unknown() -> None:
    def transport(*sent: tuple[float, float]) -> Any:
        samples = [direct.Sample(sent=s, record=SimpleNamespace(sent_at_s=at)) for s, at in sent]
        return SimpleNamespace(samples=samples)

    gateway = transport((101.0030, 1.0), (102.0010, 2.0))  # t0 at most 100.001
    pod = transport((100.5042, 0.5), (103.0100, 3.0))  # t0 at most 100.0042
    out = direct.shared_starts({"gateway": gateway, "direct": pod}, 100.0)
    assert out["t0_ms"] == pytest.approx({"gateway": 1.0, "direct": 4.2})
    assert out["t0_gap_ms"] == pytest.approx(3.2)
    unseen = SimpleNamespace(samples=[direct.Sample(sent=1.0)])  # no record joined
    for pair in ({"gateway": gateway, "direct": unseen}, {"gateway": unseen, "direct": pod}):
        out = direct.shared_starts(pair, 100.0)
        assert out["t0_gap_ms"] is None and list(out["t0_ms"].values()).count(None) == 1


def _record(at: float, ttft_ms: float | None, status: str = "ok", **kw: Any) -> RequestRecord:
    return RequestRecord(
        request_id="r",
        status=RequestStatus(status),
        sent_at_s=at,
        scheduled_at_s=at,
        first_token_at_s=None if ttft_ms is None else at + ttft_ms / 1000,
        finished_at_s=at + 1.0,
        **kw,
    )


def test_each_pass_has_its_own_p95_split_at_the_instant() -> None:
    """21 values per pass: the p95 is the second slowest (rank 0.95 x 20 = 19). A request
    scheduled exactly at the split is pass 2's; warm-up and requests that did not end ok
    are in neither figure."""
    first = [_record(10.0 + i, 101.0 + i) for i in range(21)]  # 101 .. 121
    second = [_record(50.0 + i, 201.0 + i) for i in range(21)]  # 201 .. 221
    second[0], second[20] = _record(50.0, 221.0), _record(70.0, 201.0)  # the split's own
    others = [
        _record(1.0, 9000.0, warmup=True),
        _record(11.5, 9000.0, "aborted", http_status=200),
        _record(51.5, 9000.0, "error", http_status=502),
        _record(52.5, None, "timeout"),
        _record(53.5, None, "aborted"),
        _record(2.0, None, "aborted", warmup=True),
    ]
    out = direct.shared_extras([*others, *second, *first], 50.0)
    assert out["pass_ttft_p95_ms"] == pytest.approx([120.0, 220.0])
    assert out["not_ok_by_status"] == {
        "aborted 200": 1, "aborted None": 1, "error 502": 1, "timeout None": 1,
    }  # fmt: skip
    assert direct.shared_extras(first, 50.0)["pass_ttft_p95_ms"] == [pytest.approx(120.0), None]


def test_a_request_cancelled_at_the_drains_end_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pod never answers one measured request and stops one after its first token: both
    are cancelled at the drain's end and counted on the direct path only;
    `failed_by_status` stays as it was, without them."""
    use_fakes(monkeypatch, Fake(), Fake(hang=[5], half=[9]))
    data = shared_data(drain_timeout_s=0.05)
    out = direct.run_shared(new_run_id(), data, pid_dir=str(tmp_path))
    assert out["direct"]["not_ok_by_status"] == {"aborted 200": 1, "aborted None": 1}
    assert out["direct"]["failed_by_status"] == {}
    assert out["direct"]["requests_in_window"] == 9
    assert out["gateway"]["not_ok_by_status"] == {}


# ---------------------------------------------------------------------------- the end


def test_a_stop_marker_ends_both_loops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(direct, "STOP_POLL_S", 0.02)
    run_id = new_run_id()
    fakes = Fake(hang=ALWAYS), Fake(hang=ALWAYS)

    def mark() -> None:  # once both paths have a request in flight
        if all(f.seen for f in fakes):
            Path(direct.stop_path(run_id, str(tmp_path))).write_text("stop\n")

    for f in fakes:
        f.on_request = mark
    use_fakes(monkeypatch, *fakes)
    data = shared_data(duration_s=60.0)
    assert direct.run_shared(run_id, data, pid_dir=str(tmp_path)) == {"stopped": True}
    assert all(f.cancelled == f.seen >= 1 and f.closed for f in fakes)
    assert list(tmp_path.iterdir()) == []


def test_a_stop_marker_before_the_start_means_no_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fakes = Fake(), Fake()
    built = use_fakes(monkeypatch, *fakes)
    run_id = new_run_id()
    Path(direct.stop_path(run_id, str(tmp_path))).write_text("stop\n")
    data = shared_data(start_at_unix=time.time() + 60)
    assert direct.run_shared(run_id, data, pid_dir=str(tmp_path)) == {"stopped": True}
    assert built == [] and fakes[0].seen == fakes[1].seen == 0


@pytest.mark.skipif(sys.platform == "win32", reason="signals")
@pytest.mark.parametrize("how", ["sigterm", "c10-direct-stop"])
def test_the_piped_process_is_stopped(how: str) -> None:
    """The program as the driver pipes it, with both loops under way: a SIGTERM, or the
    stop mode with its run id (the marker, and on Linux the signal), ends the process with
    `{"stopped": true}`."""
    run_id = new_run_id()
    with Server() as gateway, Server() as pod:
        data = shared_data(gateway.url, pod.url, duration_s=60.0)
        for path in ("gateway", "direct"):  # a loop ends with its last request: far off
            data[path]["arrivals"][-1] = 55.0
        program = with_data(Path(direct.__file__).read_text(encoding="utf-8"), data)
        proc = subprocess.Popen(
            [sys.executable, "-", "c10-shared", run_id],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )  # fmt: skip
        try:
            assert proc.stdin is not None
            proc.stdin.write(program)
            proc.stdin.close()
            proc.stdin = None
            deadline = time.monotonic() + 60
            while not (gateway.bodies and pod.bodies):
                assert proc.poll() is None and time.monotonic() < deadline, "no load"
                time.sleep(0.02)
            if how == "sigterm":
                os.kill(proc.pid, signal.SIGTERM)
            else:
                assert direct.main([how, run_id], None) == 0
            out, err = proc.communicate(timeout=30)
        finally:
            proc.kill()
            proc.wait()
    assert (proc.returncode, json.loads(out), err) == (0, {"stopped": True}, "")
    assert not os.path.exists(direct.pid_path(run_id))
    assert not os.path.exists(direct.stop_path(run_id))


@pytest.mark.parametrize("failing", ["gateway", "direct"])
def test_one_failing_loop_ends_the_window_without_a_result(
    failing: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """One loop raises on its third request while the other's requests are in flight: the
    other is cancelled, nothing is printed but the exception's type, as a repetition of
    the failing path alone does."""
    bad, other = Fake(fail=[2]), Fake(hang=ALWAYS)
    pair = (bad, other) if failing == "gateway" else (other, bad)
    use_fakes(monkeypatch, *pair)
    data = shared_data(duration_s=60.0)
    assert direct.main(["c10-shared", new_run_id()], data) == 1
    out, err = capsys.readouterr()
    assert out == "" and err == "m4_c10_direct c10-shared: failed: ExceptionGroup\n"
    assert other.cancelled == other.seen >= 1 and bad.closed and other.closed
    bad.seen = 0
    assert direct.main([f"c10-{failing}", new_run_id()], {**data, **data[failing]}) == 1
    out, err = capsys.readouterr()
    assert out == "" and err == f"m4_c10_direct c10-{failing}: failed: ExceptionGroup\n"


def test_a_loop_that_cannot_start_names_its_own_exception(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    other = Fake(hang=ALWAYS)
    use_fakes(monkeypatch, other, Fake())
    data = shared_data(duration_s=60.0)
    data["direct"]["requests"] = data["direct"]["requests"][:3]  # fewer than its arrivals
    assert direct.main(["c10-shared", new_run_id()], data) == 1
    out, err = capsys.readouterr()
    assert out == "" and err == "m4_c10_direct c10-shared: failed: ValueError\n"
    assert other.cancelled == other.seen


def test_the_hard_deadline_covers_both_loops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ended: list[str] = []

    async def stuck(url: str, *args: Any, **kw: Any) -> Any:
        try:
            await asyncio.Event().wait()
        finally:
            ended.append(url)

    monkeypatch.setattr(native, "run_open_loop", stuck)
    monkeypatch.setattr(direct, "DEADLINE_SLACK_S", 0.0)
    use_fakes(monkeypatch, Fake(), Fake())
    data = shared_data(duration_s=0.1, drain_timeout_s=0.1)
    with pytest.raises(TimeoutError):
        direct.run_shared(new_run_id(), data, pid_dir=str(tmp_path))
    assert sorted(ended) == ["http://gateway.test/v1", "http://pod.test/v1"]


# ---------------------------------------------------------------------------- the data


def _without(block: str, field: str) -> Callable[[dict[str, Any]], Any]:
    return lambda d: d[block].pop(field)


def _with(block: str, field: str, value: Any = "x") -> Callable[[dict[str, Any]], Any]:
    return lambda d: d[block].update({field: value})


def _swap(d: dict[str, Any]) -> None:
    d["gateway"], d["direct"] = d["direct"], d["gateway"]


@pytest.mark.parametrize(
    ("spoil", "error"),
    [
        pytest.param(_swap, "ValueError", id="swapped"),
        pytest.param(lambda d: d.pop("gateway"), "TypeError", id="no gateway block"),
        pytest.param(lambda d: d.pop("direct"), "TypeError", id="no direct block"),
        *(
            pytest.param(_with("gateway", k), "ValueError", id=f"gateway with {k}")
            for k in ("url", "server_name", "token", "cache_salt")
        ),
        *(
            pytest.param(_with("direct", k), "ValueError", id=f"direct with {k}")
            for k in ("base_url", "api_key")
        ),
        pytest.param(_with("direct", "api_key", ""), "ValueError", id="direct with an empty key"),
        pytest.param(_without("gateway", "base_url"), "ValueError", id="gateway without url"),
        pytest.param(_without("gateway", "api_key"), "ValueError", id="gateway without key"),
        *(
            pytest.param(_without("direct", k), "ValueError", id=f"direct without {k}")
            for k in ("url", "server_name", "token", "cache_salt")
        ),
    ],
)
@pytest.mark.parametrize("mode", ["c10-shared", "c10-shared-preflight"])
def test_wrong_blocks_are_refused_before_any_connection(
    mode: str,
    spoil: Callable[[dict[str, Any]], Any],
    error: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    built = use_fakes(monkeypatch, Fake(), Fake())
    data = shared_data() if mode == "c10-shared" else preflight_data("http://g", "http://p")
    spoil(data)
    assert direct.main([mode, new_run_id()], data) == 1
    out, err = capsys.readouterr()
    assert out == "" and err == f"m4_c10_direct {mode}: failed: {error}\n" and built == []


@pytest.mark.parametrize("field", direct.SHARED_FIELDS)
def test_a_shared_field_is_given_once_at_the_top(field: str) -> None:
    data = shared_data()
    blocks = direct.shared_blocks(data, direct.SHARED_FIELDS)
    assert blocks["gateway"][field] == blocks["direct"][field] == data[field]
    twice = {**data, "direct": {**data["direct"], field: data[field]}}
    with pytest.raises(ValueError):
        direct.shared_blocks(twice, direct.SHARED_FIELDS)
    del data[field]
    with pytest.raises(KeyError):
        direct.shared_blocks(data, direct.SHARED_FIELDS)


def test_nothing_else_of_the_top_level_reaches_a_block() -> None:
    """A credential misplaced at the top goes to neither path."""
    data = shared_data(api_key=KEY, token=TOKEN)
    blocks = direct.shared_blocks(data, direct.SHARED_FIELDS)
    assert "token" not in blocks["gateway"] and "api_key" not in blocks["direct"]


def test_the_usage_line_names_the_shared_modes(capsys: pytest.CaptureFixture[str]) -> None:
    assert direct.main(["c10-shared"], {}) == 2
    assert "|c10-shared|c10-shared-preflight|" in capsys.readouterr().err


# ---------------------------------------------------------------------------- the preflight


def test_the_shared_preflight_reports_both_paths(capsys: pytest.CaptureFixture[str]) -> None:
    with Server(request_ids=True) as gateway, Server() as pod:
        data = preflight_data(gateway.url, pod.url)
        assert direct.main(["c10-shared-preflight", new_run_id()], data) == 0
        out = json.loads(capsys.readouterr().out)
        single = {p: direct.preflight(new_run_id(), data[p]) for p in ("gateway", "direct")}
    assert_no_secret_crossed(gateway, pod)
    assert len(gateway.bodies) == len(pod.bodies) == 2  # the shared form's, then the single's
    assert set(out) == {"shared", "gateway", "direct"} and out["shared"] is True
    assert out["gateway"]["request_ids"] == ["gw-1"]
    assert out["direct"]["request_ids"] == [pod.headers[0]["x-loom-request-id"]]
    for path in ("gateway", "direct"):  # what the path's own preflight reports, but the ids
        got, want = dict(out[path]), dict(single[path])
        got.pop("request_ids"), want.pop("request_ids")
        assert got == want
        assert got["ok"] == got["requests"] == got["records_joined"] == got["cached_read"] == 1
        assert got["path"] == path and got["request_id_read"] == got["new_connections"] == 1


def test_the_shared_preflight_shows_the_path_that_fails(tmp_path: Path) -> None:
    """The pod refuses the salted request: one more without the salt, on the direct path
    only, tells why; the gateway's own report stands beside it."""
    with Server(request_ids=True) as gateway, Server(refuse_salt=True) as pod:
        out = direct.shared_preflight(new_run_id(), preflight_data(gateway.url, pod.url))
    assert out["gateway"]["ok"] == 1 and len(gateway.bodies) == 1
    assert out["direct"]["ok"] == 0 and out["direct"]["statuses"] == [400]
    assert out["direct"]["cache_salt"] == "refused"
    assert ["cache_salt" in b for b in pod.bodies] == [True, False]
