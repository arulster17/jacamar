# Architecture in detail

Two systems live in this repository: the benchmark lab, which measures each serving
configuration, and the platform at [jacamar.dev](https://jacamar.dev), built to serve the
configurations the lab selects (its public API answers from a mock engine today; see
[status](status.md)). The lab's measured cost per 1M tokens sets the platform's
prices ([pricing a model](how-to/price-a-model.md)).

More detail: [architecture.md](architecture.md) (the Phase 0 lab: components, data flow,
module contracts) and [where things run](phase1-runpod-plan.md#3-where-things-run) (the
platform on AWS and RunPod).

## Benchmark lab

```mermaid
flowchart TD
  Y["experiment YAML"] --> R["runner"]
  R --> GP["GPU hosts"]
  R --> MK["simulated engine (free)"]
  GP --> LG["load search"]
  MK --> LG
  GP --> EV["quality gate"]
  MK --> EV
  LG --> DB[("results DB")]
  EV --> DB
  DB --> RE["reports"]
```

- **Experiment YAML**: the configurations to sweep, with models from the model registry.
- **Runner**: estimates the cost before a run, refuses a plan over its cap, and stops a run that would go past it (budget guard).
- **GPU hosts**: RunPod pods or AWS EC2 instances, running vLLM or SGLang.
- **Simulated engine**: a free stand-in for a GPU host.
- **Load search**: finds the highest request rate within the latency target.
- **Quality gate**: evals and logprob divergence against a reference configuration
  ([quality gate](quality-gate.md)).
- **Results DB**: every run's measurements.
- **Reports**: leaderboards, compare, reproduce and roofline.

## Platform

```mermaid
flowchart TD
  CL["OpenAI SDK client"] --> CD
  BR["browser"] --> CD
  subgraph Box["one AWS box"]
    CD["Caddy (HTTPS)"] --> WB["web app"]
    CD --> GW["gateway"]
    GW --> RD[("Redis")]
    RD -->|usage stream| BL["billing"]
    GW -->|wake| PM["pool manager"]
    PM -->|starts, stops| MP["mock pods (default)"]
    GW -->|mTLS| MP
  end
  PM -->|starts, stops| RP["RunPod GPU pods"]
  GW -->|mTLS| RP
  WB --> PG[("Postgres on RDS")]
  BL --> PG
```

- **Caddy**: HTTPS in front of the web app and the gateway.
- **Web app**: sign-in, API keys, playground, usage, billing, models and admin.
- **Gateway**: the OpenAI-compatible API, with API keys, rate limits and balance
  reservation; it writes each request's usage to a Redis stream.
- **Billing**: reads the usage stream into a double-entry ledger in Postgres, with Stripe in
  test mode.
- **Pool manager**: starts and stops pods, keeps their leases (a pod shuts itself down if its lease is not renewed), issues pod certificates and
  stops idle pods. The gateway asks it to wake a cold model through Redis.
- **Pods**: by default the box serves mock pods; RunPod GPU pods (a pod proxy in front of
  vLLM) have run only in paid test sessions. The gateway reaches either kind over mutual TLS.
- **Terraform and the deploy tooling** (not drawn) build the box and the RDS database.
