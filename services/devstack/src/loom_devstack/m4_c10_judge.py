"""C10's verdict (docs/phase1-m4-spec.md §4 C10, §5 "Load test", §9 Q3, Q10 and Q11): pure
functions of what an attempt measured, so the rules are tested without a run.

The owner decided on 2026-12-12 (18:42Z), by name, that rules (a) and (c) are judged
against a bare-engine arm on the same pod plus an allowance, not against the October Lab
row; that rule (b), c2, (r) and the error limits stay as they are (for (b) until the
owner's decision of 2026-12-24, below); that the Lab row and
each arm's reading against it are information only; and that sessions without a bare arm
are NOT RUN, never a pass. The allowances, B's validity numbers and classes, and the
bounding rule for an incomplete B below are the package of 2026-12-12, approved by the
owner on 2026-12-13T03:39:01Z (M4 spec §9 item 28; the sha256 of the approved text,
d9e080408e6815126b7aeeb01581c354ca6775555466dfc115b22826f9be26bf, is of the operator's
kit file `m4ops/m4-2bf3a65/evidence/decisions/bare-arm-rule/PACKAGE-FULL-TEXTS.md`, on the
operator's PC, not in the repository; the repository's copy,
docs/m4-c10-bare-arm-package.md, fills that text's date and answer placeholders and so has
another sha256): fixed before any bare-arm data, never moved after a run, except by the
owner's own decision by name. One such decision: the owner's decision A of
2026-12-14T00:44:10.460Z moved the TTFT allowance of (a) and (c) from 10 ms to 20 ms
(`BARE_TTFT_ALLOWANCE_MS`, `TTFT_ALLOWANCE_DECIDED_ON`). Their values live in one block
below.

Rule (b) reads the gateway and the direct path from shared windows since the owner's
decision by name of 2026-12-24T03:55:34.677Z (`RULE_B_DECIDED_ON`; M4 spec §9 item 37):
after each repetition's windows one client process sends a new trace on both paths at
once, twice, each measured request on the other path in the second pass (`judge_shared`).
The limit stays 10 ms at p95. Not shown to be at least as strict: the gateway carries
about half its request rate in a shared window; the owner decided it by name. c2, (r), (a),
(c) and the bare arm keep the separate windows. The 70B has its shared windows since the same
day (passes of 150 s, the 8B's 420 s; item 41); nothing here reads the phase.

The noise rule (`noise_ms`, `term_inconclusive`; the owner's decision B, item 1, of
2026-12-14T00:44:10.460Z, exact: "1. A C10 miss smaller than the run's own measured noise
is INCONCLUSIVE, not FAIL, and may be measured again on the same release. A pass still
needs a run under the limit."). The owner's words give no formula; the formula below was
the operator's proposal, approved by the owner's yes of 2026-12-14T04:28:36.556Z
(`NOISE_RULE_APPROVED_ON`; exact: "Yes to A and B as written in your message and in
WORDING.md, with your readings and your five choices as they are. B7: agreed, not in this
release."; M4 spec §9 item 30). Only the TTFT and TPOT terms of rules (a), (b), (c) and
c2: for each, d_i is the term's left figure minus its right figure in repetition i (the
rule's fixed additions left out; (a)'s TTFT reads D'_i, (b) both figures of shared window
i, the direct one without the client's own handshakes, as (b) reads it, and with B
incomplete B_i are the figures of the B the miss stands
on); the noise is the sample
standard deviation (n - 1) of d_1 to d_3 over the square root of 3, from the unrounded
per-repetition figures; a missing repetition figure gives no noise figure (the miss is a
miss). A term's miss (its combined left figure, as recorded, minus its bound) is
inconclusive only when it is smaller than the noise and smaller than the term's own fixed
allowance (`noise_cap`); equal is not smaller. Never an error limit, (r), tok/s or a
product event. A term whose rule has any flagged input is never inconclusive: the stricter
reading, the operator's, of the approved "never ... anything NOT RUN or invalid"
(`noise_state`; for (b) and c2 an invalid input or one that only makes them easier, for (a)
and (c) an invalid input of the path, B's test-client causes or B's other reasons but those
that only say B is incomplete, and for every rule an attempt-level invalid reason); such a
miss stays what it was before the noise rule.

An attempt is 3 repetitions on each of three arms, on the same pod, interleaved so that
each repetition's arms send the same requests at the same times (`m4_items_load.C10_ORDER`):

- the gateway path: the Lab's requests through `http://gateway:8080/v1` (as before);
- the direct path: the same requests straight to the pod from the poolmgr container, with
  the manager's client certificate (`m4_c10_direct`);
- the bare arm B: the same requests from a loopback client on the pod itself
  (`m4_c10_bare`), plain HTTP to the engine; never in the rehearsal (mock pods have no SSH).

Gates, with G, D and B the attempt's combined figures (bench `log_mean_ci`, geometric mean
over the 3 repetitions) on the gateway path, the direct path and the bare arm:

- (c) on the gateway path: G TTFT p95 <= B TTFT p95 + `BARE_TTFT_ALLOWANCE_MS` + R_c +
  10 ms (§9 Q3's own 10 ms, unchanged); G TPOT p95 <= B TPOT p95 +
  `BARE_TPOT_ALLOWANCE_MS`; G tok/s >= `BARE_TOK_S_FRACTION` x B tok/s; errors <= 1%. R_c,
  the RTT term (unchanged), is never a value placed inside a histogram bucket above the
  samples (§9 Q11, audit 2.7): the smaller of the histogram's interpolated p95 and either
  the exact p95 of the gateway log's raw `upstream_min_rtt_us` (when the log holds every
  sample the histogram counted) or the lower edge of the bucket that holds the p95
  (`m4_items_load.run_attempt`).
- (a) the direct path: D' TTFT p95 <= B TTFT p95 + `BARE_TTFT_ALLOWANCE_MS` + R_raw (R_raw,
  unchanged: the exact p95 of the direct connections' kernel min RTT, the smaller of the
  per-request and the per-connection figure); D TPOT p95 <= B TPOT p95 +
  `BARE_TPOT_ALLOWANCE_MS`; D tok/s >= `BARE_TOK_S_FRACTION` x B tok/s; errors <= 1%. D'
  is D without the direct test client's own handshake round trips (the owner's answer of
  2026-12-12T23:41:01Z; `direct_a_ttft`, `a_ttft_figure`): in each direct repetition a
  request that had to open its own connection (every connection the client opened
  before was carrying another request, or idle `A_IDLE_EXPIRY_MS` or more, and no earlier
  request that failed before its headers, its connection not named, ended less than
  `A_IDLE_EXPIRY_MS` before the send, or never) counts its
  TTFT less min(`HANDSHAKE_ROUND_TRIPS` x its connection's min_rtt, its time before the
  wire); D' is never above D. (r), the error limits and (a)'s TPOT and tok/s read D as
  measured; (b) and c2 leave the same handshakes out of direct figures of their own.
- The Lab row is no pass limit in (a) or (c): each arm's reading against it is recorded as
  information (`m4_items_load.bare_beside_rules`); it stays the source of the request set,
  its rate and its window.
- (b) the gateway's budget: G_S TTFT p95 <= D_S' TTFT p95 + 10 ms, from the 3 shared windows
  only (`judge_shared`): in each window the p95 of the one client's TTFT over each path's
  measured requests of both passes, combined as G and D are; on the direct path without
  the test client's own handshakes, as (a) has it (`direct_b_ttft`; the owner's decision
  by name of 2026-12-25, `B_C2_HANDSHAKES_DECIDED_ON`, M4 spec §9 item 43). G_S keeps
  every connection a gateway request waited for. No gateway timer
  enters it. On each path, measured requests that did not end ok, those cancelled at the
  drain's end included, <= 1% over the 3 windows. Fewer than 3 windows with figures: "not
  run" (a path over the 1% misses without a TTFT figure when every window ran, sent what
  it was given and counted its requests on both paths). The separate windows' G - D (this
  rule until 2026-12-24) is recorded and named in C10's result line when it is over 10 ms,
  never judged (`separate_form`).
- (c2) next to (b), never instead of it (the user's decision D3, 2026-12-09): per request,
  the time outside the pod round trip (client TTFT minus the pod round trip's first byte:
  on the gateway path the gateway log's `upstream_first_byte_ms` joined by the request
  id, on the direct path the direct client's own first byte, and there less the client's
  own handshakes, as in (b): they sit in its time before the wire), its exact p95 per
  repetition, combined as (b) combines TTFT p95s: G2 <= D2 + 10 ms (`out_of_pod`,
  `c2_figures`), on the separate windows. Its inputs' validity is the separate pair's
  (`pair_checks`), which was (b)'s too until 2026-12-24. A measured request without its value
  (not joined, a field missing) makes c2 "not run": never a pass, never re-run.
- (r) connection reuse, per pair (G's and D's repetition n): the new gateway-to-pod
  connections in the gateway repetition's window exceed the direct repetition's by at
  most `reuse_slack`.

A shared window's validity (V1 to V12 of the design of item 37; `shared_checks`): its
own list, none of which can make a pass. A window that did not send what it was given,
or that has no count of a path's measured requests, makes (b) "not run"; one input that
only makes (b) easier keeps a miss a miss and makes a would-be pass invalid; an unknown
input makes (b) invalid, but a path over the 1% stays a miss unless the client or the
gateway container's CPU record is the unknown one (V5, V11: what an error count depends
on, as in (a) and (c)). A shared client that failed, printed no figure or started late
fails C10 before this module (`m4_items_load.shared_rep`).

B's validity, in the package's three classes (approved 2026-12-13, §9 item 28; `bare_validity`):
(1) B's test client fell behind or failed (saturated; no send-lag sample or send lag p99
over the limit; its CPU at its limit; its loop lag over the paired direct repetition's;
its program not started or not finished, its SSH session lost, its output cut, a figure
missing; and, this build's addition, its start off the planned start that its vLLM TTFT
window is anchored to, `BARE_START_ALIGN_MAX_S`), and a B preflight failed for such a
cause (on the attempt that follows it only, as the package's item 28 has it): an invalid
input, so the attempt is invalid unless a miss stands; (2) B slower or different for another reason
(the engine cgroup's `cpu.stat` `nr_throttled`, as the pod sampler reads it, rose in its
window; its cached share below the paired direct one's; vLLM's TTFT mean in its window
above the paired direct window's; its longest all-stream chunk gap above the paired direct
repetition's; its measured request ids not exactly the paired direct repetition's, or for
any of them its scheduled time, prompt tokens or completion tokens not the paired direct
row's; a measured request not ok or short of its tokens; the compile guard or the sampler
not covering its window, this build's reading of "covering" being `_coverage`'s), and a B
preflight failed for another cause (a non-200, no first token, `cache_salt` refused, no
cached prompt tokens): (a) and (c) not measured unless a miss of them stands; (3) a stall
or compile sign in B's window (counted when stamped up to its end + `BARE_SIGN_LATENCY_S`,
the guard's own detection latency): a product event, a miss, read in every B window
whether or not that repetition printed a result (with no start time from B, over the
driver's planned window, `BARE_WINDOW_READ_AFTER_S`'s block) and judged before any
invalid-input reason.
B's window for (2) and (3) runs from the end of its warm-up to the end of its drain (its
measured requests keep streaming into the drain); vLLM's TTFT mean, B's CPU, loop lag and
send lag stay on its measured window. B's preflight is judged with this validity at the
attempt's end (its test-client causes on the attempt that follows it, its other causes on
every attempt); the attempt still runs G, D
and B (`m4_items_load.bare_preflight`, `bare_inputs`). A miss of (a) or (c) stands when it
misses on B's figures as read and, with B incomplete (a repetition without a result, a
measured request failed or missing), still misses with each failed or missing B request
counted the way that most favours the platform: as never answered, its TTFT and TPOT with
no upper bound and no tokens for tok/s (`bare_rep_bound`, `_bare_check`). A short B
request (ok, fewer tokens than it asked for) is not counted as never answered: its
measured times and its tokens count, and it stays a class (2) reason on its own. This
replaces the Lab terms of (a) and (c) for every C10 the driver judges, on any release: a
paid session without a bare arm has (a) and (c) NOT RUN.

Verdict (`verdict`, §9 Q11: "A miss is a fail", the user, 2026-12-05; with the noise rule
above, approved by the owner's yes of 2026-12-14T04:28:36.556Z). Each rule is judged on its own
inputs:

1. Product events are misses whatever else was measured (`product`): the gateway at its
   CPU limit ("gateway CPU-bound"), the gateway restarted or reloaded its client
   certificate in a gateway or shared window, the gateway did not answer its metrics
   page, the ready pod changed or was missing (on any arm), a shared window did not run,
   gateway 5xx answers over 1% (of the gateway windows, and again of the shared ones), a
   stall or compile sign in a bare window.
2. A rule whose inputs are valid and that missed is a miss, whatever is invalid elsewhere,
   unless every one of its misses is an inconclusive term miss and none of its inputs is
   flagged (the noise rule above); no bare-arm reason turns a miss into anything else.
2b. Otherwise, a rule whose every miss is an inconclusive term miss on valid inputs, none
   of them flagged, makes the attempt "inconclusive" (C10 INCONCLUSIVE: never a pass,
   never a FAIL, never re-run in the session), whatever is invalid or not run elsewhere.
3. Otherwise, any invalid input of any rule makes the attempt invalid (the only kind that
   is re-run, once): the test client fell behind (client_saturated_count, send lag), the
   `acceptance` container at its CPU limit, a missing measurement (a docker-stats sample,
   send-lag samples, the generator's CPU slices, a figure the direct script must print);
   the like-for-like rules of the direct path (its generator, loop lag, cache share,
   connections), which only judge (a), (c2) and (r); a shared window's own, which judge
   (b); B's test-client faults.
4. Else, (b) without its 3 shared windows' figures, c2 without its per-request data, or
   (a) and (c) not measured for a bare-arm reason (no bare arm at all in a paid session,
   B's class (2), a B preflight failed for a cause other than the test client), makes the
   attempt "not run" (C10 NOT RUN, never a pass, never re-run). The rehearsal has no bare
   arm (mock pods have no SSH); that is not a bare-arm reason: its (a) and (c) check
   their errors only and are labelled "not measured: no bare arm (errors within 1%)",
   never "pass".
5. Else pass.

A (b), c2 or (r) miss stands when its only invalid inputs make it easier to pass (a slow
direct generator, a gateway with more cache hits, a direct path with more new
connections): the miss is then more certain, not less. So a pass needs every rule passed
on valid inputs and no product event: everything the old rule needed on the same data,
but for the Lab-row terms of (a) and (c), which the owner replaced by the bare arm, the
windows (b) reads, which the owner's decision of 2026-12-24 made the shared ones, and
(a)'s new-connection term (D' in place of D in (a)'s TTFT), which the owner asked for at
2026-12-12T23:41:01Z, and the TTFT allowance of (a) and (c), which the owner's decision A
moved from 10 ms to 20 ms on 2026-12-14. An inconclusive attempt is never a pass either:
"A pass still needs a run under the limit." (the owner, 2026-12-14T00:44:10.460Z).

Nothing here infers a cause. `observations` states measured differences only.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, TypeGuard

from loom_bench.metrics.summary import Distribution, RunSummary
from loom_bench.stats import log_mean_ci, percentile

GATEWAY_BUDGET_MS = 10.0  # §9 Q3's "+10 ms": the gateway's overhead budget, (b) and (c)
MAX_ERROR_RATE = 0.01
# §5's invalid-run rule: a test client whose send lag p99 is over this fell behind (read
# by `m4_items_load.SEND_LAG_P99_MS`; here so that the bare arm's copy below is this one).
SEND_LAG_P99_MS = 50.0
# (r): a gateway window may open this many more new upstream connections than the paired
# direct window: max(5, 2% of the requests). A pool that reuses its connections opens new
# ones only when concurrency rises above its size or an idle one expires, the same on
# both paths; one new connection per request (M4's 8B session: 3,433 for 3,438 streams)
# is 50x over it.
REUSE_SLACK_MIN = 5
REUSE_SLACK_FRACTION = 0.02
# The direct path's own sanity: at most this share of its requests on a new connection
# (the defect's signature is 1.0; a correct pool at the 70B's peaks is about 0.1).
DIRECT_NEW_CONN_MAX = 0.25
# Prefix-cache hits (share of prompt tokens served from cache): either path above 2%, or
# the gateway's above the direct path's by more than 1 point, makes the two paths not
# like-for-like: for (b) in a shared window (V7), for c2 in the separate pair.
# M4's 8B session measured 0-0.5%.
CACHE_FRACTION_MAX = 0.02
CACHE_FRACTION_GAP = 0.01
# The separate direct generator's event-loop lag (p99) above the gateway path's client's by
# more than this: a late loop stamps the first token late, which would make D slower and c2
# easier (and (b) until 2026-12-24). (b)'s own check (V10) has this number too
# (`SHARED_LOOP_LAG_ASYM_MS`), for the shared client's lag over that direct generator's.
LOOP_LAG_ASYM_MS = 1.0
# The direct generator's own CPU (one process): 3 slices of 5 s in a row at >= 95% of a
# core, as §5's container rule.
GEN_CPU_AT_LIMIT_PCT = 95.0
GEN_CPU_RUN = 3

# ---- rule (b)'s shared windows (`judge_shared`; the client, `m4_c10_direct` mode
# `c10-shared`; the driver, `m4_items_load.shared_rep`)
# The time of the owner's decision by name that (b) reads them (M4 spec §9 item 37).
RULE_B_DECIDED_ON = "2026-12-24T03:55:34.677Z"
# How many (b) needs, one after each of C10's 3 repetitions. Who needs it: (b)'s combined
# figure and its noise figure. Copied from the noise rule's `NOISE_REPETITIONS`, 3 (a test
# pins the two equal). The rehearsal runs one.
SHARED_WINDOWS = 3
REHEARSAL_SHARED_WINDOWS = 1
# V2: the two loops' starts at most this far apart. Who needs it: (b), whose passes must
# see the same arrivals on both paths (the 8B's come about every 452 ms, the 70B's about
# every 500 ms). Copied from the send-lag limit, with its reason.
SHARED_T0_GAP_MAX_MS = SEND_LAG_P99_MS
# V9: no gateway load for at least this long before the window. Who needs it: (b), whose
# two connection pools must both start cold. Copied from the gateway's own idle expiry,
# `loom_gateway.routing.UPSTREAM_KEEPALIVE_S` (a test pins the two equal); the driver waits
# 5 s more (`m4_items_load.GATEWAY_IDLE_S`), so this should not fire.
SHARED_GATEWAY_IDLE_MIN_S = 60.0
# V10: the shared client's loop lag p99 over the same repetition's direct window's. Who
# needs it: (b), because a gateway that starves the box slows both paths and so hides
# itself. Copied from the pair's loop-lag check.
SHARED_LOOP_LAG_ASYM_MS = LOOP_LAG_ASYM_MS
# A window's parts, as the driver counts the requests planned and sent (V1).
SHARED_PARTS = ("warmup", "pass1", "pass2")

# C10's same-pod bare arm B (`m4_c10_bare`; the owner's decision of 2026-12-12T18:42Z that
# rules (a) and (c) are judged against it plus an allowance). Every allowance and validity
# number of the arm lives here and nowhere else.
# APPROVED by the owner on 2026-12-13T03:39:01Z with the package of 2026-12-12 (M4 spec §9
# item 28; d9e080408e6815126b7aeeb01581c354ca6775555466dfc115b22826f9be26bf is the sha256
# of the approved text, the operator's kit file
# `m4ops/m4-2bf3a65/evidence/decisions/bare-arm-rule/PACKAGE-FULL-TEXTS.md` on the
# operator's PC, not of the repository's copy docs/m4-c10-bare-arm-package.md, which fills
# that text's date and answer placeholders): fixed before any bare-arm data,
# never moved after a run (the trial pod's run included), except by the owner's own
# decision by name: the TTFT allowance below moved from 10 ms to 20 ms by the owner's
# decision A of 2026-12-14T00:44:10.460Z (`TTFT_ALLOWANCE_DECIDED_ON`). Every other number
# of this block is the package's, as approved.
# The package also has it that after the trial pod this block, `bare_validity` and
# `m4_c10_bare` change only to fix a plumbing fault the trial found, each named in the
# record with its evidence, never because of the trial's TTFT, TPOT or tok/s figures.
# The yes's time, recorded with the allowances in each attempt (`gates.bare.allowances`).
APPROVED_ON = "2026-12-13T03:39:01Z"
#
# The free CI agreement test (services/devstack/tests/test_devstack_m4_c10_bare_agree.py):
# the bench's client as the direct path runs it (`m4_c10_direct`) and `m4_c10_bare`, fed
# the same scripted stream, report TTFT p95 within this many ms (the note's proposal,
# direct-path appendix.md:86; not measured), on a virtual clock: every stamp is exactly
# the scripted time, so only the clients' code can differ. Not on real sockets: a
# real-socket form (d136d2c: both clients against the stub engine on loopback, the median
# of 15 rounds' TTFT p95 gaps within this bound) failed 5 of the 20 runs of CI's flake
# check (run 49045144205; medians -0.545 to -1.251 ms, B's TTFT p95 lower than the bench
# client's, MEASURED), and a wall-clock bound of 0.5 ms cannot be held under that load
# (no timing-flaky test; the bound is never widened to make a test pass), so it was
# removed (the operator's decision D3 of 2026-12-12). How far the two clients differ on
# real sockets is not gated: on CI's loaded loopback B read lower by 0.5-1.3 ms at the
# median in 5 of 20 runs (a B that reads lower makes (a) and (c) stricter by as much, a
# B that reads higher would make them looser); on a pod, NOT KNOWN.
BARE_CLIENT_AGREE_MS = 0.5
#
# The allowances of rules (a) and (c) against B (the package's §2, A1-A3), read by
# `judge_attempt` (approved 2026-12-13, §9 item 28; A1 changed by the owner on 2026-12-14).
# A1, TTFT, in (a) and in (c): 20 ms, the owner's decision A, by name, at
# 2026-12-14T00:44:10.460Z, exact: "Decision A (mine, by name): the pod-hop TTFT allowance
# in C10 rules (a) and (c) changes from 10 ms. Reason: 10 was copied from the gateway
# budget and never derived for a pod hop; today's run measured the hop at about 10.1 ms,
# on the line and inside noise. New value: 15 ms if the pod-hop figure (direct D' minus
# bare minus the RTT term) is at most 12 ms in each of today's three repetitions,
# otherwise 20 ms. Today's FAIL stays recorded as a FAIL under the old number. One more 8B
# runs on the new release."
# Who needs the number: the owner, and every C10 judged from this release on. Where it
# comes from: the owner's test on the counting 8B of 2026-12-13/14 on release f6ed82b. Its
# pod-hop figure per repetition, D'_i - B_i - R (R the run's one RTT term of rule (a),
# 32.124 ms; D' 451.341, 460.489, 456.272 ms and B 421.266, 407.661, 412.474 ms, the
# report's per-repetition figures, MEASURED), is -2.049, 20.704 and 11.674 ms (COMPUTED);
# the second is over 12 ms, so the value is 20 ms. It is no longer copied from the gateway
# budget: GATEWAY_BUDGET_MS stays 10.0 and stays (c)'s own extra term on top of this one,
# and both rules keep their RTT terms. One constant for (a) and (c), the 8B and the 70B
# (the operator's reading of "the pod-hop TTFT allowance in C10 rules (a) and (c)"). The
# f6ed82b run is never re-judged by this code: its FAIL stands under 10 ms, and nothing
# here reads a stored report.
BARE_TTFT_ALLOWANCE_MS = 20.0
# The time of the owner's decision A, recorded beside the allowances in each attempt
# (`gates.bare.allowances.ttft_decided_on`); APPROVED_ON stays the package's own yes, for
# its other numbers.
TTFT_ALLOWANCE_DECIDED_ON = "2026-12-14T00:44:10.460Z"
# A2, TPOT on both paths: the operator's choice of about 4 x 0.237 ms (0.237 ms: the
# same-pod noise between two arms in a 3-repetition difference, computed from 2026-12-10's
# and 2026-12-12's per-repetition G - D); the factor chosen so that a 0.3 ms shift fails
# under 0.2%.
BARE_TPOT_ALLOWANCE_MS = 1.0
# A3, tok/s on both paths: at least this share of B's; copied from the 1% error limit.
BARE_TOK_S_FRACTION = 0.99
#
# B's validity numbers (the package's §2; `bare_validity`). Copied from the direct path's
# checks (`m4_items_load.bare_rep` applies the send-lag one, through `judge_outcome`'s
# `send_lag_max_ms`):
BARE_SEND_LAG_P99_MS = SEND_LAG_P99_MS
# The start lead (the package's "the 20 s start lead"): B's client is sent its planned
# start this long after the driver starts its SSH session (`m4_items_load.bare_rep`), copied
# from the direct path's `m4_items_load.DIRECT_START_LEAD_S` (a test pins the two equal).
BARE_START_LEAD_S = 20.0
# This build's reading (review of 2026-12-12), taken into §9 item 28 and approved with the
# package on 2026-12-13: B's vLLM TTFT mean comes from engine-page reads on the box's clock at the
# planned start + warm-up and + duration, while B's client starts on the pod's clock. B's
# start may be at most this far from that planned start, its lateness on the pod's clock
# plus half the width of the measured pod-box clock offset's bounds; past it, or with the
# offset not measured, a test-client fault (class (1)). The value is copied from the gateway
# client's `m4_items_load.GATEWAY_START_LATE_MAX_S` (a test pins the two equal), for the same
# reason (the window's observer anchored to the planned start), but the consequence is not
# the gateway's: a late gateway client fails C10 (`m4_items_load` raises), while a late or
# unaligned B is class (1), the attempt invalid with its one re-run unless a miss stands.
BARE_START_ALIGN_MAX_S = 0.5
BARE_CPU_AT_LIMIT_PCT = GEN_CPU_AT_LIMIT_PCT  # for BARE_CPU_RUN slices of 5 s in a row
BARE_CPU_RUN = GEN_CPU_RUN
BARE_LOOP_LAG_ASYM_MS = LOOP_LAG_ASYM_MS  # B's loop lag p99 over the paired direct one's
BARE_CACHE_FRACTION_GAP = CACHE_FRACTION_GAP  # B's cached share under the paired direct one's
# New: no tolerance: any rise of the engine cgroup's `cpu.stat` `nr_throttled` (as the pod
# sampler reads it, `m4_pod_checks.engine_throttling`) in B's window (any throttling in
# B's window could slow B).
BARE_NR_THROTTLED_RISE_MAX = 0
# New: vLLM's own TTFT mean in B's window at most this far above the paired direct
# window's (the largest stored same-pod gap between two arms' vLLM TTFT means in a
# repetition without a gateway pause or stall, 178.418 - 174.824 = 3.594 ms, computed
# from 2026-12-09's repetition 2, plus a margin the operator chose). The mean alone lets
# B's p95 rise by up to about 40 ms per repetition (the package's estimate under an
# inferred pause model): the chunk-gap check below exists for that.
BARE_VLLM_TTFT_MEAN_GAP_MS = 5.0
# New: B's longest all-stream chunk gap (`m4_c10_bare.longest_chunk_gap_ms`: the longest
# time in the window when no measured stream got a chunk while at least one had its first
# token and was not done) at most this far above the paired direct repetition's. 50 ms is
# copied from the send-lag p99 limit, another check (its own name here, so moving one
# never moves the other); how long the gap is normally is not known.
BARE_CHUNK_GAP_MS = 50.0
# "The compile guard or the sampler not covering B's window" (class (2)), which the
# package's first text named without a number. This build's reading, taken into §9 item 28
# and approved with the package on 2026-12-13: the pod sampler covers the window when its
# `s` lines in it are at least this share of the window's seconds (copied from the probe's
# `m4_probe.SAMPLER_ON_MIN_LINES_FRACTION`: one line a second, `pod_sampler.EVERY_S`; 0.9
# is the probe's own choice, not measured) ...
#
# The same share is asked of the lines on which the stall sign could be read
# (`m4_pod_checks.stall_reading_counts`'s `stall_readable_lines`; audit finding F30,
# 2026-12-24). Who needs it: the judge of B's validity, for rules (a) and (c). Why: the
# sampler goes on writing its line a second when its GPU reader has ended or the engine's
# metrics do not answer. The stall sign needs a GPU utilisation and the engine's metrics
# on a line, and those metrics on the line before it, so it can never come from such
# lines: their "0 stall signs" is "not seen", not "none". Where from: no number of its
# own but this constant, copied from the line-count check, because the readings come once
# a line: a window needs as many lines that can show a stall as it needs lines at all. The
# 16 bare windows on file (four paid sessions and two trial pods, 2026-12-13 to
# 2026-12-23) had 0.9958 to 1.0 such lines a second (counted from their records files).
# Known gap: this is a count only. `BARE_SAMPLER_MAX_GAP_S` below limits a hole of missing
# lines, not a run of lines on which no stall can be seen: such a run of up to about a
# tenth of the window (about 27 s in the 8B's 270 s) still reads as covered, and a stall
# inside it raises no sign.
BARE_SAMPLER_MIN_LINES_FRACTION = 0.9
# ... and no gap between its `s` lines, the window's edges included
# (`m4_pod_checks.bare_window_summary`'s `max_gap_s`), is longer than this: the stall sign
# is read from each line, so a hole in the lines would hide a stall (review of 2026-12-12;
# the line count alone let one hole of about 21 s pass in an 8B window). Twice the
# sampler's line period (`pod_sampler.EVERY_S`, 1 s): one missed line passes, two in a row
# do not. The largest gap the review measured under load: 1.0 s in probe-1's sampler lines
# (release 2bf3a65) and 1.002-1.005 s in every C10 window of the 2026-12-12 session
# (e231259). Also this build's reading, taken into §9 item 28 and approved with it ...
BARE_SAMPLER_MAX_GAP_S = 2.0
# ... and the compile guard covers it when it started before the window, did not stop in
# it, and wrote at least one `summary` line per this many seconds of it (copied from
# `pod_compile_guard.SUMMARY_EVERY_S`, 60 s, that file's own choice) ...
BARE_GUARD_SUMMARY_EVERY_S = 60.0
# ... and no gap between its `summary` lines, the window's edges included
# (`m4_pod_checks.bare_window_summary`'s guard `max_gap_s`), is longer than this. In the
# package, approved 2026-12-13 (review of 2026-12-12, round 3: the count alone let a guard
# that hung after its first summaries pass, and its own sign lines in the hole go unseen).
# Twice the guard's own 60 s period, the same factor as the sampler's 2.0 s (twice its 1 s
# period; the operator's factor, not measured with B on the pod). The guard's period
# measured at most 61.02 s in every stored guard file (review of 2026-12-12). The two-
# readings rule (P2): "covers" read as count and no long hole, the stricter.
BARE_GUARD_MAX_GAP_S = 2 * BARE_GUARD_SUMMARY_EVERY_S
# Where B's window ends for its class (2) and (3) checks (the stall and compile signs, the
# guard's and the sampler's cover, the engine cgroup's throttling bracket, B's chunk gap):
# not at the end of its measured window but at the end of its drain, t0 + duration +
# the drain timeout (8B 60 s, 70B 90 s; `m4_items_load.LAB_WINDOW`), since B's measured
# requests keep streaming into the drain and are aborted at its end. In the
# package, approved 2026-12-13 (review of 2026-12-12, round 3: about 21% of the 8B's measured
# requests end after the measured window, and a 3 s pause there raised B's TPOT p95 from
# 43.000 to 45.933 ms with no check firing; the reviewer's figures, computed on a model).
# No number: the plan's own window and drain. vLLM's TTFT mean, B's CPU slices, loop lag
# and send lag stay on the measured window, like the paired direct figures they are
# compared with; B's chunk gap over its window and drain is compared with the paired
# direct repetition's over its measured window (the stricter of the two readings: a
# longer D window could only raise D's figure and so loosen the check).
#
# B's stall and compile signs count when stamped up to that end + BARE_SIGN_LATENCY_S
# (the operator's decision D2 of 2026-12-12, after the review of round 3): the compile
# guard stamps a `sign` line with the time it writes it, not the compile's, and finds a
# written compile file only on its file walk (every `pod_compile_guard.WALK_EVERY_S`) and
# a compiler process or a monitor line on its look (every `LOOK_EVERY_S`), so a compile in
# the window's last seconds is stamped after its end (the sampler's new-file list comes on
# the same 5 s walk, its compiler processes on its 1 s line). Not a choice: the guard's two
# periods, copied (the judge cannot import the pod's script; a test pins them to
# `loom_poolmgr.scripts.pod_compile_guard`'s), added. Cover and throttling stay on the
# window itself. A sign stamped in that span counts as B's: stricter, and the span holds
# no B load. In the package, approved 2026-12-13.
BARE_GUARD_WALK_EVERY_S = 5.0  # pod_compile_guard.WALK_EVERY_S
BARE_GUARD_LOOK_EVERY_S = 1.0  # pod_compile_guard.LOOK_EVERY_S
BARE_SIGN_LATENCY_S = BARE_GUARD_WALK_EVERY_S + BARE_GUARD_LOOK_EVERY_S
# The window read waits until the pod's clock is this far past the end of the signs' span
# (the window's end + BARE_SIGN_LATENCY_S; `m4_items_load.bare_read_at`), so a sign
# stamped up to that end and the sampler's first line at or after the window's end (the
# throttling bracket's end, the cover's last edge) can exist: the sampler's own gap bound
# above, copied (one missed line still found), so neither is a race.
BARE_WINDOW_READ_AFTER_S = BARE_SAMPLER_MAX_GAP_S
# Not a choice: B's and the direct path's per-request rows hold times rounded to 0.001 ms
# (`m4_c10_direct.request_rows`, `m4_c10_bare.request_rows`); B's figures recomputed from
# the rows for the bounding rule add this, in the platform's favour.
BARE_ROW_ROUNDING_MS = 0.001
# B's TTFT timed from the wire (the owner's decision by name, 2026-12-20, question 5 of the
# return-to-70B questions; option chosen "Yes, time B from the wire (Recommended)"; the
# question as asked: "In C10, should the in-pod reference client (the bare arm B) be timed
# from the moment its request is on the wire, instead of from when the client decides to
# send? This makes rules (a) and (c) a little stricter."). B's TTFT is each measured
# request's first token less the moment its request went on the wire (`wire_ms`: after the
# bare client's body encoding and its loopback connect, right before the write), not its
# send stamp (`sent_ms`); D', G, D and every other arm stay as they were. At least as
# strict: wire >= send on every row, so B can only drop, and the noise rule reads the same
# B_i (`wire_timed`). The figure is made from the rows, whose times are rounded to 0.001 ms:
# each value is taken less `BARE_ROW_ROUNDING_MS` (each of its two times may be off by half
# a unit), so B is never above the exact wire-timed figure (the strict side: the operator's
# reading, with the owner's yes of 2026-12-21, "Yes, all three", docs/phase1-m4-spec.md §9
# item 33; it can move a bound by at most 0.001 ms). A measured request in B's TTFT
# population (ok, with a first token) without a finite wire time not before its send, or
# rows that do not hold exactly the summary's population, leave that repetition's B timed
# from the send with a test-client fault (`BARE_NO_WIRE`, class (1)): never a pass (a pass
# on it is invalid), and a miss against the send-timed B, which is the larger, is a miss
# against the wire-timed one too.
BARE_TTFT_FROM = "wire"
BARE_TTFT_FROM_DECIDED_ON = "2026-12-20"
BARE_NO_WIRE = "B's TTFT could not be timed from the wire"
# Rule (a)'s direct TTFT figure without the direct test client's own new-connection cost
# (`direct_a_ttft`; the owner's answer of 2026-12-12T23:41:01Z, "1. Take the test client's
# own new-connection cost out of rule (a). Design it and put it on the same page, so there
# is still one yes."; the design newconn-final; in the package, approved 2026-12-13).
# Not a choice: TCP's handshake (RFC 9293) and TLS 1.3's full handshake (RFC 8446 §2) cost
# one round trip each before the request can go; the direct client and the pod proxy
# allow TLS 1.3 only. So a request that had to open its own connection counts its TTFT
# less this many of its connection's min_rtt (never more than its time before the wire).
HANDSHAKE_ROUND_TRIPS = 2
# Copied from `m4_c10_direct.KEEPALIVE_S` (a test pins the two equal): an earlier
# connection idle this long at a request's send was let expire by the client itself, so
# opening a new one is still the client's own cost; one idle for less (closed by the
# other end, or not yet back in the pool) makes the request keep its whole TTFT.
A_IDLE_EXPIRY_MS = 60_000.0
# Rule (a)'s TTFT label in its miss text when it reads D' (`judge_attempt`): "direct TTFT
# p95" names D as measured, the figure the estimates show.
A_TTFT_LABEL = "D' TTFT p95 (the client's own handshake round trips out)"
# Rule (b) and c2 leave the same handshakes out of their direct figures (`direct_b_ttft`,
# `out_of_pod`), by the same mechanism and constants, and no number of their own: the
# owner's decision by name of this date (M4 spec §9 item 43, whose words are quoted there;
# its time of day was not recorded). Their gateway figures keep every connection a request
# waited for.
B_C2_HANDSHAKES_DECIDED_ON = "2026-12-25"
# With B printing no start time (no result, or a result without `t0_unix`), B's real
# start is not known, so the window read for B's signs (and its other class (2) and (3)
# checks) is the package's span (its item 28, "Signs in every B repetition"; approved
# 2026-12-13, P3 (i)): from the driver's own planned start (on the pod's clock: the
# box's plus the measured offset's middle, or the box's when the offset was not measured;
# warm-up included) to the later of the planned drain's end and the end of the driver's
# call (`m4_items_load.bare_check_window`). No number. That span holds all of B's load: B
# waits for its planned start and its client stops when the call ends (its stdin
# closes); the driver waits for the read before it starts anything else. Review of
# 2026-12-12 (code-fix-r2): d44e523's wider union (10 s before the planned start + the
# warm-up, 120 s after the planned start + the duration, both copied from the window
# read's margins) is gone: it differed from the package's text, and its extra span held
# no load (the driver only waits for the read there). The pod's clock against the box's
# not measured: that window may be off by the unmeasured offset, which nothing bounds
# (not known); the attempt then has B's class (1) reason for the unmeasured offset as
# well, and a sign still read in the window is a product event. On this branch too, signs
# count up to the span's end + BARE_SIGN_LATENCY_S (D2).
# The read's wait is bounded by the driver's own plan, never by B's printed start alone
# (review of 2026-12-12, code-fix-r1: a pod clock stepped forward would otherwise make the
# driver sleep that far): with B's t0, the read is made at the latest when the pod's clock
# is BARE_SIGN_LATENCY_S + BARE_WINDOW_READ_AFTER_S past the later of the planned drain's
# end + BARE_START_ALIGN_MAX_S (a later start is a class (1) alignment fault anyway) and
# the end of the driver's call. A window whose end lies beyond that is still read as it is (its
# missing end line: not covering, class (2)). No new number. The wait is made in slices
# of at most BARE_WINDOW_WAIT_SLICE_S, each through the session's checkpoint (a stop or
# the time box seen within a slice, as the C19 polls do; a size of this build's choosing,
# not a rule's number, below C10's longest other wait, `m4_items_load.LOG_REREAD_WAIT_S`,
# 5 s).
BARE_WINDOW_WAIT_SLICE_S = 1.0

# ---------------------------------------------------------------------------- the noise rule
# The owner's decision B, item 1, at 2026-12-14T00:44:10.460Z, exact: "1. A C10 miss smaller
# than the run's own measured noise is INCONCLUSIVE, not FAIL, and may be measured again on
# the same release. A pass still needs a run under the limit." The owner's words give no
# formula: everything below (the terms, the noise figure, the allowance cap, the verdict
# order) was the operator's proposal (the CLAUDE.md bullet "M4 C10 noise", items (1) to
# (7), shown to the owner on 2026-12-14), approved by the owner's yes of
# 2026-12-14T04:28:36.556Z, exact: "Yes to A and B as written in your message and in
# WORDING.md, with your readings and your five choices as they are. B7: agreed, not in this
# release." (M4 spec §9 item 30).
#
# The time of that yes, recorded with the noise figures in each attempt
# (`gates.noise.approved_on`). A test (`test_the_noise_rule_waits_for_the_owner_s_yes`)
# pins its form, a UTC time as the record of the owner's words gives it.
NOISE_RULE_APPROVED_ON = "2026-12-14T04:28:36.556Z"
# A C10 attempt's verdict, and a rule's state, when its only misses are inconclusive term
# misses (`term_inconclusive`): never a pass, never a FAIL, never re-run in the session.
INCONCLUSIVE = "inconclusive"
# The number of repetitions a term's noise needs (the proposal's "d_1 to d_3", "divided by
# the square root of 3"): C10's three repetitions (`m4_items_load.C10_ORDER` has three
# slots; a test pins the two equal). Fewer figures (a repetition missing, or the
# rehearsal's one pair) give no noise figure, so a miss stays a miss. Not a choice: the
# proposal's own number. For (b) they are the three shared windows' (`SHARED_WINDOWS`).
NOISE_REPETITIONS = 3
# The terms the rule covers, each with the fixed allowance that caps an inconclusive miss
# (the proposal's item (3): "smaller than the noise and also smaller than the term's own
# fixed allowance"; the cap is the operator's addition, stricter than the owner's words:
# without it, one wild repetition widens the noise and hides its own miss, as the 308.969 ms
# miss of rule (b) on 2026-12-10, noise 632.113 ms, COMPUTED, would have been hidden).
# Keys: (rule, gate key). Not new numbers: each is the rule's own allowance, read from its
# one place (`noise_cap`): (a) TTFT the pod-hop allowance; (c) TTFT the pod-hop allowance
# plus (c)'s own gateway budget; TPOT on (a) and (c) its allowance; (b) and c2 the gateway
# budget. tok/s, the error limits, (r) and product events are not terms: never inconclusive.
NOISE_TERMS = (
    ("a", "ttft_p95_ms"),
    ("a", "tpot_p95_ms"),
    ("c", "ttft_p95_ms"),
    ("c", "tpot_p95_ms"),
    ("b", "ttft_p95_ms"),
    ("c2", "out_of_pod_p95_ms"),
)


def noise_cap(rule: str, key: str) -> float:
    """The fixed allowance of a noise term (`NOISE_TERMS`), read from the constants each
    rule's bound uses, so moving an allowance moves its cap with it."""
    if (rule, key) == ("a", "ttft_p95_ms"):
        return BARE_TTFT_ALLOWANCE_MS
    if (rule, key) == ("c", "ttft_p95_ms"):
        return BARE_TTFT_ALLOWANCE_MS + GATEWAY_BUDGET_MS
    if key == "tpot_p95_ms" and rule in ("a", "c"):
        return BARE_TPOT_ALLOWANCE_MS
    if (rule, key) in (("b", "ttft_p95_ms"), ("c2", "out_of_pod_p95_ms")):
        return GATEWAY_BUDGET_MS
    raise ValueError(f"not a noise term: ({rule}, {key})")


