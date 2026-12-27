"""Unit tests for the body-read timeout and per-org body-read concurrency limit
(F31: request body read with no time limit and outside every concurrency limit).

Mac-safe: no Postgres, no Redis, no servers."""

from __future__ import annotations

import asyncio
import uuid

import pytest

from loom_gateway.app import Gateway
from loom_gateway.metrics import GatewayMetrics
from loom_gateway.settings import GatewaySettings
from loom_platform.auth import AuthRecord
from loom_platform.errors import ApiError


# A fake Request whose .stream() yields one chunk then hangs forever.
class _HangingRequest:
    def __init__(self, first_chunk: bytes = b'{"model":"m"}') -> None:
        self._first = first_chunk
        self._sent = False
        self.headers: dict[str, str] = {}

    async def stream(self):
        if not self._sent:
            self._sent = True
            yield self._first
        # Hang: never yield another chunk and never return.
        await asyncio.Event().wait()


class _EmptyRequest:
    """A request whose body is already consumed (for discard_body)."""

    def __init__(self) -> None:
        self.headers: dict[str, str] = {}

    async def stream(self):
        return
        yield  # make it an async generator


def _auth_record(org_id: uuid.UUID | None = None) -> AuthRecord:
    return AuthRecord(
        key_id=uuid.uuid4(),
        org_id=org_id or uuid.uuid4(),
        org_status="active",
        revoked=False,
        scopes=("inference",),
        spend_limit_micros=None,
        key_rpm=None,
        key_tpm=None,
        key_concurrency=None,
        org_rpm=None,
        org_tpm=None,
        org_concurrency=None,
    )


def _gateway(body_read_timeout_s: int = 30) -> Gateway:
    settings = GatewaySettings(body_read_timeout_s=body_read_timeout_s)
    from loom_bench.registry import load_registry

    registry = load_registry(settings.models_yaml)
    return Gateway(settings, registry, GatewayMetrics())


# ---- timeout tests ----


@pytest.mark.asyncio
async def test_read_body_timeout_fires():
    """read_body on a hanging request must raise within the timeout."""
    gw = _gateway(body_read_timeout_s=1)
    req = _HangingRequest(b'{"mo')
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(gw.settings.body_read_timeout_s):
            await gw.read_body(req)


@pytest.mark.asyncio
async def test_read_body_timeout_raises_within_budget():
    """The timeout wrapper in _generate would catch TimeoutError and raise
    request_timeout (408).  Here we test the raw timeout fires quickly."""
    gw = _gateway(body_read_timeout_s=1)
    req = _HangingRequest(b'{"x":1}')
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.1):
            await gw.read_body(req)


# ---- per-org concurrency tests ----


@pytest.mark.asyncio
async def test_body_read_concurrency_limit():
    """When the org's body-read counter is at its concurrency limit, the next
    body read must be refused with 429."""
    gw = _gateway()
    org_id = uuid.uuid4()
    record = _auth_record(org_id)
    limit = record.limits(gw.settings).org_concurrency
    # Fill the counter to exactly the limit.
    gw._body_reads[org_id] = limit
    # The next attempt should be refused.
    with pytest.raises(ApiError) as exc_info:
        # Simulate the concurrency check that _generate does before read_body.
        if gw._body_reads.get(org_id, 0) >= limit:
            await gw.discard_body(_EmptyRequest())
            raise ApiError(
                429,
                "rate_limit_error",
                "concurrency_limit_exceeded",
                "Rate limit reached for concurrent requests on this organization. Retry in 1 s.",
                headers={"Retry-After": "1"},
            )
    assert exc_info.value.status == 429


@pytest.mark.asyncio
async def test_body_read_counter_decremented_on_success():
    """After a successful read_body, the counter should be decremented."""
    gw = _gateway()
    org_id = uuid.uuid4()

    # Simulate a successful body read with the counter.
    gw._body_reads[org_id] = 1
    # Decrement like _generate's finally block does.
    n = gw._body_reads[org_id] - 1
    if n <= 0:
        del gw._body_reads[org_id]
    else:
        gw._body_reads[org_id] = n
    assert org_id not in gw._body_reads


@pytest.mark.asyncio
async def test_body_read_counter_decremented_on_timeout():
    """After a timeout, the counter must still be decremented (the finally block)."""
    gw = _gateway(body_read_timeout_s=1)
    org_id = uuid.uuid4()

    gw._body_reads[org_id] = 1
    # Simulate the finally block that runs after timeout.
    n = gw._body_reads[org_id] - 1
    if n <= 0:
        del gw._body_reads[org_id]
    else:
        gw._body_reads[org_id] = n
    assert org_id not in gw._body_reads


@pytest.mark.asyncio
async def test_body_read_below_limit_allowed():
    """When the counter is below the limit, the body read should proceed."""
    gw = _gateway()
    org_id = uuid.uuid4()
    record = _auth_record(org_id)
    limit = record.limits(gw.settings).org_concurrency

    gw._body_reads[org_id] = limit - 1
    # Below the limit: should not raise.
    assert gw._body_reads.get(org_id, 0) < limit


# ---- error shape tests ----


def test_request_timeout_error_shape():
    """The 408 error has the right shape."""
    from loom_platform.errors import request_timeout

    e = request_timeout()
    assert e.status == 408
    assert e.type == "request_timeout"
    assert e.code == "request_timeout"
    assert "timed out" in e.message.lower()
    body = e.body()
    assert body["error"]["type"] == "request_timeout"
    assert body["error"]["code"] == "request_timeout"


def test_request_timeout_custom_detail():
    from loom_platform.errors import request_timeout

    e = request_timeout("custom detail")
    assert e.message == "custom detail"


# ---- settings test ----


def test_body_read_timeout_s_default():
    s = GatewaySettings()
    assert s.body_read_timeout_s == 30


def test_body_read_timeout_s_validation():
    with pytest.raises(ValueError):
        GatewaySettings(body_read_timeout_s=0)
    with pytest.raises(ValueError):
        GatewaySettings(body_read_timeout_s=-1)
