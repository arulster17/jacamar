# A1's plan: fixed before the counted run

Written from the smoke runs only. Nothing here changes after counted data was seen. The
numbers are in `plan.json`, which the code reads; this file says what they are for.

## 1. The counted run

Started only by a commit that sets `"mode": "counted"` in `plan.json`; a later commit sets it back
to `smoke` (pushed only after the counted run has ended: a second waiting push would cancel the first). One workflow run, three identical jobs (runner CPUs differ), each on its own
`ubuntu-24.04` x86_64 runner, limit 170 minutes. The order in each job:

1. Idle baseline: 100 single requests, one at a time (1025 tokens in, 4 out), direct, then bare.
2. Per shape (70B, then 8B), repetitions 0 and 1 (the shape file's first two; the same
   repetition for all four conditions), each with both stub modes, each mode as a pair of one
   direct and one bare repetition next to each other:

| Repetition | burst | spread |
|---|---|---|
| 0 | stamps-off direct, direct, bare | bare, direct, stamps-off direct |
| 1 | bare, direct | direct, bare |

| Shape | Run | Warm-up | Measured | Drain, at most | Step (rep 0, 1) | Bytes a chunk |
|---|---|---|---|---|---|---|
| 70B, `/v1/completions` | 180 s | 30 s | 150 s | 90 s | 27.06, 26.35 ms | 334 |
| 8B, `/v1/chat/completions` | 255 s | 45 s | 210 s | 60 s | 35.6, 36.0 ms | 327 |

A job: 2 idle and 20 load repetitions. 70B: 10 x about 210 s; 8B: 10 x about 290 s; about 90 minutes with
starts and stops (an estimate). The stamps-off control comes before its stamped twin in "burst" and
after it in "spread", so a drift of the runner does not always favour one side. "Burst": a step's chunks back to back. "Spread": 160 us apart. How
tightly the real vLLM writes them is NOT KNOWN; neither mode is the answer.

Each repetition has a new stub, a new proxy and a new client process (the client as in C10; on
the pod the proxy lives on). The proxy process also runs, idle, during the bare repetitions.

All comparisons are inside one job; the three jobs are then set side by side, never pooled
into one distribution.

## 2. Formulas

Per request, over measured requests (arrived in the window, ended ok); numpy's linear percentiles:

- TTFT = first token - wire. hop = figure(direct) - figure(bare), for mean, p50 and p95.
- hop, rule (a) form: direct TTFT = first token - sent, less min(2 x min_rtt, wire - sent) for a
  request that opened its connection; bare as above.
- hop, same engine time: direct TTFT* = (direct TTFT - direct stub time) + its bare twin's stub
  time; figure(TTFT*) - figure(bare TTFT) over the twins. Stub time = the stub's read of the
  request to its first chunk written.
- TTFT = seg1 + seg2 + stub time + seg4 + seg5 + seg6 (README.md).
- As on the pod: `c_head` = headers - wire (direct), `p_head` = proxy's engine head read - `started`,
  `b_head` = headers - wire (bare, the same request). A = c_head - p_head - min_rtt. P = p_head - b_head.
  H = (first byte - headers) direct - (first byte - headers) bare.
- Proxy CPU per chunk = its CPU time over the window's seconds / chunks the stub wrote in them.

### What is quoted, fixed before the run

Three figures, never swapped for one another, each for both stub modes, all three jobs and
both repetitions (the range, never the best one):

(a) **Like for like with the pod's hop**: direct minus bare, the client's part in it. For p95 the
rule (a) form, `hop_rule_a_ms`; for means `hop_ms` and A, P, H and their sum, each against the same
figure of the pod. `hop_same_engine_ms` is the steadier form of the same mean. Not scaled.
The loopback `min_rtt` (p95 under 0.03 ms in smoke) is the pod rule's RTT term here: left out as zero.

| Pod (docs/phase1-m4-acceptance.md) | hop mean, rep 0 / 1 / 2 | hop p95, rule (a), run |
|---|---|---|
| 70B | 16.5 / 20.4 / 17.8 ms | 23.164 ms with B from the send; 24.82 with B from the wire (20 + 4.822) |
| 8B | 5.4 / 7.0 / 8.5 ms | 11.640 ms with B from the send |

This harness times B from the wire, so on the 70B 24.82 is the match for p95. The pod's run
figure is a difference of geometric means over three repetitions; here two repetitions run, each
shown alone. The 8B's wire form and the pod's A, P, H per repetition are in the session's notes,
not in this public repository; they were written before this run (sha256 of that file:
`822a41fabea8b13476522e9a418c80ef243c09351d59538a45f881cfaf1ae0b0`).