def noise_ms(d: Sequence[float | None]) -> float | None:
    """A term's noise: the standard error of its per-repetition differences d_1 to d_3,
    their sample standard deviation (n - 1) divided by the square root of 3. None (no noise
    figure, so a miss stays a miss) when any figure is missing or not finite, or there are
    not exactly `NOISE_REPETITIONS` of them."""
    if len(d) != NOISE_REPETITIONS or not all(_fin(x) for x in d):
        return None
    vals = [float(x) for x in d if x is not None]
    mean = sum(vals) / len(vals)
    var = sum((x - mean) ** 2 for x in vals) / (len(vals) - 1)
    return math.sqrt(var) / math.sqrt(len(vals))


# "Smaller" in `term_inconclusive` is decided on the difference rounded to 9 decimals and
# strictly above 0. Why 9: the miss and the cap are figures at a 0.001 ms step, but the miss
# is computed in binary floats (515.478 - 505.478 = 9.999999999999943), so a 3-decimal miss
# equal to its cap, or to its noise, can come out a few 1e-14 ms smaller; 9 decimals is far
# below the figures' 0.001 ms step and far above double rounding error at these magnitudes
# (about 1e-13 ms at 500 ms). It is not a pass rule's number of its own: it makes the
# approved "equal is not smaller" true in binary arithmetic, and it can only turn a
# would-be inconclusive miss into a miss (the strict direction), never the other way. The
# noise itself stays unrounded, as approved.
_SMALLER_DECIMALS = 9


def term_inconclusive(miss: float | None, noise: float | None, cap: float) -> bool:
    """A term's miss (its combined left figure minus its bound; > 0 is a miss) is
    inconclusive only when it is smaller than the noise and smaller than the term's own
    fixed allowance `cap`; equal is not smaller (each difference rounded to
    `_SMALLER_DECIMALS` and strictly above 0), and no noise figure is never inconclusive."""
    if miss is None or noise is None or not miss > 0:
        return False
    return round(noise - miss, _SMALLER_DECIMALS) > 0 and round(cap - miss, _SMALLER_DECIMALS) > 0


def noise_state(
    state: str,
    missed: Sequence[str],
    inconclusive: Sequence[str],
    flagged: Sequence[str] = (),
) -> str:
    """A rule's state with the noise rule: a "miss" whose every miss text (`missed`) is an
    inconclusive term miss (`inconclusive`) is INCONCLUSIVE, but only when none of the
    rule's inputs carries a flagged reason (`flagged`: an invalid input of the rule, an
    input that only makes it easier, B's test-client causes or B's other reasons for (a)
    and (c), an attempt-level invalid reason; B incomplete alone is not one). Any other
    miss in it (another term on valid inputs, an error limit, tok/s, (r)), or any flagged
    input, keeps it a miss; every other state is unchanged (a miss on invalid inputs is
    "invalid", never inconclusive). The flagged-input condition is the stricter reading,
    the operator's, of the approved "never ... anything NOT RUN or invalid": a miss with
    such an input stays what it was before the noise rule."""
    if flagged:
        return state
    if state == "miss" and missed and all(m in inconclusive for m in missed):
        return INCONCLUSIVE
    return state


