"""`GatewayServer` freezes the startup heap between the app's startup and the bind
(`loom_gateway.__main__`; `loop_lag.freeze_heap`, tested in test_gateway_gc_freeze.py).

uvicorn's `Server.startup` is replaced by one that runs the app's lifespan startup and then
records "bind" instead of binding (or, as uvicorn does, stops when the startup failed), so
the order is seen without a port. Every test passes a recorder for the freeze: a real
`gc.freeze()` here would freeze this pytest worker's heap for the rest of its life, which
the CI heap gate counts (`loom_platform.testing_gcwatch`).

- The order is app startup, freeze, bind; the freeze gets the gateway's `Gen2Log`.
- No freeze when the role check failed (no bind either: the gate's shutdown runs), when
  the app's startup failed, or when the server is already exiting (a signal).
- The default freeze is `loop_lag.freeze_heap`.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from types import SimpleNamespace
from typing import Any

import pytest
import uvicorn

import loom_gateway.__main__ as entry
from loom_gateway import loop_lag
from loom_platform.db import role_gate

Events = list[str]


def _app(events: Events, *, fail_startup: bool = False) -> Callable[..., Awaitable[None]]:
    async def app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        assert scope["type"] == "lifespan"
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                events.append("app")
                if fail_startup:
                    await send({"type": "lifespan.startup.failed", "message": "test"})
                    return
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                events.append("app-stop")
                await send({"type": "lifespan.shutdown.complete"})
                return

    return app


@pytest.fixture
def events(monkeypatch: pytest.MonkeyPatch) -> Events:
    seen: Events = []

    async def startup(self: uvicorn.Server, sockets: Any = None) -> None:
        await self.lifespan.startup()
        if self.lifespan.should_exit:
            seen.append("startup-failed")  # uvicorn's sys.exit(3) here
            return
        seen.append("bind")

    monkeypatch.setattr(uvicorn.Server, "startup", startup)
    return seen


def _server(events: Events, freezes: list[Any], **app_kw: Any) -> entry.GatewayServer:
    async def drain(grace_s: float) -> None:
        events.append("drain")

    gen2 = loop_lag.Gen2Log()
    gateway = SimpleNamespace(loop_lag=SimpleNamespace(gc=SimpleNamespace(gen2=gen2)), drain=drain)

    def freeze(g: loop_lag.Gen2Log) -> None:
        events.append("freeze")
        freezes.append(g)

    config = uvicorn.Config(_app(events, **app_kw), lifespan="on", log_config=None)
    server = entry.GatewayServer(config, gateway, 1.0, freeze=freeze)  # type: ignore[arg-type]
    config.load()
    server.lifespan = config.lifespan_class(config)
    return server


async def test_the_freeze_runs_after_the_app_startup_and_before_the_bind(events: Events) -> None:
    freezes: list[Any] = []
    server = _server(events, freezes)
    await server.startup()
    await server.lifespan.shutdown()
    assert events == ["app", "freeze", "bind", "app-stop"]
    assert freezes == [server.gateway.loop_lag.gc.gen2]


async def test_no_freeze_when_the_role_check_failed(
    events: Events, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(role_gate, "_failed", True)
    freezes: list[Any] = []
    server = _server(events, freezes)
    await server.startup()
    assert events == ["app", "drain", "app-stop"]  # the gate's shutdown, no bind
    assert freezes == [] and server.should_exit


async def test_no_freeze_when_the_app_startup_failed(events: Events) -> None:
    freezes: list[Any] = []
    server = _server(events, freezes, fail_startup=True)
    await server.startup()
    assert events == ["app", "startup-failed"]
    assert freezes == []


async def test_no_freeze_when_the_server_is_already_exiting(events: Events) -> None:
    freezes: list[Any] = []
    server = _server(events, freezes)
    server.should_exit = True  # as uvicorn's signal handler sets it during the startup
    await server.startup()
    await server.lifespan.shutdown()
    assert events == ["app", "bind", "app-stop"]
    assert freezes == []


def test_the_default_freeze_is_freeze_heap() -> None:
    config = uvicorn.Config(_app([]), lifespan="on", log_config=None)
    server = entry.GatewayServer(config, SimpleNamespace(), 1.0)  # type: ignore[arg-type]
    assert server.freeze is loop_lag.freeze_heap
