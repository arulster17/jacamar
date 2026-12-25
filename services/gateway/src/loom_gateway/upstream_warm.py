"""Spare connections to a busy pod, opened before a request needs them (contracts §9
"Transport", "Spare connections").

httpcore opens a connection only for a request it has already taken, so a request that
finds every pooled connection in use waits for a TCP connect and a TLS handshake.
`SpareBackend` keeps a small stock of finished connections below httpcore's pool, in the
network backend: when httpcore asks it to connect, it hands one over and the connect and
handshake steps return at once. No private httpcore state is touched (only
`pool.connections` and the connections' public methods are read).

- While `UPSTREAM_SPARE_START` requests to a replica are open (`PodLoad.open`, counted by
  `routing.ReloadingTransport`), `UPSTREAM_SPARES` connections to it are kept ready
  (`LOOM_UPSTREAM_SPARES` may set fewer; with 0 no request names its pod to this module, so
  every request connects as with the plain `LoopBackend`): idle
  pooled ones count, and so do openings in progress. `refill` runs inside `connect_tcp`, at
  the moment a spare is taken (any later and the next request of a burst finds one less);
  when a request starts to be written, which is when a pooled connection it was given stops
  being idle; when a request ends; and when a spare expires.
- An opening is a TCP connect, the socket options and the TLS handshake. No request and no
  pod token is sent. Each step has the connect timeout of the pod's latest request
  (`LOOM_UPSTREAM_CONNECT_TIMEOUT_S`, as httpcore applies it to a request's own connect).
- A spare is used only by a request to the same address and server name, on the TLS context
  it was opened with (one backend per context; once the context is replaced, `outdated`,
  nothing more is opened on it). A request without the `POD_EXTENSION`
  extension (the trust probe) is never counted and never gets one.
- A spare that no request used is closed `UPSTREAM_KEEPALIVE_S` after it was opened, also
  when the load has fallen below `UPSTREAM_SPARE_START`: until then a request can take it.
- A failed opening fails no request. It logs one `upstream spare connection failed` line and
  pauses openings to that replica for `SPARE_PAUSE_S`; a trust failure (the gateway
  rejected the pod's certificate) is logged inside a pause too, without making it longer.
  A spare the pod ended before it was
  used counts as one: under TLS 1.3 a pod that refuses the client certificate does so after
  the gateway's side of the handshake is done, so a spare to it opens and then ends. That
  is seen by a refill under load or by a request that tries to take the spare; one that
  ends unseen (the load fell, or its life was over first) is closed with no line.
- Every opening counts in the connect metrics like a request's own (`count_connect`), and
  also in `loom_gateway_upstream_spare_openings_total`. A request that takes a spare counts
  in `loom_gateway_upstream_used_connections_total`, as one that opens its own does.

Everything runs on one event loop, and the stock changes only between awaits.
"""

from __future__ import annotations

import asyncio
import logging
import ssl
import time
import typing
from collections.abc import Callable, Iterable
from contextvars import ContextVar
from dataclasses import dataclass

import httpcore
from httpcore import AsyncNetworkStream, ConnectError

from loom_gateway.upstream_error import describe
from loom_gateway.upstream_net import LoopBackend, LoopStream
from loom_gateway.upstream_timing import count_connect
from loom_platform.pod_transport import UPSTREAM_SPARE_START, UPSTREAM_SPARES

if typing.TYPE_CHECKING:
    from loom_gateway.metrics import GatewayMetrics

log = logging.getLogger("loom_gateway.request")  # the logger of the pod attempts' lines

# The request extension that names the pod a request goes to (a `PodRef`).
POD_EXTENSION = "loom_pod"
# No opening to a replica for this long after one failed. Who needs it: a pod that refuses
# or drops handshakes, so that the gateway does not open three more at every request.
# Copied from `GatewaySettings.replica_penalty_s` (10 s), the gateway's pause for a replica
# that failed a request.
SPARE_PAUSE_S = 10.0
# Loop turns a spare that looks readable gets, to tell a TLS session ticket the loop has not
# read yet (the connection is fine) from the pod's close. On asyncio's loop a socket event
# that is ready now is handled within two turns; the third is margin.
_SETTLE_TURNS = 3

PodKey = tuple[bytes, int, str]


@dataclass(frozen=True)
class PodRef:
    """The names a pod's connections are counted and logged under."""

    metrics: GatewayMetrics
    model: str
    replica: str


@dataclass(eq=False)
class PodLoad:
    """One replica as the transport sees it, across TLS reloads."""

    origin: httpcore.Origin
    server_name: str
    ref: PodRef
    connect_timeout: float | None = None
    open: int = 0  # requests sent whose response is not closed yet
    paused_until: float = 0.0  # loop time before which nothing is opened ahead

    @property
    def key(self) -> PodKey:
        return (self.origin.host, self.origin.port, self.server_name)


