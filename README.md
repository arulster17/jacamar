<p align="center"><img src="docs/img/jacamar-logo.svg" width="96" alt="Jacamar logo, a pixel bird"></p>
<h1 align="center">Jacamar</h1>
<p align="center">An OpenAI-compatible inference API for open-weight LLMs, backed by a benchmark lab.</p>
<p align="center"><a href="https://jacamar.dev">jacamar.dev</a> · <a href="docs/README.md">Docs</a> · <a href="docs/benchmark-lab.md#headline-results">Results</a> · <a href="docs/status.md">Status</a></p>

Jacamar is an OpenAI-compatible API for open-weight LLMs, with prepaid billing. A benchmark lab measures each serving setup for goodput at a latency target, cost per 1M tokens and quality against BF16, and a faster setup is cleared to serve only if it passes the quality gate.

## Quickstart

```python
import os
from openai import OpenAI

client = OpenAI(
    base_url="https://api.jacamar.dev/v1",
    api_key=os.environ["JACAMAR_API_KEY"],
)

stream = client.chat.completions.create(
    model="qwen3-8b",
    messages=[{"role": "user", "content": "Say hello."}],
    stream=True,
)

for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
```

> **Note:** The public API currently answers from a mock engine, not a real model. Real GPUs have served only in paid test sessions.

Create an API key in the dashboard at [jacamar.dev](https://jacamar.dev) after signing in with an email link; new accounts are approved by hand. See [Using the API](docs/api.md) for models, prices and usage.

## Benchmark results

Measured on RunPod GPUs. Goodput is the highest tested request rate that met the latency target (p95 time to first token at most 1 s, p95 time per output token at most 50 ms); the bracket shows the next rate tested, which missed it.

[All results](docs/benchmark-lab.md#headline-results) · Method: [cost model](docs/cost-model.md), [quality gate](docs/quality-gate.md)

| Setup | Goodput | Cost per 1M tokens | Quality gate vs BF16 | Verdict |
|---|---|---|---|---|
| Llama 3.3 70B, FP8, 2x H100 (1k in, 1k out) | 2 req/s (4 missed) | $0.5464 | pass | cleared to serve (FP8) |
| Qwen3-8B, BF16, 1x L40S (chat) | 2.213 req/s (2.449 missed) | $0.1032 | reference | cleared to serve (BF16) |
| Qwen3-8B, FP8 + FP8 KV cache, 1x L40S (chat) | 5.239 req/s (5.511 missed) | $0.0467 | inconclusive (RunPod), failed IFEval (AWS) | not cleared to serve |

![Qwen3-8B config sweep: goodput and cost per config, gate verdict marked](docs/img/8b-config-sweep.png)

The quality gate also caught two engines breaking strict tool calling on Qwen3-8B: SGLang 0.5.21 scored 11.11 points below vLLM, and TensorRT-LLM in BF16 13.83 points below vLLM BF16. The TensorRT-LLM bug was reported upstream as [#21903](https://github.com/NVIDIA/TensorRT-LLM/issues/21903), and a fix was submitted in [PR #21906](https://github.com/NVIDIA/TensorRT-LLM/pull/21906); see the [TensorRT-LLM archive](docs/archive/tensorrt-llm.md).

## Architecture

- **Gateway**: the OpenAI-compatible API, with API keys, rate limits and balance reservation; it connects to GPU pods over mutual TLS (mTLS).
- **Billing**: prepaid credit on a double-entry ledger in Postgres, with Stripe in test mode.
- **Pool manager**: starts GPU pods on demand, issues their certificates and stops idle pods.
- **Benchmark lab**: sweeps engines (vLLM, SGLang), precisions and GPUs on RunPod and AWS, and prices each setup per 1M tokens.

The platform runs on a single AWS instance with Postgres on RDS, provisioned with Terraform. Packages and commands use the internal code name, Loom.

Layout: `bench/` (benchmark lab), `services/` (gateway, billing, pool manager, pod proxy), `apps/web/` (dashboard), `infra/aws/` and `deploy/` (Terraform, deploy tooling). See [where things run](docs/phase1-runpod-plan.md#3-where-things-run).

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

Runs at no cost and needs no GPU. Requires [uv](https://docs.astral.sh/uv/), which installs the pinned Python 3.12.

```bash
uv sync
mkdir -p results && export LOOM_DATABASE_URL=sqlite:///results/loom.db
uv run bench plan bench/experiments/mock-smoke.yaml   # estimate only
uv run bench run bench/experiments/mock-smoke.yaml
uv run bench report                                   # reports/leaderboard.{md,html,csv}
```

This completes 24 runs on a simulated GPU and a small quality gate; its simulated spend never counts toward the lab's real-money cap. For the full platform in Docker, the test suite, Windows notes and paid GPU runs, see [docs/local-dev.md](docs/local-dev.md).

## Project status

[jacamar.dev](https://jacamar.dev) has been live since 2026-12-02. Milestone M4, acceptance on real GPUs, was closed as not passed on 2026-12-16 because Llama 3.3 70B failed its latency-under-load check.

For Qwen3-8B, the test driver passed every item, with two checks only partly made. See [docs/status.md](docs/status.md) for what is built, what is not, and what it costs.

## Documentation

- Results: [headline results](docs/benchmark-lab.md#headline-results), [run notes](docs/benchmark-lab.md), [reports](reports/) (config hashes and image digests)
- Write-ups: [70B FP8 on H100](docs/writeups/70b-fp8-on-h100.md), [roofline and profiling](docs/perf/roofline-and-profiling.md), [speculative decoding](docs/perf/speculative-decoding.md), [TensorRT-LLM (archived)](docs/archive/tensorrt-llm.md)
- Method: [quality gate](docs/quality-gate.md), [cost model](docs/cost-model.md)
- Platform: [API](docs/api.md), [plan](docs/phase1-runpod-plan.md), [contracts](docs/phase1-contracts.md), [security](docs/security.md), [local development](docs/local-dev.md)
- Runbooks: [RunPod](docs/runbook-runpod.md), [AWS](docs/runbook.md), [platform](docs/runbook-platform.md)
- Acceptance records: [lab](docs/phase0-acceptance.md), [laptop](docs/phase1-m1-acceptance.md), [pool manager](docs/phase1-m2-acceptance.md), [AWS](docs/phase1-m3-acceptance.md), [real GPUs](docs/phase1-m4-acceptance.md)
- [Status](docs/status.md), [docs index](docs/README.md), [plan and decisions](docs/PLAN.md)

## License

Apache-2.0 ([LICENSE](LICENSE)).
