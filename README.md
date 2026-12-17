<p align="center"><img src="docs/img/jacamar-logo.svg" width="96" alt="Jacamar logo, a pixel bird"></p>
<h1 align="center">Jacamar</h1>
<p align="center">OpenAI-compatible inference for open-weight LLMs, with a benchmark lab that measures each configuration's cost, latency and quality.</p>
<p align="center"><a href="https://jacamar.dev">jacamar.dev</a> · <a href="docs/README.md">Docs</a> · <a href="docs/benchmark-lab.md#headline-results">Results</a> · <a href="docs/status.md">Status</a></p>

Each serving configuration (engine, precision, GPU) is benchmarked for throughput at a latency target, blended cost per 1M tokens and quality against BF16; a faster one is selected only if it passes the [quality gate](docs/quality-gate.md). This repository holds the platform (gateway, billing, GPU pool manager, dashboard) and the benchmark lab.

## Quickstart

> [!NOTE]
> The hosted API currently returns responses from a mock engine, not a real model. Real models have run on GPUs only in paid test sessions; see [Project status](#project-status).

Install the SDK with `pip install openai`, then run:

```python
import os
from openai import OpenAI

client = OpenAI(base_url="https://api.jacamar.dev/v1", api_key=os.environ["JACAMAR_API_KEY"])

stream = client.chat.completions.create(
    model="qwen3-8b",
    messages=[{"role": "user", "content": "Say hello."}],
    stream=True,
)

for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
```

To get a key, sign in at [jacamar.dev](https://jacamar.dev) with an email link (new accounts are approved manually), then create one on the API keys page. See [Using the API](docs/api.md) for models, pricing and usage.

## Benchmark results

Goodput: the highest tested request rate within the latency target (p95 time to first token ≤ 1 s, p95 time per output token ≤ 50 ms, errors ≤ 1%; each judged on the upper end of the 95% confidence interval over 3 repetitions). In parentheses: the lowest rate that failed. Measured on RunPod.

[All results](docs/benchmark-lab.md#headline-results) · Method: [cost model](docs/cost-model.md), [quality gate](docs/quality-gate.md)

| Configuration | Goodput | Blended cost per 1M tokens | Quality gate vs BF16 | Lab decision |
|---|---|---|---|---|
| Llama 3.3 70B, FP8, 2x H100 (1k in, 1k out) | 2 req/s (fails at 4) | $0.5464 | pass | selected |
| Qwen3-8B, BF16, 1x L40S (chat) | 2.213 req/s (fails at 2.449) | $0.1032 | reference | selected |
| Qwen3-8B, FP8 + FP8 KV cache, 1x L40S (chat) | 5.239 req/s (fails at 5.511) | $0.0467 | inconclusive; failed IFEval on AWS | blocked by the gate |

![Qwen3-8B config sweep: goodput and cost per config, gate verdict marked](docs/img/8b-config-sweep.png)

On AWS (1x L40S), the gate also failed two engines on strict tool calling with Qwen3-8B, against vLLM 0.30.0 BF16: SGLang 0.5.21 by 11.11 points and TensorRT-LLM 1.4.0rc2 BF16 by 13.83. TensorRT-LLM's tool parser forced a prefix without the space Qwen3 writes after `"name":`; reported as [NVIDIA/TensorRT-LLM#21903](https://github.com/NVIDIA/TensorRT-LLM/issues/21903), fix submitted in [#21906](https://github.com/NVIDIA/TensorRT-LLM/pull/21906) ([details](docs/archive/tensorrt-llm.md)).

## Architecture

- **Gateway**: OpenAI-compatible API with API keys, rate limiting and balance reservation; connects to GPU pods over mutual TLS (mTLS).
- **Billing**: prepaid credit on a double-entry ledger in Postgres, with Stripe in test mode.
- **Pool manager**: starts GPU pods on demand, issues their TLS certificates and stops idle pods.
- **Benchmark lab**: sweeps engines (vLLM, SGLang), precisions and GPUs on RunPod and AWS, prices each configuration per 1M tokens at the latency target and gates it on quality.

The platform runs on a single EC2 instance with Postgres on RDS, provisioned with Terraform. Package and command names use the internal code name `loom`.

Layout: `bench/` benchmark lab · `services/` platform services, dev stack and acceptance drivers · `apps/web/` dashboard · `infra/aws/` Terraform · `deploy/` production config. See [where things run](docs/phase1-runpod-plan.md#3-where-things-run).

<details>
<summary>Architecture diagram</summary>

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

</details>

## Run locally

No GPU or cloud account needed. Requires [uv](https://docs.astral.sh/uv/), which installs the pinned Python 3.12.

```bash
git clone https://github.com/arulster17/jacamar && cd jacamar
uv sync
mkdir -p results && export LOOM_DATABASE_URL=sqlite:///results/loom.db
uv run bench plan bench/experiments/mock-smoke.yaml   # estimate only
uv run bench run bench/experiments/mock-smoke.yaml
uv run bench report                                   # reports/leaderboard.{md,html,csv}
```

This runs 24 load tests and a small quality gate on a simulated GPU and writes a leaderboard to `reports/`. For the full platform in Docker, the test suite and paid GPU runs, see [docs/local-dev.md](docs/local-dev.md).

## Project status

- Live at [jacamar.dev](https://jacamar.dev) since 2026-12-02; the public API answers from a mock engine.
- Milestone M4 (acceptance on real GPUs) was closed as not passed on 2026-12-16: Llama 3.3 70B missed three p95 time-to-first-token bounds under load.
- Qwen3-8B (session of 2026-12-14): the test driver passed every check; two log checks were only partly made.

Details: [docs/status.md](docs/status.md).

## Documentation

- Results: [headline results](docs/benchmark-lab.md#headline-results), [run notes](docs/benchmark-lab.md), [reports](reports/) (config hashes and image digests)
- Write-ups: [70B FP8 on H100](docs/writeups/70b-fp8-on-h100.md), [roofline and profiling](docs/perf/roofline-and-profiling.md), [speculative decoding](docs/perf/speculative-decoding.md), [TensorRT-LLM (archived)](docs/archive/tensorrt-llm.md)
- Method: [quality gate](docs/quality-gate.md), [cost model](docs/cost-model.md)
- Platform: [API](docs/api.md), [plan](docs/phase1-runpod-plan.md), [contracts](docs/phase1-contracts.md), [security](docs/security.md), [local development](docs/local-dev.md)
- Runbooks: [RunPod](docs/runbook-runpod.md), [AWS](docs/runbook.md), [platform](docs/runbook-platform.md)
- Acceptance records: [Phase 0 (lab)](docs/phase0-acceptance.md), [M1 (local stack)](docs/phase1-m1-acceptance.md), [M2 (pool manager)](docs/phase1-m2-acceptance.md), [M3 (AWS)](docs/phase1-m3-acceptance.md), [M4 (real GPUs)](docs/phase1-m4-acceptance.md)
- [Status](docs/status.md), [docs index](docs/README.md), [plan and decisions](docs/PLAN.md)

## License

Licensed under the [Apache License 2.0](LICENSE).