# The pod of the request being sent, for `connect_tcp`, which httpcore calls in the
# request's own task with an address only. None: no spare may be used.
current_pod: ContextVar[PodLoad | None] = ContextVar("loom_gateway_current_pod", default=None)


@dataclass(eq=False)
class _Spare:
    stream: LoopStream
    timer: asyncio.TimerHandle


class _Handover(AsyncNetworkStream):
    """A spare as `connect_tcp` returns it: `start_tls` gives the finished stream itself.
    `opened_ahead` tells `connect_trace` that nothing was connected here."""

    opened_ahead = True

    def __init__(self, stream: LoopStream, ctx: ssl.SSLContext, server_name: str) -> None:
        self._stream = stream
        self._ctx = ctx
        self._server_name = server_name

    async def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,  # noqa: ASYNC109 (httpcore's interface)
    ) -> AsyncNetworkStream:
        if ssl_context is not self._ctx or server_hostname != self._server_name:
            # `connect_tcp` chose it by this name, on this backend's context: unreachable
            # unless httpcore changes. Never use a connection checked for another name.
            await self.aclose()
            raise ConnectError(ConnectionError("a spare connection of another server or context"))
        return self._stream

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:  # noqa: ASYNC109
        return await self._stream.read(max_bytes, timeout)

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:  # noqa: ASYNC109
        await self._stream.write(buffer, timeout)

    async def aclose(self) -> None:
        await self._stream.aclose()

    def get_extra_info(self, info: str) -> typing.Any:
        return self._stream.get_extra_info(info)