def noise_term(
    rule: str,
    key: str,
    d: Sequence[float | None],
    value: float | None,
    bound: float | None,
    *,
    missed: bool,
    why: str | None = None,
) -> dict[str, Any]:
    """One term's record for the report (`gates.noise.terms`): its per-repetition
    differences, its noise, its combined value and bound, the miss (value - bound: a
    positive figure is a miss, a negative one the margin), its cap, and whether the miss is
    under its noise and its cap (`under_noise_and_cap`; `missed`: the rule counted the miss;
    a term not gated, as (b) and c2 in the rehearsal, never is). `inconclusive` here is the
    term alone; `judge_attempt` sets it again from the rule's final state (`rule_state`):
    true only when the rule ended INCONCLUSIVE."""
    noise = noise_ms(d)
    miss = None if value is None or bound is None else float(value) - float(bound)
    cap = noise_cap(rule, key)
    under = bool(missed) and term_inconclusive(miss, noise, cap)
    rec: dict[str, Any] = {
        "d_ms": [None if x is None else float(x) for x in d],
        "noise_ms": noise,
        "value": value,
        "bound": bound,
        "miss_ms": miss,
        "cap_ms": cap,
        "under_noise_and_cap": under,
        "inconclusive": under,
    }
    if noise is None:
        rec["no_noise"] = why or (
            f"not {NOISE_REPETITIONS} per-repetition figures: no noise figure (a miss is a miss)"
        )
    return rec


# The form of the owner's yes for the noise rule: a UTC time as the record of the owner's
# words gives it (YYYY-MM-DDTHH:MM:SS, optional fraction, Z).
_UTC_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$")


def noise_rule_approved() -> bool:
    """Whether `NOISE_RULE_APPROVED_ON` holds the time of the owner's yes (a UTC time), not
    the "PENDING-OWNER-YES" placeholder. Read for the report's label only: the code judges
    the same way either way (it is merged only after the yes)."""
    return bool(_UTC_TIME.match(NOISE_RULE_APPROVED_ON))


def _per_rep_summaries(
    records: Sequence[Mapping[str, Any]], summaries: Sequence[RunSummary]
) -> dict[int, RunSummary]:
    """A path's summaries by repetition number: the driver appends a path's records and its
    summaries in the same order (`m4_items_load.run_attempt`), so they pair one to one when
    their counts agree; when they do not (a repetition without a summary), the pairing is
    not known and every repetition's figure is missing ({}), so no noise figure."""
    if len(records) != len(summaries):
        return {}
    return {int(r["rep"]): s for r, s in zip(records, summaries, strict=True)}


def _p95(s: RunSummary | None, key: str) -> float | None:
    if s is None:
        return None
    v = s.ttft_ms.p95 if key == "ttft_p95_ms" else s.tpot_ms.p95
    return float(v) if v is not None and _fin(v) else None


def _minus(x: float | None, y: float | None) -> float | None:
    return None if x is None or y is None else x - y


def noise_terms(
    *,
    reps: Sequence[Mapping[str, Any]],
    gws: Mapping[int, Mapping[str, Any]],
    directs: Mapping[int, Mapping[str, Any]],
    gw_summaries: Sequence[RunSummary],
    direct_summaries: Sequence[RunSummary],
    bare: BareArm | None,
    rep_bounds: Mapping[int, Mapping[str, Any]],
    b_fig: Mapping[str, Any],
    gates: Mapping[str, Any],
    plus: Mapping[tuple[str, str], float],
    a_reads_d_prime: bool,
    b_d: Sequence[float | None],
    bound_b: float | None,
    bound_c2: float | None,
    missed: Mapping[tuple[str, str], bool],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Every noise term's record (`noise_term`) from the attempt's own figures, with no new
    measurement: G_i and D_i from each repetition's summary (unrounded), D'_i from each
    direct repetition's `a_ttft` record when rule (a) read D' (`a_reads_d_prime`; else D_i,
    the figure (a) read), B_i from B's summaries as read or, when the miss stands on B with
    its lost requests counted (`b_fig` "bounded" and that bound the larger, so the smaller
    miss), from `bare_rep_bound`'s records (`rep_bounds`); (b)'s d_i are `b_d`, shared window
    i's G_S - D_S' (`judge_shared`, unrounded); c2's G2_i and D2_i from each
    repetition's out-of-pod record (the judge's own figures, made to 0.001 ms where they are
    made). A term's bound is the one its rule judged: for (a) and (c) B's combined figure +
    `plus`; for (b) and c2 the bound `judge_attempt` used. `missed`: the rule counted the
    term's miss."""
    g_by = _per_rep_summaries([r for r in reps if r["path"] == "gateway"], gw_summaries)
    d_by = _per_rep_summaries([r for r in reps if r["path"] == "direct"], direct_summaries)
    paths = sorted(set(gws) | set(directs))
    with_b = sorted(set(paths) | (set(bare.planned) if bare is not None else set()))
    out: dict[tuple[str, str], dict[str, Any]] = {}
    as_read = b_fig.get("as_read")
    read: Mapping[str, Any] = as_read if isinstance(as_read, Mapping) else b_fig
    for rule in ("a", "c"):
        for key in ("ttft_p95_ms", "tpot_p95_ms"):
            rule_gates = gates.get(rule)
            gate = rule_gates.get(key) if isinstance(rule_gates, Mapping) else None
            value = gate.get("value") if isinstance(gate, Mapping) else None
            b, br = _f(b_fig.get(key)), _f(read.get(key))
            bound = None
            source = None
            if bare is not None and b is not None and br is not None:
                bounded = b_fig.get("source") == "bounded" and b >= br
                bound = (b if bounded else br) + plus[(rule, key)]
                source = "bounded" if bounded else "as read"
            d: list[float | None] = []
            for n in with_b:
                if rule == "a":
                    left = _p95(d_by.get(n), key)
                    if key == "ttft_p95_ms" and a_reads_d_prime:
                        rec = (directs.get(n) or {}).get("a_ttft")
                        left = _f(rec.get("p95_ms")) if isinstance(rec, Mapping) else None
                else:
                    left = _p95(g_by.get(n), key)
                if source == "bounded":
                    right = _f((rep_bounds.get(n) or {}).get(key))
                else:
                    right = _p95(bare.summaries.get(n), key) if bare is not None else None
                d.append(_minus(left, right))
            why = None if bound is not None else "the term was not judged against B"
            rec_t = noise_term(rule, key, d, value, bound, missed=missed[(rule, key)], why=why)
            rec_t["b_figure"] = source
            out[(rule, key)] = rec_t
    gate_b = gates.get("b")
    out[("b", "ttft_p95_ms")] = noise_term(
        "b", "ttft_p95_ms", b_d,
        gate_b.get("value") if isinstance(gate_b, Mapping) else None, bound_b,
        missed=missed[("b", "ttft_p95_ms")],
        why=None if bound_b is not None else "(b) not run",
    )  # fmt: skip

    def oop(r: Mapping[str, Any] | None) -> float | None:
        o = (r or {}).get("out_of_pod")
        if not isinstance(o, Mapping) or o.get("not_measured"):
            return None
        return _f((o.get("ms") or {}).get("p95"))

    gate_c2 = gates.get("c2")
    d_c2 = [_minus(oop(gws.get(n)), oop(directs.get(n))) for n in paths]
    out[("c2", "out_of_pod_p95_ms")] = noise_term(
        "c2", "out_of_pod_p95_ms", d_c2,
        gate_c2.get("value") if isinstance(gate_c2, Mapping) else None, bound_c2,
        missed=missed[("c2", "out_of_pod_p95_ms")],
        why=None if bound_c2 is not None else "c2 not run",
    )  # fmt: skip
    return out


KNOWN_DIFFERENCES = (
    "known configuration differences, not measured causes:",
    "(a) adds mTLS, the pod proxy and the network round trip to the bare arm's loopback on"
    " the same pod; (b) adds the gateway",
    "the served engine adds --enable-prompt-tokens-details (plan §9)",
    "the gateway asks for usage on every chunk (continuous_usage_stats, plan §8); the direct"
    " path sends the same body",
)

_APPROVED = " (approved 2026-12-13, §9 item 28)"
# Rules (a) and (c): the package approved 2026-12-13, and their TTFT allowance moved by the
# owner's decision A (`TTFT_ALLOWANCE_DECIDED_ON`); the label says both, so a report never
# reads 20 ms as part of the 2026-12-13 package.
_APPROVED_A = (
    " (approved 2026-12-13, §9 item 28; the TTFT allowance 20 ms by the owner's decision A,"
    f" {TTFT_ALLOWANCE_DECIDED_ON})"
)
# The noise rule's label: the owner's yes (`NOISE_RULE_APPROVED_ON`); the first form was the
# label while the placeholder stood, before the yes.
_NOISE_LABEL = (
    " (the operator's proposal, not yet the owner's rule)"
    if NOISE_RULE_APPROVED_ON == "PENDING-OWNER-YES"
    else f" (the owner's yes, {NOISE_RULE_APPROVED_ON})"
)
# How (b)'s and c2's texts name what their direct figure leaves out.
_OWN_OUT = (
    "without the direct test client's own handshakes (as in (a):"
    f" {HANDSHAKE_ROUND_TRIPS} x min_rtt on each request that had to open its own connection,"
    " never more than its time before the wire; the owner's decision by name,"
    f" {B_C2_HANDSHAKES_DECIDED_ON}, §9 item 43)"
)
RULES = {
    "c": f"gateway TTFT p95 <= bare TTFT p95 + {BARE_TTFT_ALLOWANCE_MS:g} ms + RTT p95 (the"
    " smaller of the gateway histogram's interpolated p95 and the log's raw p95 or the"
    f" bucket's lower edge) + {GATEWAY_BUDGET_MS:g} ms; gateway TPOT p95 <= bare TPOT p95 +"
    f" {BARE_TPOT_ALLOWANCE_MS:g} ms; gateway tok/s >= {BARE_TOK_S_FRACTION:g} x bare tok/s;"
    " gateway errors <= 1%; the Lab row information only" + _APPROVED_A,
    "a": "direct TTFT p95 with the direct client's own handshake round trips out"
    f" ({HANDSHAKE_ROUND_TRIPS} x min_rtt on each request that had to open its own"
    " connection, §9 item 28)"
    f" <= bare TTFT p95 + {BARE_TTFT_ALLOWANCE_MS:g} ms + RTT p95 (raw"
    " min_rtt, exact, the smaller of per request and per connection); direct TPOT p95 <="
    f" bare TPOT p95 + {BARE_TPOT_ALLOWANCE_MS:g} ms; direct tok/s >= {BARE_TOK_S_FRACTION:g}"
    " x bare tok/s; direct errors <= 1%; the Lab row information only" + _APPROVED_A,
    "bare": "B, the same-pod bare arm, each figure the geometric mean of its 3 repetitions;"
    " (1) its test client fell behind or failed (saturated; send lag p99 over"
    f" {BARE_SEND_LAG_P99_MS:g} ms or no sample; its CPU at {BARE_CPU_AT_LIMIT_PCT:g}% for"
    f" {BARE_CPU_RUN} slices of 5 s in a row; loop lag p99 over the paired direct one's +"
    f" {BARE_LOOP_LAG_ASYM_MS:g} ms; its program not started or not finished, its session"
    " lost, its output cut, a figure missing; its start more than"
    f" {BARE_START_ALIGN_MAX_S:g} s from the planned start its vLLM TTFT window is anchored"
    " to, or the pod's clock not measured), or its preflight failed for such a cause (the"
    " attempt that follows it only) = invalid input, unless a miss stands; (2) slower or"
    " different for another reason (the engine cgroup's cpu.stat nr_throttled, as the pod"
    " sampler reads it, rose in its"
    f" window; its cached share below the paired direct one's by more than"
    f" {BARE_CACHE_FRACTION_GAP:g}; vLLM's TTFT mean in its window above the paired direct"
    f" window's by more than {BARE_VLLM_TTFT_MEAN_GAP_MS:g} ms; its longest all-stream chunk"
    f" gap above the paired direct repetition's by more than {BARE_CHUNK_GAP_MS:g} ms; its"
    " measured request ids not exactly the paired direct repetition's, or for any of them"
    " its scheduled time, prompt tokens or completion tokens not the paired direct row's; a"
    " measured request not ok or short of its tokens; the compile guard or the sampler not"
    " covering its window), or its preflight failed for another cause (non-200, no first"
    " token, cache_salt refused, no cached prompt tokens) = (a) and (c) not measured unless"
    " a miss of them stands; (3) a stall or compile sign in its window (counted when"
    f" stamped up to its end + {BARE_SIGN_LATENCY_S:g} s, the compile guard's file walk and"
    " look periods; cover and throttling on the window itself) = product event,"
    " read in every B window whether or not B printed a result and judged before any"
    " invalid-input reason; its window for (2) and (3) runs from its warm-up's end to its"
    " drain's end, from its start time; with none, from the driver's planned start (warm-up"
    " included) to the later of the planned drain's end and the end of the driver's call;"
    " a miss of (a) or (c) stands when it misses on B's figures as read and, with B"
    " incomplete, still"
    " misses with each failed or missing B request counted as never answered (TTFT and"
    " TPOT with no upper bound, no tokens for tok/s; a short request counts with its"
    " measured times and tokens and stays a reason of (2)); no bare-arm reason turns a miss"
    " into anything else; no bare arm in a paid session = (a) and (c) not measured, never"
    " a pass" + _APPROVED,
    "b": f"gateway TTFT p95 <= direct TTFT p95 + {GATEWAY_BUDGET_MS:g} ms, both from the"
    f" {SHARED_WINDOWS} shared windows only: in each, one client sends and times both paths"
    " on one clock and plays one trace twice, each measured request on the other path in"
    " the second pass; each path's p95 of the client's TTFT over its measured requests, the direct"
    f" path's {_OWN_OUT}, the gateway path's as measured, combined as the geometric mean"
    " of the windows; no gateway"
    " timer enters it; on each path, measured requests that did not end ok, those cancelled"
    f" at the drain's end included, <= {MAX_ERROR_RATE:.0%} over the windows; fewer windows"
    " with figures, or one that did not send what it was given or has no count of a path's"
    " measured requests = not run, never a pass (when every window ran, sent what it was"
    " given and has its counts, a path over that limit is a miss without a TTFT figure too);"
    " the"
    " separate windows' gateway less direct TTFT p95 (this rule until 2026-12-24) is"
    f" recorded, and named in C10's result line when over {GATEWAY_BUDGET_MS:g} ms, never"
    f" judged (the owner's decision by name, {RULE_B_DECIDED_ON}, §9 item 37;"
    " the 70B's windows: 2026-12-24, §9 item 41)",
    "b_validity": "a shared window, V1 to V12; none can make a pass: each measured request"
    " once per path in the pass the rule gave it, and the warm-up as given, else (b) not run"
    " (V1); a count of each path's"
    " measured requests, else (b) not run (V6); easier = a miss stands and a"
    f" would-be pass is invalid: the loops' starts over {SHARED_T0_GAP_MAX_MS:g} ms apart or"
    " not known (V2), the gateway's cached share over"
    f" {CACHE_FRACTION_MAX:g} or over {CACHE_FRACTION_GAP:g} above the direct path's (V7),"
    " the direct path's new connections over the gateway's +"
    f" max({REUSE_SLACK_MIN}, {REUSE_SLACK_FRACTION:.0%}) or over {DIRECT_NEW_CONN_MAX:g} per"
    f" request (V8), gateway load less than {SHARED_GATEWAY_IDLE_MIN_S:g} s before it or"
    " not known (V9),"
    " a direct request whose own handshake is not known (its rows, new connection, min_rtt"
    " or wire time not recorded; V5),"
    f" the client's loop lag p99 over {SHARED_LOOP_LAG_ASYM_MS:g} ms above the same"
    " repetition's direct window's (V10); invalid = re-run once unless a miss on valid"
    f" inputs stands: the client saturated, its send lag p99 over {SEND_LAG_P99_MS:g} ms, its"
    f" CPU at {GEN_CPU_AT_LIMIT_PCT:g}% for {GEN_CPU_RUN} slices of 5 s in a row or not"
    f" covering the window (V5), the direct path's cached share over {CACHE_FRACTION_MAX:g}"
    " (V7), a figure of V5, V7, V8 or V10 missing, the gateway container's CPU record"
    f" incomplete (V11); a path over the {MAX_ERROR_RATE:.0%} limit = a miss (V6),"
    " invalid only for a reason of V5 or V11; a window"
    " that did not run = a product event (V12); a client that started late, failed or"
    " printed no figure fails C10 (V3, V4); in the rehearsal V7 and V10 are recorded, not"
    " applied",
    "r": "per pair (G's and D's repetition n): gateway new upstream connections in the"
    f" window <= direct's +"
    f" max({REUSE_SLACK_MIN}, {REUSE_SLACK_FRACTION:g} x requests)",
    "c2": "next to (b), never instead of it (the user's decision D3, 2026-12-09): per"
    " request, out of pod = client TTFT - the pod round trip's first byte (gateway path:"
    " the gateway log's upstream_first_byte_ms joined by its request id; direct path: the"
    f" direct client's own first byte from the wire, and its time before the wire {_OWN_OUT});"
    " each repetition's exact p95, combined"
    " over the repetitions as (b) (geometric mean); gateway p95 <= direct p95 +"
    f" {GATEWAY_BUDGET_MS:g} ms. A measured request (not warm-up, ok, with a first token)"
    " without its value on either path: c2 not run, never a pass; a direct request whose own"
    " handshake is not known: a miss stands, a would-be pass is invalid",
    "order": "product event (gateway CPU-bound, gateway restart or TLS reload, gateway"
    " metrics page unanswered, in a gateway or shared window; pod changed or missing; a"
    " shared window that did not run; gateway 5xx > 1% of the gateway windows or of the"
    " shared ones; a stall or"
    " compile sign in a bare window) = miss; a rule missed on valid inputs = miss (a miss"
    " of (a) or (c): on B's figures as read and, with B incomplete, with B's lost requests"
    " counted as never answered), unless its every miss is an inconclusive term miss (the"
    " noise rule) and no input of the rule is flagged; else such an inconclusive miss ="
    " inconclusive, never re-run, C10"
    " INCONCLUSIVE (never a pass); any invalid input (test client: fell behind, send lag,"
    " acceptance at its CPU limit; missing measurement: stats sample, send lag, generator"
    " CPU slices, direct figures; direct-path like-for-like; a shared window's own; B's"
    " test-client causes) ="
    " invalid, re-run once; (b) not run (its shared windows), c2 not run (its per-request"
    " data missing), or (a) and (c) not"
    " measured for a bare-arm reason = not run, never re-run, C10 NOT RUN; else pass. A"
    " miss is a fail (§9 Q11), but for the noise rule's inconclusive one",
    "noise": "only the TTFT and TPOT terms of (a), (b), (c) and c2: d_i = the term's left"
    " figure minus its right figure in repetition i, the rule's fixed additions left out"
    " ((a) TTFT: D'_i - B_i; (a) TPOT: D_i - B_i; (c): G_i - B_i; (b): G_S,i - D_S,i,"
    " both of shared window i, D_S,i as (b) reads it; c2: G2_i - D2_i, D2_i as c2 reads it;"
    " with B incomplete, B_i of"
    " the B figure the miss stands"
    " on); noise = the sample standard deviation (n - 1) of d_1 to d_3 / sqrt(3), from the"
    " unrounded per-repetition figures; a repetition's figure missing = no noise figure,"
    " a miss is a miss; a term's miss (its combined figure as recorded minus its bound) is"
    " inconclusive only when smaller than the noise and smaller than the term's own fixed"
    f" allowance ((a) TTFT {BARE_TTFT_ALLOWANCE_MS:g} ms, (c) TTFT"
    f" {BARE_TTFT_ALLOWANCE_MS + GATEWAY_BUDGET_MS:g} ms, TPOT {BARE_TPOT_ALLOWANCE_MS:g} ms,"
    f" (b) and c2 {GATEWAY_BUDGET_MS:g} ms); equal is not smaller; never an error limit,"
    " (r), tok/s or a product event; a term whose rule has any flagged input (an invalid"
    " input, an input that only makes it easier, B's test-client causes, B's other reasons"
    " but B incomplete, an attempt-level invalid reason) is never inconclusive (the"
    " stricter reading, the operator's)" + _NOISE_LABEL,
}


# A rule's state and an attempt's verdict: c2 without its data, or (a) and (c) not
# measured for a bare-arm reason (never a pass, never re-run).
NOT_RUN = "not run"
C2_NOT_RUN = "not run: per-request data missing or not joined (never a pass)"
B_NOT_RUN = "not run: no complete set of shared windows (never a pass)"


def _num(v: Any) -> TypeGuard[int | float]:
    return isinstance(v, int | float) and not isinstance(v, bool)


def _fin(v: Any) -> TypeGuard[int | float]:
    """A number (`_num`) that is finite: not NaN, not infinite."""
    return _num(v) and math.isfinite(float(v))


def out_of_pod(
    table: Any, first_byte_by_id: dict[str, float] | None, *, path: str
) -> tuple[list[float], dict[str, Any]]:
    """Rule c2's per-request values (ms) from a repetition's client rows
    (`m4_c10_direct.REQUEST_FIELDS`): for each measured request (not warm-up, ok, with a
    first token: the requests behind the client's TTFT p95) its client TTFT (first token
    - send) minus the pod round trip's first byte, from the wire: on the gateway path the
    gateway log's `upstream_first_byte_ms` for the row's request id (`first_byte_by_id`),
    on the direct path the row's own first byte - wire. So the direct value is (wire - send)
    + (first token - first byte), and the client's own TCP and TLS handshakes sit whole in
    its first part. They are left out as rule (a) leaves them out (`own_handshakes`, taken
    from the value; at most wire - send, so that part never goes below 0;
    `B_C2_HANDSHAKES_DECIDED_ON`). The gateway path's values keep everything. Returns the
    values and a record: the population, the joined count, the missing ones by reason, the
    exact figures, on the direct path `own_handshakes` (the counts, the figures as measured,
    and `client_faults`, which never let c2 pass: `pair_checks`), and `not_measured` (why c2
    cannot use this repetition) when any measured request has no value, or there is none."""
    rec: dict[str, Any] = {"path": path}
    fields = table.get("fields") if isinstance(table, dict) else None
    rows = table.get("rows") if isinstance(table, dict) else None
    need = ("status", "warmup", "sent_ms", "first_token_ms", "wire_ms", "first_byte_ms",
            "x_request_id")  # fmt: skip
    if not isinstance(fields, list) or not isinstance(rows, list):
        rec["not_measured"] = "no per-request rows"
        return [], rec
    if any(f not in fields for f in need):
        rec["not_measured"] = "the per-request rows lack a field c2 needs"
        return [], rec
    at = {f: fields.index(f) for f in need}
    values: list[float] = []
    whole: list[float] = []
    off: dict[int, float] = {}
    if path == "direct":
        found, reason = own_handshakes(table)
        off = {h.row: h.off_ms for h in found if h.off_ms is not None}
        rec["own_handshakes"] = {
            **_handshake_counts(found),
            "client_faults": _client_faults(found, reason),
        }
    population = 0
    missing: Counter[str] = Counter()
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) < len(fields):
            missing["a short row"] += 1
            continue

        def get(f: str, row: list[Any] = row) -> Any:
            return row[at[f]]

        warmup = get("warmup")
        if not isinstance(warmup, bool):  # not known to be outside the window: counted
            population += 1
            missing["no warm-up flag"] += 1
            continue
        if warmup or get("status") != "ok" or get("first_token_ms") is None:
            continue
        population += 1
        sent, first_token = get("sent_ms"), get("first_token_ms")
        if not (_num(sent) and _num(first_token)):
            missing["no send or first-token time"] += 1
            continue
        if path == "gateway":
            rid = get("x_request_id")
            fb = (first_byte_by_id or {}).get(rid) if isinstance(rid, str) and rid else None
            if not isinstance(rid, str) or not rid:
                missing["no request id"] += 1
                continue
            if fb is None:
                missing["not in the gateway's log"] += 1
                continue
        else:
            wire, first = get("wire_ms"), get("first_byte_ms")
            if not (_num(wire) and _num(first)):
                missing["no wire or first-byte time"] += 1
                continue
            fb = float(first) - float(wire)
        whole.append(float(first_token) - float(sent) - float(fb))
        values.append(whole[-1] - off.get(i, 0.0))
    rec.update(
        population=population,
        joined=len(values),
        missing=sum(missing.values()),
        missing_by_reason=dict(sorted(missing.items())),
        ms=exact(values),
    )
    if path == "direct":
        rec["own_handshakes"]["as_measured_ms"] = exact(whole)
    if missing:
        why = ", ".join(f"{k}: {v}" for k, v in sorted(missing.items()))
        rec["not_measured"] = (
            f"{sum(missing.values())} of {population} measured requests have no value ({why})"
        )
    elif not values:
        rec["not_measured"] = "no measured request with a first token"
    return values, rec


