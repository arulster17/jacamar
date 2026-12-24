# A1: the released pod proxy under C10's load shapes, on a CI runner

Measurement only: nothing here ships, nothing here is a test, and it never runs in `ci`.
The workflow `.github/workflows/a1-podproxy-load.yml` runs on a push to the branch
`a1-podproxy-load` that changes a file other than a `.md`. `plan.json`'s `mode` picks what runs: `smoke`
(short windows, to debug the harness), `counted` (three full jobs) or `profile`. `PLAN.md` fixes the
counted matrix, the formulas and the validity limits.

The question: of the time the direct path (client, pod proxy, engine) takes over the bare
path (client, engine), how much is the proxy's, at the 70B's load and at the 8B's?

| File | What it is |
|---|---|
| `a1_proxy_entry.py` | starts the installed, released `loom_podproxy` and adds the stamps by wrapping |
| `a1_stub.py` | the stub engine: replays the engine's measured times, one global step clock |
| `a1_client.py` | the load client: C10's transport and the bench's open loop |
| `a1_run.py` | one job: pinning, processes, `/proc` samples, the matrix |
| `a1_analyze.py` | the figures, the validity check, the tables; run on several `summary.json`: the jobs side by side, every planned condition listed (FAILED or MISSING if not there; exit 1 then) |
| `shape_70b.json`, `shape_8b.json` | per request: arrival, token counts, the engine's times (numbers only) |

Mode `profile` (one job, about 13 minutes) is another question: where the proxy's CPU per
relayed chunk goes. `a1_profile.py` runs the 70B shape, direct arm, stamps off, and reads the
proxy by turns alone, under py-spy (Python stacks) and under perf (system calls, libraries);
a last repetition under cProfile gives exact call counts (its times are distorted). Artifact:
`profile.md`, `profile.json`, and in `profile/<repetition>/` the raw stacks of both profilers.
`python a1_profile.py <artifact folder>` aggregates them again.

Every process stamps `CLOCK_MONOTONIC`, one clock for the whole host.

## The artifact (`a1-<mode>-<job>-a<attempt>`)

- `summary.md`: the tables of the job summary. `summary.json`: every figure below.
- `raw/<repetition>/client.json.gz`: a row per request (`sent`, `wire`, `headers`, `first_byte`,
  `first_token`, `done`, in clock seconds; `new_conn`, `min_rtt_ms`, `tpot_ms`), 1 s token
  counts, open streams.
- `raw/<repetition>/stub.json.gz`: per request `recv`, `head_out`, `first_out`, `last_out`; per
  step `due`, `first` and `last` write, streams and chunks written; loop lag samples.
- `raw/<repetition>/proxy.json.gz`: per request `started`, `read`, `up_connect`/`up_connected`
  (new upstream connection only), `up_start`, `up_sent`, `up_head`, `head_out`, `chunk_out`, `end`.
- `raw/<repetition>/proxy-turns.json.gz`: every event-loop turn of 1 ms or more, and a
  histogram of the shorter ones. `proxy-lag_*.f64.gz`: the lag samples (little-endian doubles).
- `raw/<repetition>/samples.json.gz`: per second, each process's CPU and run-queue time
  (`/proc/PID/task/*/schedstat`, `/proc/PID/stat`) and `/proc/stat` per CPU.

## `summary.json`

`meta`: CPU model, CPU count, cores with their siblings, which CPU each process got, kernel,
the proxy's Python and package versions, commit, run id. `planned_windows`: the load of the
counted windows, by arithmetic from the shapes. `stamps_control`: proxy CPU per chunk with and
without stamps. `runs`: a repetition each. `pairs`: direct minus bare, a condition each;
`pairs_failed`: the error of a pair that could not be computed.

A distribution is `n, mean, p50, p95, p99, max`, in ms, over the measured requests (arrived after
the warm-up, ended ok) or over the measured window.

A repetition (`runs`):

- `ttft_from_wire_ms`: first token - request on the wire (connection ready). `_reused`: only
  requests on a connection that was already open. `ttft_rule_a_ms`: C10 rule (a)'s direct form:
  from the send, less two `min_rtt` when the request opened its connection.
