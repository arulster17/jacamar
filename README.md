<p align="center"><img src="docs/img/jacamar-logo.svg" width="96" alt="Jacamar logo, a pixel bird"></p>
<h1 align="center">Jacamar</h1>
<p align="center">Open-weight LLMs behind an OpenAI-compatible API, each setup benchmarked before it ships.</p>
<p align="center"><a href="https://jacamar.dev">jacamar.dev</a> · <a href="docs/README.md">Docs</a> · <a href="docs/benchmark-lab.md#headline-results">Results</a> · <a href="docs/status.md">Status</a></p>

Jacamar is an OpenAI-compatible API for open-weight LLMs, with prepaid billing. Every serving setup behind it is first measured in a benchmark lab for the load it holds at a latency target, its cost per 1M tokens and its quality against BF16, and a faster setup that fails the quality gate does not ship.

## Try it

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

Today the public API answers from a mock engine, not a real model; real GPUs have served only in paid test sessions. To get a key, sign in at [jacamar.dev](https://jacamar.dev) with an email link, and a person reviews each request ([using the API](docs/api.md)).

## Results

Measured on RunPod GPUs ([all results](docs/benchmark-lab.md#headline-results), [cost model](docs/cost-model.md), [quality gate](docs/quality-gate.md)). Load held is the highest tested rate at which the upper end of the 95% CI of TTFT p95 stays at or under 1 s, and of TPOT p95 at or under 50 ms.

| Setup | Load held at the latency target | Blended cost per 1M tokens | Quality gate vs BF16 |
|---|---|---|---|
| Llama 3.3 70B, FP8, 2x H100 (1k in, 1k out) | 2 req/s (fails at 4) | $0.5464 | pass on every task |
| Qwen3-8B, BF16, 1x L40S (chat) | 2.213 req/s (fails at 2.449) | $0.1032 | the reference |
| Qwen3-8B, FP8 + FP8 KV cache, 1x L40S (chat) | 5.239 req/s (fails at 5.511) | $0.0467 | inconclusive on RunPod, failed IFEval on AWS; not shipped |

![Qwen3-8B config sweep: goodput and cost per config, gate verdict marked](docs/img/8b-config-sweep.png)

The quality gate caught two engines breaking strict tool calling on Qwen3-8B: [SGLang 0.5.21](docs/benchmark-lab.md#qwen3-8b-vllm-vs-sglang-on-aws-g6exlarge-result-fccf9ed3-2026-10-12) (11.11 points below vLLM) and TensorRT-LLM in BF16 (13.83 points below vLLM BF16). The TensorRT-LLM parser bug was reported as [NVIDIA/TensorRT-LLM#21903](https://github.com/NVIDIA/TensorRT-LLM/issues/21903) and a fix was submitted as [PR #21906](https://github.com/NVIDIA/TensorRT-LLM/pull/21906) ([TensorRT-LLM archive](docs/archive/tensorrt-llm.md)).

## How it works

- Gateway: the OpenAI-compatible API, with keys, rate limits and a balance reserve; it reaches GPU pods over mutual TLS.
- Billing: prepaid credit on a double-entry ledger in Postgres, with Stripe in test mode.
- Pool manager: starts pods on demand, issues their certificates and stops idle ones.
- Benchmark lab: sweeps engines (vLLM, SGLang), precisions and GPUs on RunPod and AWS, and prices each setup per 1M tokens.

The platform runs on one AWS box with Postgres on RDS, defined in Terraform. The code name in this repo is Loom; packages and commands keep it.

Code lives in `bench/`, `services/` and `apps/web/`; Terraform and deploy tooling in `infra/aws/` and `deploy/` ([where things run](docs/phase1-runpod-plan.md#3-where-things-run)).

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

## Run it locally

Free, no GPU. Needs [uv](https://docs.astral.sh/uv/), which installs the pinned Python 3.12.

```bash
uv sync
mkdir -p results && export LOOM_DATABASE_URL=sqlite:///results/loom.db
uv run bench plan bench/experiments/mock-smoke.yaml   # estimate only
uv run bench run bench/experiments/mock-smoke.yaml
uv run bench report                                   # reports/leaderboard.{md,html,csv}
```

You get 24 completed runs on a simulated GPU, a small quality gate and simulated spend that never counts toward the lab's real-money cap. The whole platform with Docker, tests, Windows and paid GPU runs: [docs/local-dev.md](docs/local-dev.md).

## Status

Live at [jacamar.dev](https://jacamar.dev) since 2026-12-02. Real-GPU acceptance (milestone M4) was closed as not passed on 2026-12-16: the Llama 3.3 70B failed its latency-under-load check.

For Qwen3-8B the test driver passed every item, with two checks only partly made. What is built, what is not, and what it costs: [docs/status.md](docs/status.md).

## Docs

- Results: [headline results](docs/benchmark-lab.md#headline-results), [run notes](docs/benchmark-lab.md), [reports](reports/) (config hashes and image digests)
- Write-ups: [70B FP8 on H100](docs/writeups/70b-fp8-on-h100.md), [roofline and profiling](docs/perf/roofline-and-profiling.md), [speculative decoding](docs/perf/speculative-decoding.md), [TensorRT-LLM (archived)](docs/archive/tensorrt-llm.md)
- Method: [quality gate](docs/quality-gate.md), [cost model](docs/cost-model.md)
- Platform: [API](docs/api.md), [plan](docs/phase1-runpod-plan.md), [contracts](docs/phase1-contracts.md), [security](docs/security.md), [local development](docs/local-dev.md)
- Runbooks: [RunPod](docs/runbook-runpod.md), [AWS](docs/runbook.md), [platform](docs/runbook-platform.md)
- Acceptance records: [lab](docs/phase0-acceptance.md), [laptop](docs/phase1-m1-acceptance.md), [pool manager](docs/phase1-m2-acceptance.md), [AWS](docs/phase1-m3-acceptance.md), [real GPUs](docs/phase1-m4-acceptance.md)
- [Status](docs/status.md), [docs index](docs/README.md), [plan and decisions](docs/PLAN.md)

## License

Apache-2.0 ([LICENSE](LICENSE)).
