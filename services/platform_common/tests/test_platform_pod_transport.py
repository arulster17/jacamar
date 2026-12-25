"""The gateway-to-pod connection numbers (`loom_platform.pod_transport`) are the ones
docs/phase1-contracts.md §9 states, and hold what it says about them."""

from __future__ import annotations

import re
from pathlib import Path

from loom_platform.pod_transport import (
    UPSTREAM_KEEPALIVE_S,
    UPSTREAM_SPARE_START,
    UPSTREAM_SPARES,
)
from loom_podproxy.proxy import ProxyConfig

CONTRACTS = Path(__file__).parents[3] / "docs" / "phase1-contracts.md"


def transport_section() -> str:
    text = CONTRACTS.read_text(encoding="utf-8")
    section = text.split("\n- **Transport**:", 1)[1].split("\n- **", 1)[0]
    return " ".join(section.split())


def stated(pattern: str) -> list[float]:
    found = [float(n) for n in re.findall(pattern, transport_section())]
    assert found, pattern
    return found


def test_the_contract_states_the_numbers() -> None:
    assert stated(r"kept (\d+) s idle \(`UPSTREAM_KEEPALIVE_S`") == [UPSTREAM_KEEPALIVE_S] == [60]
    assert stated(r"is closed (\d+) s after it was opened \(`UPSTREAM_KEEPALIVE_S`\)") == [
        UPSTREAM_KEEPALIVE_S
    ]
    assert stated(
        r"while at least (\d+) requests to one replica are open \(`UPSTREAM_SPARE_START`\)"
    ) == [UPSTREAM_SPARE_START]
    assert stated(
        r"keeps (\d+) connections to it ready beyond those in use \(`UPSTREAM_SPARES`;"
    ) == [UPSTREAM_SPARES]


def test_the_contract_states_the_settings_range() -> None:
    """`LOOM_UPSTREAM_SPARES`: 0 (off) to the contract's number, which is its default."""
    assert re.findall(
        r"`LOOM_UPSTREAM_SPARES` \(§2\) takes (\d+) to (\d+), default (\d+)", transport_section()
    ) == [("0", str(UPSTREAM_SPARES), str(UPSTREAM_SPARES))]
    [row] = re.findall(
        r"^\| `LOOM_UPSTREAM_SPARES` \| (\d+) \((\d+) to (\d+)\)",
        CONTRACTS.read_text("utf-8"),
        re.M,
    )
    assert row == (str(UPSTREAM_SPARES), "0", str(UPSTREAM_SPARES))


def test_the_gateway_closes_first() -> None:
    """An idle or unused connection ends before the pod proxy's own idle timeout."""
    proxy = ProxyConfig(token="t").idle_timeout_s
    assert stated(r"below the pod proxy's (\d+) s, so the gateway always drops") == [proxy]
    assert proxy > UPSTREAM_KEEPALIVE_S


def test_spares_start_only_with_a_load_above_them() -> None:
    assert 0 < UPSTREAM_SPARES < UPSTREAM_SPARE_START
