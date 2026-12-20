# vLLM froze for seconds to compile sampler kernels mid-traffic: found, and moved before ready

M4 was Jacamar's first serving run on real GPU pods. One cause of its latency failures on
Qwen3-8B was the engine itself: vLLM stopped for seconds to compile GPU kernels while
serving. Figures are from the [M4 acceptance record](../phase1-m4-acceptance.md), the
[M4 spec](../phase1-m4-spec.md#9-open-questions-for-the-user) (§9, answers 13 and 19) and
the code of PR #141.

## Problem

C10, the latency gate, sends the same requests at the benchmark rate (2.2134 req/s)
through the gateway and straight to the pod, three repetitions per path, and judges TTFT
p95 (time to first token) and TPOT p95 (time per output token) against fixed bounds.

The [8B session on release 24324b4](../phase1-m4-acceptance.md#c10-in-detail) (2026-12-09)
failed C10: gateway TTFT p95 430.418 ms against a bound of 423.218 ms, TPOT p95 45.828 ms
against 42.681 ms. A diagnosis found that the engine paused twice inside gateway windows,
for about 7.5 s and about 3.3 to 4 s, and every stream stopped. Why was not measured: no
engine log was kept. The gateway path also spent 11.1 to 12.2 ms more than the direct path
outside the pod round trip.

## Measurement

The owner chose to take evidence from the next full session, with pod logging
([spec §9 answer 13](../phase1-m4-spec.md#9-open-questions-for-the-user)): a once-a-second
sampler (GPU use, engine metrics, new compile-cache files) and the engine and proxy logs
copied off the pod.

The [next 8B session, on release a0f7154](../phase1-m4-acceptance.md#c10-in-detail-a0f7154)
(2026-12-10), failed C10 again: gateway TTFT p95 727.787 ms against 402.058 ms, almost all
of it in one pair of repetitions:

| Pair | Gateway TTFT p95 | Direct TTFT p95 | Gateway minus direct |
|---|---|---|---|
| 0 | 2,306.277 ms | 409.549 ms | 1,896.728 ms |
| 1 | 413.556 ms | 412.63 ms | 0.926 ms |
| 2 | 404.173 ms | 404.318 ms | -0.145 ms |

The [diagnosis](../phase1-m4-acceptance.md#what-the-read-only-diagnosis-measured-not-a-verdict)
measured five engine stops of about 2.5 to 6.8 s each. In each, vLLM's generated-token
counter stayed flat while requests were running, the GPU read 0%, new Triton kernel files
appeared, and a `ptxas` compiler process ran. The engine log warned "Triton kernel JIT
compilation during inference" for the top-k/top-p and Gumbel sampling kernels.

Each stop began when the driver's once-a-minute background "trickle" request reached the
pod. The trickle sets no sampling fields, so it runs with the model's defaults (temperature
0.6, top_k 20, top_p 0.95); every C10 load request is greedy. vLLM 0.30.0's V2 model runner
registers no warm-up for these kernels ("JIT kernel warmup finished in 0.00s"), and every
new pod starts with an empty compile cache (read from code).

One part stayed unexplained: with no compile in any direct repetition, the direct-path
rule still missed by 16.9 ms, and no product fix for it was named.

## Fix

PR #141 ("pod: compile the sampler kernels before ready (vLLM plugin, warm-up and probe,
compile guard)") merged on 2026-12-11 inside batch PR #147 and was first built in release
2bf3a65. It changes the pod's engine start in three parts
([M2 spec, bootstrap](../phase1-m2-spec.md#bootstrap-over-ssh-scripts-on-stdin-run_detached);
[pool manager README](../../services/poolmgr/README.md)):

1. **A vLLM plugin** registers vLLM 0.30.0's top-k/top-p sampler warm-ups in every vLLM
   process, so they compile at engine start. The start fails unless every rank logs them.
   It does not cover the Gumbel and logprobs kernels; part 2 does.
2. **A traffic warm-up and a compile probe.** Before the pod can report ready, the warm-up
   sends sampled requests beside a running greedy stream, plus every logprobs and sampling
   option the gateway allows. Then a probe sends customer-like requests and must compile
   nothing (no new cache file, no compiler process, no "during inference" log
   line). A compile fails the start.
3. **A compile guard** watches after ready and records any compile sign. It only measures.

## Result

One paid probe pod ran on
[2bf3a65](../phase1-m4-acceptance.md#release-2bf3a65-and-the-probe-pod-2026-12-11)
(2026-12-11), diagnostic only, never a verdict on a gate item. After ready every compile
count was 0 (new files, compiler time, flat-counter seconds, guard signs) over all 889 s
from ready to the end of the sweep. The tool still printed **OPEN**, never shown. Its
reasons included that the guard's last record came 8.3 s before the end of one phase, so
those seconds were not watched, and that the sweep got 15,502 answers with status 200 for
15,505 requests (three 502s, cause not measured). The record keeps it
OPEN; the owner decided it would not hold back the next 8B session.

Later sessions did not make this a pass. The
[e231259 session](../phase1-m4-acceptance.md#c10-in-detail-e231259) (2026-12-12) failed C10;
its diagnosis found no engine stop
after ready, but a slower engine on that pod, reason not known. The f6ed82b session
(2026-12-13/14) failed C10 on the direct-path rule alone, by 0.132 ms, cause not measured.
On [ac675c6](../phase1-m4-acceptance.md#release-ac675c6-the-8b-session-2026-12-14-paid)
(2026-12-14) the driver passed every 8B item, C10 included, after the owner moved C10's
pod-hop allowance from 10 to 20 ms; at 10 ms the direct-path rule would have missed by
1.640 ms. Two of its checks were only partly made: the proxy half of C19 (the pod CA
rollover check) and the session log scan. The 70B's attempt 2 on that release failed C10,
and [M4 was closed as not passed](../phase1-m4-acceptance.md#the-closing-decision-the-verdict-and-the-money):
its verdict printed "M4 FAILED (exit 1)" on 2026-12-16.

The freezes and their cause were measured, and the fix is built to move these compiles before ready.
Its one targeted measurement reads OPEN, not shown.