(b) **The proxy's own part**: seg2 + seg4 per request (`proxy_only_seg2_seg4`). seg1 (the proxy's wait
before it parses the head, but also the client's send and TLS) and seg5 (the client's read, but also
the proxy's socket write) are mixed: shown beside it, never added to it as the proxy's. In
"burst" (b) is not a part of (a) that can be subtracted from it: see the first reading note.

(c) **(b) carried to a pod, INFERRED, "burst" only**: (b) x 141 / u and (b) x 226 / u, where u is the
stamps-on us per chunk of the same repetition (the stamps ran while (b) was measured; with the
stamps-off u it would be larger by the stamps' cost, printed beside it). 141-226 us is the pods'
ESTIMATE, from container CPU counters. Why it may be scaled: in a burst the wait is chunks ahead x time per
chunk, as long as the loop is done before the next step. "Spread" is a race against
a fixed 160 us, not proportional to u, so it is never scaled. Neither is (a).

A sentence about the pod's hop must name which of the three it uses, and give both modes.

### How to read it, known before the run

- The client needs time per chunk too. In "burst" the bare arm's first chunk waits in the client
  behind the step's other chunks (smoke: 3-5 ms on the 70B shape), while in the direct arm most of
  that wait is in the proxy (seg4) and the client keeps pace. So in "burst" the hop (a) is smaller
  than the proxy's own delay (b). Whether a pod's bare client waited like that is NOT KNOWN.
- "Spread" is a race of the proxy's time per chunk against 160 us. On two of the first three smoke
  runners the proxy (115-142 us a chunk in "spread") won it; on the third (163-188 us) it did not,
  and the client fell behind there too (seg5 1.4 ms). A pod's (ESTIMATE 141-226 us) might not. A small seg4 in
  "spread" on CI is no proof of a small one on a pod.
- In a step the newest request is written last, as vLLM v0.30.0's scheduler orders a step's
  outputs (running requests first, then the new ones: read in its source, not measured on a pod).
  So seg4 in "burst" is an upper case for the write order: with an arbitrary order, on average half the
  step's chunks would be ahead, and the wait would be about half (computed, not run).
- The stamps are in every figure but the stamps-off CPU. In "spread" there is more than one loop turn
  a chunk, so the per-turn stamp is close to a cost per chunk there: spread's us per chunk and seg4
  with stamps are upper figures; the stamps-off control gives the CPU without them.
- The two repetitions of a condition in one job are compared (us per chunk, seg4 mean) and the
  difference is printed beside every condition. Their loads differ a little (table in section 3:
  about 5% fewer open streams in the 70B's repetition 1). A larger difference is unexplained noise
  of the runner and is quoted with the figure.

## 3. Validity limits (per repetition)

A repetition over any limit is INVALID: it stays in the tables with its reasons and supports no
statement. A pair is valid only when both its repetitions are. An invalid repetition is not
run again inside the run. A failed one is listed as FAILED and turns the job red. Every counted
workflow run is reported, whatever it shows.

The limits are mine (the harness author's). The smoke column is the worst of the smoke runs in
section 4, every load repetition of either arm.

| Limit | Value | Smoke | Who needs it, and where the number comes from |
|---|---|---|---|
| requests not ok | 0 | 0 | every figure: a lost request is a hole in the load. C10 counts errors too |
| host steal, all CPUs, window | 0.5% | 0.013 | every time: if it all hit the proxy's CPU it would be 2% of it, about 0.5 ms of a 27 ms step. It read 0 in all smoke repetitions but two (0.013% each, run 51526017602, job 1), so some of these runners do report steal; whether all do is NOT KNOWN, so a 0 proves nothing; the difference of the two repetitions stands in for it |
| stub, a step's first write late, p99 | 1.0 ms | 0.09 | seg4 and the TTFT: a late step looks like engine time; 1 ms is a quarter of the smoke's 70B burst seg4 (3.7-5.8 ms) |
| stub, a step's last write late, p99, burst | 2.5 ms | 1.11 | "burst" must stay a burst: well under the time the proxy needs for the same chunks (about 4-6 ms on the 70B shape); the counted windows hold up to 69 streams, the smoke's 58 |
| the same, spread | 0.5 ms | 0.07 | "spread" must keep its 160 us gaps: 0.5 ms is 3 gaps |
| client loop lag, p99, 70B burst bare | 7.5 ms | 4.09 | all bare times there. Under twice the smoke's worst; that worst is the client's own work on a 70B burst, part of what is measured |
| client loop lag, p99, every other repetition | 4.0 ms | 2.43 | seg1, seg5 and the other bare times: a slow client would be read as hop. Under twice the smoke's worst |
| each cut of a request, smallest | -1 ms | -0.04 | the join of the three processes' stamps: a wrong join gives tens of ms below 0; a process held up between its write and its stamp stays under 1 ms. The counts below -0.1 ms are recorded. (The sum of the cuts proves nothing: it is right whatever the stamps in the middle are) |
| proxy, stub, client: ready but waiting for a CPU | 1% each | 0.15 | the pinning: 1% is 0.27 ms of a 27 ms step |
| tokens/s at the client | within 3% of the shape's | 0.14% | the load is the pod's |
| open streams, mean | within 5% of the shape's | under 1% | the same |
| open streams, max | within 4 of the shape's | 0 | the same |

"The shape's" load is computed from the shape file (`expected_load`), for the very window. For the
counted windows, beside what was measured on the pods in the same repetitions:

| | tokens/s, shape (pod) | open streams mean, shape (pod) | max, shape (pod) |
|---|---|---|---|
| 70B rep 0 | 2064 (2044) | 56.2 (56.1) | 69 (75) |
| 70B rep 1 | 2015 (2001) | 53.4 (53.2) | 62 (66) |
| 8B rep 0 | 705 (702) | 25.4 (25.9) | 37 (41) |
| 8B rep 1 | 696 (693) | 25.4 (25.5) | 37 (38) |

The peaks are 1 to 6 streams lower than the pods': the stub's step has one length for a whole
repetition, a pod's was longer at the peaks.

## 4. The smoke runs the limits come from

Windows of 20 s, 35-41 requests: for debugging, never a result.

| Workflow run | Runner CPU | Proxy us/chunk, 70B burst / spread, 8B burst / spread | seg4 mean, 70B burst | Stamps off to on, us/chunk, 70B / 8B |
|---|---|---|---|---|
| 51516869196 | Intel Xeon Platinum 8573C | 97 / 122, 125 / 142 | 4.35 ms | 96.5 to 96.9 / 122.0 to 124.6 |
| 51519407872 | AMD EPYC 9V74 | 85 / 115, 123 / 140 | 3.67 ms | 76.6 to 84.8 / 106.4 to 122.6 |
| 51522241829 | AMD EPYC 7763 | 129 / 163, 171 / 188 | 5.84 ms | 121.9 to 128.9 / 162.0 to 170.9 |

The first run had no limits yet; the second had them with 1.5 ms for the last write in burst
(2.5 since, before the third); every repetition of the second and third was valid.

Run 51526017602 ran the harness as the counted run will (three jobs, repetitions 0 and 1, the
stamps-off control in both modes, the limits of section 3), still with 20 s windows. All 66
repetitions were valid; in section 3 it set the smoke column's steal and tokens/s, no limit changed for it:

| Job | Runner CPU | Proxy us/chunk rep 0, 70B burst / spread, 8B burst / spread | seg4 mean, 70B burst | Stamps off to on, same order |
|---|---|---|---|---|
| 1 | Intel Xeon 6975P-C | 63 / 84, 85 / 103 | 2.98 ms | +3.8 / +5.6, +17.9 / +13.3% |
| 2 | AMD EPYC 9V45 | 77 / 91, 101 / 114 | 3.34 ms | -1.1 / +3.3, +6.5 / +9.4% |
| 3 | AMD EPYC 9V74 | 83 / 121, 116 / 137 | 3.54 ms | +0.8 / +7.8, +9.8 / +7.6% |

The stamps are not free: -1 to +18% proxy CPU per chunk in these 18 comparisons, each of one
repetition with and one without. A part is a fixed 0.4-0.9% of one CPU (the proxy with stamps and no
request: the lag sampler), which weighs more per chunk on the 8B shape; the rest is either the
per-turn stamp or the difference between two repetitions (NOT KNOWN which). So the CPU per chunk is
quoted from the stamps-off repetitions, with the stamps-on figure beside it.

The p95 of the raw hop (`hop_ms`, `hop_rule_a_ms`) jumps by up to one engine step (27 or 36 ms) when one
request near the p95 gets its first token a step later in one arm: in this run the 8B spread
condition read 24.58 and -21.55 ms in two jobs, with a mean hop of 1-3 ms. The counted windows hold about 300 to
460 requests, not 35 to 45, so less of that is expected, not none. So the rule (a) p95 is always
quoted with the `hop_same_engine_ms` p95 beside it, and a spread between jobs is reported as noise.

## 5. What it cannot say

A runner's CPU is not a pod's: milliseconds do not carry over; CPU per chunk is the scale to
compare by, and carrying anything to a pod stays INFERRED. The stub is not vLLM: its real
spacing of a step's chunks and its API server's own delay are not here. No network: A's part from
the network is about zero. The stub and the client share one physical core (the runner has two;
the proxy has the other one). The 8B request body sizes are an ESTIMATE (400 + 4.5 bytes a prompt
token); the 70B's are the measured mean, 5094 bytes, for every request.
