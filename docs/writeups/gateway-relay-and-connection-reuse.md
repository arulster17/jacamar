# Holding the gateway to 10 ms: connection reuse and a cheaper relay (PRs #72 and #123)

Jacamar's gateway is built to stand between a customer and a GPU pod: it checks the API key and the
balance, then relays the model's streamed answer. The plan promises that it adds "well
under 10 ms" ([PLAN.md, Stack](../PLAN.md#stack)). This page follows that promise through
M4, the first runs on real RunPod GPU pods, with the gateway on the box (the one AWS
instance that runs the platform). Numbers are from the
[M4 acceptance record](../phase1-m4-acceptance.md) and the [M4 spec](../phase1-m4-spec.md).
M4 as a whole was closed as not passed (its verdict printed "M4 FAILED", for the 70B's C10).

## Problem

Two M4 gates hold the gateway to the promise
([spec §4](../phase1-m4-spec.md#4-acceptance-items)). C11, the overhead gate, sends 400
request pairs, through the gateway and straight to the pod, and needs the median difference
under 10 ms. C10, the load test, replays the Qwen3-8B benchmark load on both paths. Its
rule (b) needs the gateway path's TTFT p95 (time to first token, 95th percentile) at most
10 ms over the direct path's; its check c2 asks the same of the part of each request's TTFT
spent outside the pod round trip.

On release 9cf1e8d (2026-12-05), the first 8B session to reach the load test, C11 failed at
12.2 ms and C10 failed too. Both FAILs stand
([Earlier attempts, kept](../phase1-m4-acceptance.md#earlier-attempts-kept)).

## Measurement

The investigation after 9cf1e8d
([spec §9, answer 10](../phase1-m4-spec.md#9-open-questions-for-the-user)) found that the
gateway opened a new TCP and TLS connection to the pod for every streamed request: 3,433
connections for 3,438 streams, about 65 to 75 ms each. The stream reader stopped at the
engine's `[DONE]` event, before the HTTP/1.1 end of body, then closed the upstream, and the
HTTP library throws away a connection whose response was not read to its end. Idle
connections were also kept only httpx's default 5 s. The same review tightened both tests,
never loosened them; C10's direct path and rule (b) came from it.

## Fix

**PR #72** (in release 24324b4): after `[DONE]` a background drain reads the rest of the
body (normally only the chunked terminator), bounded by 1 s and 64 KiB, so the connection
goes back to the pool. Idle pod connections are kept 60 s, under the pod proxy's 75 s, and
only HTTP/1.1 is offered.

On 24324b4 (2026-12-09) C11 passed at 6.477 ms. C10 failed: rule (b) gateway TTFT p95
430.418 ms against direct 392.989 + 10 = 402.989 ms, and rule (c) missed too. The diagnosis
found two engine pauses inside gateway windows, and separately 11.1 to 12.2 ms more
gateway-path time than direct outside the pod round trip, at the mean, in every pair: over
10 ms even without a pause. Whether that was the gateway's code or CPU contention on the
2-vCPU box was not separated ([C10 in detail](../phase1-m4-acceptance.md#c10-in-detail)).

**PR #123** (merged as a0f7154): a CI profile under C10's load shape put about 98% of the
gateway's CPU in per-chunk relay work on its one event loop, and about 30% in reading
from the pod, with TLS done in Python. The PR adds a network backend,
`upstream_net`, that runs httpcore over the event loop's own transports: TLS in the loop's
SSL transport (uvloop's in production), and a read that finds data already received
returns at once, with no cancel scope, timer or loop turn. It keeps a loop turn at least
every 64 KiB read, which the slow-reader cut relies on. In the CI A/B at twice C10's
rate beside a CPU burner, the c2 gap went from 14.39 to 9.99 ms and from 12.16 to 8.96 ms;
the target set before the fix, at most 5.0 ms, was not met
([spec §9, answer 18](../phase1-m4-spec.md#9-open-questions-for-the-user)).

## Result

The free rehearsal on a0f7154, on the box's t4g.medium, measured (b) at 14.502 ms and c2 at
16.163 ms, and the pair was not like-for-like by the paid rule, so the paid run did not
start. There a mock pod and both load clients share the box's 2 vCPUs with the gateway, and
there is no before number on the box, so how much #123 changed the box's gap is not
measured ([the rehearsal](../phase1-m4-acceptance.md#the-rehearsal-on-a0f7154-free)).

A box-type trial the same day: one rehearsal on m8g.medium, invalid (pair
not like-for-like); three valid rehearsals on c8g.large, (b) 3.817 to 5.513 ms and c2 6.92
to 7.706 ms
([the trial](../phase1-m4-acceptance.md#the-box-type-trial-2026-12-10-free)). Same release;
only the instance type changed. The t4g.medium pair was not like-for-like, so how much of
the change the instance type caused is not measured. The box stayed on
c8g.large, listed at $33.69 a month more than t4g.medium (an estimate from list prices).

The paid 8B session on a0f7154, on c8g.large, passed C11 at 4.454 ms, and c2 held at
9.528 ms against 11.743 ms (direct 1.743 + 10). C10 still failed, rule (b) included:
gateway TTFT p95 727.787 ms against 418.818 ms. Per pair, gateway minus direct TTFT p95 was
1,896.728, 0.926 and -0.145 ms; the first pair holds engine stops that the diagnosis traced
to vLLM compiling sampling kernels mid-traffic
([that story](./vllm-sampler-compile-freezes.md)). The FAIL stands for a0f7154
([C10 in detail (a0f7154)](../phase1-m4-acceptance.md#c10-in-detail-a0f7154)).

In short: connection reuse removed a handshake per stream, and C11 passed in both sessions
above. The relay fix's gain was measured on CI, not on the box; the box's gap came under
10 ms only after the instance type changed.
