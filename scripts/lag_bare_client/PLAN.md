# The in-pod client's loop lag on Linux: plan, fixed before the run

Measurement only, on a branch that is never merged. Written before any data from a runner
existed; nothing here changes after the run. The numbers are in `plan.json`, which the code reads.

## The question

On the last paid 70B session the in-pod "bare" client (`m4_c10_bare.py`) had a loop-lag p99 of
2.98 / 2.67 / 3.13 ms, the direct client 1.75 / 1.89 / 1.84. The judge allows 1 ms between them
(`m4_c10_judge.BARE_LOOP_LAG_ASYM_MS`). The likely cause (INFERRED): the engine writes one chunk to
each of about 55 streams almost at once, every 27 ms or so; the client needs 3-4 ms for that burst,
while the direct client gets the same chunks spread over about 13 ms.

## The arms

One repetition is these four, back to back on one runner, in an order that rotates by one arm from
repetition to repetition:

| Arm | Client | Stub engine |
|---|---|---|
| `direct_like` | today's, one process | a step's chunks spread, 230 us apart |
| `today` | today's, one process | a step's chunks back to back |
| `lean` (option 1) | `bare_lean.py`, one process | back to back |
| `two` (option 2) | today's, two processes, every other request each, one start time | back to back |

- "Today's" is the repository's `m4_c10_bare.py` read from the checkout, started with its own
  loader and frame (`python3 -I -B -c <LOADER> c10-bare <run id>`) on Python 3.12.
- `bare_lean.py` is a copy; `diff` it against `m4_c10_bare.py`: only the read path differs (an
  `asyncio.Protocol` that parses in the socket callback, with the same decoders).
- `lag_probe.py` (option 3's records) is put before the `__main__` line of every arm's client alike:
  the time of each lag sample, the begin and end of each loop turn, CPU time and CPU wait at the
  window's ends. The lag sampler and its summary are the client's own.
- `direct_like` is a **stand-in** for the direct client. It has that client's arrival shape (230 us x
  about 56 streams = about 13 ms, the width seen on the 70B) and not its program: no TLS, no pod proxy,
  no network jitter, and less CPU per chunk. It is fair for this question because the paid direct p99
  sat at the sampler's own floor (1.2-1.8 ms with almost no load), which is what an arm that keeps up
  reads. The 8B uses the same 230 us (an assumption).

## Shapes, windows, jobs

| Shape | Step (rep 0, 1, 2) | Measured window | Repetitions |
|---|---|---|---|
| 70B (`/v1/completions`, 334 bytes a chunk) | 27.06, 26.35, 27.37 ms | 90 s | 6: two on each job |
| 8B (`/v1/chat/completions`, 327 bytes) | 35.6, 36.0, 37.0 ms | 60 s | 3: one on each job |

- Shapes, steps and stub: from the branch `a1-podproxy-load`. As there, the newest stream is
  written last in a step.
- Windows: 90 s is about 9,000 ticks of 10 ms, so about 90 lie above the p99, over about 3,300 steps
  (8B: 60 and 1,650). The paid 70B window is 150 s; 90 s is what fits six repetitions of four arms.
- Warm-up 5 s, not 30 s: the streams already open at that point of the stored shape are sent in the
  first second or so, each with the tokens it has left. So the window opens at the shape's load.
- Three jobs in parallel, one runner each, 12 runs a job: about 18 minutes a job, about 56 runner
  minutes in all with the summary job (an estimate).
- CPUs: the client alone on one physical core; the stub on the other. Option 2's second process runs
  on the other thread of the client's core (a runner has two cores), which is harder on it than a pod.

## The reading rule

The judge's statistic is used as the client reports it: `loop_lag_ms.p99`. For `two` it is the larger
of the two processes' figures. **Excess** of an arm in a repetition = its p99 minus the p99 of
`direct_like` in the same repetition. Each shape is read alone.

1. **Excess shown**: today's client has an excess over 1.0 ms in at least two thirds of the shape's
   planned repetitions (70B: 4 of 6; 8B: 2 of 3), on at least 2 of the 3 jobs.
2. **No excess**: every planned repetition is valid and none is over 1.0 ms.
3. **Removed by an option** (only read when 1 holds): every planned repetition of that arm is valid
   and none has an excess over 1.0 ms.
4. **Not removed by an option** (only read when 1 holds): that arm meets the condition of 1.
5. Anything else is **not settled**.

1.0 ms is the judge's own number. The two thirds and the 2 jobs are the harness author's: one odd
runner or one odd repetition must not decide.

A run that failed or broke a validity limit supports no statement: its repetition is not over and not
under, for that arm, or for all arms when it is `direct_like`. It is not run again.

| Validity limit | Value | Why, and from where |
|---|---|---|
| failed, unsent or held-back requests | 0 | a hole in the load |
| host steal | 0.5% | from A1 |
| stub, a step's first write late, p99 | 1.0 ms | from A1: the step must be on time |
| stub, a step's last write late, p99 | burst 2.5, spread 0.5 ms | from A1: a burst stays a burst, the spread keeps its gaps |
| client start late | 0.1 s | the arms must meet the same steps |
| chunks at the client against the stub's | within 1% | a lost or late stream |

Reported beside the verdict, with no rule: the first-token bias (the client's stamp less the stub's
stamp just before it writes that token) and its change against `today`; CPU per chunk; chunks per
loop turn; the share of the latest 1% of ticks that met a step's burst, against the share of all ticks.

## How far it carries

It shows how the client behaves on Linux against a stub. It does not show a pod's number: a runner's CPU
is not a pod's, and how tightly vLLM writes a step is NOT KNOWN (the stub's own gap is reported as
`stub gap us`; about 20 us fitted the paid figures in a model). The records add a few microseconds to
each loop turn, in every arm alike.

## Reading the artifacts

    gh run download <run id> -D <dir>
    python3 scripts/lag_bare_client/lag_analyze.py <dir>
