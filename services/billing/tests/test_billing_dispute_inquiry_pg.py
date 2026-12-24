"""Dispute inquiries and chargebacks against real Postgres (contracts §7): the parts the
in-memory `test_billing_dispute_inquiry.py` cannot show (the real SQL, two deliveries at
once, events that arrive before their purchase, the reopen sweep)."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from billing_m3s_kit import (
    checkout_event,
    dispute_event,
    event_row,
    m3s_scratch_fixtures,
    m3s_settings,
    make_admin,
    make_org,
    refunds,
    rid,
)

from loom_billing.resolve import resolve_event
from loom_billing.webhooks import process_event, retry_unapplied

pytestmark = pytest.mark.postgres

m3s_template, scratch_url, scratch_pool = m3s_scratch_fixtures()

M = 10_000  # micros per cent
PURCHASED = 3000  # cents: above the 1000 disputed, so its cap cannot hide a second take


def dispute(pi: str, dispute_id: str, typ: str, status: str) -> dict[str, Any]:
    ev = dispute_event(pi, 1000, dispute_id=dispute_id)
    ev["type"] = f"charge.dispute.{typ}"
    ev["data"]["object"]["status"] = status
    return ev


async def test_inquiry_takes_nothing_then_its_escalation_takes_once(pool):
    s = m3s_settings()
    org, pi, dp = await make_org(pool), rid("pi_test"), rid("dp_test")
    await process_event(pool, checkout_event(org, PURCHASED, payment_intent=pi), settings=s)

    opened = dispute(pi, dp, "created", "warning_needs_response")
    assert (await process_event(pool, opened, settings=s)).result == "ignored"
    assert await refunds(pool, org) == []
    row = await event_row(pool, opened["id"])
    assert row is not None and row["processed_at"] is not None and row["result"] == "ignored"

    withdrawn = dispute(pi, dp, "funds_withdrawn", "needs_response")
    assert (await process_event(pool, withdrawn, settings=s)).result == "refunded"
    assert (await process_event(pool, withdrawn, settings=s)).result == "duplicate"
    assert await refunds(pool, org) == [-1000 * M]


async def test_both_chargeback_events_at_once_take_once(pool):
    # The second delivery waits for the first one's row lock: a wide lock timeout.
    s = m3s_settings(stripe_lock_timeout_ms=20_000, stripe_statement_timeout_ms=20_000)
    org, pi, dp = await make_org(pool), rid("pi_test"), rid("dp_test")
    await process_event(pool, checkout_event(org, PURCHASED, payment_intent=pi), settings=s)
    outcomes = await asyncio.gather(
        process_event(pool, dispute(pi, dp, "created", "needs_response"), settings=s),
        process_event(pool, dispute(pi, dp, "funds_withdrawn", "needs_response"), settings=s),
    )
    assert sorted(o.result for o in outcomes) == ["already_refunded", "refunded"]
    assert await refunds(pool, org) == [-1000 * M]


async def test_events_before_the_purchase_are_applied_with_it(pool):
    s = m3s_settings()
    org, pi, dp = await make_org(pool), rid("pi_test"), rid("dp_test")
    opened = dispute(pi, dp, "created", "warning_needs_response")
    withdrawn = dispute(pi, dp, "funds_withdrawn", "needs_response")
    assert (await process_event(pool, opened, settings=s)).result == "ignored"
    assert (await process_event(pool, withdrawn, settings=s)).result == "unapplied"
    await process_event(pool, checkout_event(org, PURCHASED, payment_intent=pi), settings=s)
    assert await refunds(pool, org) == [-1000 * M]


async def test_both_chargeback_events_before_the_purchase_take_once(scratch_pool):
    s = m3s_settings()
    org, pi, dp = await make_org(scratch_pool), rid("pi_test"), rid("dp_test")
    events = [dispute(pi, dp, typ, "needs_response") for typ in ("created", "funds_withdrawn")]
    for ev in events:
        assert (await process_event(scratch_pool, ev, settings=s)).result == "unapplied"

    async def state() -> tuple[Any, ...]:
        async with scratch_pool.connection() as conn:
            cur = await conn.execute(
                "SELECT clawed_back_micros FROM stripe_payments WHERE payment_intent = %s", (pi,)
            )
            clawed = await cur.fetchone()
        rows = [await event_row(scratch_pool, ev["id"]) for ev in events]
        return clawed, await refunds(scratch_pool, org), rows

    await process_event(scratch_pool, checkout_event(org, PURCHASED, payment_intent=pi), settings=s)
    after = await state()
    clawed, taken, rows = after
    assert clawed == (1000 * M,) and taken == [-1000 * M]
    assert sorted(r["result"] for r in rows) == ["already_refunded", "refunded"]
    assert all(r["processed_at"] is not None for r in rows)
    assert await retry_unapplied(scratch_pool, settings=s) == 0
    assert await state() == after


async def test_a_resolved_withdrawal_is_reopened_once_its_payment_is_credited(scratch_pool):
    s = m3s_settings()
    org, pi, dp = await make_org(scratch_pool), rid("pi_test"), rid("dp_test")
    _, admin = await make_admin(scratch_pool)
    withdrawn = dispute(pi, dp, "funds_withdrawn", "needs_response")
    await process_event(scratch_pool, withdrawn, settings=s)
    await resolve_event(scratch_pool, withdrawn["id"], admin_email=admin, reason="test", settings=s)
    await process_event(scratch_pool, checkout_event(org, 1000, payment_intent=pi), settings=s)
    assert await refunds(scratch_pool, org) == []
    assert await retry_unapplied(scratch_pool, settings=s) == 1
    assert await refunds(scratch_pool, org) == [-1000 * M]