A_TTFT_FIELDS = ("warmup", "status", "sent_ms", "wire_ms", "first_token_ms", "done_ms",
                 "new_conn", "conn", "min_rtt_ms")  # fmt: skip


# Three of `_had_to_open`'s reasons, for want of data: `_connection_fault` reads them.
USED_BEFORE = "its connection used before"
UNNAMED_FAILURE = "an earlier request failed on a connection not named"
NO_END = " idle (no end)"


def _had_to_open(
    row: Mapping[str, Any],
    rows_by_conn: Mapping[Any, list[dict[str, Any]]],
    unnamed_failed: Sequence[Mapping[str, Any]] = (),
) -> str | None:
    """Whether a measured direct request had to open its own connection (None: it did,
    so it qualifies for rule (a)'s new-connection term), else why it keeps its whole TTFT:
    "reused" (not on a new connection), "its connection used before", "no min_rtt" (none,
    or not finite), "no wire time" (none, not finite, or before the send), "an earlier
    request failed on a connection not named", or "earlier connection <c> idle <gap> ms"
    (an earlier connection neither carrying another request at the send nor idle
    `A_IDLE_EXPIRY_MS` or more; "(no end)" when it is not carrying and any of its requests
    sent before the send has no finite end). A connection counts as earlier when one of
    its requests (warm-up included) was sent before this one; it is carrying when one of
    those has a finite end after the send (the design's part 7, "a connection is carrying
    when one of its rows has sent_ms < s < done_ms"), tested first. A request with no
    finite end (None, NaN or infinity) never makes its connection carrying nor expired
    (review of 2026-12-12, code-r3): with no request carrying, it makes the connection
    idle (no end); with another request carrying, the connection is carrying (review of
    2026-12-12, review-package-r3).

    `unnamed_failed`: the rows (warm-up included) with a finite send time, no connection
    and a status not ok: a request that failed before its response headers (the direct
    client names a request's connection only once the headers are back), on a connection
    the rows cannot name. Review of 2026-12-12 (code-r2; stricter than the design's part 7,
    which made such rows never an earlier connection): one sent before this request that
    ended less than `A_IDLE_EXPIRY_MS` before its send, or with no finite end, makes the
    request keep its whole TTFT, since its connection (reset or closed by the other end,
    or a dead reused one) may be why this request had to open a new one. The boundary is
    the named connections' one: ended `A_IDLE_EXPIRY_MS` or more before the send, it is
    the client's own expiry. One still in flight at the send (a finite end after it) was
    carrying, as a named connection carrying a request is (review of 2026-12-12, code-r3:
    the package's "was carrying another request (sent before its send, done after it)")."""
    if row.get("new_conn") is not True:
        return "reused"
    s = float(row["sent_ms"])
    conn = row.get("conn")
    own = rows_by_conn.get(conn) if conn is not None else None
    if not own or min(float(x["sent_ms"]) for x in own) < s:
        return USED_BEFORE
    if not _fin(row.get("min_rtt_ms")):
        return "no min_rtt"
    wire = _f(row.get("wire_ms"))
    if wire is None or not math.isfinite(wire) or wire < s:
        return "no wire time"
    for x in unnamed_failed:
        if float(x["sent_ms"]) >= s:
            continue
        done = _f(x.get("done_ms"))
        if done is not None and math.isfinite(done) and done > s:
            continue  # in flight at the send: carrying (code-r3)
        if done is None or not math.isfinite(done) or s - done < A_IDLE_EXPIRY_MS:
            return UNNAMED_FAILURE
    for c, xs in rows_by_conn.items():
        if c == conn:
            continue
        before = [x for x in xs if float(x["sent_ms"]) < s]
        if not before:
            continue
        dones = [float(x["done_ms"]) for x in before if _fin(x.get("done_ms"))]
        if any(d > s for d in dones):
            continue  # carrying another request (one with a finite end after the send)
        if len(dones) < len(before):
            return f"earlier connection {c}{NO_END}"
        if s - max(dones) >= A_IDLE_EXPIRY_MS:
            continue  # the client's own expiry
        return f"earlier connection {c} idle {s - max(dones):.3f} ms"
    return None


@dataclass(frozen=True)
class OwnHandshake:
    """One measured direct request (not warm-up, ok, with a first token) as rule (a)'s
    mechanism reads its own handshake (`own_handshakes`)."""

    row: int  # its index in the table's rows
    ttft_ms: float  # first token - send, as measured
    off_ms: float | None  # what is taken off; None: it keeps its whole TTFT
    new: bool  # on a new connection
    kept: str | None  # why it keeps its whole TTFT (`_had_to_open`)
    fault: str | None  # why its connection is not known (`_connection_fault`)


def _connection_fault(d: Mapping[str, Any], kept: str | None) -> str | None:
    """Why a measured direct request's own handshake cannot be told or taken off: the
    client did not record whether it opened a connection, which one, its min_rtt or its
    time on the wire; or what became of an earlier connection, so whether it had to open
    one (an earlier request failed on a connection not named, or has no end; or its new
    connection had carried a request before). Rule (a) then counts the whole TTFT, which is
    its strict side. For (b) and c2 the same whole time is the easy side, so they flag it (a
    test-client fault, never a pass)."""
    if not isinstance(d.get("new_conn"), bool):
        return "no record of whether it opened a connection"
    if d["new_conn"] is False:
        return None
    if d.get("conn") is None:
        return "its new connection not named"
    if kept is not None and kept.endswith(NO_END):
        return f"an earlier connection{NO_END}"  # one reason, whichever connection it was
    known = ("no min_rtt", "no wire time", USED_BEFORE, UNNAMED_FAILURE)
    return kept if kept in known else None  # else: none, or an earlier one idle < 60 s


def own_handshakes(table: Any) -> tuple[list[OwnHandshake], str | None]:
    """The measured requests of a direct window's rows, each with what rule (a)'s mechanism
    takes off for the direct test client's own handshake (§9 item 28): a request that had to
    open its own connection (`_had_to_open`, which also reads the rows with no connection
    and a status not ok, warm-up included) loses min(`HANDSHAKE_ROUND_TRIPS` x its
    `min_rtt_ms`, `wire_ms` - `sent_ms`); every other one loses nothing. One place for the
    three rules that read it: (a) (`direct_a_ttft`), (b) (`direct_b_ttft`) and c2
    (`out_of_pod`). With any doubt about the rows as a whole: no requests, and the reason (no
    table, a field missing, a short row, a warm-up flag not True or False, a measured
    request without a send time, a send time not finite)."""
    fields = table.get("fields") if isinstance(table, dict) else None
    rows = table.get("rows") if isinstance(table, dict) else None
    if not isinstance(fields, list) or not isinstance(rows, list):
        return [], "no per-request rows"
    gone = [f for f in A_TTFT_FIELDS if f not in fields]
    if gone:
        return [], f"a field missing from the rows: {', '.join(gone)}"
    docs: list[dict[str, Any]] = []
    for r in rows:
        if not isinstance(r, list) or len(r) < len(fields):
            return [], "a short row"
        docs.append(dict(zip(fields, r, strict=False)))
    if any(not isinstance(d.get("warmup"), bool) for d in docs):
        return [], "a warm-up flag not True or False"
    measured = [
        (i, d) for i, d in enumerate(docs)
        if d["warmup"] is False and d.get("status") == "ok" and d.get("first_token_ms") is not None
    ]  # fmt: skip
    if any(not (_fin(d.get("sent_ms")) and _fin(d.get("first_token_ms"))) for _, d in measured):
        return [], "a measured request without a send or first-token time"
    if any(_num(d.get("sent_ms")) and not _fin(d.get("sent_ms")) for d in docs):
        # Not known to be before or after any send (code-r3): no row is placed by guess.
        return [], "a request with a send time not finite"
    by_conn: dict[Any, list[dict[str, Any]]] = {}
    unnamed_failed: list[dict[str, Any]] = []
    for d in docs:
        if not _fin(d.get("sent_ms")):
            continue
        if d.get("conn") is not None:
            by_conn.setdefault(d["conn"], []).append(d)
        elif d.get("status") != "ok":
            unnamed_failed.append(d)
    out: list[OwnHandshake] = []
    for i, d in measured:
        sent = float(d["sent_ms"])
        why = _had_to_open(d, by_conn, unnamed_failed)
        off = None
        if why is None:
            off = min(HANDSHAKE_ROUND_TRIPS * float(d["min_rtt_ms"]), float(d["wire_ms"]) - sent)
        out.append(
            OwnHandshake(
                row=i,
                ttft_ms=float(d["first_token_ms"]) - sent,
                off_ms=off,
                new=d.get("new_conn") is True,
                kept=why,
                fault=_connection_fault(d, why),
            )
        )
    return out, None


def _handshake_counts(found: Sequence[OwnHandshake]) -> dict[str, Any]:
    """The counts a record shows of `own_handshakes`: measured, on a new connection,
    qualified, kept whole by reason (among the new-connection requests), the time off."""
    taken = [h.off_ms for h in found if h.off_ms is not None]
    kept = Counter(h.kept for h in found if h.kept is not None and h.kept != "reused")
    return {
        "measured": len(found),
        "new": sum(1 for h in found if h.new),
        "qualified": len(taken),
        "kept": dict(sorted(kept.items())),
        "taken_off_total_ms": round(sum(taken), 3),
        "taken_off_max_ms": round(max(taken), 3) if taken else None,
    }


def _client_faults(found: Sequence[OwnHandshake], reason: str | None) -> list[str]:
    """What makes the direct client's own handshakes not known, for (b) and c2: the rows as
    a whole (`reason`), or the requests by reason."""
    if reason is not None:
        return [f"the direct client's own handshakes not known: {reason}"]
    n = Counter(h.fault for h in found if h.fault is not None)
    return [
        f"the direct client's own handshake not known on {k} measured request(s): {why}"
        for why, k in sorted(n.items())
    ]


def direct_a_ttft(table: Any, ttft_p95_ms: float | None, ttft_n: int | None) -> dict[str, Any]:
    """One direct repetition's TTFT p95 as rule (a) reads it (§9 item 28, the owner's
    answer of 2026-12-12T23:41:01Z; approved 2026-12-13): each measured request (not
    warm-up, ok, with a first token: the population behind the summary's TTFT p95) counts
    its TTFT less what `own_handshakes` takes off. The figure: the summary's TTFT p95
    (`ttft_p95_ms`) exactly when none qualifies ("as measured"), else the smaller of it and
    the values' p95 (numpy's linear interpolation) + `BARE_ROW_ROUNDING_MS` ("rows"); so
    never above the summary's. Any doubt about the rows gives the summary's p95 with the
    reason ("fallback"): `own_handshakes`' own reasons, or a measured count not the
    summary's (`ttft_n`). Returns the figure, its source, the counts (measured, on a new
    connection, qualified, kept whole by reason, among the new-connection requests) and the
    time taken off."""
    out: dict[str, Any] = {"p95_ms": ttft_p95_ms, "source": "fallback", "reason": None}
    if ttft_p95_ms is None:
        return {**out, "reason": "no TTFT p95"}
    found, reason = own_handshakes(table)
    if reason is None and len(found) != ttft_n:
        reason = f"measured count {len(found)} not the summary's {ttft_n}"
    if reason is not None:
        return {**out, "reason": reason}
    out.update(_handshake_counts(found))
    if not out["qualified"]:
        return {**out, "source": "as measured"}
    rows_p95 = percentile([h.ttft_ms - (h.off_ms or 0.0) for h in found], 95)
    rows_p95 += BARE_ROW_ROUNDING_MS
    return {**out, "p95_ms": min(float(ttft_p95_ms), rows_p95), "source": "rows"}


NO_TTFT_P95 = "no TTFT p95"


def direct_b_ttft(table: Any, ttft_p95_ms: float | None, ttft_n: int | None) -> dict[str, Any]:
    """One direct window's TTFT p95 as rule (b) reads it (`B_C2_HANDSHAKES_DECIDED_ON`; M4
    spec §9 item 43): the direct test client's own handshakes out, by rule (a)'s mechanism
    (`own_handshakes`). Two differences from `direct_a_ttft`, both because the direct figure
    is on the other side here (a larger one makes (b) easier, where it makes (a) harder):
    `BARE_ROW_ROUNDING_MS` is not added; and what (a) settles by counting the whole TTFT for
    want of data (no usable rows, a new connection without its number, min_rtt or wire time)
    is named in `client_faults`, which never lets (b) pass (`shared_checks`, V5). The figure
    is never above the summary's, which stays beside it (`as_measured_ms`)."""
    out: dict[str, Any] = {
        "p95_ms": ttft_p95_ms,
        "as_measured_ms": ttft_p95_ms,
        "source": "fallback",
        "client_faults": [],
    }
    if ttft_p95_ms is None:
        return {**out, "reason": NO_TTFT_P95}  # (b) is not run
    found, reason = own_handshakes(table)
    if reason is None and len(found) != ttft_n:
        reason = f"measured count {len(found)} not the summary's {ttft_n}"
    out["client_faults"] = _client_faults(found, reason)
    if reason is not None:
        return {**out, "reason": reason}
    out.update(_handshake_counts(found))
    if not out["qualified"]:
        return {**out, "source": "as measured"}
    rows_p95 = percentile([h.ttft_ms - (h.off_ms or 0.0) for h in found], 95)
    return {**out, "p95_ms": min(float(ttft_p95_ms), rows_p95), "source": "rows"}


def wire_minus_sent(table: Any) -> dict[str, Any]:
    """`exact` of wire - send over a repetition's measured requests (not warm-up, ok) with
    both times: on the bare arm its body's encoding and its loopback connect (it connects
    per request). Information only: no rule reads it."""
    rows = measured_rows(table) or []
    return exact(
        [
            float(r["wire_ms"]) - float(r["sent_ms"])
            for r in rows
            if r.get("status") == "ok" and _num(r.get("wire_ms")) and _num(r.get("sent_ms"))
        ]
    )


def a_ttft_figure(
    directs: Mapping[int, Mapping[str, Any]],
    d: Mapping[str, Any],
    *,
    record: str = "a_ttft",
    rule: str = "(a)",
) -> tuple[dict[str, Any] | None, str | None]:
    """Rule (a)'s combined direct TTFT p95 (`direct_a_ttft` per repetition, combined as D,
    bench `log_mean_ci`; with `record` "b_ttft", the separate windows' (b) form's, from
    `direct_b_ttft`), and a note when it reads D as measured instead: a repetition
    without the record or its figure, the repetitions' number not D's, no estimate, or
    an estimate above D's (never: each figure is at most its summary's)."""
    as_measured = d.get("ttft_p95_ms")
    figs: list[float | None] = []
    for n in sorted(directs):
        rec = directs[n].get(record)
        figs.append(_f(rec.get("p95_ms")) if isinstance(rec, Mapping) else None)
    why = None
    e = estimate(figs) if figs else None
    if not figs or any(f is None for f in figs):
        why = "a direct repetition has no new-connection record or figure"
    elif not isinstance(as_measured, Mapping) or e is None:
        why = "no combined figure"
    elif int(e["n"]) != int(as_measured.get("n") or 0):
        why = f"{e['n']} direct repetitions with a figure, D has {as_measured.get('n')}"
    elif float(e["mean"]) > float(as_measured["mean"]):
        why = "the combined figure is above D's"
    if why is not None:
        return (dict(as_measured) if isinstance(as_measured, Mapping) else None), (
            f"{rule} reads D as measured: {why}"
        )
    return e, None


def c2_figures(
    gws: dict[int, dict[str, Any]], directs: dict[int, dict[str, Any]]
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[str]]:
    """Each path's combined c2 figure (bench `log_mean_ci` of the repetitions' exact p95s,
    as (b) combines TTFT p95s), and the reasons c2 is not run (missing data)."""
    why: list[str] = []
    out: list[dict[str, Any] | None] = []
    for name, reps in (("gateway", gws), ("direct", directs)):
        p95s: list[float | None] = []
        for rep_no in sorted(reps):
            o = reps[rep_no].get("out_of_pod")
            if not isinstance(o, dict):
                why.append(f"rep {rep_no} ({name}): no out-of-pod record")
                p95s.append(None)
                continue
            if o.get("not_measured"):
                why.append(f"rep {rep_no} ({name}): {o['not_measured']}")
            p95s.append((o.get("ms") or {}).get("p95"))
        if not reps:
            why.append(f"no {name} repetition")
        e = estimate(p95s) if p95s else None
        if e is None and p95s and not why:
            why.append(f"{name}: a repetition's p95 is not positive")
        out.append(e)
    return out[0], out[1], why


def c2_direct_as_measured(directs: Mapping[int, Mapping[str, Any]]) -> float | None:
    """c2's direct figure with every handshake in (the rule until 2026-12-25), combined as
    c2 is: recorded beside c2's own, judged by nothing."""
    p95s = [
        _f(_block(_block(_block(r, "out_of_pod"), "own_handshakes"), "as_measured_ms").get("p95"))
        for _, r in sorted(directs.items())
    ]
    e = estimate(p95s) if p95s else None
    return None if e is None else e["mean"]


def reuse_slack(requests: int) -> int:
    return max(REUSE_SLACK_MIN, math.ceil(REUSE_SLACK_FRACTION * requests))


def _rounded(v: float | None, nd: int = 3) -> float | None:
    return None if v is None else round(v, nd)


def exact(values: Sequence[float]) -> dict[str, Any]:
    """n, p50, p95, p99, mean, min, max of raw samples (bench `percentile`: numpy's linear
    interpolation between samples, not a histogram's buckets)."""
    vals = [float(v) for v in values]
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals),
        "p50": round(percentile(vals, 50), 3),
        "p95": round(percentile(vals, 95), 3),
        "p99": round(percentile(vals, 99), 3),
        "mean": round(sum(vals) / len(vals), 3),
        "min": round(min(vals), 3),
        "max": round(max(vals), 3),
    }


def estimate(values: Sequence[float | None]) -> dict[str, Any] | None:
    vals = [v for v in values if v is not None]
    if not vals or len(vals) != len(values) or any(v <= 0 for v in vals):
        return None
    e = log_mean_ci(vals)
    return {"mean": round(e.mean, 3), "lo": _rounded(e.lo), "hi": _rounded(e.hi), "n": e.n}


def path_figures(summaries: Sequence[RunSummary]) -> dict[str, Any]:
    """A path's combined figures over its repetitions and its error rate."""
    attempted = sum(s.counts["ok"] + s.counts["error"] + s.counts["timeout"] for s in summaries)
    failed = sum(s.counts["error"] + s.counts["timeout"] for s in summaries)
    return {
        "ttft_p95_ms": estimate([s.ttft_ms.p95 for s in summaries]),
        "tpot_p95_ms": estimate([s.tpot_ms.p95 for s in summaries]),
        "output_tok_s": estimate([s.throughput.output_tok_s for s in summaries]),
        "error_rate": round(failed / attempted, 6) if attempted else 1.0,
    }


def _check(
    label: str, e: dict[str, Any] | None, bound: float, op: str
) -> tuple[dict[str, Any], str | None]:
    if e is None:
        return {"value": None, "bound": round(bound, 3), "pass": False}, f"{label}: no value"
    v = float(e["mean"])
    ok = v <= bound if op == "<=" else v >= bound
    gate = {"value": v, "bound": round(bound, 3), "pass": ok}
    return gate, None if ok else f"{label} {v} {'>' if op == '<=' else '<'} {bound:.3f}"


def rtt_raw(per_request: Sequence[float], per_connection: Sequence[float]) -> dict[str, Any]:
    """(a)'s RTT term: the exact p95 of the direct path's min_rtt samples, per request and
    per connection; the smaller one (the stricter bound) is used."""
    req = exact(per_request)
    conn = exact(per_connection)
    candidates = [x["p95"] for x in (req, conn) if x["n"]]
    return {
        "per_request": req,
        "per_connection": conn,
        "p95_ms": min(candidates) if candidates else None,
    }


GEN_CPU_LIMIT_REASON = "the direct generator sat at its CPU limit"


def gen_cpu_at_limit(cpu_pct: Sequence[float]) -> bool:
    run = 0
    for v in cpu_pct:
        run = run + 1 if v >= GEN_CPU_AT_LIMIT_PCT else 0
        if run >= GEN_CPU_RUN:
            return True
    return False


def client_behind(saturated: int, lag_p99_ms: float | None, limit_ms: float) -> list[str]:
    """§5's invalid-run rule for a test client: saturated, no send-lag sample, or a send lag
    p99 over `limit_ms`. Read by `m4_items_load.judge_outcome` for every arm, and here for
    a shared window's paths."""
    out = []
    if saturated > 0:
        out.append(f"client_saturated_count {saturated} > 0")
    if lag_p99_ms is None:
        out.append("no send-lag samples: whether the client fell behind is not measured")
    elif lag_p99_ms > limit_ms:
        out.append(f"send lag p99 {lag_p99_ms:.1f} ms > {limit_ms:g} ms")
    return out


def gateway_5xx_rate(reps: Iterable[Mapping[str, Any]]) -> float:
    """The share of the gateway repetitions' measured requests answered 5xx (or of the
    shared windows' gateway sides; from each record's `failed_by_status`, "<status> <http
    status>"): the gateway's own errors, counted whatever the test client's state."""
    total = 0
    bad = 0
    for r in reps:
        counts = r.get("counts") or {}
        total += sum(int(counts.get(k) or 0) for k in ("ok", "error", "timeout"))
        for key, n in (r.get("failed_by_status") or {}).items():
            code = str(key).split()[-1]
            if code.isdigit() and int(code) >= 500:
                bad += int(n)
    return bad / total if total else 0.0


