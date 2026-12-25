"""The gateway's upstream read path on uvloop, production's event loop, through the whole
stack over real mTLS (the gateway, fake engines, the real pod proxy; Postgres and Redis).

The gateway reads pods through `loom_gateway.upstream_net` (httpcore over the loop's own
transports), so TLS runs in the loop's SSL transport: uvloop's own implementation in
production, asyncio's in the rest of the gateway's tests. The tests below are imported
unchanged from the modules named, and run again here on uvloop (this directory's
conftest). Each still runs on asyncio in its own module.

- Cuts and their bill: a pod stream cut mid-body by a TLS close (uvicorn's), a TCP FIN
  with no close_notify, or a reset; a stall cut at the request deadline; a cut before
  the first event retried; a client that hangs up closes the upstream. Bytes to the
  client, the usage event and the retry, on the loop backend and on httpcore's anyio
  backend as the reference (test_gateway_upstream_cuts.py, test_gateway_billing.py).
- A burst larger than the stream backlog limit, piled up unread behind a held reader,
  to a client that reads: not cut, every token delivered, a loop turn at least every
  READ_TURN_BYTES read (test_gateway_upstream_cuts.py).
- Certificate reload: a new client certificate or CA bundle used by new connections
  while an open stream finishes on its old one; a broken file keeps the old context
  (test_gateway_m3_cert_reload.py).
- TLS failures as logged: an untrusted pod is a trust failure, a refused connect is
  not; the trust probe and its positive control (test_gateway_b20_tls_reason.py).
- Connection reuse and the request log's upstream timing fields, through the fake engine
  and the real pod proxy; the drain after [DONE] (test_gateway_m4_conn_reuse.py).
- Spare connections to a busy pod: bursts through the gateway and the real pod proxy, the
  behaviour below 8 open requests, and every failure (test_gateway_pod_spares.py,
  test_gateway_pod_spares_faults.py).
"""

from __future__ import annotations

import asyncio

import pytest
import uvloop

# Imported so pytest collects them here as well; F401: used by collection only.
from test_gateway_b20_tls_reason import (  # noqa: F401
    test_a_trust_probe_against_a_trusted_server_says_the_control_failed,
    test_the_gateway_logs_a_refused_pod_without_a_trust_reason,
    test_the_gateway_logs_an_untrusted_pod_as_a_trust_failure,
    test_the_trust_probe_is_found_by_the_runbooks_filter,
)
from test_gateway_billing import (  # noqa: F401
    test_client_abort_bills_the_tokens_the_engine_sent,
    test_request_timeout_cuts_the_stream,
    test_retry_when_stream_dies_before_its_first_event,
    test_upstream_lost_mid_stream_is_not_retried,
)
from test_gateway_m3_cert_reload import (  # noqa: F401
    setup,
    test_a_file_that_fails_to_load_keeps_the_old_context_and_logs_an_error,
    test_new_ca_bundle_is_trusted_for_new_connections_while_an_open_stream_finishes,
    test_new_client_cert_is_used_for_new_connections_while_an_open_stream_finishes,
)
from test_gateway_m4_conn_reuse import (  # noqa: F401
    test_a_hung_body_after_done_is_closed_at_the_drain_bound,
    test_concurrent_streams_then_more_reuse_the_pool,
    test_data_after_done_is_capped,
    test_request_log_has_upstream_timing,
    test_sequential_streams_reuse_one_upstream_connection,
    test_streams_through_the_real_pod_proxy_reuse_one_connection,
)
from test_gateway_pod_spares import (  # noqa: F401
    test_a_fourth_request_at_once_opens_its_own,
    test_a_hang_up_is_followed_by_exactly_one_new_connection,
    test_a_request_that_takes_an_idle_connection_leaves_the_stock_full,
    test_after_an_idle_life_nothing_is_left_and_the_next_request_connects,
    test_below_8_open_requests_nothing_is_opened_ahead,
    test_bursts_at_a_new_peak_find_their_connections_open,
    test_bursts_through_the_gateway_and_the_real_pod_proxy,
    test_left_over_spares_serve_the_first_requests_after_a_load,
    test_the_trust_probe_gets_no_spare_and_is_not_counted,
    test_with_the_spares_off_every_burst_request_connects_for_itself,
)
from test_gateway_pod_spares_faults import (  # noqa: F401
    test_a_failed_opening_fails_no_request,
    test_a_new_client_certificate_closes_the_old_spares_at_once,
    test_a_new_pod_at_the_same_address_never_gets_the_old_pods_spare,
    test_a_pod_that_refuses_the_client_certificate_pauses_the_openings,
    test_a_request_below_8_that_finds_an_ended_spare_logs_it,
    test_a_spare_the_pod_closed_is_dropped_and_the_next_is_used,
    test_a_stop_during_an_opening_leaves_nothing,
    test_a_stop_with_spares_ready_closes_them,
    test_a_trust_failure_inside_a_pause_is_logged_and_does_not_extend_it,
    test_an_ended_spare_nobody_looked_at_expires_with_no_line,
    test_an_opening_in_its_handshake_across_a_reload_is_dropped,
    test_an_untrusted_pod_certificate_is_found_by_the_runbooks_filter,
    test_nothing_is_opened_on_a_replaced_certificate,
    test_the_load_falls_during_an_opening,
    test_when_every_spare_was_closed_the_request_opens_its_own,
)
from test_gateway_upstream_cuts import (  # noqa: F401
    test_a_burst_to_a_client_that_reads_is_not_cut,
    test_a_pod_cut_before_the_first_event_is_retried,
    test_a_pod_cut_mid_stream_is_upstream_lost_billed_and_not_retried,
    test_a_pod_that_stalls_mid_stream_is_cut_at_the_deadline,
)

pytestmark = [pytest.mark.postgres, pytest.mark.redis]


@pytest.fixture(autouse=True)
async def on_uvloop() -> None:
    """Every test here runs on uvloop (else this directory's conftest hook did not
    apply, and these would only repeat the asyncio runs)."""
    assert isinstance(asyncio.get_running_loop(), uvloop.Loop), asyncio.get_running_loop()
