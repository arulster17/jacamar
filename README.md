# Jacamar

Jacamar is an OpenAI-compatible API for open-weight LLMs, with prepaid billing, built on a
benchmark lab that measures how much load each serving setup holds within a latency target,
what 1M tokens cost at that load (with 95% confidence intervals), and whether quality holds
against BF16. A faster setup that fails the quality gate does not ship.
Site: **[jacamar.dev](https://jacamar.dev)**. The code name in this repo is Loom; packages
and commands keep it.

**What is live today**

- jacamar.dev has served since 2026-12-02 from one AWS box (web app, API gateway, billing,
  GPU pool manager) with Postgres on RDS, all built with Terraform. Every live check of that
  deployment passed except one, the Stripe webhook retry-and-resend check, which is partly
  done ([record](docs/phase1-m3-acceptance.md)).
- Anyone can request an account. A person reviews each one, and approved accounts start
  with $5 of free credit. Payments run in Stripe test mode, so no real money changes hands.
- Outside paid test sessions, the API answers from a mock engine, not a real model.
- Real-GPU serving through the platform has **not passed** its acceptance test. Qwen3-8B on
  one L40S GPU has served through the live gateway in paid test sessions, and the
  latency-under-load check failed each time it was measured. The 70B model has not run on
  the platform ([record](docs/phase1-m4-acceptance.md)).

[Use the API](#use-the-api) · [Run the lab free](#quick-start-free-no-gpu) · [What is and is not done](#what-is-and-is-not-done) · [All results](docs/benchmark-lab.md#headline-results) · [Docs](docs/README.md)

## What the lab found

Measured on RunPod and AWS GPUs; [how the lab measures](#how-the-lab-measures).

- **Llama 3.3 70B in FP8 held 4x the load of BF16 on the same 2x H100 pod** (2 vs 0.5 req/s), passed the quality gate on every task, and cut blended cost from $2.37 to $0.546 per 1M tokens. The 4x is bounded by the search grid (FP8 passed 2 req/s and failed 4), the BF16 figure is untrusted (its run-to-run variation was over 10%), and FP8 still costs 2.60x DeepInfra's FP8 list price. [Write-up](docs/writeups/70b-fp8-on-h100.md).
- **The quality gate caught two engines breaking strict tool calling on Qwen3-8B.** SGLang 0.5.21 lost 11.11 points against vLLM ([result](docs/benchmark-lab.md#qwen3-8b-vllm-vs-sglang-on-aws-g6exlarge-result-fccf9ed3-2026-10-12)). TensorRT-LLM lost 13.83 points in BF16, because its parser forced a prefix without the space Qwen3 writes. That was reported upstream as [NVIDIA/TensorRT-LLM#21903](https://github.com/NVIDIA/TensorRT-LLM/issues/21903), and a fix was submitted as [PR #21906](https://github.com/NVIDIA/TensorRT-LLM/pull/21906) ([TensorRT-LLM archive](docs/archive/tensorrt-llm.md)).
- **The cheaper 8B setups did not ship.** FP8 weights with an FP8 KV cache served Qwen3-8B chat at 2.4x BF16's rate for 45% of its blended cost. Its gate was inconclusive on RunPod and failed IFEval on AWS, so BF16 stays the only shipped 8B setup ([sweep](docs/benchmark-lab.md#qwen3-8b-config-sweep-result-7a8237d0-2026-10-10)).
- **Why that setup gave 2.4x and not the 3.1x the decode math predicts:** chat brings prompts to prefill too, and those prefill chunks ride inside decode steps and stretch the p95 tail ([roofline and profiling](docs/perf/roofline-and-profiling.md)).

![Qwen3-8B config sweep: goodput and cost per config, gate verdict marked](docs/img/8b-config-sweep.png)

Qwen3-8B on one L40S: goodput and blended cost per config; only BF16 ships.

Every config with its confidence intervals and ship verdict, plus speculative decoding, RunPod against AWS and the 4x L40S dead end: [all results](docs/benchmark-lab.md#headline-results).

## Use the API

It works with the OpenAI SDKs. The base URL is `https://api.jacamar.dev/v1`; once your account is approved, use a key from the dashboard's API keys page.

```bash
curl https://api.jacamar.dev/v1/chat/completions \
  -H "Authorization: Bearer $LOOM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "qwen3-8b", "messages": [{"role": "user", "content": "Hello"}]}'
```

- Models: `qwen3-8b` and `llama-3.3-70b-instruct-fp8`.
- Prices and live status: `GET https://api.jacamar.dev/v1/models` needs no key. Prices come from the lab's measured cost at the latency target ([how a model is priced](docs/how-to/price-a-model.md)).
- Models start on demand. A model that is asleep or starting answers 503 with Retry-After.
- Each response carries its cost in the `X-Loom-Cost-USD` header. A key can have a spend limit. The dashboard shows usage by day, model and key, and has a playground.
- Outside paid test sessions the replies come from a mock engine.

## How the lab measures

TTFT is the time to the first token; TPOT is the time per output token after the first.

- **Goodput:** the highest Poisson arrival rate at which the upper end of the 95% CI of TTFT p95 stays at or under 1 s and of TPOT p95 at or under 50 ms, over 3 repetitions per load. The result is a bracket ([cost model](docs/cost-model.md)).
- **Cost per 1M tokens:** the hourly price divided by throughput at goodput, with log-t CIs. A run-to-run variation over 10% marks a result untrusted and keeps it unranked.
- **Quality gate:** a paired bootstrap per item against BF16 on GSM8K, IFEval, tool calling and JSON schema, plus logprob limits (KL 0.05 nats, top-1 95%). Only PASS ships; FAIL and INCONCLUSIVE block ([quality gate](docs/quality-gate.md)).
- Every run is stored with its config hash and re-runs with `bench reproduce <id>`; budget guards, TTL watchdogs and reapers cap paid runs ([provenance](docs/benchmark-lab.md#provenance-and-reproduce), [budget rails](docs/benchmark-lab.md#budget-rails)).

## Quick start (free, no GPU)

Needs [uv](https://docs.astral.sh/uv/) (it installs the pinned Python 3.12). From a clone of this repository:

```bash
uv sync
mkdir -p results && export LOOM_DATABASE_URL=sqlite:///results/loom.db
uv run bench plan bench/experiments/mock-smoke.yaml   # estimate only
uv run bench run bench/experiments/mock-smoke.yaml
uv run bench report                                   # reports/leaderboard.{md,html,csv}
```

In PowerShell, line 2 is `New-Item -ItemType Directory -Force results; $env:LOOM_DATABASE_URL = "sqlite:///results/loom.db"`.

You get 24 completed runs on a simulated GPU (2 setups x 2 workloads x 3 loads x 2 repetitions), a small quality gate between the two setups, and simulated spend that never counts toward the overall cap.

- The whole platform on mock pods and a Stripe stub, with Docker: [the whole stack](docs/local-dev.md#the-whole-stack).
- Tests: `uv run pytest -q` ([tests](docs/local-dev.md#tests)). The code is POSIX-first: on native Windows the gateway's tests do not collect, so pass the other test folders explicitly.
- Real GPU runs cost money: run `bench plan` first and read [docs/runbook-runpod.md](docs/runbook-runpod.md) (AWS: [docs/runbook.md](docs/runbook.md)).

## Architecture

```mermaid
flowchart LR
  subgraph Lab["Benchmark lab"]
    Y["experiment YAML + model registry"] --> R["runner: cost estimate, budget guard"]
    R --> GP["GPU pods on RunPod or AWS: vLLM, SGLang"]
    R --> MK["simulated engine (free)"]
    GP --> LG["load search at the latency target"]
    MK --> LG
    GP --> EV["quality gate: evals, logprob divergence"]
    MK --> EV
    LG --> DB[("results DB")]
    EV --> DB
    DB --> RE["reports, compare, reproduce, roofline"]
  end
  subgraph Platform["Platform: jacamar.dev, one AWS box"]
    CL["OpenAI SDK client"] --> CD["Caddy (HTTPS)"]
    BR["browser"] --> CD
    CD --> WB["web app: sign-in, keys, playground, usage, billing, models, admin"]
    CD --> GW["gateway: keys, rate limits, balance reserve"]
    GW --> RD[("Redis")]
    GW --> BL["billing: usage stream, double-entry ledger, Stripe (test mode)"]
    BL --> PG[("Postgres on RDS")]
    WB --> PG
    GW -->|mTLS| MP["mock pods on the box (default)"]
    GW -->|mTLS| RP["RunPod GPU pods: pod proxy + vLLM (paid test sessions)"]
    PM["pool manager: starts and stops pods, leases, pod certificates, idle stop"] --> MP
    PM --> RP
    TF["Terraform + deploy tooling"]
  end
  RE -.->|prices from measured cost| GW
```

Code is in `bench/`, `services/` and `apps/web/`; Terraform and deploy tooling are in `infra/aws/` and `deploy/`. Where things run: [docs/phase1-runpod-plan.md](docs/phase1-runpod-plan.md#3-where-things-run); service interfaces: [docs/phase1-contracts.md](docs/phase1-contracts.md); security: [docs/security.md](docs/security.md).

## What is and is not done

**Done**

- Benchmark lab: every item met, changed by a recorded decision or deferred, except the public results page and waitlist: site built, not published; no waitlist backend ([record](docs/phase0-acceptance.md)).
- The whole platform on a laptop with mock GPUs: all ten checks passed. Gateway median added latency 4.9 ms; zero balance overshoot under 64 concurrent requests; a revoked key refused 3 ms after the revoke commits ([record](docs/phase1-m1-acceptance.md)).
- The GPU pool manager, tested offline against fakes: the stack run passed every check ([record](docs/phase1-m2-acceptance.md)).
- The AWS deployment at jacamar.dev: every live check passed except the Stripe retry-and-resend check, which is partly done. On mock pods the gateway added a median of 6.294 ms ([record](docs/phase1-m3-acceptance.md)).

**Not done**

- Real GPUs behind the live gateway: not passed ([record](docs/phase1-m4-acceptance.md)). The latency-under-load check failed each time it was measured. The check of our spend against RunPod's bill failed in one session and is pending in another. The gateway overhead check at low load passed in the two latest sessions and failed in an earlier one.
- The 70B model and its FP8 smoke test: not run on the platform.
- Pod certificate rollover: in each of the two latest sessions 4 requests failed during the rollover, each a 503 with Retry-After, and the record has the check as partly. A rollover with no failed request is planned for go-live.
- The move to RunPod's REST API v2: no end-to-end smoke pass yet ([spec](docs/runpod-v2-migration-spec.md)).
- Go-live with both models on real GPUs: not started ([plan](docs/phase1-runpod-plan.md)).
- Public results site: built, not published ([docs/site.md](docs/site.md)).
- Live payments: Stripe test mode only.

**What it costs**

- Benchmark GPU spend: $142.40 over 41 experiments from the lab's first phase (that results database was lost, so the figure is carried over), plus $3.904562 for a later smoke (four runs), against a $399.75 overall cap ([bench/budget.yaml](bench/budget.yaml)). Manual diagnostic pods are outside it.
- Each paid platform test session's cost is in the [real-GPU record's money table](docs/phase1-m4-acceptance.md#money).
- Hosting: about $102 a month at AWS list prices for the current box, an estimate, not a bill ([cost table](docs/phase1-m3-spec.md#14-costs-and-the-stage-b-cap)).

## Docs and write-ups

- Results: [all results](docs/benchmark-lab.md#headline-results) and the full run notes in [docs/benchmark-lab.md](docs/benchmark-lab.md).
- Write-ups: [70B FP8 on H100](docs/writeups/70b-fp8-on-h100.md), [roofline and profiling](docs/perf/roofline-and-profiling.md), [speculative decoding](docs/perf/speculative-decoding.md), and [TensorRT-LLM, November 2026; engine since removed](docs/archive/tensorrt-llm.md).
- Method: [quality gate](docs/quality-gate.md), [cost model](docs/cost-model.md).
- Platform: [plan](docs/phase1-runpod-plan.md), [contracts](docs/phase1-contracts.md), [security](docs/security.md), [local development](docs/local-dev.md).
- Operations: [RunPod runbook](docs/runbook-runpod.md), [AWS runbook](docs/runbook.md), [platform runbook](docs/runbook-platform.md).
- Acceptance records: [benchmark lab](docs/phase0-acceptance.md), [platform on a laptop](docs/phase1-m1-acceptance.md), [pool manager](docs/phase1-m2-acceptance.md), [AWS deployment](docs/phase1-m3-acceptance.md), [real GPUs](docs/phase1-m4-acceptance.md).
- [docs/README.md](docs/README.md) indexes every doc; [docs/PLAN.md](docs/PLAN.md) holds the plan and decisions.

## License

Licensed under Apache-2.0 ([LICENSE](LICENSE)).