def pair_checks(gw: dict[str, Any], direct: dict[str, Any], *, rehearsal: bool) -> dict[str, Any]:
    """(r) and the like-for-like rules of one pair (a gateway and a direct repetition of
    the same plan), which guard c2 and (r); they guarded (b) too until it read the shared
    windows (`shared_checks` has its own list since 2026-12-24). Returns {"r_miss",
    "r_invalid", "r_easier", "c2_invalid", "c2_easier", "record"}: `*_invalid` inputs that
    make the rule's verdict unknown, `*_easier` inputs that only make the rule easier to
    pass (a miss with only these still stands). In the rehearsal, c2's loop-lag and
    prefix-cache guards (`pair_guards`) are evaluated for the record only
    (`record["c2_guards"]`, "applied" False): they never enter the lists."""
    out: dict[str, Any] = {
        "r_miss": [],
        "r_invalid": [],
        "r_easier": [],
        "c2_invalid": [],
        "c2_easier": [],
    }
    rep = gw.get("rep")
    gc = gw.get("connections") or {}
    dc = direct.get("connections") or {}
    g_new, d_new = gc.get("upstream_new_in_window"), dc.get("new_in_window")
    g_req, d_req = int(gc.get("requests_in_window") or 0), int(dc.get("requests_in_window") or 0)
    slack = reuse_slack(max(g_req, d_req))
    record: dict[str, Any] = {
        "rep": rep,
        "gateway_upstream_new": g_new,
        "gateway_client_new": (gc.get("client") or {}).get("new_in_window"),
        "direct_new": d_new,
        "requests": {"gateway": g_req, "direct": d_req},
        "slack": slack,
        "counted": isinstance(g_new, int | float) and isinstance(d_new, int | float),
    }
    out["record"] = record
    for name, v in (("the gateway's upstream", g_new), ("the direct path's", d_new)):
        if not isinstance(v, int | float):
            out["r_invalid"].append(f"rep {rep}: no count of {name} new connections")
    if _num(g_new) and _num(d_new) and g_new - d_new > slack:
        out["r_miss"].append(
            f"connection reuse (rep {rep}): the gateway opened {g_new:g} new upstream"
            f" connections, the direct path {d_new:g} (slack {slack})"
        )
    easier = direct_reopened(f"rep {rep}", g_new, d_new, g_req, d_req)
    out["r_easier"] += easier
    out["c2_easier"] += easier  # a handshake's work slows the direct path (`direct_reopened`)
    oop = direct.get("out_of_pod")
    if isinstance(oop, Mapping) and not oop.get("not_measured"):  # else c2 is not run
        out["c2_easier"] += [f"rep {rep}: {f}" for f in handshake_faults(oop, "own_handshakes")]
    ttft_g, ttft_d = gw.get("ttft_p95_ms"), direct.get("ttft_p95_ms")
    if ttft_g is not None and ttft_d is not None:
        record["ttft_p95_diff_ms"] = round(float(ttft_g) - float(ttft_d), 3)
    lag_g = (gw.get("loop_lag_ms") or {}).get("p99")
    lag_d = (direct.get("loop_lag_ms") or {}).get("p99")
    record["loop_lag_p99_ms"] = {"gateway_client": lag_g, "direct": lag_d}
    cg, cd = gw.get("cached_prompt_fraction"), direct.get("cached_prompt_fraction")
    record["cached_prompt_fraction"] = {"gateway": cg, "direct": cd}
    guards = pair_guards(rep, lag_g, lag_d, cg, cd)
    if rehearsal:
        # These guard c2, which the rehearsal records only: what they would have said is
        # recorded beside the pair, and never changes the rehearsal's verdict.
        record["c2_guards"] = {"applied": False, **guards}
        return out
    out["c2_easier"] += guards["c2_easier"]
    out["c2_invalid"] += guards["c2_invalid"]
    return out


def handshake_faults(doc: Mapping[str, Any], key: str) -> list[str]:
    """The direct client's faults in its own-handshake record under `key` (`direct_b_ttft`'s
    or `out_of_pod`'s): with one, a handshake may still be in the direct figure, which makes
    (b) or c2 easier: a miss stands, a would-be pass is invalid. No record is a fault too,
    and so is (b)'s without its figure (but for a window with no TTFT: (b) is then not run)."""
    rec = _block(doc, key)
    faults = rec.get("client_faults")
    no_figure = key == "b_ttft" and not _fin(rec.get("p95_ms")) and rec.get("reason") != NO_TTFT_P95
    if not isinstance(faults, list) or (no_figure and not faults):
        return ["no record of the direct client's own handshakes"]
    return [str(f) for f in faults]


def direct_reopened(tag: str, g_new: Any, d_new: Any, g_req: int, d_req: int) -> list[str]:
    """The direct path opened more new connections than the gateway by more than the slack,
    or on more than `DIRECT_NEW_CONN_MAX` of its requests: handshakes slow it, so a rule
    that compares the gateway path with it is easier to pass. (b) and c2 leave the
    handshakes' round trips out, not their work (the TLS computation on both ends), nor a
    connection the client did not have to open; so the check still holds for them."""
    out: list[str] = []
    if not isinstance(d_new, int | float):
        return out
    slack = reuse_slack(max(g_req, d_req))
    if isinstance(g_new, int | float) and d_new - g_new > slack:
        out.append(
            f"{tag}: the direct path opened {d_new:g} new connections, the gateway"
            f" {g_new:g} (slack {slack}): not like-for-like"
        )
    if d_req and d_new / d_req > DIRECT_NEW_CONN_MAX:
        out.append(
            f"{tag}: the direct path opened {d_new:g} new connections for {d_req}"
            f" requests (> {DIRECT_NEW_CONN_MAX:g} per request)"
        )
    return out


def pair_guards(rep: Any, lag_g: Any, lag_d: Any, cg: Any, cd: Any) -> dict[str, list[str]]:
    """c2's like-for-like guards on one pair: the loop-lag asymmetry and the prefix-cache
    shares. Returns {"c2_easier", "c2_invalid"} (`pair_checks`)."""
    easier: list[str] = []
    invalid: list[str] = []
    if lag_d is not None and lag_g is not None and lag_d > lag_g + LOOP_LAG_ASYM_MS:
        easier.append(
            f"rep {rep}: the direct generator's loop lag p99 {lag_d} ms > the gateway"
            f" client's {lag_g} ms + {LOOP_LAG_ASYM_MS:g} ms"
        )
    for name, lag in (("the direct generator", lag_d), ("the gateway path's client", lag_g)):
        if lag is None:
            invalid.append(f"rep {rep}: no loop-lag figure for {name}")
    cache_easier, cache_invalid = cache_guards(f"rep {rep}", cg, cd)
    return {"c2_easier": easier + cache_easier, "c2_invalid": invalid + cache_invalid}


def cache_guards(tag: str, cg: Any, cd: Any) -> tuple[list[str], list[str]]:
    """The prefix-cache shares of the gateway path (`cg`) and the direct one (`cd`) in a
    pair or a shared window: (inputs that only make the comparison easier to pass, inputs
    that make it unknown)."""
    easier: list[str] = []
    invalid: list[str] = []
    for name, v in (("gateway", cg), ("direct", cd)):
        if v is None:
            invalid.append(
                f"{tag}: no cached prompt share on the {name} path: the prefix-cache rule"
                " not checked"
            )
        elif v > CACHE_FRACTION_MAX:
            why = (
                f"{tag}: {name} prefix-cache hits {v:.4f} of prompt tokens > {CACHE_FRACTION_MAX:g}"
            )
            # Gateway hits make the gateway path faster (the rule easier); direct hits make
            # the direct path faster (harder: its miss is not like-for-like).
            (easier if name == "gateway" else invalid).append(why)
    if cg is not None and cd is not None and cg - cd > CACHE_FRACTION_GAP:
        easier.append(
            f"{tag}: the gateway's prefix-cache hits ({cg:.4f}) exceed the direct"
            f" path's ({cd:.4f}) by more than {CACHE_FRACTION_GAP:g}"
        )
    return easier, invalid


def judged(missed: Sequence[str], invalid: Sequence[str], easier: Sequence[str] = ()) -> str:
    """One rule: "miss" (missed on valid inputs, or with only inputs that make it easier),
    "invalid" (missed on invalid inputs, or passed with any invalid or easier input),
    "pass"."""
    if missed:
        return "invalid" if invalid else "miss"
    return "invalid" if (invalid or easier) else "pass"


# The report's labels for rules whose check was not made (the user, 2026-12-08, "C10
# rehearsal labels"): with no bare arm (the rehearsal: mock pods have no SSH), (a) and (c)
# check only their error rates; in the rehearsal (b) is recorded, not gated. A shared window
# without a TTFT on a path makes (b) not run there too, so `judge_attempt` no longer reaches
# `B_NOT_RECORDED` (the label until 2026-12-24); it stays for `rule_labels`' `b_recorded`,
# which scripts/m4_c10_c2_stored_data.py passes. In a paid session, (a) and (c) not measured for a
# bare-arm reason say so, never "pass". Labels only: the verdict is judged on the states
# before they are relabelled.
NO_BARE_ARM_REHEARSAL = "not measured: no bare arm (errors within 1%)"
NO_BARE_ARM_NOT_RUN = "not measured: no bare arm (never a pass)"
BARE_NOT_MEASURED = "not measured: the bare arm's inputs (never a pass)"
NOT_GATED = "recorded, not gated"
B_NOT_RECORDED = "not recorded: no TTFT on a path (not gated)"


def rule_labels(
    rules: dict[str, str],
    *,
    bare_gated: bool,
    bare_present: bool,
    b_gated: bool,
    b_recorded: bool,
) -> dict[str, str]:
    """The labels the report shows: `rules` with "pass" replaced where the check was not
    made or not gated, (a) and (c) "not run" named for their bare-arm reason, and (b) and c2
    "not run" named for theirs. "miss" and "invalid" stay as they are."""
    out = dict(rules)
    for key in ("a", "c"):
        if not bare_gated and out.get(key) == "pass":
            out[key] = NO_BARE_ARM_REHEARSAL
        elif out.get(key) == NOT_RUN:
            out[key] = BARE_NOT_MEASURED if bare_present else NO_BARE_ARM_NOT_RUN
    if not b_gated and out.get("b") == "pass":
        out["b"] = NOT_GATED if b_recorded else B_NOT_RECORDED
    if out.get("b") == NOT_RUN:
        out["b"] = B_NOT_RUN
    # c2 as (b): recorded, not gated, in the rehearsal; and never "pass" when not run.
    if not b_gated and out.get("c2") == "pass":
        out["c2"] = NOT_GATED
    if out.get("c2") == NOT_RUN:
        out["c2"] = C2_NOT_RUN
    return out


def verdict(*, product: Sequence[str], rules: dict[str, str]) -> str:
    """§9 Q11: a product event is a miss; a rule missed on valid inputs is a miss (its
    state "miss": a miss that is not, as a whole, inconclusive, `noise_state`); else a rule
    whose misses are all inconclusive makes the attempt inconclusive (the noise rule:
    never a pass, never re-run, whatever is invalid or not run elsewhere); else any invalid
    input makes the attempt invalid; else a rule not run ((b) without its shared windows,
    c2 without its per-request data, (a) and (c) not measured for a bare-arm reason) makes
    it not run (never a pass, never re-run); else pass."""
    if product:
        return "miss"
    states = set(rules.values())
    if "miss" in states:
        return "miss"
    if INCONCLUSIVE in states:
        return INCONCLUSIVE
    if "invalid" in states:
        return "invalid"
    if NOT_RUN in states:
        return NOT_RUN
    return "pass"


# ---------------------------------------------------------------------------- rule (b)

# What a check of a shared window does to (b) when it does not hold. None can make a pass.
EASIER = "easier"  # a miss stands, a would-be pass is invalid (`judged`)
INVALID = "invalid"  # (b) is unknown: invalid, unless a miss on valid inputs stands
PRODUCT_EVENT = "product event"  # a miss whatever else was measured
THE_DRIVERS = "the driver's: a client that does not hold it fails C10 before the judge"


def _block(doc: Mapping[str, Any], path: str) -> Mapping[str, Any]:
    v = doc.get(path)
    return v if isinstance(v, Mapping) else {}


def _sends_differ(block: Mapping[str, Any], name: str) -> list[str]:
    """V1 on one path: the parts whose requests sent are not exactly those planned (their
    count and the sha256 of their ids), or not recorded."""
    sends = _block(block, "sends")
    planned, sent = _block(sends, "planned"), _block(sends, "sent")
    out = []
    for part in SHARED_PARTS:
        p, q = _block(planned, part), _block(sent, part)
        if not all(_num(x.get("n")) and x.get("sha256") for x in (p, q)):
            out.append(f"the {name} path's {part} requests planned or sent are not recorded")
        elif (p["n"], p["sha256"]) != (q["n"], q["sha256"]):
            out.append(
                f"the {name} path sent {q['n']} {part} requests, not exactly the {p['n']}"
                " given to it"
            )
    return out


def not_ok_counts(block: Mapping[str, Any]) -> tuple[int, int]:
    """(b)'s error count on one path of a shared window: its measured requests that did not
    end ok, those cancelled at the drain's end included (no tok/s rule reads these windows,
    so nothing else would see them), and all its measured requests."""
    counts = _block(block, "counts")
    total = sum(int(v) for v in counts.values())
    return total - int(counts.get("ok") or 0), total


def _over_errors(not_ok: int, total: int) -> bool:
    """No measured request at all is over the limit, as in `path_figures`."""
    return total <= 0 or not_ok / total > MAX_ERROR_RATE


def shared_checks(
    doc: Mapping[str, Any], direct: Mapping[str, Any] | None, *, rehearsal: bool
) -> dict[str, dict[str, Any]]:
    """The validity of one shared window (`m4_items_load.shared_rep`'s record), V1 to V12 of
    the design (M4 spec §9 item 37): {"ok", "found": [{"effect", "why"}]} for each, and
    "applied" False for the two the rehearsal only records (V7 and V10, the cache and
    loop-lag guards, as it does the pair's). `direct`: the separate direct repetition of
    the repetition the window follows (V10). V6 is a rule over all the windows
    (`judge_shared`): its entry here has this window's own counts, and a reason only for a
    path without any. A window that did not run has only V12; its other checks were not made
    ("ok" None)."""
    tag = f"shared window {doc.get('index')}"
    names = [f"V{i}" for i in range(1, 13)]
    found: dict[str, list[dict[str, str]]] = {v: [] for v in names}

    def add(v: str, effect: str, whys: Iterable[str]) -> None:
        found[v] += [{"effect": effect, "why": f"{tag}: {w}"} for w in whys]

    if doc.get("ran") is not True:
        add("V12", PRODUCT_EVENT, [f"it did not run ({doc.get('why') or 'no reason recorded'})"])
        return {
            v: {"ok": False if v == "V12" else None, "found": found[v]} for v in names
        }  # fmt: skip

    g, d = _block(doc, "gateway"), _block(doc, "direct")
    paths = (("gateway", g), ("direct", d))
    for name, block in paths:
        add("V1", NOT_RUN, _sends_differ(block, name))

    gap = doc.get("t0_gap_ms")
    if not _fin(gap):
        add("V2", EASIER, ["how far apart its two loops started is not known"])
    elif abs(gap) > SHARED_T0_GAP_MAX_MS:
        add("V2", EASIER, [f"its two loops started {gap:g} ms apart (> {SHARED_T0_GAP_MAX_MS:g})"])

    for name, block in paths:
        sat, lag = block.get("client_saturated_count"), block.get("send_lag_p99_ms")
        if not _num(sat):
            add("V5", INVALID, [f"{name} path: no client_saturated_count"])
            sat = 0
        behind = client_behind(int(sat), float(lag) if _fin(lag) else None, SEND_LAG_P99_MS)
        add("V5", INVALID, [f"{name} path: {w}" for w in behind])
    generator = _block(doc, "generator")
    missing, cpu = generator.get("missing"), generator.get("cpu_pct")
    if not isinstance(missing, list) or not isinstance(cpu, list):
        add("V5", INVALID, ["no record of the client's CPU"])
    else:
        add("V5", INVALID, missing)
        if not all(_fin(v) for v in cpu):
            add("V5", INVALID, ["a slice of the client's CPU is not a finite number"])
        if gen_cpu_at_limit([v for v in cpu if _num(v)]):
            add("V5", INVALID, ["the client sat at its CPU limit"])
    # The direct client's own handshakes, which (b) leaves out: where the client did not
    # record what that needs, they are still in the direct figure, so (b) is only easier.
    add("V5", EASIER, handshake_faults(d, "b_ttft"))

    # A window that ran without a count of a path's measured requests is not 0 of 0, which the
    # other windows would carry within the limit: (b) is not run, as with its `sends` missing
    # (V1). The operator's strict-side reading of "missing data never counts as a pass", not
    # a new approved check; `shared_rep` always records the counts.
    rates = {name: not_ok_counts(block) for name, block in paths}
    for name, (_, total) in rates.items():
        if total <= 0:
            add("V6", NOT_RUN, [f"the {name} path's measured requests are not counted"])

    shares = [block.get("cached_prompt_fraction") for _, block in paths]
    # A share that is not a finite number is a missing one, never one within the limits.
    easier, invalid = cache_guards(tag, *(v if _fin(v) else None for v in shares))
    found["V7"] += [{"effect": EASIER, "why": w} for w in easier]
    found["V7"] += [{"effect": INVALID, "why": w} for w in invalid]

    gc, dc = _block(g, "connections"), _block(d, "connections")
    g_new, d_new = gc.get("upstream_new_in_window"), dc.get("new_in_window")
    g_req, d_req = gc.get("requests_in_window"), dc.get("requests_in_window")
    for what, v in (("the gateway's upstream", g_new), ("the direct path's", d_new)):
        if not _fin(v):
            add("V8", INVALID, [f"no count of {what} new connections"])
    if not _num(g_req) or not _num(d_req) or not d_req:
        add("V8", INVALID, ["no count of its requests: its new connections not compared"])
    elif _fin(d_new):
        reopened = direct_reopened(tag, g_new, d_new, int(g_req), int(d_req))
        found["V8"] += [{"effect": EASIER, "why": w} for w in reopened]

    idle = doc.get("gateway_idle_before_s")
    if not _fin(idle):
        add("V9", EASIER, ["how long the gateway had no load before it is not known"])
    elif idle < SHARED_GATEWAY_IDLE_MIN_S:
        add("V9", EASIER, [
            f"the gateway had no load for {idle:g} s before it (< {SHARED_GATEWAY_IDLE_MIN_S:g})"
        ])  # fmt: skip

    # One event loop, its lag reported once per path: the larger of the two.
    lag_of = [_block(block, "loop_lag_ms").get("p99") for _, block in paths]
    lags = [float(x) for x in lag_of if _fin(x)]
    beside = _block(direct or {}, "loop_lag_ms").get("p99")
    if len(lags) < len(paths):
        add("V10", INVALID, ["no loop-lag figure for its client"])
    if not _fin(beside):
        add("V10", INVALID, [
            f"no loop-lag figure for the direct window of rep {doc.get('after_rep')}"
        ])  # fmt: skip
    elif len(lags) == len(paths) and max(lags) > beside + SHARED_LOOP_LAG_ASYM_MS:
        add("V10", EASIER, [
            f"its client's loop lag p99 {max(lags)} ms > the direct window's of rep"
            f" {doc.get('after_rep')} {beside} ms + {SHARED_LOOP_LAG_ASYM_MS:g} ms"
        ])  # fmt: skip

    stats = _block(doc, "observer").get("stats_missing")
    if not isinstance(stats, list):
        add("V11", INVALID, ["no record of the gateway container's CPU samples"])
    else:
        add("V11", INVALID, stats)

    out: dict[str, dict[str, Any]] = {v: {"ok": not found[v], "found": found[v]} for v in names}
    for v in ("V3", "V4"):
        out[v]["by"] = THE_DRIVERS
    out["V6"] = {
        "ok": not any(_over_errors(*r) for r in rates.values()),
        "found": found["V6"],
        "not_ok": {name: {"not_ok": n, "measured": total} for name, (n, total) in rates.items()},
        "judged": "over all the windows together (gates.b.errors)",
    }
    if rehearsal:
        for v in ("V7", "V10"):
            out[v]["applied"] = False
    return out


# The checks whose "invalid" inputs an error count depends on: the client, and the gateway
# container's CPU record. As in (a) and (c), whose error misses only their own path's client
# or missing measurements make invalid: the cache, connection and loop-lag guards (V7, V8,
# V10) are the TTFT comparison's.
ERROR_COUNT_CHECKS = ("V5", "V11")


def _found(
    checks: Mapping[str, Mapping[str, Any]], effect: str, only: Sequence[str] | None = None
) -> list[str]:
    """The reasons with one effect in a window's checks (`only`: in these of them), without
    those the rehearsal only records."""
    return [
        f["why"]
        for v, c in checks.items()
        if c.get("applied") is not False and (only is None or v in only)
        for f in c["found"]
        if f["effect"] == effect
    ]


@dataclass(frozen=True)
class RuleB:
    """Rule (b) as the shared windows read it (`judge_shared`)."""

    gate: dict[str, Any]  # gates["b"]
    beside: dict[str, Any]  # gates["b_beside"]: recorded, never judged
    windows: list[dict[str, Any]]  # the attempt's `shared`, each with its `checks`
    bound: float | None
    ttft_miss: str | None
    error_misses: list[str]
    not_run: list[str]
    sent_as_planned: bool  # every window ran, sent what it was given and has its counts
    invalid: list[str]
    errors_invalid: list[str]  # those of `invalid` an error count depends on
    easier: list[str]
    product: list[str]
    d_ms: list[float | None]  # G_S,i - D_S',i, unrounded (the noise rule)
    rate_5xx: float

    def state(self) -> str:
        """(b)'s state before the noise rule. Without its three figures it is not run, but
        the error limit stands alone: a path over it (none of its requests ended ok, say)
        misses although it has no TTFT, when every window ran, sent what it was given and
        has its counts. And a miss of it stands on its own inputs (`ERROR_COUNT_CHECKS`),
        whatever makes the TTFT comparison invalid."""
        if self.not_run and not (self.error_misses and self.sent_as_planned):
            return NOT_RUN
        if self.error_misses and not self.errors_invalid:
            return "miss"
        return judged([*self._ttft(), *self.error_misses], self.invalid, self.easier)

    def _ttft(self) -> list[str]:
        return [self.ttft_miss] if self.ttft_miss else []

    def standing(self) -> list[str]:
        """The misses a "miss" state stands on: the TTFT one only on valid inputs."""
        return [*([] if self.invalid else self._ttft()), *self.error_misses]


