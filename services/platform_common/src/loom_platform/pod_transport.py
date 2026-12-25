"""The numbers of the gateway-to-pod connections (docs/phase1-contracts.md §9 "Transport").

They are the contract's, so they live here and not in the gateway: a test holds them equal
to the contract's text, and the M4 driver's tests read the first one. `loom_gateway.routing`
and `loom_gateway.upstream_warm` use them.
"""

from __future__ import annotations

# An idle connection to a pod is kept this long, and so is a spare one that no request has
# used. Who needs it: the gateway must drop such a connection before the pod proxy does
# (its `idle_timeout_s`, 75 s, which starts at the handshake), so that no request is written
# to a connection the other end is closing. Where it comes from: contracts §9 (M4).
UPSTREAM_KEEPALIVE_S = 60.0

# Connections to one replica kept ready beyond those in use, idle pooled ones included,
# while the replica is busy (`UPSTREAM_SPARE_START`). Who needs it: a customer whose request
# comes when more requests are open than ever before; without a spare it waits for a TCP
# connect and a TLS handshake (about 80 ms to the 70B's pod). Where it comes from: a model of
# random arrivals at the 70B's measured load (300 windows): 2 spares left a request waiting
# in 48 windows, 3 in 5, 4 in none (at the 8B's load: 62, 3 and none). With 4 the gateway
# opened more connections than M4's rule (r) allows in 2 of the 70B's windows, with 3 in
# none, if the direct path opens what the gateway did without spares. It is the default and
# the most `LOOM_UPSTREAM_SPARES` allows (loom_gateway.settings); 0 there turns spares off.
UPSTREAM_SPARES = 3

# Open requests to one replica from which spares are opened ahead. Who needs it: mainly the
# M4 checks that send one request at a time and count or wait out connections (C11's
# rotation expects exactly one new connection, C19 leaves the gateway idle for over 60 s,
# C10's shared windows start with no connection, C10's preflight). Below 8 they see what they
# saw before spares existed. The cost: a customer at low load, or after a quiet minute, still
# pays the first handshakes. Where it comes from: a pick, not a measurement. It is above the
# 4 streams the gateway's reuse test holds open, and below 13 and 40, the fewest open at any
# measured request of the stored 8B and 70B sessions (C10's separate windows, at the full
# rate). In the 8B's shared windows the gateway carries half the rate, and there the load
# falls below 8 at times (modelled: at 2.6% of the measured requests, the fewest open about
# 5): spares are then not refilled until 8 are open again, though those that are ready stay
# usable. The 70B's stays above 8 (modelled: fewest 10).
UPSTREAM_SPARE_START = 8

__all__ = ["UPSTREAM_KEEPALIVE_S", "UPSTREAM_SPARES", "UPSTREAM_SPARE_START"]