class SpareBackend(LoopBackend):
    """`LoopBackend` with a stock of spare connections, for one TLS context and its pool."""

    def __init__(
        self,
        ctx: ssl.SSLContext,
        *,
        life_s: float,
        max_connections: int,
        spares: int = UPSTREAM_SPARES,
        socket_options: Iterable[typing.Any] = (),
    ) -> None:
        self._ctx = ctx
        self._life_s = life_s
        self._max = max_connections
        self._spares = spares
        self._options = list(socket_options)
        self.pool: httpcore.AsyncConnectionPool | None = None  # set once it is built
        # Whether a newer TLS context has replaced this one (`ReloadingTransport` sets it).
        self.outdated: Callable[[], bool] = lambda: False
        self._ready: dict[PodKey, list[_Spare]] = {}
        self._opening: dict[asyncio.Task[None], PodKey] = {}
        self._closing: set[asyncio.Task[None]] = set()
        self._closed = False

    # -------------------------------------------------------------- what there is

    def ready(self, key: PodKey) -> int:
        return len(self._ready.get(key, ()))

    def opening(self, key: PodKey) -> int:
        return sum(k == key for k in self._opening.values())

    def total(self) -> int:
        """The pool's connections, the spares and the openings together."""
        pooled = 0 if self.pool is None else len(self.pool.connections)
        return pooled + sum(map(len, self._ready.values())) + len(self._opening)

    def _idle(self, pod: PodLoad, enough: int) -> int:
        """Pooled connections to the pod that can take a request now, counted up to
        `enough` (`has_expired` looks at the socket)."""
        n = 0
        for c in () if self.pool is None else self.pool.connections:
            if n >= enough:
                break
            n += c.is_idle() and c.can_handle_request(pod.origin) and not c.has_expired()
        return n

    # -------------------------------------------------------------- taking one

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,  # noqa: ASYNC109 (httpcore's interface)
        local_address: str | None = None,
        socket_options: Iterable[typing.Any] | None = None,
    ) -> AsyncNetworkStream:
        pod = current_pod.get()
        if pod is not None:
            stream = await self._take(pod)
            if stream is not None:
                self.refill(pod)
                return _Handover(stream, self._ctx, pod.server_name)
        self._make_room()
        if pod is not None:
            self.refill(pod)
        return await super().connect_tcp(host, port, timeout, local_address, socket_options)

    async def _take(self, pod: PodLoad) -> LoopStream | None:
        """The oldest spare that is still open; ended ones are dropped on the way."""
        while spares := self._ready.get(pod.key):
            spare = spares[0]
            self._remove(pod.key, spare)  # before any await: no other request can get it
            stream = spare.stream
            try:
                for _ in range(_SETTLE_TURNS):
                    if stream.ended() or not stream.get_extra_info("is_readable"):
                        break
                    await asyncio.sleep(0)
            except BaseException:
                self._close(stream)
                raise
            if (why := stream.ended()) is not None:
                self._failed(pod, why)
            elif not stream.get_extra_info("is_readable"):
                return stream
            self._close(stream)
        return None

    # -------------------------------------------------------------- opening ahead

    def refill(self, pod: PodLoad) -> None:
        """Open what is missing for the wanted number of ready connections to the pod."""
        if self._closed or self.outdated() or pod.open < UPSTREAM_SPARE_START:
            return
        for spare in list(self._ready.get(pod.key, ())):
            if (why := spare.stream.ended()) is not None:
                self._remove(pod.key, spare)
                self._close(spare.stream)
                self._failed(pod, why)
        loop = asyncio.get_running_loop()
        if loop.time() < pod.paused_until:
            return
        missing = self._spares - self.ready(pod.key) - self.opening(pod.key)
        if missing > 0:
            missing -= self._idle(pod, missing)
        for _ in range(min(missing, self._max - self.total())):
            task = loop.create_task(self._open(pod))
            self._opening[task] = pod.key
            task.add_done_callback(self._opened)

    def _opened(self, task: asyncio.Task[None]) -> None:
        self._opening.pop(task, None)

    async def _open(self, pod: PodLoad) -> None:
        ref, limit = pod.ref, pod.connect_timeout
        try:
            t0 = time.perf_counter()
            tcp = await super().connect_tcp(
                pod.origin.host.decode("ascii"),
                pod.origin.port,
                timeout=limit,
                socket_options=self._options,
            )
            t1 = time.perf_counter()
            count_connect(ref.metrics, ref.model, ref.replica, "tcp", t1 - t0)
            ref.metrics.upstream_spare_openings.labels(ref.model).inc()
            # What httpcore sets before its own handshakes (HTTP/1.1 only).
            self._ctx.set_alpn_protocols(["http/1.1"])
            stream = await tcp.start_tls(self._ctx, pod.server_name, limit)
            count_connect(ref.metrics, ref.model, ref.replica, "tls", time.perf_counter() - t1)
        except Exception as e:
            self._failed(pod, e)
            return
        assert isinstance(stream, LoopStream)
        # No await from here on: this opening stops being counted as the spare starts to be.
        self._opening.pop(typing.cast("asyncio.Task[None]", asyncio.current_task()), None)
        # Meanwhile the load fell, or a newer TLS context replaced this one.
        if self._closed or self.outdated() or pod.open < UPSTREAM_SPARE_START:
            self._close(stream)
            return
        stream.opened_ahead = True
        loop = asyncio.get_running_loop()
        spare: _Spare = _Spare(
            stream, loop.call_later(self._life_s, lambda: self._expire(pod, spare))
        )
        self._ready.setdefault(pod.key, []).append(spare)

    def _failed(self, pod: PodLoad, why: BaseException) -> None:
        now = asyncio.get_running_loop().time()
        failure = describe(why)
        paused = now < pod.paused_until
        # One line a pause (openings run up to three at a time), but every trust failure is
        # logged: a CA rollover's trust scan must not miss one behind another failure.
        if self._closed or (paused and not failure.trust):
            return
        if not paused:
            pod.paused_until = now + SPARE_PAUSE_S
        log.warning(
            "upstream spare connection failed",
            extra={
                "fields": {
                    "model": pod.ref.model,
                    "replica": pod.ref.replica,
                    **failure.fields(),
                    "probe": False,
                }
            },
        )

    # -------------------------------------------------------------- closing

    def _remove(self, key: PodKey, spare: _Spare) -> None:
        spare.timer.cancel()
        spares = self._ready[key]
        spares.remove(spare)
        if not spares:
            del self._ready[key]

    def _close(self, stream: LoopStream) -> None:
        task = asyncio.get_running_loop().create_task(stream.aclose())
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)

    def _expire(self, pod: PodLoad, spare: _Spare) -> None:
        self._remove(pod.key, spare)
        self._close(spare.stream)
        self.refill(pod)

    def _make_room(self) -> None:
        """A request's own connection (already in the pool) goes before any spare: keep
        the pool, the spares and the openings within the connection cap together."""
        over = self.total() - self._max
        for key in list(self._ready):
            for spare in list(self._ready[key]):
                if over <= 0:
                    return
                self._remove(key, spare)
                self._close(spare.stream)
                over -= 1
        for task in list(self._opening)[: max(over, 0)]:
            del self._opening[task]
            task.cancel()
            self._closing.add(task)  # so that `aclose` waits for it
            task.add_done_callback(self._closing.discard)

    async def aclose(self) -> None:
        """Close every spare, stop every opening, and open none from now on. The
        connections in use are the pool's."""
        self._closed = True
        for key in list(self._ready):
            for spare in list(self._ready[key]):
                self._remove(key, spare)
                self._close(spare.stream)
        tasks = [*self._opening, *self._closing]
        for task in self._opening:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


__all__ = [
    "POD_EXTENSION",
    "SPARE_PAUSE_S",
    "PodKey",
    "PodLoad",
    "PodRef",
    "SpareBackend",
    "current_pod",
]