def judge_shared(
    windows: Sequence[Mapping[str, Any]],
    summaries: Sequence[Mapping[str, RunSummary]],
    directs: Mapping[int, Mapping[str, Any]],
    *,
    rehearsal: bool,
) -> RuleB:
    """Rule (b) from the shared windows' records (`m4_items_load.shared_rep`) and each
    path's summary of each, in the same order: G_S TTFT p95 <= D_S' TTFT p95 +
    `GATEWAY_BUDGET_MS`, each path's figure its windows' p95s combined as G and D are
    (`estimate`): G_S as measured; D_S' without the direct test client's own handshakes
    (the window's `b_ttft`, `direct_b_ttft`; never above the summary's);
    each path's measured requests that did not end ok <= `MAX_ERROR_RATE` over the windows.
    `directs`: the separate direct repetitions by number (V10). In the rehearsal (one
    window) both are recorded, not gated."""
    want = REHEARSAL_SHARED_WINDOWS if rehearsal else SHARED_WINDOWS
    not_run: list[str] = []
    if len(windows) != want:
        not_run.append(f"{len(windows)} shared windows, not {want}")
    # Summaries that do not pair with the windows one to one belong to none of them.
    by_window = list(summaries) if len(summaries) == len(windows) else [{}] * len(windows)
    judged_windows: list[dict[str, Any]] = []
    p95s: dict[str, list[float | None]] = {"gateway": [], "direct": []}
    direct_whole: list[float | None] = []
    product: list[str] = []
    invalid: list[str] = []
    errors_invalid: list[str] = []
    easier: list[str] = []
    sent_as_planned = len(windows) == want
    for doc, by_path in zip(windows, by_window, strict=True):
        after = doc.get("after_rep")
        direct = directs.get(after) if isinstance(after, int) else None
        checks = shared_checks(doc, direct, rehearsal=rehearsal)
        judged_windows.append({**doc, "checks": checks})
        tag = f"shared window {doc.get('index')}"
        events = _block(doc, "observer").get("product_events") or []
        product += [f"{tag}: {e}" for e in events] + _found(checks, PRODUCT_EVENT)
        unsent = _found(checks, NOT_RUN)
        not_run += unsent
        invalid += _found(checks, INVALID)
        errors_invalid += _found(checks, INVALID, ERROR_COUNT_CHECKS)
        easier += _found(checks, EASIER)
        ran = doc.get("ran") is True
        sent_as_planned = sent_as_planned and ran and not unsent
        for path, values in p95s.items():
            v = _p95(by_path.get(path), "ttft_p95_ms") if ran else None
            if path == "direct":
                direct_whole.append(v)
                own = _f(_block(_block(doc, path), "b_ttft").get("p95_ms"))
                if v is not None and own is not None:  # without it: a fault of V5
                    v = min(v, own)
            values.append(v)
            if v is None:
                not_run.append(f"{tag}: no TTFT p95 on the {path} path")
    ran_windows = [w for w in windows if w.get("ran") is True]
    rates = {}
    for path in p95s:
        pairs = [not_ok_counts(_block(w, path)) for w in ran_windows]
        rates[path] = (sum(n for n, _ in pairs), sum(t for _, t in pairs))
    error_misses = [
        f"(b) {path} requests not ok in the shared windows {n} of {t} > {MAX_ERROR_RATE}"
        for path, (n, t) in rates.items()
        if ran_windows and _over_errors(n, t)
    ]
    gs, ds = estimate(p95s["gateway"]), estimate(p95s["direct"])
    if (gs is None or ds is None) and not not_run:
        not_run.append("a shared window's TTFT p95 is not positive")
    errors = {
        path: {"not_ok": n, "measured": t, "rate": round(n / t, 6) if t else None}
        for path, (n, t) in rates.items()
    }
    gate: dict[str, Any] = {"value": None, "bound": None, "pass": False}
    bound = ttft_miss = None
    if not not_run and gs is not None and ds is not None:
        bound = float(ds["mean"]) + GATEWAY_BUDGET_MS
        gate, ttft_miss = _check("(b) gateway TTFT p95", gs, bound, "<=")
        ttft_miss = _names_direct(ttft_miss)
        gate["direct"] = ds["mean"]
        whole = estimate(direct_whole)
        gate["direct_as_measured"] = None if whole is None else whole["mean"]
    gate["pass"] = gate["pass"] and not error_misses
    gate.update(
        gated=not rehearsal,
        windows=len(ran_windows),
        errors={**errors, "bound": MAX_ERROR_RATE, "pass": bool(ran_windows) and not error_misses},
    )
    if not_run:
        gate["not_run"] = not_run
    return RuleB(
        gate=gate,
        beside=shared_beside(ran_windows),
        windows=judged_windows,
        bound=bound,
        ttft_miss=ttft_miss,
        error_misses=error_misses,
        not_run=not_run,
        sent_as_planned=sent_as_planned,
        invalid=invalid,
        errors_invalid=errors_invalid,
        easier=easier,
        product=product,
        d_ms=[_minus(x, y) for x, y in zip(p95s["gateway"], p95s["direct"], strict=True)],
        rate_5xx=gateway_5xx_rate(_block(w, "gateway") for w in ran_windows),
    )


