"""Starts the RELEASED pod proxy unchanged and adds time stamps by wrapping (measurement only).

    env A1_OUT=<dir> A1_STAMPS=1 <proxy venv>/bin/python a1_proxy_entry.py <loom-podproxy's own flags>

It imports the installed `loom_podproxy.proxy`, wraps a few methods, and calls its `main()`.
With A1_STAMPS=0 nothing is wrapped and only the CPU totals are written at exit. Standard
library only: this runs in the proxy's own virtual environment. All times are
`time.monotonic()` (CLOCK_MONOTONIC, shared by every process of the host).

Cost: per request, a handful of clock reads; per chunk, nothing after a request's first
chunk (the wrapped `write` removes itself); per event-loop turn, one Python call and four
clock reads; 100 timer wake-ups a second for the lag sampler.
"""

from __future__ import annotations

import asyncio
import atexit
import json
import os
import resource
import sys
import time
from array import array
from pathlib import Path
from typing import Any

import loom_podproxy.proxy as px

OUT = Path(os.environ["A1_OUT"])
STAMPS = os.environ.get("A1_STAMPS", "1") == "1"
LAG_TICK_S = 0.01

now = time.monotonic
thread_cpu = time.thread_time

rows: list[dict[str, Any]] = []
current: dict[Any, dict[str, Any]] = {}  # the request task -> its row
turn_at, turn_wall, turn_cpu = array("d"), array("d"), array("d")
lag_at, lag_late = array("d"), array("d")


def wrap_requests() -> None:
    cls = px.PodProxy
    o_init, o_handle, o_route = cls.__init__, cls._handle, cls._route
    o_body, o_relay = cls._read_body, cls._relay

    async def handle(self: Any, *args: Any) -> Any:
        task = asyncio.current_task()
        row = current[task] = {"started": now()}
        try:
            return await o_handle(self, *args)
        finally:
            row["end"] = now()
            current.pop(task, None)
            rows.append(row)

    async def route(
        self: Any, conn: Any, reader: Any, writer: Any, method: Any, path: Any, headers: Any
    ) -> Any:
        rid = headers.get(b"x-loom-request-id", b"")
        current[asyncio.current_task()]["rid"] = rid.decode("latin-1")
        return await o_route(self, conn, reader, writer, method, path, headers)

    async def read_body(self: Any, conn: Any, reader: Any) -> Any:
        body = await o_body(self, conn, reader)
        current[asyncio.current_task()]["read"] = now()
        return body

    async def relay(self: Any, conn: Any, reader: Any, writer: Any, response: Any) -> Any:
        row = current[asyncio.current_task()]
        original = writer.write

        def write(data: bytes) -> None:
            original(data)
            if "head_out" not in row:
                row["head_out"] = now()
            else:
                row["chunk_out"] = now()
                del writer.write  # the class's own method again: later chunks cost nothing

        writer.write = write
        return await o_relay(self, conn, reader, writer, response)

    def init(self: Any, *args: Any, **kwargs: Any) -> None:
        o_init(self, *args, **kwargs)
        build = self._http.build_request

        def build_request(*a: Any, **k: Any) -> Any:
            row = current[asyncio.current_task()]

            async def trace(event: str, info: dict[str, Any]) -> None:
                if event == "connection.connect_tcp.started":
                    row["up_connect"] = now()
                elif event == "connection.connect_tcp.complete":
                    row["up_connected"] = now()
                elif event == "http11.send_request_headers.started":
                    row["up_start"] = now()
                elif event == "http11.send_request_body.complete":
                    row["up_sent"] = now()
                elif event == "http11.receive_response_headers.complete":
                    row["up_head"] = now()

            return build(*a, extensions={"trace": trace}, **k)

        self._http.build_request = build_request

    cls.__init__, cls._handle, cls._route = init, handle, route  # type: ignore[method-assign]
    cls._read_body, cls._relay = read_body, relay  # type: ignore[method-assign]


def wrap_loop(loop: Any) -> None:
    """A turn's busy time: from the selector's return to its next call (wall and thread CPU)."""
    selector = loop._selector
    original = selector.select
    last_wall, last_cpu = now(), thread_cpu()

    def select(timeout: float | None = None) -> Any:
        nonlocal last_wall, last_cpu
        wall, cpu = now(), thread_cpu()
        turn_at.append(last_wall)
        turn_wall.append(wall - last_wall)
        turn_cpu.append(cpu - last_cpu)
        events = original(timeout)
        last_wall, last_cpu = now(), thread_cpu()
        return events

    selector.select = select


async def lag_sampler() -> None:
    while True:
        due = now() + LAG_TICK_S
        await asyncio.sleep(LAG_TICK_S)
        t = now()
        lag_at.append(t)
        lag_late.append(t - due)


def install() -> None:
    wrap_requests()
    o_serve = px.serve

    async def serve(args: Any) -> None:
        wrap_loop(asyncio.get_running_loop())
        task = asyncio.create_task(lag_sampler())
        try:
            await o_serve(args)
        finally:
            task.cancel()

    px.serve = serve  # type: ignore[assignment]


def dump() -> None:
    use = resource.getrusage(resource.RUSAGE_SELF)
    for name, values in (
        ("turn_at", turn_at), ("turn_wall", turn_wall), ("turn_cpu", turn_cpu),
        ("lag_at", lag_at), ("lag_late", lag_late),
    ):  # fmt: skip
        with open(OUT / f"proxy-{name}.f64", "wb") as f:
            values.tofile(f)
    doc = {
        "stamps": STAMPS,
        "python": sys.version,
        "loop": LOOP[0] if LOOP else None,
        "rows": rows,
        "ru_utime_s": use.ru_utime,
        "ru_stime_s": use.ru_stime,
    }
    (OUT / "proxy.json").write_text(json.dumps(doc))


LOOP: list[str] = []

if __name__ == "__main__":
    atexit.register(dump)
    if STAMPS:
        install()
    LOOP.append(asyncio.get_event_loop_policy().__class__.__name__)
    if os.environ.get("A1_CPROFILE") == "1":  # mode "profile" only: exact call counts
        import cProfile

        prof = cProfile.Profile()
        prof.enable()
        try:
            px.main()
        finally:
            prof.disable()
            prof.create_stats()
            calls = [[*k, v[1], v[2], v[3]] for k, v in prof.stats.items()]  # type: ignore[attr-defined]
            (OUT / "proxy-cprofile.json").write_text(json.dumps(calls))
    else:
        px.main()
