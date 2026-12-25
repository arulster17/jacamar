"""Helpers for the spare-connection tests (contracts §9 "Spare connections";
loom_gateway.upstream_warm). They need no Postgres and no Redis: the gateway's own
upstream transport (`ReloadingTransport` on a real `TlsSource`) against stand-in pods.

- `StubPod`: a TLS 1.3 server that requires a client certificate and keeps connections
  alive. It answers each request's headers at once and its body when `gate` is set, and
  knows which of its connections carried no request.
- `Front`: a TCP forwarder in front of pods that decides per accepted connection where it
  goes: a port, "hold" (nothing forwarded until `release`), or "close".
- `Rig`: the transport, its metrics, and requests as the gateway's proxy sends them.

Waits are on a state, with a failure bound (`BOUND_S`), never on a time.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import ssl
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import httpx
import pytest
from gateway_m3_cert_kit import Issued, bundle, issue, new_ca, write_atomic
from gateway_testkit import SERVER_NAME

from loom_gateway.metrics import GatewayMetrics
from loom_gateway.routing import PodTransport, ReloadingTransport, TlsSource
from loom_gateway.settings import GatewaySettings
from loom_gateway.upstream_timing import UpstreamTiming, connect_trace
from loom_gateway.upstream_warm import POD_EXTENSION, PodLoad, PodRef, SpareBackend

MODEL = "m"
BOUND_S = 20.0


async def until(check: Callable[[], bool], what: str = "") -> None:
    """Wait until `check` holds; fails after BOUND_S (a failure bound, not a timing)."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + BOUND_S
    while not check():
        assert loop.time() < deadline, f"never held: {what}"
        await asyncio.sleep(0.002)


# ------------------------------------------------------------------ certificates


@dataclass
class Pki:
    directory: Path
    ca: Issued
    gateway: Issued

    @property
    def ca_file(self) -> Path:
        return self.directory / "ca.pem"

    @property
    def gateway_file(self) -> Path:
        return self.directory / "gateway.pem"

    def new_gateway_cert(self) -> Issued:
        self.gateway = issue(self.ca, server=False)
        write_atomic(self.gateway_file, self.gateway.combined())
        return self.gateway

    def server_context(self, dns: str = SERVER_NAME, client_ca: Issued | None = None) -> Any:
        leaf = issue(self.ca, server=True, dns=dns)
        pem = self.directory / f"{leaf.cert.serial_number}.pem"
        pem.write_bytes(leaf.combined())
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.load_cert_chain(pem)
        ctx.load_verify_locations(cadata=bundle(client_ca or self.ca).decode())
        return ctx


def pki(directory: Path) -> Pki:
    ca = new_ca("loom-spares-ca")
    p = Pki(directory, ca, issue(ca, server=False))
    p.ca_file.write_bytes(bundle(ca))
    p.new_gateway_cert()
    return p


# ------------------------------------------------------------------ pods


@dataclass(eq=False)
class PodConn:
    writer: asyncio.StreamWriter
    client_serial: int
    requests: int = 0
    closed: bool = False