def shared_beside(windows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What is recorded beside (b), never judged: per shared window the gateway's own TTFT
    timer (its request log, exact; it cannot see the time before its handler starts) and
    each path's TTFT p95 per pass (one pass regularly slower would not cancel exactly);
    and c2's form from the shared windows."""
    gws = {i: dict(_block(w, "gateway")) for i, w in enumerate(windows)}
    directs = {i: dict(_block(w, "direct")) for i, w in enumerate(windows)}
    g2, d2, missing = c2_figures(gws, directs)
    g_ms, d_ms = (None if e is None else e["mean"] for e in (g2, d2))
    per_window = []
    for w in windows:
        g, d = _block(w, "gateway"), _block(w, "direct")
        per_window.append(
            {
                "index": w.get("index"),
                "gateway_own_ttft_ms": _block(_block(g, "upstream_timing"), "log").get(
                    "ttft_ms", NOT_AVAILABLE
                ),
                "pass_ttft_p95_ms": {
                    "gateway": g.get("pass_ttft_p95_ms"),
                    "direct": d.get("pass_ttft_p95_ms"),
                },
            }
        )
    return {
        "judged": False,
        "windows": per_window,
        "c2_form": {
            "gateway": g_ms,
            "direct": d_ms,
            "diff_ms": _rounded(_minus(g_ms, d_ms)),
            "not_measured": missing,
        },
    }


def separate_form(
    g: Mapping[str, Any],
    d: Mapping[str, Any] | None,
    directs: Mapping[int, Mapping[str, Any]],
) -> dict[str, Any]:
    """Rule (b)'s windows until 2026-12-24: the separate windows' G TTFT p95 less D's,
    combined as before, D without the direct test client's own handshakes as in (b)
    (`direct_b_ttft`; as measured, with a `note`, when a repetition has no such figure; it
    stays beside it, `direct_as_measured`). Recorded, never judged. Over the budget (`over`), C10's
    result line names it: it is the one sign of a gateway fault that shows only at the full
    rate, which the gateway does not carry in a shared window."""
    gt, whole = g.get("ttft_p95_ms"), None if d is None else d.get("ttft_p95_ms")
    out: dict[str, Any] = {"judged": False, "gateway": None, "direct": None, "diff_ms": None,
                           "budget_ms": GATEWAY_BUDGET_MS, "over": None}  # fmt: skip
    if d is None or gt is None or whole is None:
        out["note"] = "no TTFT on a path of the separate windows"
        return out
    own, note = a_ttft_figure(directs, d, record="b_ttft", rule="it")
    faults = [
        f"rep {n}: {f}" for n, r in sorted(directs.items()) for f in handshake_faults(r, "b_ttft")
    ]
    if note or faults:
        out["note"] = note or "; ".join(faults)
    dt_ = own or whole
    out["direct_as_measured"] = whole["mean"]
    gate, over = _check("", gt, float(dt_["mean"]) + GATEWAY_BUDGET_MS, "<=")
    out.update(
        gateway=gate["value"],
        direct=dt_["mean"],
        diff_ms=_rounded(gate["value"] - float(dt_["mean"])),
        over=over is not None,
    )
    return out


WITHOUT_OWN_HANDSHAKES = " without its client's own handshakes"


def _names_direct(miss: str | None) -> str | None:
    """(b)'s or c2's miss line, saying which direct figure its bound is made of."""
    return None if miss is None else f"{miss} (the direct path's{WITHOUT_OWN_HANDSHAKES})"


def separate_form_line(attempt: Mapping[str, Any]) -> str | None:
    """What C10's result line says of the separate windows' form when it is over 10 ms."""
    sep = (attempt.get("gates") or {}).get("b_separate_windows") or {}
    if sep.get("over") is not True:
        return None
    own = "" if sep.get("note") else WITHOUT_OWN_HANDSHAKES
    return (
        f"the separate windows' gateway TTFT p95 is {sep['diff_ms']:.3f} ms over the direct"
        f" path's{own} (over {GATEWAY_BUDGET_MS:g} ms), at the full request rate: shown, never"
        " judged; rule (b) reads the shared windows, where the gateway carries about half"
        " that rate, so this is the one sign of a gateway fault only at the full rate"
    )


# ---------------------------------------------------------------------------- the bare arm B


@dataclass(frozen=True)
class BareArm:
    """The bare arm B's measurements as the verdict reads them (`m4_items_load.run_attempt`).

    - `docs`: B's repetition records by repetition number (`m4_items_load.bare_rep`: its
      faults, figures, its longest all-stream chunk gap, the engine cgroup's
      `nr_throttled` rise as the pod sampler reads it (`cgroup`), the guard's and
      sampler's read of its window);
    - `summaries`: the bench summary of each B repetition that printed one;
    - `tables`: B's per-request rows by repetition (`m4_c10_direct.REQUEST_FIELDS`), and
      `direct_tables` the paired direct repetitions' (for the request ids);
    - `planned`: each repetition's measured requests (not warm-up) as planned: request id
      -> the completion tokens it must return (its `max_tokens` when it asks for exactly
      that many with `ignore_eos`, else None). Its keys are the B repetitions planned;
    - `preflight`: B's preflight faults by cause (`m4_items_load.bare_preflight`:
      {"client": [...], "other": [...]}, and "product" when no ready replica was found
      for it (the pod missing); each preflight runs once): `client` on the attempt that
      follows it only, `other` and `product` on every attempt
      (`m4_items_load.bare_inputs`); None: none to judge."""

    docs: Mapping[int, Mapping[str, Any]]
    summaries: Mapping[int, RunSummary]
    tables: Mapping[int, Any]
    direct_tables: Mapping[int, Any]
    planned: Mapping[int, Mapping[str, int | None]]
    preflight: Mapping[str, Sequence[str]] | None = None


# `m4_items_load.bare_rep`'s fault when no replica was ready for a B repetition: the pod
# changed or missing, a product event (not B's test client).
BARE_NO_REPLICA = "no ready replica for the bare arm"
# The kinds of stall and compile sign `m4_pod_checks.bare_window_summary` counts in B's
# window (`loom_poolmgr.podlogs.compiles_after`): any one is class (3), a product event.
SIGN_KINDS = ("guard_signs", "stall_seconds", "compiler_seconds", "files", "files_not_listed")


def bare_cpu_at_limit(cpu_pct: Sequence[float]) -> bool:
    """B's client at its CPU limit: `BARE_CPU_RUN` slices of 5 s in a row at
    `BARE_CPU_AT_LIMIT_PCT` or more (class (1))."""
    run = 0
    for v in cpu_pct:
        run = run + 1 if v >= BARE_CPU_AT_LIMIT_PCT else 0
        if run >= BARE_CPU_RUN:
            return True
    return False


def measured_rows(table: Any) -> list[dict[str, Any]] | None:
    """A per-request table's measured rows (not warm-up) as dicts; None when it is not a
    table (no fields or rows)."""
    if not isinstance(table, dict):
        return None
    fields, rows = table.get("fields"), table.get("rows")
    if not isinstance(fields, list) or not isinstance(rows, list):
        return None
    out = []
    for row in rows:
        if not isinstance(row, list) or len(row) < len(fields):
            continue
        doc = dict(zip(fields, row, strict=False))
        if doc.get("warmup") is False:
            out.append(doc)
    return out


def _answered(row: Mapping[str, Any]) -> bool:
    """A measured request B got an answer to: ok, with its send, first-token and end times
    and an integer token count. Anything else (not ok, a time or the count missing) is
    failed: counted as never answered by the bounding rule."""
    tokens = row.get("completion_tokens")
    if row.get("status") != "ok":
        return False
    if not all(_num(row.get(k)) for k in ("sent_ms", "first_token_ms", "done_ms")):
        return False
    return isinstance(tokens, int) and not isinstance(tokens, bool)


def _short(row: Mapping[str, Any], want: int | None) -> bool:
    """An answered request with fewer tokens than it asked for (`want`: its `max_tokens`
    when it asks for exactly that many with `ignore_eos`): a class (2) reason on its own,
    never counted as never answered (P3 (ii), the package's "each failed or missing B
    request")."""
    return want is not None and int(row["completion_tokens"]) < want


def _p95_with_slowest(values: Sequence[float], slowest: int) -> float | None:
    """The p95 (numpy's linear interpolation, as the bench's summaries) of `values` plus
    `slowest` values slower than any: None (no bound) when the p95 reaches one of them."""
    vals = sorted(values)
    n = len(vals) + slowest
    if n == 0:
        return None
    rank = 0.95 * (n - 1)
    lo = math.floor(rank)
    hi = min(lo + 1, n - 1)
    if hi >= len(vals):
        return None
    return vals[lo] + (vals[hi] - vals[lo]) * (rank - lo)


def bare_wire_summary(summary: RunSummary, table: Any) -> tuple[RunSummary | None, dict[str, Any]]:
    """One B repetition's summary with its TTFT timed from the wire (`BARE_TTFT_FROM`): the
    summary's other figures as they are, its `ttft_ms` the distribution of each request of
    its TTFT population (measured, ok, with a first token) at first token − wire −
    `BARE_ROW_ROUNDING_MS`. Returns (the summary, its record), or (None, the record with
    its `problem`) when the rows cannot give it: no table, a population that is not the
    summary's, or a request without a finite wire time not before its send."""
    rec: dict[str, Any] = {"send_p95_ms": summary.ttft_ms.p95}
    rows = measured_rows(table)
    if rows is None:
        return None, {**rec, "problem": "no per-request rows"}
    pop = [r for r in rows if r.get("status") == "ok" and r.get("first_token_ms") is not None]
    if len(pop) != summary.ttft_ms.n:
        return None, {
            **rec,
            "problem": f"{len(pop)} requests in the rows' TTFT population, the summary's"
            f" {summary.ttft_ms.n}",
        }
    values: list[float] = []
    missing = 0
    for r in pop:
        first, wire, sent = _f(r.get("first_token_ms")), _f(r.get("wire_ms")), _f(r.get("sent_ms"))
        if (
            first is None
            or wire is None
            or sent is None
            or not (math.isfinite(first) and math.isfinite(wire) and math.isfinite(sent))
            or wire < sent
        ):
            missing += 1
            continue
        values.append(first - wire - BARE_ROW_ROUNDING_MS)
    if missing:
        return None, {
            **rec,
            "problem": f"{missing} of {len(pop)} measured requests have no wire time (or one"
            " before their send, or not finite)",
        }
    dist = Distribution.of(values)
    return summary.model_copy(update={"ttft_ms": dist}), {**rec, "wire_p95_ms": dist.p95}


def wire_timed(bare: BareArm) -> tuple[BareArm, dict[str, Any]]:
    """B with each repetition's TTFT timed from the wire (`bare_wire_summary`), and the
    record the attempt keeps (`gates.bare.ttft_timed_from`). A repetition whose rows cannot
    give it keeps its send-timed summary and gets a test-client fault (`BARE_NO_WIRE`) in
    its record's faults, which `bare_validity` reads as class (1): never a pass. Nothing
    else of B changes."""
    summaries = dict(bare.summaries)
    docs = dict(bare.docs)
    reps: dict[str, Any] = {}
    for rep_no in sorted(bare.summaries):
        new, rec = bare_wire_summary(bare.summaries[rep_no], bare.tables.get(rep_no))
        reps[str(rep_no)] = rec
        if new is not None:
            summaries[rep_no] = new
        elif rep_no in docs:
            doc = dict(docs[rep_no])
            doc["faults"] = [*(doc.get("faults") or []), f"{BARE_NO_WIRE}: {rec['problem']}"]
            docs[rep_no] = doc
    record = {
        "from": BARE_TTFT_FROM,
        "decided_on": BARE_TTFT_FROM_DECIDED_ON,
        "rounding_taken_ms": BARE_ROW_ROUNDING_MS,
        "reps": reps,
    }
    return replace(bare, summaries=summaries, docs=docs), record


def bare_rep_bound(
    summary: RunSummary | None, table: Any, planned: Mapping[str, int | None]
) -> dict[str, Any]:
    """One B repetition's figures for the bounds of (a) and (c). Complete (every planned
    measured request in its rows once, answered: ok, with its times and tokens): its
    summary's own TTFT p95, TPOT p95 and output tok/s. Otherwise the figures that most
    favour the platform (the package's bounding rule, approved 2026-12-13): each failed or missing
    request (not ok, a time or its token count missing, its id absent or not exactly once)
    counted as never answered, its TTFT and TPOT with no upper bound (so the p95 is None,
    no bound, once it reaches one) and no tokens for tok/s; recomputed from the rows (the
    bench's definitions: TTFT = first token - send, TPOT = (end - first token) / (tokens
    - 1)), plus the rows' rounding, and never below the summary's own (a figure that
    favours the platform). A short request (answered, fewer tokens than asked) counts with
    its measured TTFT, TPOT (from 2 tokens) and its actual tokens: never as never answered
    (P3 (ii)); `short` counts them for `bare_validity`'s class (2) reason. `complete`:
    answered and not short; `incomplete`: never answered."""
    n = len(planned)
    out: dict[str, Any] = {"planned": n, "complete": 0, "short": 0, "incomplete": n}
    rows = measured_rows(table)
    if summary is None or rows is None:
        return {**out, "ttft_p95_ms": None, "tpot_p95_ms": None, "output_tok_s": 0.0}
    by_id: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_id.setdefault(str(r.get("request_id")), []).append(r)
    ttfts: list[float] = []
    tpots: list[float] = []
    tokens = 0
    answered = short = 0
    for rid, want in planned.items():
        found = by_id.get(rid) or []
        if len(found) != 1 or not _answered(found[0]):
            continue
        r = found[0]
        answered += 1
        short += _short(r, want)
        sent, first, done = float(r["sent_ms"]), float(r["first_token_ms"]), float(r["done_ms"])
        n_tok = int(r["completion_tokens"])
        tokens += n_tok
        # TTFT from the wire (`BARE_TTFT_FROM`); a row without a usable wire time keeps its
        # send (the larger value: the bound favours the platform, as the rule's bounding
        # does, and `wire_timed` has already made that repetition a test-client fault).
        wire = _f(r.get("wire_ms"))
        start = wire if wire is not None and math.isfinite(wire) and wire >= sent else sent
        ttfts.append(first - start)
        if n_tok >= 2:
            tpots.append((done - first) / (n_tok - 1))
    out.update(complete=answered - short, short=short, incomplete=n - answered)
    s_ttft, s_tpot = summary.ttft_ms.p95, summary.tpot_ms.p95
    s_tok = summary.throughput.output_tok_s
    if answered == n:  # none lost: the summary's own figures, as G's and D's
        return {**out, "ttft_p95_ms": s_ttft, "tpot_p95_ms": s_tpot, "output_tok_s": s_tok}
    slowest = n - answered

    def upper(values: list[float], own: float | None) -> float | None:
        p = _p95_with_slowest(values, slowest)
        if p is None:
            return None
        return max(p + BARE_ROW_ROUNDING_MS, own if own is not None else p)

    tok = tokens / summary.window_s if summary.window_s > 0 else 0.0
    return {
        **out,
        "ttft_p95_ms": upper(ttfts, s_ttft),
        "tpot_p95_ms": upper(tpots, s_tpot),
        "output_tok_s": min(tok, s_tok),
    }


_FIG_KEYS = ("ttft_p95_ms", "tpot_p95_ms", "output_tok_s")


def bare_figures(bare: BareArm) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """B's combined figures for the bounds (`source` "measured": every repetition
    complete, `path_figures` of its summaries, as G's and D's; "bounded": the geometric
    mean of `bare_rep_bound`'s figures, None for TTFT or TPOT (no bound) when any
    repetition has none, 0 for tok/s (no bound) when any has no tokens; None: no
    repetition planned), B's figures as read (`as_read`: `path_figures` of its summaries
    when every planned repetition printed one, else None each; equal to the figures when
    "measured"), and each repetition's bound record."""
    reps = sorted(bare.planned)
    per = [
        {"rep": r, **bare_rep_bound(bare.summaries.get(r), bare.tables.get(r), bare.planned[r])}
        for r in reps
    ]
    if not reps:
        return {"source": None}, per
    as_read: dict[str, float | None] = dict.fromkeys(_FIG_KEYS)
    f = None
    if all(r in bare.summaries for r in reps):
        f = path_figures([bare.summaries[r] for r in reps])
        for key in _FIG_KEYS:
            e = f[key]
            as_read[key] = None if e is None else float(e["mean"])
    if f is not None and all(p["incomplete"] == 0 for p in per):
        return {"source": "measured", **as_read, "as_read": dict(as_read), "estimates": f}, per

    def combined(key: str) -> float | None:
        vals = [p[key] for p in per]
        if key == "output_tok_s":
            if any(v is None or v <= 0 for v in vals):
                return 0.0
        elif any(v is None for v in vals):
            return None
        e = estimate(vals)
        return None if e is None else float(e["mean"])

    return {
        "source": "bounded",
        **{key: combined(key) for key in _FIG_KEYS},
        "as_read": as_read,
    }, per


# For each measured request id, B's row must hold what the paired direct row holds (the
# package's identity check: the same load, so no number): the scheduled time, the prompt
# tokens and the completion tokens on every id found once in both tables, as the package
# words it ("for any of them B's scheduled time, prompt tokens or completion tokens not
# equal to the paired direct row's"; P1). So a measured request the direct path failed
# (its tokens not B's) makes (a) and (c) not measured: a pass of them needs every paired
# direct request answered as B's was, inside the unchanged 1% error limit (a stricter
# form than the build's earlier both-ok reading, which the package does not hold).
SAME_LOAD_FIELDS = ("scheduled_ms", "prompt_tokens", "completion_tokens")


def same_load(b_table: Any, d_table: Any) -> dict[str, Any]:
    """B's measured rows against the paired direct repetition's, request id by request id:
    `compared` ids found once in each, `differ` those whose `SAME_LOAD_FIELDS` are not all
    equal (exactly: an identity), `by_field` how many differ in each field, `examples` the
    first 5 such ids, `readable` False when a table is missing (nothing compared). The ids
    themselves are `bare_validity`'s other check."""
    b_rows, d_rows = measured_rows(b_table), measured_rows(d_table)
    if b_rows is None or d_rows is None:
        return {"readable": False, "compared": 0, "differ": 0, "by_field": {}, "examples": []}
    b_by: dict[str, list[dict[str, Any]]] = {}
    d_by: dict[str, list[dict[str, Any]]] = {}
    for rows, by in ((b_rows, b_by), (d_rows, d_by)):
        for r in rows:
            by.setdefault(str(r.get("request_id")), []).append(r)
    by_field = dict.fromkeys(SAME_LOAD_FIELDS, 0)
    examples: list[str] = []
    compared = differ = 0
    for rid in sorted(set(b_by) & set(d_by)):
        if len(b_by[rid]) != 1 or len(d_by[rid]) != 1:
            continue
        compared += 1
        b_row, d_row = b_by[rid][0], d_by[rid][0]
        bad = [f for f in SAME_LOAD_FIELDS if b_row.get(f) != d_row.get(f)]
        for f in bad:
            by_field[f] += 1
        if bad:
            differ += 1
            if len(examples) < 5:
                examples.append(rid)
    return {"readable": True, "compared": compared, "differ": differ, "by_field": by_field,
            "examples": examples}  # fmt: skip


def no_first_token(table: Any) -> bool:
    """A per-request table whose measured rows (not warm-up) hold no first token: nothing
    for the longest all-stream chunk gap to measure (`m4_c10_bare.longest_chunk_gap_ms` is
    None then). False for a table that cannot be read (the figure is then missing)."""
    rows = measured_rows(table)
    return rows is not None and not any(_num(r.get("first_token_ms")) for r in rows)


def _ids(table: Any) -> list[str] | None:
    rows = measured_rows(table)
    return None if rows is None else sorted(str(r.get("request_id")) for r in rows)


def _f(v: Any) -> float | None:
    return float(v) if _num(v) else None


def _coverage(gs: Any, rep: int) -> list[str]:
    """Why the compile guard or the pod sampler does not cover B's window (class (2)), from
    `m4_items_load.bare_window`'s read; [] when both cover it."""
    tag = f"rep {rep} (bare)"
    if not isinstance(gs, Mapping) or gs.get("read") is not True:
        err = gs.get("error") if isinstance(gs, Mapping) else None
        return [f"{tag}: the compile guard's and the sampler's lines were not read ({err})"]
    out = [f"{tag}: {p}" for p in gs.get("problems") or []]
    window = gs.get("window")
    w = (
        float(window[1]) - float(window[0])
        if isinstance(window, list) and len(window) == 2 and all(_num(x) for x in window)
        else None
    )
    if w is None or w <= 0:
        return [*out, f"{tag}: no window to check the guard's and the sampler's cover"]
    s = gs.get("sampler") or {}
    lines = _f(s.get("s_lines"))
    if lines is None or lines < BARE_SAMPLER_MIN_LINES_FRACTION * w:
        out.append(
            f"{tag}: the pod sampler wrote {lines} lines in a {w:g} s window (fewer than"
            f" {BARE_SAMPLER_MIN_LINES_FRACTION:g} a second): it does not cover the window"
        )
    # Lines alone do not show that a stall could be seen (audit finding F30): too few on
    # which the stall sign could be read, or no count of them (a read by an older
    # `m4_pod_checks`), is a window not covered, never a window without a stall. A blind run
    # too short to fail the count still passes (`BARE_SAMPLER_MIN_LINES_FRACTION`'s note).
    seen = s.get("stall_readable_lines")
    if not _fin(seen):
        out.append(
            f"{tag}: the pod sampler's lines on which a stall could be seen were not counted:"
            " stalls not measured, it does not cover the window"
        )
    elif seen < BARE_SAMPLER_MIN_LINES_FRACTION * w:
        out.append(
            f"{tag}: a stall could be seen on only {seen} of the pod sampler's lines in a"
            f" {w:g} s window (fewer than {BARE_SAMPLER_MIN_LINES_FRACTION:g} a second; lines"
            f" with a GPU utilisation: {s.get('gpu_util_lines')}, with the engine's metrics:"
            f" {s.get('vllm_lines')}): stalls not measured, it does not cover the window"
        )
    gap = _f(s.get("max_gap_s"))
    if gap is None or gap > BARE_SAMPLER_MAX_GAP_S:
        out.append(
            f"{tag}: the pod sampler's longest gap between lines in the window (its edges"
            f" included) is {gap} s (more than {BARE_SAMPLER_MAX_GAP_S:g} s, or not read): it"
            " does not cover the window"
        )
    g = gs.get("guard") or {}
    want = math.floor(w / BARE_GUARD_SUMMARY_EVERY_S)
    summaries = _f(g.get("summaries_in_window"))
    if g.get("started_before") is None:
        out.append(f"{tag}: the compile guard did not start before the window")
    if g.get("stopped_in_window") is not False:
        out.append(f"{tag}: the compile guard stopped in the window, or that is not known")
    if summaries is None or summaries < want:
        out.append(
            f"{tag}: the compile guard wrote {summaries} summary lines in the window (fewer"
            f" than {want}, one per {BARE_GUARD_SUMMARY_EVERY_S:g} s): it does not cover it"
        )
    g_gap = _f(g.get("max_gap_s"))
    if g_gap is None or g_gap > BARE_GUARD_MAX_GAP_S:
        out.append(
            f"{tag}: the compile guard's longest gap between summary lines in the window (its"
            f" edges included) is {g_gap} s (more than {BARE_GUARD_MAX_GAP_S:g} s, or not"
            " read): it does not cover the window"
        )
    return out


def _signs(gs: Any) -> tuple[bool, dict[str, Any] | None]:
    """The stall and compile signs of a window read (`m4_items_load.bare_window`): (read,
    the signs when counted). Read means the read was made (`read` True)."""
    if not isinstance(gs, Mapping) or gs.get("read") is not True:
        return False, None
    signs = gs.get("signs")
    if not isinstance(signs, Mapping) or not _num(signs.get("total")):
        return True, None
    return True, dict(signs)


def bare_validity(
    bare: BareArm,
    directs: Mapping[int, Mapping[str, Any]],
    path_reps: Iterable[int] = (),
) -> dict[str, Any]:
    """B's validity, in the package's three classes (approved 2026-12-13), and B's
    figures for the bounds (`bare_figures`). Returns {"client": class (1) reasons (an
    invalid input), "other": class (2) reasons ((a) and (c) not measured where they would
    pass), "incomplete": those of "other" that only say a repetition's measured requests
    failed or are missing (B incomplete), "product": class (3) and the pod missing (product
    events), "figures", "reps"}.
    `directs` are the direct path's repetition records by repetition (the pairs);
    `path_reps` the gateway path's repetition numbers. A repetition of either path with no
    B repetition planned is one B did not run (class (1)), so B's mean never stands on
    fewer repetitions than G's and D's (`m4_items_load.bare_inputs` plans them all)."""
    client: list[str] = []
    other: list[str] = []
    # The class (2) reasons that only say B is incomplete (failed or missing measured
    # requests), also in `other`: the noise rule's one B reason that is not a flagged input,
    # since its approved wording defines B_i "With B incomplete".
    incomplete: list[str] = []
    product: list[str] = []
    figures, per = bare_figures(bare)
    records = []
    if bare.preflight is not None:  # judged here, at the attempt's end (the package)
        client += [str(x) for x in bare.preflight.get("client") or []]
        other += [str(x) for x in bare.preflight.get("other") or []]
        product += [str(x) for x in bare.preflight.get("product") or []]  # the pod missing
    for rep_no in sorted((set(directs) | set(path_reps)) - set(bare.planned)):
        client.append(f"rep {rep_no} (bare): no B repetition planned for it: it did not run")
    for rep_no, bound in zip(sorted(bare.planned), per, strict=True):
        tag = f"rep {rep_no} (bare)"
        doc = bare.docs.get(rep_no)
        if doc is None:
            client.append(f"{tag}: the repetition did not run")
            continue
        faults = [str(x) for x in doc.get("faults") or []]
        # Class (3) first, for every B repetition whose window was read, whether or not it
        # printed a result or a start time (P3 (i), approved): a stall or compile sign there
        # is a product event, judged before any invalid-input reason.
        gs = doc.get("guard_sampler")
        read, signs = _signs(gs)
        if signs is not None and signs["total"] > 0:
            kinds = {k: signs.get(k) for k in SIGN_KINDS if signs.get(k)}
            product.append(f"{tag}: a stall or compile sign in B's window ({kinds})")
        elif read and signs is None:
            other.append(f"{tag}: the stall and compile signs in B's window were not counted")
        for f in faults:
            if f == BARE_NO_REPLICA:
                product.append(f"{tag}: {f} (the pod changed or missing)")
            else:
                client.append(f"{tag}: {f}")
        if rep_no not in bare.summaries:
            if not faults:
                client.append(f"{tag}: no result")
            records.append({"rep": rep_no, "bound": bound})
            continue
        if bound["incomplete"]:
            why_incomplete = (
                f"{tag}: {bound['incomplete']} of {bound['planned']} measured requests failed"
                " or missing"
            )
            other.append(why_incomplete)
            incomplete.append(why_incomplete)
        if bound["short"]:
            other.append(
                f"{tag}: {bound['short']} of {bound['planned']} measured requests short of"
                " their tokens"
            )
        d = directs.get(rep_no)
        rec: dict[str, Any] = {"rep": rep_no, "bound": bound}
        records.append(rec)
        if d is None:
            other.append(f"{tag}: no paired direct repetition: its like-for-like checks not made")
        else:
            bl = _f((doc.get("loop_lag_ms") or {}).get("p99"))
            dl = _f((d.get("loop_lag_ms") or {}).get("p99"))
            rec["loop_lag_p99_ms"] = {"bare": bl, "direct": dl}
            if bl is None or dl is None:
                client.append(f"{tag}: no loop-lag figure for B or its paired direct repetition")
            elif bl > dl + BARE_LOOP_LAG_ASYM_MS:
                client.append(
                    f"{tag}: B's loop lag p99 {bl} ms > the direct generator's {dl} ms +"
                    f" {BARE_LOOP_LAG_ASYM_MS:g} ms"
                )
            bc, dc = _f(doc.get("cached_prompt_fraction")), _f(d.get("cached_prompt_fraction"))
            rec["cached_prompt_fraction"] = {"bare": bc, "direct": dc}
            # B's share is its bench summary's (a required figure, so never cut alone); None
            # means no ok B request reported cached prompt tokens: the engine's answer, as
            # the preflight's "no cached prompt tokens", so class (2), not a client fault.
            if bc is None or dc is None:
                other.append(f"{tag}: no cached prompt share for B or its paired direct one")
            elif dc - bc > BARE_CACHE_FRACTION_GAP:
                other.append(
                    f"{tag}: B's cached prompt share {bc:.4f} is below the direct path's"
                    f" {dc:.4f} by more than {BARE_CACHE_FRACTION_GAP:g}"
                )
            bg, dg = _f(doc.get("longest_chunk_gap_ms")), _f(d.get("longest_chunk_gap_ms"))
            rec["longest_chunk_gap_ms"] = {"bare": bg, "direct": dg}
            if bg is None and no_first_token(bare.tables.get(rep_no)):
                other.append(  # nothing to measure, not the client failing (review, 12-12)
                    f"{tag}: no measured B stream had a first token: B's chunk-gap check not made"
                )
            elif bg is None:
                client.append(f"{tag}: no longest all-stream chunk gap from B's client")
            elif dg is None:
                other.append(
                    f"{tag}: no longest all-stream chunk gap for the paired direct repetition:"
                    " B's chunk-gap check not made"
                )
            elif bg > dg + BARE_CHUNK_GAP_MS:
                other.append(
                    f"{tag}: B's longest all-stream chunk gap {bg} ms is above the paired"
                    f" direct repetition's {dg} ms by more than {BARE_CHUNK_GAP_MS:g} ms"
                )
            be = _f(((doc.get("engine") or {}).get("ttft") or {}).get("mean_ms"))
            de = _f(((d.get("engine") or {}).get("ttft") or {}).get("mean_ms"))
            rec["engine_ttft_mean_ms"] = {"bare": be, "direct": de}
            if be is None or de is None:
                other.append(f"{tag}: no vLLM TTFT mean for B's window or its paired direct one")
            elif be - de > BARE_VLLM_TTFT_MEAN_GAP_MS:
                other.append(
                    f"{tag}: vLLM's TTFT mean in B's window {be} ms is above the paired direct"
                    f" window's {de} ms by more than {BARE_VLLM_TTFT_MEAN_GAP_MS:g} ms"
                )
        b_ids = _ids(bare.tables.get(rep_no))
        d_ids = _ids(bare.direct_tables.get(rep_no))
        same = b_ids is not None and b_ids == d_ids == sorted(bare.planned[rep_no])
        rec["request_ids_same"] = same
        if not same:
            other.append(
                f"{tag}: B's measured request ids are not exactly the paired direct"
                " repetition's (and the plan's)"
            )
        load = same_load(bare.tables.get(rep_no), bare.direct_tables.get(rep_no))
        rec["same_load"] = load
        if not load["readable"]:
            other.append(
                f"{tag}: B's or the paired direct rows not readable: same load not checked"
            )
        elif load["differ"]:
            other.append(
                f"{tag}: {load['differ']} of {load['compared']} measured requests differ from the"
                f" paired direct rows in scheduled time, prompt or completion tokens"
                f" ({load['by_field']}; e.g. {', '.join(load['examples'])})"
            )
        rise = _f((doc.get("cgroup") or {}).get("nr_throttled_rise"))
        rec["nr_throttled_rise"] = rise
        if rise is None:
            other.append(
                f"{tag}: the engine cgroup's nr_throttled (the pod sampler's) was not read"
                " around B's window"
            )
        elif rise < 0:  # not one continuous counter (the cgroup recreated?): rise unknown
            other.append(
                f"{tag}: the engine cgroup's nr_throttled (the pod sampler's) fell by {-rise:g}"
                " across B's window: not one counter, so its rise is not known"
            )
        elif rise > BARE_NR_THROTTLED_RISE_MAX:
            other.append(
                f"{tag}: the engine cgroup's nr_throttled (the pod sampler's) rose by {rise:g}"
                " in B's window"
            )
        other += _coverage(gs, rep_no)
    return {
        "client": client,
        "other": other,
        "incomplete": incomplete,
        "product": product,
        "figures": figures,
        "reps": records,
        # `bare_rep_bound`'s record of every planned repetition, by repetition (the noise
        # rule's B_i when the miss stands on B with its lost requests counted).
        "rep_bounds": {int(p["rep"]): p for p in per},
    }


def _bare_check(
    label: str, e: dict[str, Any] | None, b: float | None, b_read: float | None, *,
    plus: float = 0.0, times: float = 1.0, op: str,
) -> tuple[dict[str, Any], str | None]:  # fmt: skip
    """One comparison of (a) or (c) against B: `<=` against B + `plus`, `>=` against
    `times` x B. A path without a value misses, as before (its own failure, not B's). A
    miss stands only when the path misses against B's figure as read (`b_read`) and
    against B's figure with each failed or missing B request counted as never answered
    (`b`, `bare_figures`; the same figure when B is complete). B without a figure (None,
    or no tokens for `>=`) bounds nothing: no miss, never a pass. A path that misses
    against one and not the other is no miss and no pass (`pass` None): with B
    incomplete, B's reasons then make the rule not measured."""

    def bound_of(x: float | None) -> float | None:
        if op == "<=":
            return None if x is None else x + plus
        return None if x is None or x <= 0 else x * times

    bound, bound_read = bound_of(b), bound_of(b_read)
    if e is None:
        return {"value": None, "bound": _rounded(bound), "pass": False}, f"{label}: no value"
    v = float(e["mean"])
    if bound is None or bound_read is None:
        return {"value": v, "bound": _rounded(bound), "bound_as_read": _rounded(bound_read),
                "pass": None, "bounded": False}, None  # fmt: skip

    def ok(x: float) -> bool:
        return v <= x if op == "<=" else v >= x

    gate = {"value": v, "bound": round(bound, 3), "bound_as_read": round(bound_read, 3)}
    if ok(bound) and ok(bound_read):
        return {**gate, "pass": True}, None
    if not ok(bound) and not ok(bound_read):
        sign = ">" if op == "<=" else "<"
        return {**gate, "pass": False}, f"{label} {v} {sign} {bound:.3f}"
    return {**gate, "pass": None, "misses_on_one_only": True}, None


def against_b(
    prefix: str,
    fig: dict[str, Any],
    b_fig: dict[str, Any],
    rtt_and_more_ms: float,
    labels: Mapping[str, str] | None = None,
    by_key: dict[str, str] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """A path's three comparisons against B (rules (a) and (c)): TTFT p95 <= B's +
    `BARE_TTFT_ALLOWANCE_MS` + `rtt_and_more_ms` (the rule's RTT term, and (c)'s own
    10 ms); TPOT p95 <= B's + `BARE_TPOT_ALLOWANCE_MS`; output tok/s >=
    `BARE_TOK_S_FRACTION` x B's; each against B's figures as read and as bounded
    (`_bare_check`). `labels` replaces a comparison's label in its miss text (rule (a)'s
    TTFT when it reads D', `A_TTFT_LABEL`). Returns the gates and the misses; `by_key`,
    when given, receives each miss text by its gate key (the noise rule's terms)."""
    gates: dict[str, Any] = {"against": "bare"}
    misses: list[str] = []
    as_read = b_fig.get("as_read")
    read: dict[str, Any] = as_read if isinstance(as_read, dict) else b_fig
    checks: tuple[tuple[str, str, float, float, str], ...] = (
        ("ttft_p95_ms", "TTFT p95", BARE_TTFT_ALLOWANCE_MS + rtt_and_more_ms, 1.0, "<="),
        ("tpot_p95_ms", "TPOT p95", BARE_TPOT_ALLOWANCE_MS, 1.0, "<="),
        ("output_tok_s", "output tok/s", 0.0, BARE_TOK_S_FRACTION, ">="),
    )
    for key, label, plus, times, op in checks:
        gates[key], miss = _bare_check(
            prefix + (labels or {}).get(key, label), fig[key], b_fig.get(key), read.get(key),
            plus=plus, times=times, op=op,
        )  # fmt: skip
        if miss:
            misses.append(miss)
            if by_key is not None:
                by_key[key] = miss
    return gates, misses


def rule_b_state(rule_b: RuleB, *, rehearsal: bool) -> str:
    """(b)'s state before the noise rule. The rehearsal records its misses and does not gate
    them, but its window must have run and be valid, as the pair behind c2 must."""
    if not rehearsal:
        return rule_b.state()
    return NOT_RUN if rule_b.not_run else judged([], rule_b.invalid, rule_b.easier)


def judge_attempt(
    attempt: dict[str, Any],
    gw_summaries: Sequence[RunSummary],
    direct_summaries: Sequence[RunSummary],
    *,
    rtt_hist_p95_ms: float,
    raw_rtt: dict[str, Any],
    lab: Any,
    rehearsal: bool,
    bare: BareArm | None,
    shared_summaries: Sequence[Mapping[str, RunSummary]] = (),
) -> None:
    """Fill the attempt's `estimates`, `gates`, `misses`, `invalid_reasons`, `product`,
    `rules` (labels, `rule_labels`), `pairs`, `verdict` and `observations`.
    `attempt["reps"]` holds the gateway and direct repetitions' records, each with `path`,
    `rep`, `product` (product events), `invalid` (the gateway path's test client and
    missing measurements) and `invalid_new` (the direct path's, and a (r) count not read);
    `attempt["product_events"]` the attempt's own (the pod changed). `rtt_hist_p95_ms`
    is (c)'s RTT term, R_c. `bare` is the bare arm B (None: no bare arm, as in the
    rehearsal, where (a) and (c) check only their error rates; in a paid session (a) and
    (c) are then not measured, never a pass). `lab` is information only: no rule reads it.
    `attempt["shared"]` holds the shared windows' records (each gains its `checks`) and
    `shared_summaries` each one's summary by path, in the same order: rule (b) reads them
    and nothing else (`judge_shared`); without them it is not run."""
    reps = attempt["reps"]
    gws = {r["rep"]: r for r in reps if r["path"] == "gateway"}
    directs = {r["rep"]: r for r in reps if r["path"] == "direct"}
    g = path_figures(gw_summaries)
    d = path_figures(direct_summaries) if direct_summaries else None
    gates: dict[str, Any] = {}
    product = [i for r in reps for i in r.get("product") or []]
    product += list(attempt.get("product_events") or [])
    rate_5xx = gateway_5xx_rate(gws.values())
    gates["gateway_5xx_rate"] = round(rate_5xx, 6)
    if rate_5xx > MAX_ERROR_RATE:
        product.append(f"gateway 5xx rate {rate_5xx:.4f} > {MAX_ERROR_RATE}")
    # Rule (b), from the shared windows alone. The 1% limit on the gateway's 5xx answers is
    # read again for them, apart from the gateway windows'.
    rule_b = judge_shared(
        attempt.get("shared") or [], shared_summaries, directs, rehearsal=rehearsal
    )
    if rule_b.windows:
        attempt["shared"] = rule_b.windows
        gates["shared_gateway_5xx_rate"] = round(rule_b.rate_5xx, 6)
    product += rule_b.product
    if rule_b.rate_5xx > MAX_ERROR_RATE:
        product.append(
            f"gateway 5xx rate in the shared windows {rule_b.rate_5xx:.4f} > {MAX_ERROR_RATE}"
        )
    gates["b"] = rule_b.gate
    gates["b_beside"] = rule_b.beside
    gates["b_separate_windows"] = separate_form(g, d, directs)
    # B's TTFT timed from the wire (`BARE_TTFT_FROM`, the owner's decision of 2026-12-20),
    # before its validity and figures, so the bounds, the bounded figures and the noise
    # rule's B_i all read it.
    wire_rec: dict[str, Any] | None = None
    if bare is not None and not rehearsal:
        bare, wire_rec = wire_timed(bare)
    # The bare arm's validity (classes (1) to (3)) and its figures for (a) and (c).
    bv = bare_validity(bare, directs, gws) if bare is not None and not rehearsal else None
    b_fig: dict[str, Any] = bv["figures"] if bv is not None else {"source": None}
    if bv is not None:
        product += bv["product"]
    b_client = list(bv["client"]) if bv is not None else []
    b_other = list(bv["other"]) if bv is not None else []
    if not rehearsal and bv is None:
        b_other.append("no bare arm: rules (a) and (c) not measured (never a pass)")
    elif bv is not None and b_fig["source"] is None:
        b_other.append("no bare repetition planned: rules (a) and (c) not measured")
    gates["bare"] = {
        "gated": not rehearsal,
        "run": bv is not None,
        "source": b_fig["source"],
        "figures": {k: b_fig.get(k) for k in ("ttft_p95_ms", "tpot_p95_ms", "output_tok_s")},
        "client_faults": b_client,
        "not_measured": b_other,
        "product": [] if bv is None else bv["product"],
        "reps": [] if bv is None else bv["reps"],
        "ttft_timed_from": wire_rec,
        "allowances": {
            "ttft_ms": BARE_TTFT_ALLOWANCE_MS,
            "tpot_ms": BARE_TPOT_ALLOWANCE_MS,
            "tok_s_fraction": BARE_TOK_S_FRACTION,
            "approved": True,
            "approved_on": APPROVED_ON,
            # The owner's decision A: the TTFT allowance's own time (20 ms since then).
            "ttft_decided_on": TTFT_ALLOWANCE_DECIDED_ON,
        },
    }
    a_by_key: dict[str, str] = {}
    c_by_key: dict[str, str] = {}
    a_note: str | None = "(a) not judged against B"
    bound_c2: float | None = None
    # Inputs of each rule that are invalid (unknown verdict) or only make it easier.
    c_invalid = [i for r in gws.values() for i in r.get("invalid") or []]
    d_invalid: list[str] = []
    for r in directs.values():
        d_invalid += r.get("invalid_new") or []
        d_invalid += r.get("invalid") or []
    r_invalid = [i for r in gws.values() for i in r.get("invalid_new") or []]
    r_easier: list[str] = []
    c2_invalid: list[str] = []
    c2_easier: list[str] = []
    c_misses: list[str] = []
    a_misses: list[str] = []
    # The rehearsal records (b), it does not gate it.
    b_ttft_miss = None if rehearsal else rule_b.ttft_miss
    b_misses = [] if rehearsal else rule_b.standing()
    r_misses: list[str] = []
    if g["error_rate"] > MAX_ERROR_RATE:
        c_misses.append(f"error rate {g['error_rate']:.4f} > {MAX_ERROR_RATE}")
    gates["errors"] = {
        "gateway": g["error_rate"],
        "direct": None if d is None else d["error_rate"],
        "bound": MAX_ERROR_RATE,
    }
    bounds: dict[str, Any] = {}
    if b_fig["source"] is not None:
        gates["c"], found = against_b(
            "", g, b_fig, rtt_hist_p95_ms + GATEWAY_BUDGET_MS, by_key=c_by_key
        )
        c_misses += found
        bounds["c"] = {
            "ttft_p95_ms_max": gates["c"]["ttft_p95_ms"]["bound"],
            "tpot_p95_ms_max": gates["c"]["tpot_p95_ms"]["bound"],
            "output_tok_s_min": gates["c"]["output_tok_s"]["bound"],
        }
    pairs = []
    for rep_no in sorted(set(gws) | set(directs)):
        if rep_no not in gws:
            product.append(f"rep {rep_no}: the gateway repetition did not run")
            continue
        if rep_no not in directs:
            d_invalid.append(f"rep {rep_no}: the direct repetition did not run")
            r_invalid.append(f"rep {rep_no}: no direct repetition to pair")
            continue
        pc = pair_checks(gws[rep_no], directs[rep_no], rehearsal=rehearsal)
        r_misses += pc["r_miss"]
        r_invalid += pc["r_invalid"]
        r_easier += pc["r_easier"]
        c2_invalid += pc["c2_invalid"]
        c2_easier += pc["c2_easier"]
        pairs.append(pc["record"])
    if not pairs:
        r_invalid.append("no pair of repetitions: (r) not checked")
    gates["r"] = {
        "pass": bool(pairs) and all(p["counted"] for p in pairs) and not r_misses,
    }
    if d is None:
        d_invalid.append("the direct path measured nothing")
    else:
        if d["error_rate"] > MAX_ERROR_RATE:
            a_misses.append(f"direct error rate {d['error_rate']:.4f} > {MAX_ERROR_RATE}")
        if b_fig["source"] is not None:
            r_term = raw_rtt.get("p95_ms")
            # (a)'s TTFT reads D' (`direct_a_ttft`, §9 item 28): the direct client's own
            # handshake round trips out; its TPOT and tok/s, and (r), read D. (b) and c2
            # have direct figures of their own, the same handshakes out.
            d_a, a_note = a_ttft_figure(directs, d)
            # The miss text names D' when (a) read it; "direct TTFT p95" stays D as
            # measured, the figure the estimates show (review of 2026-12-12, code-r2).
            gates["a"], found = against_b(
                "(a) direct ", {**d, "ttft_p95_ms": d_a}, b_fig, r_term or 0.0,
                labels=None if a_note is not None else {"ttft_p95_ms": A_TTFT_LABEL},
                by_key=a_by_key,
            )  # fmt: skip
            gates["a"]["d_ttft_p95_ms"] = {
                "as_measured": d["ttft_p95_ms"],
                "rule_a": d_a,
                "note": a_note,
            }
            a_misses += found
            bounds["a"] = {
                "ttft_p95_ms_max": gates["a"]["ttft_p95_ms"]["bound"],
                "tpot_p95_ms_max": gates["a"]["tpot_p95_ms"]["bound"],
                "output_tok_s_min": gates["a"]["output_tok_s"]["bound"],
            }
            if r_term is None:
                attempt.setdefault("notes", []).append(
                    "no raw RTT sample on the direct path: (a) adds 0 ms of RTT"
                )
        if not rehearsal and (g["ttft_p95_ms"] is None or d["ttft_p95_ms"] is None):
            c2_invalid.append("c2: no TTFT on a path of the separate windows")
    # c2 compares the separate windows' two paths: the gateway path's invalid client makes
    # its left side unknown. Of the direct path's invalid inputs only its generator at its
    # CPU limit is known to make the direct side slower (a late read stamps a late first
    # byte), so c2 easier and a miss with it stands; any other (a saturated or late sender
    # sends less at once, a failed or missing repetition leaves the direct side from fewer
    # requests, missing figures) can move it either way, so c2's verdict is unknown:
    # invalid, re-run once (§9 Q11, the test client). (b) had these too until it read the
    # shared windows.
    d_easier_c2 = [x for x in d_invalid if x.endswith(GEN_CPU_LIMIT_REASON)]
    d_unknown_c2 = [x for x in d_invalid if not x.endswith(GEN_CPU_LIMIT_REASON)]
    # c2 (the user's decision D3, 2026-12-09), next to (b): the time outside the pod round
    # trip, per request, at p95, gateway within 10 ms of direct, on the separate windows.
    # Missing per-request data: c2 not run (never a pass, never re-run).
    c2_misses: list[str] = []
    g2, d2, c2_missing = c2_figures(gws, directs)
    if not c2_missing and g2 is not None and d2 is not None:
        bound_c2 = float(d2["mean"]) + GATEWAY_BUDGET_MS
        gate_c2, miss_c2 = _check("c2 gateway out-of-pod p95", g2, bound_c2, "<=")
        gates["c2"] = {
            **gate_c2,
            "direct": d2["mean"],
            "direct_as_measured": c2_direct_as_measured(directs),
            "gated": not rehearsal,
        }
        if miss_c2 and not rehearsal:
            c2_misses.append(str(_names_direct(miss_c2)))
    else:
        gates["c2"] = {"value": None, "pass": False, "gated": not rehearsal,
                       "not_run": c2_missing or ["no figure"]}  # fmt: skip
    c2_measured = "value" in gates["c2"] and gates["c2"]["value"] is not None
    # B complete ("measured") but one of its figures missing: that comparison of (a) or (c)
    # was not made (`_bare_check`'s pass None), so it is never a pass: "a figure missing",
    # class (1) (review of 2026-12-12). With B incomplete ("bounded") an open bound is
    # B's class (2) reason already, so nothing is added there.
    if b_fig["source"] == "measured":
        for key in _FIG_KEYS:
            if any(
                isinstance(gates.get(rule), dict) and gates[rule][key].get("pass") is None
                for rule in ("c", "a")
            ):
                b_client.append(
                    f"B's {key} figure missing: that comparison of (a) and (c) was not made"
                )

    def against_bare(key: str, missed: Sequence[str], path_invalid: Sequence[str]) -> str:
        """(a) or (c) (`key`): a miss (its errors, or a comparison against B that misses on
        B's figures as read and with B's lost requests counted in the platform's favour) is
        a miss on the path's valid inputs and invalid on its invalid ones, as before,
        whatever B's faults; else the path's invalid inputs, then B's test-client causes
        (invalid), then a bare-arm reason (not run); a pass only when each of its three
        comparisons against B was made and passed; the rehearsal, with no bare arm, checks
        the errors only (its labels say so)."""
        if missed or path_invalid:
            return judged(missed, path_invalid)
        if rehearsal:
            return "pass"
        if b_client:
            return "invalid"
        if b_other or b_fig["source"] != "measured":
            return NOT_RUN
        made = gates.get(key)
        if not isinstance(made, dict) or any(made[m].get("pass") is not True for m in _FIG_KEYS):
            return "invalid"  # a comparison not made (never reached: B's reason above)
        return "pass"

    rules = {
        "c": against_bare("c", c_misses, c_invalid),
        "r": judged(r_misses, r_invalid, r_easier),
        "a": against_bare("a", a_misses, d_invalid),
        "b": rule_b_state(rule_b, rehearsal=rehearsal),
        "c2": (
            judged(c2_misses, c2_invalid + c_invalid + d_unknown_c2, c2_easier + d_easier_c2)
            if c2_measured
            else NOT_RUN
        ),
    }
    # The noise rule (approved by the owner's yes, NOISE_RULE_APPROVED_ON):
    # every TTFT and TPOT term of (a), (b), (c) and c2 recorded with its inputs, missed or
    # not; a rule whose every miss is an inconclusive term miss becomes INCONCLUSIVE.
    terms = noise_terms(
        reps=reps,
        gws=gws,
        directs=directs,
        gw_summaries=gw_summaries,
        direct_summaries=direct_summaries,
        bare=bare if bv is not None else None,
        rep_bounds=bv["rep_bounds"] if bv is not None else {},
        b_fig=b_fig,
        gates=gates,
        plus={
            ("a", "ttft_p95_ms"): BARE_TTFT_ALLOWANCE_MS + (raw_rtt.get("p95_ms") or 0.0),
            ("c", "ttft_p95_ms"): BARE_TTFT_ALLOWANCE_MS + rtt_hist_p95_ms + GATEWAY_BUDGET_MS,
            ("a", "tpot_p95_ms"): BARE_TPOT_ALLOWANCE_MS,
            ("c", "tpot_p95_ms"): BARE_TPOT_ALLOWANCE_MS,
        },
        a_reads_d_prime=a_note is None,
        b_d=rule_b.d_ms,
        bound_b=rule_b.bound,
        bound_c2=bound_c2,
        missed={
            ("a", "ttft_p95_ms"): "ttft_p95_ms" in a_by_key,
            ("a", "tpot_p95_ms"): "tpot_p95_ms" in a_by_key,
            ("c", "ttft_p95_ms"): "ttft_p95_ms" in c_by_key,
            ("c", "tpot_p95_ms"): "tpot_p95_ms" in c_by_key,
            ("b", "ttft_p95_ms"): b_ttft_miss is not None,
            ("c2", "out_of_pod_p95_ms"): bool(c2_misses),
        },
    )
    texts = {
        ("a", "ttft_p95_ms"): a_by_key.get("ttft_p95_ms"),
        ("a", "tpot_p95_ms"): a_by_key.get("tpot_p95_ms"),
        ("c", "ttft_p95_ms"): c_by_key.get("ttft_p95_ms"),
        ("c", "tpot_p95_ms"): c_by_key.get("tpot_p95_ms"),
        ("b", "ttft_p95_ms"): b_ttft_miss,
        ("c2", "out_of_pod_p95_ms"): c2_misses[0] if c2_misses else None,
    }
    # A rule's flagged inputs: a term of it is never inconclusive while any is there (the
    # stricter reading, the operator's, of the approved "never ... anything NOT RUN or
    # invalid"; `noise_state`): its own invalid inputs (which already make a miss invalid),
    # the inputs that only make (b) or c2 easier (before the noise rule such a miss stood:
    # "the miss is then more certain, not less"), for (a) and (c) B's test-client causes and
    # B's other reasons but those that only say B is incomplete (the approved wording
    # defines B_i "With B incomplete"), and an attempt-level invalid reason. Such a miss stays
    # what it was before the noise rule: a miss, or invalid.
    attempt_invalid = [str(x) for x in attempt.get("invalid_attempt") or []]
    b_incomplete = set(bv["incomplete"]) if bv is not None else set()
    b_flagged = b_client + [x for x in b_other if x not in b_incomplete]
    c2_inputs = c2_invalid + c_invalid + d_unknown_c2 + c2_easier + d_easier_c2
    flagged = {
        "c": c_invalid + b_flagged + attempt_invalid,
        "a": d_invalid + b_flagged + attempt_invalid,
        "b": rule_b.invalid + rule_b.easier + attempt_invalid,
        "c2": c2_inputs + attempt_invalid,
    }
    inconclusive_texts: dict[str, list[str]] = {}
    inconclusive_lines: list[str] = []
    for (rule, key), rec in terms.items():
        text = texts[(rule, key)]
        if rec["under_noise_and_cap"] and text is not None:
            inconclusive_texts.setdefault(rule, []).append(text)
    for key, found in (("c", c_misses), ("a", a_misses), ("b", b_misses), ("c2", c2_misses)):
        rules[key] = noise_state(rules[key], found, inconclusive_texts.get(key, []), flagged[key])
        if rules[key] == INCONCLUSIVE:
            for (rule, k), rec in terms.items():
                text = texts[(rule, k)]
                if rule == key and rec["under_noise_and_cap"] and text is not None:
                    inconclusive_lines.append(
                        f"{text}: inconclusive (miss {rec['miss_ms']:.3f} ms < noise"
                        f" {rec['noise_ms']:.3f} ms and < its allowance {rec['cap_ms']:g} ms;"
                        " never a pass)"
                    )
    # Each term's record: its rule's final state (before the report's labels) and its
    # flagged inputs; "inconclusive" only when the rule ended INCONCLUSIVE.
    for (rule, _k), rec in terms.items():
        rec["rule_state"] = rules[rule]
        rec["flagged_inputs"] = sorted(set(flagged[rule]))
        rec["inconclusive"] = bool(rec["under_noise_and_cap"]) and rules[rule] == INCONCLUSIVE
    gates["noise"] = {
        "rule": "the operator's proposal" if not noise_rule_approved() else "the owner's rule",
        "approved_on": NOISE_RULE_APPROVED_ON,
        "repetitions": NOISE_REPETITIONS,
        "terms": {f"{rule}.{key}": rec for (rule, key), rec in terms.items()},
    }
    misses = list(product)
    for key, found in (
        ("c", c_misses), ("r", r_misses), ("a", a_misses), ("b", b_misses), ("c2", c2_misses),
    ):  # fmt: skip
        if rules[key] == "miss":
            misses += found
    invalid = c_invalid + d_invalid + r_invalid + c2_invalid + rule_b.invalid
    # Inputs that only make (b), c2 or (r) easier are invalid reasons only where the rule
    # did not miss: a miss with them stands (an inconclusive rule never has one: such an
    # input is a flagged input of it, which keeps its miss a miss).
    invalid += [x for key, xs in (("r", r_easier), ("c2", c2_easier), ("b", rule_b.easier))
                if rules[key] not in ("miss", INCONCLUSIVE) for x in xs]  # fmt: skip
    invalid += b_client  # B's test client: a would-be pass (or not run) is invalid
    invalid += list(attempt.get("invalid_attempt") or [])
    if bounds:
        attempt["bounds"] = {
            "against": "the bare arm B on the same pod (allowances approved 2026-12-13; the"
            f" TTFT allowance {BARE_TTFT_ALLOWANCE_MS:g} ms by the owner's decision A,"
            f" {TTFT_ALLOWANCE_DECIDED_ON})",
            "b_source": b_fig["source"],
            **bounds,
            "error_rate_max": MAX_ERROR_RATE,
        }
    attempt.update(
        estimates={"gateway": g, "direct": d},
        gates=gates,
        pairs=pairs,
        product=product,
        rules=rule_labels(
            rules,
            bare_gated=not rehearsal,
            bare_present=bv is not None,
            b_gated=not rehearsal,
            b_recorded=rule_b.bound is not None,
        ),
        invalid_reasons=sorted(set(invalid)),
        misses=misses,
        inconclusive=inconclusive_lines,
    )
    attempt["verdict"] = verdict(product=product, rules=rules)
    if attempt["verdict"] in ("pass", NOT_RUN) and invalid:
        attempt["verdict"] = "invalid"  # an attempt-level reason (never a pass on it)
    attempt["observations"] = observations(attempt, lab)


def not_run_reasons(attempt: Mapping[str, Any]) -> list[str]:
    """Why an attempt is "not run": (b) without its shared windows, c2 without its
    per-request data, and (a) and (c) not measured for a bare-arm reason (no bare arm, B's
    class (2))."""
    gates = attempt.get("gates") or {}
    rules = attempt.get("rules") or {}
    out: list[str] = []
    if rules.get("b") == B_NOT_RUN:
        out += [f"(b): {w}" for w in (gates.get("b") or {}).get("not_run") or []]
    if rules.get("c2") == C2_NOT_RUN:
        out += [f"c2: {w}" for w in (gates.get("c2") or {}).get("not_run") or []]
    if any(rules.get(k) in (NO_BARE_ARM_NOT_RUN, BARE_NOT_MEASURED) for k in ("a", "c")):
        out += [f"(a) and (c): {w}" for w in (gates.get("bare") or {}).get("not_measured") or []]
    return out


def observations(attempt: dict[str, Any], lab: Any) -> list[str]:
    """Measured statements about a missed or invalid attempt; no inferred cause."""
    if attempt.get("verdict") == "pass":
        return []
    out: list[str] = list(attempt.get("misses") or [])
    out += list(attempt.get("inconclusive") or [])
    gates = attempt.get("gates") or {}
    a = (gates.get("a") or {}).get("ttft_p95_ms")
    if a and a["pass"] is False and a["value"] is not None and a["bound"] is not None:
        # The figure named as the miss line names it: D' when (a) read it (review of
        # 2026-12-12, code-r3), so the excess is never read as D's as measured.
        d_rec = (gates.get("a") or {}).get("d_ttft_p95_ms")
        if isinstance(d_rec, Mapping) and d_rec.get("note") is None:
            what = f"the direct path's {A_TTFT_LABEL}"
        else:
            what = "the direct path, without the gateway,"
        out.append(
            f"(a): {what} is {a['value'] - a['bound']:.1f} ms over its bound against the bare arm"
        )
    bare = gates.get("bare") or {}
    if bare.get("source") == "bounded":
        out.append(
            "bare arm: incomplete, so its figures count each failed or missing request as"
            " never answered (TTFT and TPOT with no upper bound, no tokens for tok/s; in the"
            " platform's favour)"
        )
    if bare.get("client_faults"):
        out.append(f"bare arm, its test client: {'; '.join(bare['client_faults'][:5])}")
    if bare.get("not_measured") and bare.get("gated"):
        out.append(f"bare arm, not measured: {'; '.join(bare['not_measured'][:5])}")
    if bare.get("product"):
        out.append(f"bare arm, product events: {'; '.join(bare['product'][:5])}")
    b = gates.get("b") or {}
    if b.get("value") is not None and b["value"] > b["bound"]:
        over = b["value"] - b["bound"] + GATEWAY_BUDGET_MS
        out.append(
            f"(b): the gateway path's TTFT p95 is {over:.1f} ms over the direct path's"
            f"{WITHOUT_OWN_HANDSHAKES} in the shared windows"
        )
    if b.get("not_run"):
        out.append(f"(b) not run: {'; '.join(b['not_run'][:5])}")
    separate = separate_form_line(attempt)
    if separate:
        out.append(separate)
    c2 = gates.get("c2")
    if c2 and c2.get("value") is not None and not c2["pass"]:
        out.append(
            "(c2): the gateway path's time outside the pod round trip (p95) is"
            f" {c2['value'] - c2['direct']:.1f} ms over the direct path's"
            f"{WITHOUT_OWN_HANDSHAKES}"
        )
    elif c2 and c2.get("not_run"):
        out.append(f"(c2) not run: {'; '.join(c2['not_run'][:5])}")
    for p in attempt.get("pairs") or []:
        out.append(
            f"rep {p['rep']}: new connections in the window: gateway upstream"
            f" {p['gateway_upstream_new']}, gateway client {p['gateway_client_new']}, direct"
            f" {p['direct_new']} (requests {p['requests']})"
        )
    statuses: Counter[str] = Counter()
    for r in attempt.get("reps") or []:
        statuses.update(r.get("failed_by_status") or {})
    if statuses:
        out.append(f"failed requests by status: {dict(sorted(statuses.items()))}")
    for w in attempt.get("shared") or []:
        not_ok = {
            p: n for p in ("gateway", "direct") if (n := _block(w, p).get("not_ok_by_status"))
        }
        if not_ok:
            out.append(f"shared window {w.get('index')}: requests not ok by status: {not_ok}")
    for r in attempt.get("reps") or []:
        log = (r.get("upstream_timing") or {}).get("log")
        ttft = log.get("ttft_ms") if isinstance(log, dict) else None
        gw_ttft = ttft.get("p95") if isinstance(ttft, dict) else None
        client = r.get("ttft_p95_ms")
        if client is not None and isinstance(gw_ttft, int | float):
            out.append(
                f"rep {r['rep']} (gateway): client TTFT p95 {client} ms, the gateway's own"
                f" {gw_ttft} ms (its log, exact): {float(client) - gw_ttft:.1f} ms between"
            )
    mean = attempt.get("means")
    if mean:
        out.append(
            "means (exact, not a cause): direct client TTFT {client} ms, the engine's TTFT"
            " {engine} ms, the direct min RTT {rtt} ms; client - engine - RTT = {rest} ms".format(
                **mean
            )
        )
    if attempt.get("misses") or attempt.get("inconclusive"):
        out.extend(KNOWN_DIFFERENCES)
    return out


# ---------------------------------------------------------------------------- the gateway's log

# The gateway's per-request log line (`msg` "request"): `ts` at the settle, `latency_ms`
# and `ttft_ms` from M3 on; the upstream split from the connection-reuse release on
# (loom_gateway.proxy `_upstream_fields`). Read by name: a release without a field gives
# "not available" for it, never a failure.
LOG_FIELDS = (
    "ttft_ms",
    "latency_ms",
    "pre_dispatch_ms",
    "upstream_wait_ms",
    "upstream_headers_ms",
    "upstream_first_byte_ms",
    "upstream_first_token_ms",
    "first_token_sent_ms",
    "upstream_connect_ms",
    "upstream_min_rtt_us",
)
NOT_AVAILABLE = "not available"


def _ts(value: Any) -> dt.datetime | None:
    try:
        t = dt.datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.UTC)


def gateway_log_split(
    lines: Iterable[str],
    *,
    model: str,
    stream: bool,
    window: tuple[dt.datetime, dt.datetime],
    rtt_sink: list[float] | None = None,
    first_byte_sink: dict[str, float] | None = None,
    settled_by: dt.datetime | None = None,
) -> dict[str, Any]:
    """Exact figures of the gateway's request lines for `model` whose request started
    (`ts` - `latency_ms`) inside `window` (and, with `settled_by`, settled by then): per
    field n, p50, p95, p99, mean, or "not available". Counts and numbers only: never a
    line, an id or an org. `rtt_sink`, when given, receives every such line's
    `upstream_min_rtt_us` in ms, streamed or not (the raw samples behind (c)'s RTT term;
    kept in memory, never in the report). `first_byte_sink`, when given, receives the
    `upstream_first_byte_ms` of every request line of `model` with this `stream`, by its
    `request_id`, whatever its times (rule c2 joins the client's rows to it; in memory,
    never in the report)."""
    values: dict[str, list[float]] = {f: [] for f in LOG_FIELDS}
    n = 0
    new_conn = 0
    for line in lines:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            doc = json.loads(line)
        except ValueError:
            continue
        if not isinstance(doc, dict) or doc.get("msg") != "request":
            continue
        if doc.get("model") != model:
            continue
        if first_byte_sink is not None and bool(doc.get("stream")) == stream:
            rid, fb = doc.get("request_id"), doc.get("upstream_first_byte_ms")
            if isinstance(rid, str) and isinstance(fb, int | float) and not isinstance(fb, bool):
                first_byte_sink[rid] = float(fb)
        end = _ts(doc.get("ts"))
        lat = doc.get("latency_ms")
        if end is None or not isinstance(lat, int | float):
            continue
        if settled_by is not None and end > settled_by:
            continue
        start = end - dt.timedelta(milliseconds=float(lat))
        if not window[0] <= start < window[1]:
            continue
        rtt = doc.get("upstream_min_rtt_us")
        if rtt_sink is not None and isinstance(rtt, int | float) and not isinstance(rtt, bool):
            rtt_sink.append(float(rtt) / 1000.0)
        if bool(doc.get("stream")) != stream:
            continue
        n += 1
        if doc.get("upstream_new_connection") is True:
            new_conn += 1
        for f in LOG_FIELDS:
            v = doc.get(f)
            if isinstance(v, int | float) and not isinstance(v, bool):
                values[f].append(float(v))
    out: dict[str, Any] = {"requests": n}
    for f, vals in values.items():
        out[f] = exact(vals) if vals else NOT_AVAILABLE
    out["upstream_new_connection"] = new_conn if values["upstream_headers_ms"] else NOT_AVAILABLE
    return out
