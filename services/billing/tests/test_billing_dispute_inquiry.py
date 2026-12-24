"""A Stripe dispute inquiry takes no credit back; a chargeback does, once (contracts §7).

Runs `handle_event` on an in-memory connection, so it needs no server. The same rules
against real Postgres are in `test_billing_dispute_inquiry_pg.py`."""

from __future__ import annotations

import contextlib
import itertools
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from billing_m3s_kit import STALE_TOTAL, charge_event, dispute_event, gauge

from loom_billing.webhooks import handle_event

M = 10_000  # micros per cent
PI = "pi_test_inquiry"
DISPUTE = "dp_test_inquiry"
PURCHASED = 10_000 * M  # $100
PART = 4_000  # cents: a dispute below the purchase, so its cap cannot hide a second take


class FakeConn:
    """One credited $100 payment, and the statements `handle_event` sends for a clawback.
    An unknown statement fails the test."""

    def __init__(self) -> None:
        self.org = uuid.uuid4()
        self.account = uuid.uuid4()
        self.processed: dict[str, Any] = {}
        self.results: dict[str, str] = {}
        self.refunded = 0
        self.clawed = 0
        self.refs: list[str] = []  # external_ref of each `refund` transaction
        self.taken: list[int] = []  # credit taken back, in order
        self._row: tuple[Any, ...] | None = None

    @contextlib.asynccontextmanager
    async def cursor(self) -> AsyncIterator[FakeConn]:
        yield self

    async def fetchone(self) -> tuple[Any, ...] | None:
        return self._row

    async def execute(self, query: str, params: Any = ()) -> None:
        self._row = None
        if query.startswith("INSERT INTO stripe_events"):
            self.processed.setdefault(params[0], None)
        elif query.startswith("SELECT processed_at FROM stripe_events"):
            self._row = (self.processed[params[0]],)
        elif query.startswith("UPDATE stripe_events SET result"):
            result, at, evt_id = params
            self.results[evt_id], self.processed[evt_id] = result, at
        elif "FROM stripe_payments" in query:
            assert params == (PI,)
            self._row = (self.org, PURCHASED, self.refunded, self.clawed)
        elif query.startswith("UPDATE stripe_payments SET refunded_micros"):
            self.refunded = params[0]
        elif query.startswith("UPDATE stripe_payments SET clawed_back_micros"):
            self.clawed += params[0]
        elif query.startswith("SELECT 1 FROM ledger_transactions WHERE kind = 'refund'"):
            self._row = (1,) if params[1] in self.refs else None
        elif query.startswith("SELECT loom_org_credit_account"):
            self._row = (self.account,)
        elif "loom_post_transaction" in query:
            kind, _key, _org, ref, _memo, accounts, amounts = params
            assert kind == "refund" and accounts[0] == self.account
            self.refs.append(ref)
            self.taken.append(-amounts[0])
            self._row = (uuid.uuid4(), True)
        else:
            raise AssertionError(f"unexpected statement: {query}")


def dispute(typ: str, status: str, cents: int = 10_000) -> dict[str, Any]:
    ev = dispute_event(PI, cents, dispute_id=DISPUTE)
    ev["type"] = f"charge.dispute.{typ}"
    ev["data"]["object"]["status"] = status
    return ev


async def run(conn: FakeConn, *events: dict[str, Any]) -> list[str]:
    return [(await handle_event(conn, ev)).result for ev in events]  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "status", ["warning_needs_response", "warning_under_review", "warning_closed"]
)
async def test_an_inquiry_takes_no_credit_back(status):
    conn = FakeConn()
    ev = dispute("created", status)
    results = await run(conn, ev)
    assert conn.taken == []
    assert results == ["ignored"]
    assert conn.processed[ev["id"]] is not None  # done: never retried, never stale


async def test_a_partial_inquiry_settled_by_a_refund_is_taken_once():
    conn = FakeConn()
    await run(
        conn, dispute("created", "warning_needs_response", 4_000), charge_event(PI, 4_000, 10_000)
    )
    assert conn.taken == [4_000 * M]


async def test_an_escalated_inquiry_is_taken_back_when_funds_are_withdrawn():
    """Every order of the inquiry's `created`, the withdrawal and a replay of each."""
    opened = dispute("created", "warning_needs_response", PART)
    withdrawn = dispute("funds_withdrawn", "needs_response", PART)
    for order in set(itertools.permutations([0, 0, 1, 1])):
        conn = FakeConn()
        await run(conn, *([opened, withdrawn][i] for i in order))
        assert conn.taken == [PART * M], order


@pytest.mark.parametrize("withdrawn_first", [False, True])
async def test_a_chargeback_is_taken_once_from_either_event(withdrawn_first):
    types = ("created", "funds_withdrawn")
    events = [dispute(typ, "needs_response", PART) for typ in types]
    if withdrawn_first:
        events.reverse()
    conn = FakeConn()
    results = await run(conn, *events, *events)
    assert results == ["refunded", "already_refunded", "duplicate", "duplicate"]
    assert conn.taken == [PART * M]


async def test_an_escalation_after_a_partial_refund_is_capped_at_the_purchase():
    conn = FakeConn()
    await run(
        conn,
        dispute("created", "warning_needs_response"),
        charge_event(PI, 4_000, 10_000),
        dispute("funds_withdrawn", "needs_response"),
    )
    assert conn.taken == [4_000 * M, 6_000 * M]


def test_funds_withdrawn_is_a_subscribed_type_of_the_stale_counter():
    assert gauge(STALE_TOTAL, type="charge.dispute.funds_withdrawn") is not None
