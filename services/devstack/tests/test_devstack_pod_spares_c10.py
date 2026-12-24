"""The gateway's spare connections (contracts §9 "Transport", `loom_platform.pod_transport`)
against the M4 checks that count or wait out its connections (docs/phase1-m4-spec.md §4):
none of those checks needs a change, and these relations are why."""

from __future__ import annotations

from loom_devstack.m4_c10_judge import REUSE_SLACK_MIN, SHARED_GATEWAY_IDLE_MIN_S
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


def test_the_unused_spares_of_a_moment_fit_rule_rs_slack() -> None:
    """Rule (r): the gateway's new connections at most the direct path's plus a slack of at
    least REUSE_SLACK_MIN. The spares unused at a window's end are extra."""
    assert UPSTREAM_SPARES <= REUSE_SLACK_MIN


def test_no_spare_outlives_the_shared_windows_idle_wait() -> None:
    """V9: at least this long without gateway load, so both pools start cold."""
    assert UPSTREAM_KEEPALIVE_S <= SHARED_GATEWAY_IDLE_MIN_S