- `transport_ms`: `ttft_from_wire` without the stub engine's own time (its read of the request
  to its first chunk): everything that is not the engine.
- `pieces_ms`, the cut of each request:
  - `seg1_wire_to_started`: client wire to the proxy's `started` (request head parsed);
  - `seg2_started_to_stub`: to the stub's read of the whole request; in it `seg2a_body_read`,
    `seg2b_read_to_send` (building the request, the pool, locks; `seg2_upstream_connect` when it
    connected), `seg2c_send`, `seg2d_sent_to_stub_recv` (can be just under 0: the stub may read
    before the proxy's own stamp after the send);
  - `stub`: the engine's time, not the proxy's; `stub_head`: to its response head;
  - `seg4_first_chunk_relay`: the stub's write of the first chunk to the proxy's write of it;
  - `seg5_proxy_to_client`: to the client's read of it; `seg6_first_token_after_first_chunk`:
    the client parsing it (and, on chat, the role chunk before the first token);
  - seg1 + seg2 + stub + seg4 + seg5 + seg6 = TTFT from the wire; `cut_residual_ms_max` is the
    largest error of that sum (true by construction: no check of the join);
  - `proxy_only_seg2_seg4`: seg2 + seg4 of each request, the proxy's own part;
  - `seg3_head_relay` (information, not on the first-token path): the response head's way
    through the proxy, in it `seg3a_stub_head_to_proxy_read`;
  - `p_proxy` = (started to engine head read) - (stub's read to its head); `h_proxy` = first
    chunk's way from the stub to the client less the head's way: P and H with the stub's own
    times in place of a second run;
  - on the bare arm: `wire_to_stub`, `stub_first_to_client`, `stub_head_to_client`.
- `pieces_min_ms`, `pieces_below_minus_0_1_ms`: each cut's smallest value and how many requests
  are below -0.1 ms: what a wrong join of the stamps would show in.
- `proxy`: `cpu.cpu_pct` (% of one CPU), `cpu.wait_ms_per_s` and `wait_pct` (ready to run, waiting
  for a CPU), `cpu_us_per_chunk` (CPU over the chunks the stub wrote in the same seconds,
  per-request work included; the pod's ESTIMATE is 141-226), `lag_ms` (a 10 ms sleep's lateness;
  about 0.1 ms of it is there on an idle loop), `turn_wall_ms`/`turn_cpu_ms` (work in one event-loop
  turn, from the selector's return to its next call), `turns_per_s`, `busy_wall_pct`,
  `time_in_turns_over_5ms_pct`, `new_upstream_connections` (measured requests that opened one).
- `stub`: `step_late_ms` (first write - due), `last_write_late_ms` (last write against its due
  time), `step_write_span_ms`, `streams_per_step`, `chunks_per_s`, `lag_ms`, `cpu`.
- `client`: `cpu`, `loop_lag_ms` (the bench's probe), `send_late_ms`, `tokens_per_s`, `open_streams`
  (every 100 ms, wire to done). `expected_load`: what the shape gives by arithmetic.
- `host`: steal, and per CPU busy, interrupt and steal %. `errors_all`, `proxy_warnings`.
- `invalid`: the reasons the repetition is INVALID; empty when valid.

A pair (`pairs`):

- `hop_ms`: direct minus bare of `ttft_from_wire` at mean, p50 and p95. `hop_reused_ms`: reused
  connections only. `hop_rule_a_ms`: the direct arm in rule (a)'s form.
- `hop_same_engine_ms`: the hop when each direct request is given the engine time its bare twin
  got. The stub, like vLLM, gives a first token with a decode step, so a request read 1 ms later
  can get it a whole step later: a chance that adds noise to `hop_ms`. This form removes it.
- `transport_diff_ms`: direct minus bare of `transport_ms`.
- `pod_split_ms`: A, P and H, computed as on the pod (PLAN.md).
- `valid`: both repetitions valid.
