# Jacamar

Jacamar is an OpenAI-compatible API for open-weight LLMs, with prepaid billing. Every serving setup behind it is first measured in a benchmark lab: how much load it holds within a latency target, what 1M tokens cost at that load (with 95% confidence intervals), and whether quality holds against BF16. A faster setup that fails the quality gate does not ship. Site: **[jacamar.dev](https://jacamar.dev)**. The code name in this repo is Loom; packages and commands keep it.

**What is built**

- **The platform, live at [jacamar.dev](https://jacamar.dev) since 2026-12-02:** a web dashboard, an OpenAI-compatible API gateway, prepaid billing on a double-entry ledger, and a pool manager that starts pods on demand, issues their certificates and stops idle ones. It runs on one AWS box with Postgres on RDS, and the AWS infrastructure is defined in Terraform.
- **Real GPUs through the live gateway, in paid test sessions:** Qwen3-8B on one L40S GPU and Llama 3.3 70B in FP8 on two H100s have served through the gateway to rented RunPod pods over mutual TLS. In the last 8B session (2026-12-14), at the lab's load for that setup (2.2134 req/s of chat), the gateway path's TTFT p95 was 401.125 ms against 401.552 ms calling the pod directly, with a TPOT p95 of 41.428 ms; at low load the gateway added a median of 3.998 ms ([record](docs/phase1-m4-acceptance.md#c10-in-detail-ac675c6-8b)).
- **The benchmark lab:** it has swept engines (vLLM, SGLang), precisions and GPUs on RunPod and AWS, finding the highest load each setup holds within the latency target, pricing it per 1M tokens and gating it on quality. Every run records its config hash and full provenance, and `bench reproduce <id>` re-runs a stored run.
- **What it found:** Llama 3.3 70B in FP8 on a 2x H100 pod measured at $0.546 per 1M blended tokens, passing the quality gate on every task; and the gate caught two engines breaking strict tool calling on Qwen3-8B, one of them reported upstream with a fix submitted ([details](#what-the-lab-found)).

Status: the real-GPU acceptance tests (milestone M4) were closed as not passed on 2026-12-16, because the 70B failed its latency-under-load check; for the 8B the test driver passed every item, with two checks only partly made. Today the public API answers from a mock engine. See [what is and is not done](#what-is-and-is-not-done).

[Use the API](#use-the-api) · [Run the lab free](#quick-start-free-no-gpu) · [What is and is not done](#what-is-and-is-not-done) · [All results](docs/benchmark-lab.md#headline-results) · [Docs](docs/README.md)

## What the lab found

Measured on RunPod and AWS GPUs; [how the lab measures](#how-the-lab-measures).

- **Llama 3.3 70B in FP8 on a 2x H100 pod: $0.546 per 1M blended tokens, passing the quality gate on every task.** That is still 2.60x DeepInfra's FP8 list price. BF16 on the same pod measured $2.37, but that result is untrusted (its run-to-run variation was over 10%), so it is indicative only. FP8 held 4x BF16's load with 1,024-token prompts and 1,024-token replies; of the loads tried, FP8 passed 2 req/s and failed 4, so its true limit lies in between. [Write-up](docs/writeups/70b-fp8-on-h100.md).
- **The quality gate caught two engines breaking strict tool calling on Qwen3-8B: SGLang 0.5.21 scored 11.11 points lower than vLLM, and TensorRT-LLM in BF16 13.83 points lower than vLLM BF16.** See the [SGLang result](docs/benchmark-lab.md#qwen3-8b-vllm-vs-sglang-on-aws-g6exlarge-result-fccf9ed3-2026-10-12). TensorRT-LLM's parser forced a prefix without the space Qwen3 writes. That was reported upstream as [NVIDIA/TensorRT-LLM#21903](https://github.com/NVIDIA/TensorRT-LLM/issues/21903), and a fix was submitted as [PR #21906](https://github.com/NVIDIA/TensorRT-LLM/pull/21906). TensorRT-LLM has since been removed from the lab ([TensorRT-LLM archive](docs/archive/tensorrt-llm.md)).
- **FP8 weights with an FP8 KV cache served Qwen3-8B chat at 2.4x BF16's rate for 45% of its blended cost, and still did not ship.** Its gate was inconclusive on RunPod ([sweep](docs/benchmark-lab.md#qwen3-8b-config-sweep-result-7a8237d0-2026-10-10)) and failed IFEval on AWS ([result](docs/benchmark-lab.md#qwen3-8b-on-aws-g6exlarge-result-95cde129-2026-10-11)), so BF16 stays the only 8B setup cleared to serve.
- **Why that setup gave only 2.4x:** decode alone would give ~2.8-3.1x, but FP8 prefill is only 1.3x faster per token, and the decode steps that also process a chunk of a new prompt are the slow tokens the p95 counts ([roofline and profiling](docs/perf/roofline-and-profiling.md)).

![Qwen3-8B config sweep: goodput and cost per config, gate verdict marked](docs/img/8b-config-sweep.png)

Qwen3-8B on one L40S: goodput and blended cost per config; only BF16 is cleared to serve.

Every config with its confidence intervals and ship verdict, plus speculative decoding, RunPod against AWS and why 4x L40S could not meet the latency target at any load: [all results](docs/benchmark-lab.md#headline-results).

## Use the API

It works with the OpenAI SDKs. To get an account, sign in at [jacamar.dev](https://jacamar.dev) with an email link. A person reviews each request, and approved accounts start with $5 of free credit ([record](docs/phase1-m3-acceptance.md)). The base URL is `https://api.jacamar.dev/v1`; use a key from the dashboard's API keys page.

```bash
curl https://api.jacamar.dev/v1/chat/completions \
  -H "Authorization: Bearer $JACAMAR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "qwen3-8b", "messages": [{"role": "user", "content": "Hello"}]}'
```

- Models: `qwen3-8b` and `llama-3.3-70b-instruct-fp8`. Today every reply an outside API key gets comes from a mock engine, not a real model. In paid test sessions the models run on real GPUs (`qwen3-8b` on one L40S, the 70B on two H100s), but only the test driver's own account can call them then: before each acceptance session we revoke every other account's API keys, so a key you made earlier stops working and you make a new one afterwards ([spec](docs/phase1-m4-spec.md), §4, the preflight item C0, and §8).
- Prices and live status: `GET https://api.jacamar.dev/v1/models` needs no key. Prices come from the lab's measured cost at the latency target ([how a model is priced](docs/how-to/price-a-model.md)).
- Models start on demand. A model that is asleep or starting answers 503 with Retry-After.
- A non-streaming response carries its cost in the `X-Loom-Cost-USD` header (Loom is the code name); a stream carries it as `usage.cost_micros` in its final usage chunk when the client asks for usage ([contracts](docs/phase1-contracts.md)). A key can have a spend limit. The dashboard shows usage by day, model and key, and has a playground.

## How the lab measures

TTFT is the time to the first token; TPOT is the time per output token after the first.

- **Goodput:** the highest Poisson arrival rate at which the upper end of the 95% CI of TTFT p95 stays at or under 1 s and of TPOT p95 at or under 50 ms, over 3 repetitions per load. The result is a bracket ([cost model](docs/cost-model.md)).
- **Cost per 1M tokens:** the hourly price divided by throughput at goodput, with log-t CIs. Blended cost is the replica's hourly cost over all tokens at the workload's own input:output mix. A run-to-run variation over 10% marks a result untrusted and keeps it unranked.
- **Quality gate:** a paired bootstrap per item against BF16 on GSM8K, IFEval, tool calling and JSON schema, plus logprob limits (KL 0.05 nats, top-1 95%). Only PASS ships; FAIL and INCONCLUSIVE block ([quality gate](docs/quality-gate.md)).
- Every run records its config hash and full provenance, and `bench reproduce <id>` re-runs a stored run; budget guards, TTL watchdogs and reapers cap paid runs ([provenance](docs/benchmark-lab.md#provenance-and-reproduce), [budget rails](docs/benchmark-lab.md#budget-rails)). The database of the first 41 experiments, which held the runs behind the findings above, was lost, so those runs cannot be re-run by id; their config hashes and image digests stay in the reports.

## Quick start (free, no GPU)

Needs [uv](https://docs.astral.sh/uv/) (it installs the pinned Python 3.12). From a clone of this repository:

```bash
uv sync
mkdir -p results && export LOOM_DATABASE_URL=sqlite:///results/loom.db
uv run bench plan bench/experiments/mock-smoke.yaml   # estimate only
uv run bench run bench/experiments/mock-smoke.yaml
uv run bench report                                   # reports/leaderboard.{md,html,csv}
```

In PowerShell (not covered by CI), line 2 is `New-Item -ItemType Directory -Force results; $env:LOOM_DATABASE_URL = "sqlite:///results/loom.db"; $env:PYTHONUTF8 = "1"`.

You get 24 completed runs on a simulated GPU ([the spec](bench/experiments/mock-smoke.yaml): 2 setups x 2 workloads x 3 loads x 2 repetitions), a small quality gate between the two setups, and simulated spend that never counts toward the lab's real-money cap.

- The whole platform on mock pods and a Stripe stub, with Docker: [the whole stack](docs/local-dev.md#the-whole-stack).
- Tests: `uv run pytest -q` ([tests](docs/local-dev.md#tests)). The code is POSIX-first: on native Windows the gateway's tests do not collect, so pass the other test folders explicitly.
- Real GPU runs cost money: run `bench plan` first and read [docs/runbook-runpod.md](docs/runbook-runpod.md) (AWS: [docs/runbook.md](docs/runbook.md)).

## Architecture

```mermaid
flowchart LR
  subgraph Lab["Benchmark lab"]
    Y["experiment YAML + model registry"] --> R["runner: cost estimate, budget guard"]
    R --> GP["GPU hosts: RunPod pods or AWS EC2 instances, vLLM or SGLang"]
    R --> MK["simulated engine (free)"]
    GP --> LG["load search at the latency target"]
    MK --> LG
    GP --> EV["quality gate: evals, logprob divergence"]
    MK --> EV
    LG --> DB[("results DB")]
    EV --> DB
    DB --> RE["reports, compare, reproduce, roofline"]
  end
  subgraph Platform["Platform: jacamar.dev"]
    subgraph Box["one AWS box"]
      CD["Caddy (HTTPS)"]
      CD --> WB["web app: sign-in, keys, playground, usage, billing, models, admin"]
      CD --> GW["gateway: keys, rate limits, balance reserve"]
      GW --> RD[("Redis")]
      GW --> BL["billing: usage stream, double-entry ledger, Stripe (test mode)"]
      GW -->|mTLS| MP["mock pods on the box (default)"]
      PM["pool manager: starts and stops pods, leases, pod certificates, idle stop"] --> MP
    end
    CL["OpenAI SDK client"] --> CD
    BR["browser"] --> CD
    BL --> PG[("Postgres on RDS")]
    WB --> PG
    GW -->|mTLS| RP["RunPod GPU pods: pod proxy + vLLM (paid test sessions)"]
    PM --> RP
    TF["Terraform + deploy tooling"] -.->|builds| Box
    TF -.->|builds| PG
  end
  RE -.->|prices from measured cost| GW
```

Code is in `bench/`, `services/` and `apps/web/`; Terraform and deploy tooling are in `infra/aws/` and `deploy/`. Where things run: [docs/phase1-runpod-plan.md](docs/phase1-runpod-plan.md#3-where-things-run); service interfaces: [docs/phase1-contracts.md](docs/phase1-contracts.md); security: [docs/security.md](docs/security.md).

## What is and is not done

**Built and checked** (exceptions named in each line and under Not done)

- Benchmark lab: of its 19 acceptance items, 16 met, 1 changed by a recorded decision, 1 deferred to a later phase by the original project brief, and 1 partly done (the results site, below) ([record](docs/phase0-acceptance.md)).
- The whole platform on a laptop with mock GPUs: all ten checks passed. Gateway median added latency 4.9 ms; zero balance overshoot under 64 concurrent requests; a revoked key refused 3 ms after the revoke commits ([record](docs/phase1-m1-acceptance.md)).
- The GPU pool manager, tested offline against fakes: the full-stack test run passed every check ([record](docs/phase1-m2-acceptance.md)).
- The AWS deployment at jacamar.dev: live; its live acceptance checks, run from 2026-12-02 to 2026-12-08 (some passed only after a recorded failure and a fix, among them the secrets check), have all passed but one: the Stripe retry-and-resend check, which is partly done. On mock pods the gateway added a median of 6.294 ms ([record](docs/phase1-m3-acceptance.md)).

**Not done**

- Real models on the public API: not yet. Today every reply an outside API key gets comes from a mock engine, not a real model. Real GPUs ran only in paid test sessions on rented RunPod GPUs, started by hand, with every other account's API keys revoked first. Opening the API to outside users on real GPUs comes with a later milestone, the go-live (M5): not started ([plan](docs/phase1-runpod-plan.md#13-milestones-and-acceptance)).
- Real GPUs behind the live gateway (milestone M4): closed as not passed; its verdict printed "M4 FAILED (exit 1)" on 2026-12-16 ([record](docs/phase1-m4-acceptance.md)). Its latency-under-load check, C10, runs each model at the lab's load through the gateway, straight to the pod, and against the engine called on the pod itself, and compares their TTFT and TPOT p95.
  - Llama 3.3 70B in FP8 on two H100s, attempt 2 (2026-12-15): every driver item passed but C10 (one more, planned for the 8B only, did not apply), and C10 FAILED on three TTFT p95 rules (through the gateway 378.468 ms against a bound of 360.027 ms; straight to the pod, with the client's own connection set-up taken out, 353.161 against 349.997; the gateway against the direct path's 363.377 plus 10 ms, 378.468 against 373.377). The same two checks as the 8B's below were only partly made, and nobody watched the RunPod console during the session (a manual safety check the spec planned for the 70B). Attempt 1, earlier that day, stopped while its pod was starting (the driver's cold-start check failed, "weight download too slow": RunPod took 697 s to show the pod running), recorded as a slow-download bootstrap failure; C10 did not run in it. The FAIL stands until a later session measures a pass; the next planned step for the 70B is to fix what the diagnosis points at, then re-measure in one new paid 70B session ([what the diagnosis found](docs/phase1-m4-acceptance.md#what-the-read-only-diagnosis-found-not-a-verdict)).
  - Qwen3-8B on one L40S (2026-12-14): the driver passed every item; two checks were only partly made: the pod proxies' half of the certificate-rollover log check (read over the rollover's own window, not the whole one), and the session's log scan. Seven earlier 8B attempts did not pass. Two, on release 076e3db (2026-12-05), stopped before C10: the first when RunPod refused the pool manager's key, the second when its pod failed its start. Five failed C10 (one of them, release 9cf1e8d, also failed the gateway's low-load overhead check, at 12.2 ms against under 10 ms; another, 24324b4, also failed the money check that compares the account balance's drop with the session's spend), and those FAILs stand; only one of them (release f6ed82b, a 0.132 ms miss) was about the pod-hop allowance below.
  - C10's pod-hop allowance (the pod hop: TTFT p95 straight to the pod, with the client's own connection set-up taken out, less that of the same requests sent to the engine from the pod itself, less the network round trip) moved from 10 ms to 20 ms after a failed run (PR #160). The 2026-12-14 8B session measured the hop at 11.640 ms, so it would have missed the old 10 ms ([why it moved](docs/phase1-m4-acceptance.md#why-the-c10-pod-hop-allowance-moved-from-10-ms-to-20-ms)).
- Pod certificate rollover on real GPU pods (replacing the certificate authority behind the gateway-to-pod mTLS): partly. On mock pods it passed in the AWS deployment's acceptance run ([record](docs/phase1-m3-acceptance.md)). In both 2026-12-14/15 sessions every request that failed during the rollover was a 503 with Retry-After while the pool manager restarted (3 on each model), which the check's current rule allows; it is partly because the pod proxies' logs were read over the rollover's own window only, not over the longer window the runbook names (to the end of the scan after the last step) ([record](docs/phase1-m4-acceptance.md)). A rollover with no failed request is planned for later.
- Stripe webhook retries: partly done. The retry schedule is measured for one failing delivery; the resend limit and a second failing delivery are not yet ([record](docs/phase1-m3-acceptance.md)).
- The RunPod client that the lab and the pool manager share moved to RunPod's REST API v2 after the old API went away. The lab's paid smoke run has not yet passed end to end on it, and some v2 checks have never been seen live ([spec](docs/runpod-v2-migration-spec.md), §9).
- Re-running the headline findings by id: not possible. The database of the first 41 experiments was lost; their config hashes and image digests stay in [reports/](reports/) ([bench/budget.yaml](bench/budget.yaml)).
- Speculative decoding (EAGLE3) on Qwen3-8B: its quality gate was inconclusive on IFEval; settling it needs more IFEval-like items or a second host, and has not been done ([write-up](docs/perf/speculative-decoding.md)).
- A separate static benchmark-results site (not the jacamar.dev web app) and its waitlist form: built, not published; no waitlist backend ([docs/site.md](docs/site.md), [record](docs/phase0-acceptance.md)).
- Live payments: payments run in Stripe test mode, so no real money changes hands ([record](docs/phase1-m3-acceptance.md)).
- Google sign-in: not open yet. Its consent screen is recorded in Google's testing mode, which admits only listed test users; sign in with an email link instead ([AWS deployment record](docs/phase1-m3-acceptance.md), the secrets row, B4; [AWS deployment spec](docs/phase1-m3-spec.md), the Google OAuth client row).

**What it costs**

- Benchmark GPU spend has a $399.75 overall cap. It counts every billable run in the results database in use, plus two amounts carried over from databases no longer in use: $142.40 from the first 41 experiments (that database was lost) and $3.904562 from a later smoke test ([bench/budget.yaml](bench/budget.yaml)). Manual diagnostic pods run outside the bench runner are not in it (for example the $3.40 70B tuning pod in the [run notes](docs/benchmark-lab.md#70b-tuning)).
- Real-GPU platform test spend (M4, 2026-12-05 to 2026-12-15): $21.1999 as counted by our test driver, against the $52.50 cap set for M4. RunPod's own bill: $20.7222 on the serving account, plus $0.3621 on the bench account for the FP8 smoke test, which the driver's count includes. The bench's other runs and AWS are not in it ([money table](docs/phase1-m4-acceptance.md#money)).
- Hosting: about $102 a month at AWS list prices for the whole AWS platform (the box, now a c8g.large, plus RDS, storage, secrets and monitoring), an estimate, not a bill ([cost table](docs/phase1-m3-spec.md#14-costs-and-the-stage-b-cap)).

## Docs and write-ups

- Results: [all results](docs/benchmark-lab.md#headline-results) and the full run notes in [docs/benchmark-lab.md](docs/benchmark-lab.md).
- Reports: every config hash and image digest, in [reports/](reports/) (their `bench reproduce` lines name runs from the lost database).
- Write-ups: [70B FP8 on H100](docs/writeups/70b-fp8-on-h100.md), [roofline and profiling](docs/perf/roofline-and-profiling.md), [speculative decoding](docs/perf/speculative-decoding.md), and [TensorRT-LLM, November 2026; engine since removed](docs/archive/tensorrt-llm.md).
- Method: [quality gate](docs/quality-gate.md), [cost model](docs/cost-model.md).
- Platform: [plan](docs/phase1-runpod-plan.md), [contracts](docs/phase1-contracts.md), [security](docs/security.md), [local development](docs/local-dev.md).
- Operations: [RunPod runbook](docs/runbook-runpod.md), [AWS runbook](docs/runbook.md), [platform runbook](docs/runbook-platform.md).
- Acceptance records: [benchmark lab](docs/phase0-acceptance.md), [platform on a laptop](docs/phase1-m1-acceptance.md), [pool manager](docs/phase1-m2-acceptance.md), [AWS deployment](docs/phase1-m3-acceptance.md), [real GPUs](docs/phase1-m4-acceptance.md).
- [docs/README.md](docs/README.md) is the docs index; [docs/PLAN.md](docs/PLAN.md) holds the plan and decisions.

## License

Licensed under Apache-2.0 ([LICENSE](LICENSE)).
