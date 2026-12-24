# The candidate pod proxy beside the released one: the design, fixed before the counted run

Branch-only (`a1-stamped-proxy-check`), never merged, measurement only. The question: is the
candidate pod proxy (the branch `podproxy-phase-stamps`, PR #207, which adds phase stamps to the
log) slower than the released one? The harness is A1's, taken from commit 3107bb5 (`README.md` and
`PLAN.md` here describe it; A1's own matrix is not in `plan.json` any more and nothing starts it).
`a1_sidebyside.py` runs this check. Nothing below changes after counted data was seen.

## What runs

- Released: `plan.json` `released_sha`, `ebe10ad9`. Its `services/podproxy/src` is the one of
  release 547bffd (`git diff --stat 547bffd ebe10ad9 -- services/podproxy/src` prints nothing).
- Candidate: `plan.json` `candidate_sha`.
- Each tree is checked out at its SHA, its bundle is built by its own builder and checked against its
  own `config/serving-artifacts.lock`, then installed in its own venv of the runner's Python 3.12.
  The job stops if a tree is at another SHA, or if a venv's `proxy.py` is not that tree's.
- Both start through `a1_proxy_entry.py` with `A1_STAMPS=0`: nothing is wrapped (the wrapper does not
  fit the candidate). The proxy's flags are the pod's, so its log level is INFO; its log goes to
  a file, as on a pod.
- Every repetition: direct arm, the 70B shape, the shape's repetition 0 (the same requests at the same
  times each time), 180 s with 30 s of warm-up, new processes, the proxy alone on a physical core.
- Three jobs, each on its own runner. In each: stub mode "burst", then "spread"; in each mode eight
  repetitions in the order R C C R R C C R. Neighbours are a pair: RC, CR, RC, CR.

## The figures

Per repetition: proxy CPU per relayed chunk (`/proc/PID/task/*/schedstat` over the measured window, by
the chunks the stub wrote in it), proxy CPU in % of one CPU, direct TTFT mean and p95 at the client
(from the wire, as in `PLAN.md`).

Per pair: candidate minus released. Per job and stub mode: the mean of its pairs with a 95% interval
(t, n - 1). Pooled, per stub mode: the same over the pairs of all three jobs (12 pairs, 11 degrees of
freedom). "Burst" and "spread" are never pooled with each other.

The pooled interval treats the 12 pairs as independent. Beside it, for information, stand the interval
over the three jobs' means (n = 3) and the interval over all pairs, invalid ones too.

## The verdict

Who needs it: the operator, who merges PR #207 under the standing yes only if the answer is "no", and
goes to the owner first otherwise.

- **yes** (slower beyond noise): a pooled interval lies wholly above zero for CPU per chunk (in us or in %)
  or for direct TTFT mean, in either stub mode.
- **cannot_tell**: not yes, and a job has fewer than 3 valid pairs of 4 in a stub mode, or a
  candidate repetition failed or lost a request.
- **no**: neither.

The "yes" rule is the brief's. The "cannot_tell" rule is the harness author's: 3 of 4 lets one invalid
repetition in a job and mode pass without dropping the check, and lost requests on the candidate must
never read as "no".

A pair is valid when both repetitions are, by `PLAN.md` section 3's limits (`plan.json` `limits`),
unchanged. Invalid and failed repetitions stay in the tables; none is run again inside the run.

What the rule means, known before the run: "no" says no slowdown was seen above the noise, not that
there is none, so the upper ends of the intervals are quoted with it. "Yes" says nothing about size: a
small steady cost can be seen. With two modes and two independent figures, a proxy that costs exactly
the same would still read "yes" in up to about one run in ten (4 x 2.5%, computed).

## Information, not part of the verdict

From the candidate's own log in the measured window: `cpu_s` between the first and the last `proxy
state:` line against schedstat over the same span; its `chunks` against the stub's; its tick lateness;
whether each measured request has its line and its moments are in order; three sample lines.

## Limits of it

A runner is not a pod: a CI figure in us does not carry over. One shape (70B), one schedule. The
health probes, SIGHUP and errors are not exercised.

## Running it again for another candidate

Change the one line `"candidate_sha"` in `plan.json` to the new full SHA (it must be pushed), leave
`"mode": "sidebyside"`, commit, push to `a1-stamped-proxy-check`. About 65 minutes (an estimate from
A1's counted run: about 210 s a repetition, 16 repetitions), three runners. If the proxy's `INFO`
lines change form, `STATE` in `a1_sidebyside.py` must match them, or the information part is empty; the
verdict does not read the log.