@dataclass
class StubPod:
    context: Any
    port: int = 0
    conns: list[PodConn] = field(default_factory=list)  # handshakes finished, in order
    gate: asyncio.Event = field(default_factory=asyncio.Event)

    @property
    def requests(self) -> int:
        return sum(c.requests for c in self.conns)

    def unused(self) -> list[PodConn]:
        """Open connections that carried no request."""
        return [c for c in self.conns if not c.closed and not c.requests]

    def open(self) -> int:
        return sum(not c.closed for c in self.conns)

    async def handle(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        cert = w.get_extra_info("peercert")
        conn = PodConn(w, int(cert["serialNumber"], 16))
        self.conns.append(conn)
        try:
            while True:
                await r.readuntil(b"\r\n\r\n")
                conn.requests += 1
                w.write(b"HTTP/1.1 200 OK\r\ncontent-length: 2\r\n\r\n")
                await w.drain()
                if not self.gate.is_set() and not await self._gate_or_hang_up(r):
                    return
                w.write(b"ok")
                await w.drain()
        except (asyncio.IncompleteReadError, OSError):
            pass
        finally:
            conn.closed = True
            w.close()

    async def _gate_or_hang_up(self, r: asyncio.StreamReader) -> bool:
        """Wait for the gate; False if the client hung up first (it sends nothing while
        its response is open)."""
        opened = asyncio.ensure_future(self.gate.wait())
        gone = asyncio.ensure_future(r.read(1))
        try:
            await asyncio.wait({opened, gone}, return_when=asyncio.FIRST_COMPLETED)
            return not gone.done()
        finally:
            opened.cancel()
            gone.cancel()
            await asyncio.gather(opened, gone, return_exceptions=True)


async def _stop(server: asyncio.Server, tasks: set[asyncio.Task[None]]) -> None:
    server.close()
    for t in list(tasks):
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


def _tracked(handle: Any, tasks: set[asyncio.Task[None]]) -> Any:
    async def run(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        assert task is not None
        tasks.add(task)
        try:
            await handle(r, w)
        except asyncio.CancelledError:
            w.close()
        finally:
            tasks.discard(task)

    return run


@contextlib.asynccontextmanager
async def stub_pod(
    p: Pki, dns: str = SERVER_NAME, client_ca: Issued | None = None
) -> AsyncIterator[StubPod]:
    pod = StubPod(p.server_context(dns, client_ca))
    tasks: set[asyncio.Task[None]] = set()
    server = await asyncio.start_server(
        _tracked(pod.handle, tasks), "127.0.0.1", 0, ssl=pod.context, backlog=512
    )
    pod.port = server.sockets[0].getsockname()[1]
    try:
        yield pod
    finally:
        await _stop(server, tasks)


Where = int | Literal["hold", "close"]


@dataclass
class Front:
    where: Callable[[int], Where]  # the accepted connection's number, from 1
    target: int  # where a held connection goes once released
    port: int = 0
    accepted: int = 0
    held: int = 0  # connections held now
    release: asyncio.Event = field(default_factory=asyncio.Event)

    async def handle(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self.accepted += 1
        where = self.where(self.accepted)
        if where == "close":
            w.close()
            return
        if where == "hold":
            self.held += 1
            first = await self._until_released_or_gone(r)
            self.held -= 1
            if first is None:
                w.close()
                return
            where = self.target
        else:
            first = b""
        ur, uw = await asyncio.open_connection("127.0.0.1", where)
        uw.write(first)
        try:
            await asyncio.gather(_pipe(r, uw), _pipe(ur, w))
        finally:
            uw.close()
            w.close()

    async def _until_released_or_gone(self, r: asyncio.StreamReader) -> bytes | None:
        """What the client sent while held; None if it hung up."""
        got = b""
        released = asyncio.ensure_future(self.release.wait())
        try:
            while True:
                read = asyncio.ensure_future(r.read(65536))
                await asyncio.wait({read, released}, return_when=asyncio.FIRST_COMPLETED)
                if read.done():
                    try:
                        data = read.result()
                    except OSError:
                        return None
                    if not data:
                        return None
                    got += data
                else:
                    read.cancel()
                    await asyncio.gather(read, return_exceptions=True)
                if self.release.is_set():
                    return got
        finally:
            released.cancel()


async def _pipe(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
    with contextlib.suppress(OSError):
        while data := await r.read(65536):
            w.write(data)
            await w.drain()
    w.close()


@contextlib.asynccontextmanager
async def front(where: Callable[[int], Where], target: int) -> AsyncIterator[Front]:
    f = Front(where, target)
    tasks: set[asyncio.Task[None]] = set()
    server = await asyncio.start_server(_tracked(f.handle, tasks), "127.0.0.1", 0, backlog=512)
    f.port = server.sockets[0].getsockname()[1]
    try:
        yield f
    finally:
        await _stop(server, tasks)


# ------------------------------------------------------------------ the gateway's side


@dataclass
class Held:
    """A request whose response headers have arrived; its body is still open."""

    response: httpx.Response
    timing: UpstreamTiming

    @property
    def kind(self) -> str:
        """How the request got its connection."""
        if self.timing.opened_ahead:
            assert self.timing.connects == 0 and self.timing.connect_s is None
            return "ahead"
        return "new" if self.timing.connects else "pooled"

    async def finish(self) -> None:
        """Read to the end: the connection goes back to the pool."""
        assert await self.response.aread() == b"ok"

    async def hang_up(self) -> None:
        await self.response.aclose()


@dataclass
class Rig:
    transport: ReloadingTransport
    metrics: GatewayMetrics
    source: TlsSource
    connect_timeout_s: float = BOUND_S
    held: list[Held] = field(default_factory=list)

    @property
    def current(self) -> PodTransport:
        t = self.transport._gen.transport
        assert t is not None
        return t

    @property
    def spares(self) -> SpareBackend:
        return self.current.spares

    def pod(self, name: str = SERVER_NAME) -> PodLoad:
        [pod] = [p for p in self.transport._pods.values() if p.server_name == name]
        return pod

    def ready(self, name: str = SERVER_NAME) -> int:
        return self.spares.ready(self.pod(name).key)

    def opening(self, name: str = SERVER_NAME) -> int:
        return self.spares.opening(self.pod(name).key)

    async def full(self, name: str = SERVER_NAME, n: int = 3) -> None:
        await until(
            lambda: self.ready(name) == n and not self.opening(name), f"{n} spares to {name}"
        )

    async def send(self, port: int, name: str = SERVER_NAME, *, counted: bool = True) -> Held:
        """One request, as `Proxy._send` builds it (`counted=False`: as the trust probe
        does, with no pod named), until its response headers."""
        timing = UpstreamTiming(sent_at=0.0)
        ext: dict[str, Any] = {
            "sni_hostname": name,
            "trace": connect_trace(self.metrics, MODEL, name, timing=timing),
            "timeout": {
                "connect": self.connect_timeout_s,
                "read": BOUND_S,
                "write": BOUND_S,
                "pool": BOUND_S,
            },
        }
        if counted:
            ext[POD_EXTENSION] = PodRef(self.metrics, MODEL, name)
        request = httpx.Request("GET", f"https://127.0.0.1:{port}/", extensions=ext)
        response = await self.transport.handle_async_request(request)
        assert response.status_code == 200
        out = Held(response, timing)
        self.held.append(out)
        return out

    async def hold(self, port: int, n: int, name: str = SERVER_NAME) -> list[Held]:
        """`n` requests sent together, all left open."""
        return list(await asyncio.gather(*(self.send(port, name) for _ in range(n))))

    def connects(self, phase: str = "tcp", name: str = SERVER_NAME) -> int:
        v = self.metrics.registry.get_sample_value(
            "loom_gateway_upstream_connect_seconds_count",
            {"model": MODEL, "replica": name, "phase": phase},
        )
        return int(v or 0)

    def new_connections(self) -> int:
        v = self.metrics.registry.get_sample_value(
            "loom_gateway_upstream_new_connections_total", {"model": MODEL}
        )
        return int(v or 0)

    def expire(self, name: str = SERVER_NAME) -> None:
        """As if every ready spare had reached the end of its life."""
        pod = self.pod(name)
        for spare in list(self.spares._ready.get(pod.key, ())):
            self.spares._expire(pod, spare)

    def counted(self, name: str) -> int:
        v = self.metrics.registry.get_sample_value(
            f"loom_gateway_upstream_{name}_total", {"model": MODEL}
        )
        return int(v or 0)

    def end_pause(self, name: str = SERVER_NAME) -> None:
        """As if the pause after a failed opening had passed."""
        pod = self.pod(name)
        assert pod.paused_until > asyncio.get_running_loop().time()
        pod.paused_until = 0.0


@contextlib.asynccontextmanager
async def rig(
    p: Pki, *, life_s: float = 60.0, cap: int = 2048, spares: int = 3
) -> AsyncIterator[Rig]:
    source = TlsSource(
        GatewaySettings(
            gateway_client_cert=str(p.gateway_file),
            gateway_client_key=str(p.gateway_file),
            pod_ca_cert=str(p.ca_file),
        )
    )
    limits = httpx.Limits(
        max_connections=cap, max_keepalive_connections=cap, keepalive_expiry=life_s
    )
    r = Rig(ReloadingTransport(source, limits, spares), GatewayMetrics(), source)
    try:
        yield r
    finally:
        for h in r.held:
            await h.response.aclose()
        await r.transport.aclose()


def spare_lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    """The fields of the `upstream spare connection failed` lines."""
    return [
        r.fields  # type: ignore[attr-defined]
        for r in caplog.records
        if r.getMessage() == "upstream spare connection failed"
        and r.name == "loom_gateway.request"
        and r.levelno == logging.WARNING
    ]
