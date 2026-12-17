# Status

What is built and checked, what is not done, and what it costs. The acceptance records linked below are the full record; this page is the short version.

## Built and checked

### The platform at jacamar.dev

- Live at [jacamar.dev](https://jacamar.dev) since 2026-12-02.
- It has a web dashboard, an OpenAI-compatible API gateway, prepaid billing on a double-entry ledger, and a pool manager that starts pods on demand, issues their certificates and stops idle ones.
- It runs on one AWS box with Postgres on RDS, and the AWS infrastructure is defined in Terraform.

### The benchmark lab

- It has swept engines (vLLM, SGLang), precisions and GPUs on RunPod and AWS.
- For each setup it finds the highest load held within the latency target, prices it per 1M tokens and gates it on quality.
- Every run records its config hash and full provenance, and `bench reproduce <id>` re-runs a stored run.
- Of its 19 acceptance items, 16 met, 1 changed by a recorded decision, 1 deferred to a later phase by the original project brief, and 1 partly done (the results site, below) ([record](phase0-acceptance.md)).

### The platform on a laptop with mock GPUs (M1)

- All ten checks passed ([record](phase1-m1-acceptance.md)).
- Gateway median added latency 4.9 ms.
- Zero balance overshoot under 64 concurrent requests.
- A revoked key refused 3 ms after the revoke commits.

### The GPU pool manager (M2)

- Tested offline against fakes: the full-stack test run passed every check ([record](phase1-m2-acceptance.md)).

### The AWS deployment at jacamar.dev (M3)

- Live; its live acceptance checks ran from 2026-12-02 to 2026-12-08 ([record](phase1-m3-acceptance.md)).
- They have all passed but one: the Stripe retry-and-resend check, which is partly done.
- Some passed only after a recorded failure and a fix, among them the secrets check.
- On mock pods the gateway added a median of 6.294 ms.

## Not done

### Real models on the public API

- Not yet. Today every reply an outside API key gets comes from a mock engine, not a real model.
- Real GPUs ran only in paid test sessions on rented RunPod GPUs, started by hand, with every other account's API keys revoked first.
- Opening the API to outside users on real GPUs comes with a later milestone, the go-live (M5): not started ([plan](phase1-runpod-plan.md#13-milestones-and-acceptance)).

### Real GPUs behind the live gateway (M4)

- Closed as not passed; its verdict printed "M4 FAILED (exit 1)" on 2026-12-16 ([record](phase1-m4-acceptance.md)).
- In paid test sessions, Qwen3-8B in BF16 on one L40S GPU and Llama 3.3 70B in FP8 on two H100s have served through the gateway to rented RunPod pods over mutual TLS.
- Its latency-under-load check, C10, runs each model at the lab's load through the gateway, straight to the pod, and against the engine called on the pod itself, and compares their p95 time to first token (TTFT), p95 time per output token (TPOT) and tokens per second.

#### Llama 3.3 70B in FP8 on two H100s

- Attempt 2 (2026-12-15): every driver item passed but C10 (one more, planned for the 8B only, did not apply).
- C10 FAILED on three TTFT p95 rules:
  - through the gateway, 378.468 ms against a bound of 360.027 ms;
  - straight to the pod, with the client's own connection set-up taken out, 353.161 against 349.997;
  - the gateway against the direct path's 363.377 plus 10 ms, 378.468 against 373.377.
- The same two checks as the 8B's below were only partly made.
- Nobody watched the RunPod console during the session (a manual safety check the spec planned for the 70B).
- Attempt 1, earlier that day, stopped while its pod was starting: the driver's cold-start check failed, "weight download too slow" (RunPod took 697 s to show the pod running).
- Attempt 1 is recorded as a slow-download bootstrap failure; C10 did not run in it.
- The FAIL stands until a later session measures a pass.
- The next planned step for the 70B is to fix what the diagnosis points at, then re-measure in one new paid 70B session ([what the diagnosis found](phase1-m4-acceptance.md#what-the-read-only-diagnosis-found-not-a-verdict)).

#### Qwen3-8B on one L40S

- Session of 2026-12-14: the driver passed every item.
- Two checks were only partly made: the pod proxies' half of the certificate-rollover log check (read over the rollover's own window, not the whole one), and the session's log scan.
- In that session, at the lab's load for that setup (2.2134 req/s of chat), the gateway path's TTFT p95 was 401.125 ms against 401.552 ms calling the pod directly, with a TPOT p95 of 41.428 ms ([record](phase1-m4-acceptance.md#c10-in-detail-ac675c6-8b)).
- At low load the gateway added a median of 3.998 ms.

Seven earlier 8B attempts did not pass. Five of them failed C10, and those FAILs stand ([release history](phase1-m4-acceptance.md#release-history-2026-12-05-to-2026-12-15)).

| Release | Date | Result |
|---|---|---|
| 076e3db | 2026-12-05 | stopped before C10: RunPod refused the pool manager's key |
| 076e3db | 2026-12-05 | stopped before C10: its pod failed its start |
| 9cf1e8d | 2026-12-05 | C10 FAIL; also failed the gateway's low-load overhead check, at 12.2 ms against under 10 ms |
| 24324b4 | 2026-12-09 | C10 FAIL; also failed the money check that compares the account balance's drop with the session's spend |
| a0f7154 | 2026-12-10 | C10 FAIL |
| e231259 | 2026-12-12 | C10 FAIL |
| f6ed82b | 2026-12-13/14 | C10 FAIL, by 0.132 ms on the direct path at the 10 ms pod-hop allowance then in force |

Of the five, the f6ed82b miss is the one that bears on the pod-hop allowance below.

#### The pod-hop allowance

- The pod hop: TTFT p95 straight to the pod, with the client's own connection set-up taken out, less that of the same requests sent to the engine from the pod itself, less the network round trip.
- C10's allowance for it moved from 10 ms to 20 ms after a failed run (PR #160).
- The 2026-12-14 8B session measured the hop at 11.640 ms, so it would have missed the old 10 ms ([why it moved](phase1-m4-acceptance.md#why-the-c10-pod-hop-allowance-moved-from-10-ms-to-20-ms)).

### Pod certificate rollover on real GPU pods

- Replacing the certificate authority behind the gateway-to-pod mTLS: partly.
- On mock pods it passed in the AWS deployment's acceptance run ([record](phase1-m3-acceptance.md)).
- In the 2026-12-14 (8B) and 2026-12-15 (70B) sessions every request that failed during the rollover was a 503 with Retry-After while the pool manager restarted (3 on each model), which the check's current rule allows.
- It is partly because the pod proxies' logs were read over the rollover's own window only, not over the longer window the runbook names (to the end of the scan after the last step) ([record](phase1-m4-acceptance.md)).
- A rollover with no failed request is planned for later.

### Other open items

- Stripe webhook retries: partly done. The retry schedule is measured for one failing delivery; the resend limit and a second failing delivery are not yet ([record](phase1-m3-acceptance.md)).
- The RunPod client that the lab and the pool manager share moved to RunPod's REST API v2 after the old API went away.
- The lab's paid smoke run has not yet passed end to end on v2, and some v2 checks have never been seen live ([spec](runpod-v2-migration-spec.md), §9).
- Re-running the headline findings by id: not possible. The database of the first 41 experiments was lost, and the reports' `bench reproduce` lines name runs from it; their config hashes and image digests stay in [reports/](../reports/) ([bench/budget.yaml](../bench/budget.yaml)).
- Speculative decoding (EAGLE3) on Qwen3-8B: its quality gate was inconclusive on IFEval, and settling that verdict needs more IFEval-like items or a second host, which has not been done ([write-up](perf/speculative-decoding.md)).
- A separate static benchmark-results site (not the jacamar.dev web app) and its waitlist form: built, not published; no waitlist backend ([site.md](site.md), [record](phase0-acceptance.md)).
- Live payments: payments run in Stripe test mode, so no real money changes hands ([record](phase1-m3-acceptance.md)).
- Google sign-in: not open yet; sign in with an email link instead.
- The Google consent screen is recorded in Google's testing mode, which admits only listed test users ([AWS deployment record](phase1-m3-acceptance.md), the secrets row, B4; [AWS deployment spec](phase1-m3-spec.md), the Google OAuth client row).

## What it costs

### Benchmark GPU spend

- It has a $399.75 overall cap ([bench/budget.yaml](../bench/budget.yaml)).
- The cap counts every billable run in the results database in use.
- It also counts two amounts carried over from databases no longer in use: $142.40 from the first 41 experiments (that database was lost) and $3.904562 from a later smoke test.
- Manual diagnostic pods run outside the bench runner are not in it (for example the $3.40 70B tuning pod in the [run notes](benchmark-lab.md#70b-tuning)).

### Real-GPU platform test spend (M4, 2026-12-05 to 2026-12-15)

- $21.1999 by the test driver's count, against the $52.50 cap set for M4 ([money table](phase1-m4-acceptance.md#money)).
- RunPod's own bill: $20.7222 on the serving account, plus $0.3621 billed on the bench account for the FP8 smoke test (the driver's count includes it as $0.3623).
- The bench's other runs and AWS are not in it.

### Hosting

- About $102 a month at AWS list prices for the whole AWS platform: the box, now a c8g.large, plus RDS, storage, secrets and monitoring.
- That is an estimate, not a bill ([cost table](phase1-m3-spec.md#14-costs-and-the-stage-b-cap)).

## How the lab measures

TTFT is the time to the first token; TPOT is the time per output token after the first.

- Goodput: the highest Poisson arrival rate at which the upper end of the 95% CI of TTFT p95 stays at or under 1 s and of TPOT p95 at or under 50 ms, over 3 repetitions per load.
- The goodput result is a bracket ([cost model](cost-model.md)).
- Cost per 1M tokens: the hourly price divided by throughput at goodput, with log-t CIs.
- Blended cost is the replica's hourly cost over all tokens at the workload's own input:output mix.
- A run-to-run variation over 10% marks a result untrusted and keeps it unranked.
- Quality gate: a paired bootstrap per item against BF16 on GSM8K, IFEval, tool calling and JSON schema, plus logprob limits (KL 0.05 nats, top-1 95%).
- Only PASS ships; FAIL and INCONCLUSIVE block ([quality gate](quality-gate.md)).
- Budget guards, TTL watchdogs and reapers cap paid runs ([provenance](benchmark-lab.md#provenance-and-reproduce), [budget rails](benchmark-lab.md#budget-rails)).
- The database of the first 41 experiments, which held the runs behind the findings on this page, was lost, so those runs cannot be re-run by id; their config hashes and image digests stay in the reports.

## What the lab found, in more detail

Measured on RunPod and AWS GPUs.

- Llama 3.3 70B in FP8 on a 2x H100 pod: $0.546 per 1M blended tokens, passing the quality gate on every task. That is still 2.60x DeepInfra's FP8 list price.
- BF16 on the same pod measured $2.37, but that result is untrusted (its run-to-run variation was over 10%), so it is indicative only.
- FP8 held 4x BF16's load with 1,024-token prompts and 1,024-token replies; of the loads tried, FP8 passed 2 req/s and failed 4, so its true limit lies in between ([write-up](writeups/70b-fp8-on-h100.md)).
- The quality gate caught two engines breaking strict tool calling on Qwen3-8B: SGLang 0.5.21 scored 11.11 points lower than vLLM, and TensorRT-LLM in BF16 13.83 points lower than vLLM BF16 ([SGLang result](benchmark-lab.md#qwen3-8b-vllm-vs-sglang-on-aws-g6exlarge-result-fccf9ed3-2026-10-12)).
- TensorRT-LLM's parser forced a prefix without the space Qwen3 writes. That was reported upstream as [NVIDIA/TensorRT-LLM#21903](https://github.com/NVIDIA/TensorRT-LLM/issues/21903), and a fix was submitted as [PR #21906](https://github.com/NVIDIA/TensorRT-LLM/pull/21906).
- TensorRT-LLM has since been removed from the lab ([TensorRT-LLM archive](archive/tensorrt-llm.md)).
- FP8 weights with an FP8 KV cache served Qwen3-8B chat at 2.4x BF16's rate for 45% of its blended cost, and still did not ship.
- Its gate was inconclusive on RunPod ([sweep](benchmark-lab.md#qwen3-8b-config-sweep-result-7a8237d0-2026-10-10)) and failed IFEval on AWS ([result](benchmark-lab.md#qwen3-8b-on-aws-g6exlarge-result-95cde129-2026-10-11)), so BF16 stays the only 8B setup cleared to serve.
- Why that setup gave only 2.4x: decode alone would give ~2.8-3.1x, but FP8 prefill is only 1.3x faster per token.
- The decode steps that also process a chunk of a new prompt are the slow tokens the p95 counts ([roofline and profiling](perf/roofline-and-profiling.md)).
- The [results page](benchmark-lab.md#headline-results) also covers speculative decoding, RunPod against AWS and why 4x L40S could not meet the latency target at any load.
