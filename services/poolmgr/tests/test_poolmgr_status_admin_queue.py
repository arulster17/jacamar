"""`loom-poolmgr status` prints the admin commands still queued on `loom:poolmgr:admin`, so
an operator can see one that is stuck.

`status` runs through its real entry point (`cli.main`). Redis is a fake that knows only
the calls `status` may make: a pop or a write raises AttributeError. Postgres is replaced
by a connection that answers nothing (no pods, no spend). No server is needed.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from poolmgr_m3_kit import PoolmgrRun, poolmgr_run_fixture  # noqa: F401
from redis.exceptions import ConnectionError as RedisConnectionError

from loom_poolmgr import cli
from loom_poolmgr.manager import ADMIN_QUEUE, push_admin

SPEND_LINE = "spend this month: "


class ReadOnlyRedis:
    """The two reads `status` makes; `queue` is the admin list."""

    def __init__(self) -> None:
        self.queue: list[bytes] = []
        self.fail_queue = False
        self.closed = False

    async def hgetall(self, key: str) -> dict[bytes, bytes]:
        return {}  # no pool hash: `cold`

    async def lrange(self, key: str, start: int, end: int) -> list[bytes]:
        assert (key, start, end) == (ADMIN_QUEUE, 0, -1)
        if self.fail_queue:
            raise RedisConnectionError("injected: lrange failed")
        return list(self.queue)

    async def aclose(self) -> None:
        self.closed = True


class Pusher:
    """What `push_admin` needs, so the queued bytes are the CLI's own."""

    def __init__(self, queue: list[bytes]) -> None:
        self.queue = queue

    async def rpush(self, key: str, value: str) -> None:
        assert key == ADMIN_QUEUE
        self.queue.append(value.encode())


class NoRowsConnection:
    async def __aenter__(self) -> NoRowsConnection:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None


@pytest.fixture(name="redis")
def redis_fixture(poolmgr_run: PoolmgrRun, monkeypatch: pytest.MonkeyPatch) -> ReadOnlyRedis:
    fake = ReadOnlyRedis()

    async def connect(*args: Any, **kwargs: Any) -> NoRowsConnection:
        return NoRowsConnection()

    async def live_rows(conn: Any) -> list[Any]:
        return []

    async def month_to_date_micros(conn: Any, now: Any) -> int:
        return 0

    monkeypatch.setattr(cli.Redis, "from_url", lambda *a, **kw: fake)
    monkeypatch.setattr(cli.psycopg.AsyncConnection, "connect", connect)
    monkeypatch.setattr(cli.store, "live_rows", live_rows)
    monkeypatch.setattr(cli.spend, "month_to_date_micros", month_to_date_micros)
    return fake


def queue_lines(h: PoolmgrRun, redis: ReadOnlyRedis, capsys: pytest.CaptureFixture[str]) -> Any:
    """Run `status`; the lines after the spend line. All it printed before stays as it was."""
    capsys.readouterr()
    code = h.main("status")
    out = capsys.readouterr().out
    assert code in (0, None), f"exit {code}\n{out}"
    assert redis.closed
    lines = out.splitlines()
    assert lines[0].startswith("trust bundle: "), out
    assert "qwen3-8b: cold, retry after 300 s, 0 replica(s)" in lines, out
    spend = [i for i, line in enumerate(lines) if line.startswith(SPEND_LINE)]
    assert len(spend) == 1, out
    return lines[spend[0] + 1 :]


def test_status_prints_the_queued_commands_in_order_and_leaves_them(
    poolmgr_run: PoolmgrRun, redis: ReadOnlyRedis, capsys: pytest.CaptureFixture[str]
) -> None:
    async def push() -> None:
        pusher: Any = Pusher(redis.queue)
        await push_admin(pusher, {"op": "stop", "model": "qwen3-8b"})
        await push_admin(pusher, {"op": "drain", "pod_id": "pod1"})

    asyncio.run(push())
    before = list(redis.queue)
    assert queue_lines(poolmgr_run, redis, capsys) == [
        "admin queue: 2 queued, oldest first:",
        '  {"op": "stop", "model": "qwen3-8b"}',
        '  {"op": "drain", "pod_id": "pod1"}',
    ]
    assert redis.queue == before


def test_status_says_when_the_queue_is_empty(
    poolmgr_run: PoolmgrRun, redis: ReadOnlyRedis, capsys: pytest.CaptureFixture[str]
) -> None:
    assert queue_lines(poolmgr_run, redis, capsys) == ["admin queue: empty"]


def test_status_prints_an_unreadable_entry_safely(
    poolmgr_run: PoolmgrRun, redis: ReadOnlyRedis, capsys: pytest.CaptureFixture[str]
) -> None:
    """Not JSON, not UTF-8, and JSON nested too deep to parse: one line each, and the
    command behind them is still shown."""
    deep = b"[" * 200_000
    redis.queue = [b"stop\nqwen3-8b", b"\xff\x00", deep, b'{"op": "rekey"}']
    assert queue_lines(poolmgr_run, redis, capsys) == [
        "admin queue: 4 queued, oldest first:",
        r"  unreadable entry: b'stop\nqwen3-8b'",
        r"  unreadable entry: b'\xff\x00'",
        f"  unreadable entry: {deep!r}",
        '  {"op": "rekey"}',
    ]


def test_status_goes_on_when_the_queue_cannot_be_read(
    poolmgr_run: PoolmgrRun, redis: ReadOnlyRedis, capsys: pytest.CaptureFixture[str]
) -> None:
    redis.fail_queue = True
    assert queue_lines(poolmgr_run, redis, capsys) == [
        "admin queue: not read (ConnectionError: injected: lrange failed)"
    ]
