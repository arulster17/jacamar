<p align="center"><img src="docs/img/jacamar-logo.svg" width="96" alt="Jacamar logo, a pixel bird"></p>
<h1 align="center">Jacamar</h1>
<p align="center">OpenAI-compatible inference for open-weight LLMs, with a benchmark lab that measures each configuration's cost, latency and quality.</p>
<p align="center"><a href="https://jacamar.dev">jacamar.dev</a> · <a href="docs/README.md">Docs</a> · <a href="docs/benchmark-lab.md#headline-results">Results</a> · <a href="docs/status.md">Status</a></p>

A faster configuration (engine, precision, GPU) is selected only if it passes the [quality gate](docs/quality-gate.md). This repository holds the platform (gateway, billing, GPU pool manager, dashboard) and the benchmark lab.

- **$0.546 per 1M blended tokens**: Llama 3.3 70B in FP8 on 2x H100 holds 2 req/s within the latency target and passes the quality gate on every task ([results](docs/benchmark-lab.md#headline-results)).
- **13.83 points** lower on strict tool calling for TensorRT-LLM 1.4.0rc2 than for vLLM (Qwen3-8B, BF16), caught by the quality gate: its tool parser dropped the space Qwen3 writes after `"name":`. Reported as [NVIDIA/TensorRT-LLM#21903](https://github.com/NVIDIA/TensorRT-LLM/issues/21903), fix submitted in [#21906](https://github.com/NVIDIA/TensorRT-LLM/pull/21906) ([details](docs/archive/tensorrt-llm.md)).
- **3.998 ms** median added by the gateway in front of a real GPU pod (limit 10 ms; Qwen3-8B session of 2026-12-14; [details](docs/status.md#qwen3-8b-on-one-l40s)).

<p align="center"><a href="https://jacamar.dev"><img src="docs/img/jacamar-home.png" width="720" alt="The jacamar.dev home page: the headline &quot;Open-weight models. OpenAI-compatible API. Prices set by measurement.&quot; next to a Python example that calls the API with the OpenAI SDK"></a></p>

## Quickstart

> [!NOTE]
> The hosted API currently returns responses from a mock engine, not a real model. Real models have run on GPUs only in paid test sessions; see [Project status](#project-status).

Install the SDK with `pip install openai`, then run:

```python
import os
from openai import OpenAI

client = OpenAI(
    base_url="https://api.jacamar.dev/v1",
    api_key=os.environ["LOOM_API_KEY"],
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

To get a key, sign in at [jacamar.dev](https://jacamar.dev) with an email link (new accounts are approved manually), then create one on the API keys page. See [Using the API](docs/api.md) for models, pricing and usage.

## Benchmark results

Goodput: the highest tested request rate within the latency target (p95 time to first token ≤ 1 s, p95 time per output token ≤ 50 ms, errors ≤ 1%; each judged on the upper end of the 95% confidence interval over 3 repetitions). In parentheses: the lowest rate that failed. Measured on RunPod.

| Configuration | Goodput | Blended cost per 1M tokens | Quality gate vs BF16 | Lab decision |
|---|---|---|---|---|
| Llama 3.3 70B, FP8, 2x H100 (1k in, 1k out) | 2 req/s (fails at 4) | $0.546 | pass | selected |
| Qwen3-8B, BF16, 1x L40S (chat) | 2.213 req/s (fails at 2.449) | $0.1032 | reference | selected |
| Qwen3-8B, FP8 + FP8 KV cache, 1x L40S (chat) | 5.239 req/s (fails at 5.511) | $0.0467 | inconclusive; failed IFEval on AWS | blocked by the gate |

On AWS the gate also blocked SGLang 0.5.21 for strict tool calling, 11.11 points below vLLM ([result](docs/benchmark-lab.md#qwen3-8b-vllm-vs-sglang-on-aws-g6exlarge-result-fccf9ed3-2026-10-12)).

[All results](docs/benchmark-lab.md#headline-results) · [How the lab measures](docs/benchmark-lab.md#how-the-lab-measures) · [Cost model](docs/cost-model.md) · [Quality gate](docs/quality-gate.md)

## Architecture

- **Gateway**: OpenAI-compatible API with API keys, rate limits and balance reservation; talks to GPU pods over mutual TLS.
- **Billing**: prepaid credit on a double-entry ledger in Postgres, with Stripe in test mode.
- **Pool manager**: starts GPU pods on demand, issues their certificates and stops idle pods.
- **Benchmark lab**: sweeps engines (vLLM, SGLang), precisions and GPUs on RunPod and AWS, prices each configuration per 1M tokens and gates it on quality.

The platform runs on one EC2 instance with Postgres on RDS, provisioned with Terraform. Package and command names use the internal code name `loom`. Code: `bench/` lab · `services/` platform · `apps/web/` dashboard · `infra/aws/` Terraform · `deploy/` production config.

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

**Built**

- Live at [jacamar.dev](https://jacamar.dev) since 2026-12-02, deployed on AWS with Terraform.
- OpenAI-compatible gateway, prepaid billing on a double-entry ledger, a GPU pool manager and a web dashboard.
- A benchmark lab that has swept vLLM and SGLang across precisions and GPUs on RunPod and AWS.
- The platform on a laptop with mock GPUs passed all ten of its checks; the pool manager passed its offline full-stack test run.
- Both models have served through the live gateway to rented GPU pods over mutual TLS, in paid test sessions.

**Not done**

- The public API answers from a mock engine.
- Llama 3.3 70B (FP8, 2x H100) failed the project's own latency-under-load check on 2026-12-15: p95 time to first token missed three limits, by 18.441 ms through the gateway, 3.164 ms straight to the pod and 5.091 ms for the gateway against the direct path. It stays a FAIL; the real-GPU milestone (M4) was closed as not passed on 2026-12-16.

Everything else, open items included: [docs/status.md](docs/status.md).

## Documentation

- Results: [headline results](docs/benchmark-lab.md#headline-results), [run notes](docs/benchmark-lab.md), [reports](reports/) (config hashes and image digests)
- [Write-ups](docs/writeups/README.md): one-page stories (problem, measurement, fix, result), each number linked to its record.
- Deep dives: [70B FP8 on H100](docs/writeups/70b-fp8-on-h100.md), [roofline and profiling](docs/perf/roofline-and-profiling.md), [speculative decoding](docs/perf/speculative-decoding.md), [TensorRT-LLM (archived)](docs/archive/tensorrt-llm.md)
- Method: [quality gate](docs/quality-gate.md), [cost model](docs/cost-model.md)
- Platform: [API](docs/api.md), [plan](docs/phase1-runpod-plan.md), [contracts](docs/phase1-contracts.md), [security](docs/security.md), [local development](docs/local-dev.md)
- Runbooks: [RunPod](docs/runbook-runpod.md), [AWS](docs/runbook.md), [platform](docs/runbook-platform.md)
- Acceptance records: [Phase 0 (lab)](docs/phase0-acceptance.md), [M1 (local stack)](docs/phase1-m1-acceptance.md), [M2 (pool manager)](docs/phase1-m2-acceptance.md), [M3 (AWS)](docs/phase1-m3-acceptance.md), [M4 (real GPUs)](docs/phase1-m4-acceptance.md)
- [Status](docs/status.md), [docs index](docs/README.md), [plan and decisions](docs/PLAN.md)

## License

Licensed under the [Apache License 2.0](LICENSE).
