"""The gateway's spare connections (contracts §9 "Transport", `loom_platform.pod_transport`)
against the M4 checks that count or wait out its connections (docs/phase1-m4-spec.md §4):
none of those checks needs a change, and these relations are why."""

from __future__ import annotations

from loom_devstack.m4_c10_judge import SHARED_GATEWAY_IDLE_MIN_S, pair_checks
from loom_platform.pod_transport import (
    UPSTREAM_KEEPALIVE_S,
    UPSTREAM_SPARE_START,
    UPSTREAM_SPARES,
)

# C11 (its hang-ups and pairs), C19's request loop, C5a, C5b, C6 and C10's preflight each
# hold one request open at a time; the one-a-minute canaried trickle can add one.
MOST_OPEN_IN_A_ONE_AT_A_TIME_CHECK = 2


def test_the_one_at_a_time_checks_never_start_the_spares() -> None:
    """C11 needs exactly one new connection after a hang-up; C19 a new handshake after an
    idle time; the preflight one connection."""
    assert UPSTREAM_SPARE_START > MOST_OPEN_IN_A_ONE_AT_A_TIME_CHECK


def test_one_full_stock_of_unused_spares_is_no_miss_of_rule_r() -> None:
    """Rule (r) on a pair whose gateway opened what the direct path did and one full stock of
    spares that no request used: not a miss. Only that. Over a window spares are also renewed
    every 60 s, so a window can add more than one stock (spec §9 item 42), and the direct path
    can open fewer than the gateway needed: this says nothing about either."""
    need = 20
    gateway = {"rep": 0, "connections": {"upstream_new_in_window": need + UPSTREAM_SPARES,
               "upstream_used_in_window": need, "requests_in_window": 300}}  # fmt: skip
    direct = {"rep": 0, "connections": {"new_in_window": need, "requests_in_window": 300}}
    assert pair_checks(gateway, direct, rehearsal=False)["r_miss"] == []


def test_no_spare_outlives_the_shared_windows_idle_wait() -> None:
    """V9: at least this long without gateway load, so both pools start cold."""
    assert UPSTREAM_KEEPALIVE_S <= SHARED_GATEWAY_IDLE_MIN_S
