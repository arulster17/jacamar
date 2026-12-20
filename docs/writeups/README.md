# Write-ups

One-page stories about Jacamar. Each has four parts (problem, measurement, fix,
result), and every number links to its record.

Status: M4, the platform's first serving runs on real GPU pods, was closed as not passed
([record](../phase1-m4-acceptance.md#the-closing-decision-the-verdict-and-the-money)). The
pages say what passed, what failed and what was only partly checked.

## Platform

- [vLLM sampler-kernel compile freezes](./vllm-sampler-compile-freezes.md): five engine
  stops of about 2.5 to 6.8 s each from mid-traffic kernel compiles, and a fix that
  compiles them before ready; its probe reads OPEN, not shown.
- [Gateway connection reuse and relay](./gateway-relay-and-connection-reuse.md): a new
  connection per stream (3,433 for 3,438 streams) fixed; C11 passed at 6.477 and 4.454 ms
  while C10 still failed; the relay fix's gain was measured on CI, not on the box.
- [TensorRT-LLM tool-calling bug](./tensorrt-llm-upstream-bug.md): strict tool calling
  fell −13.83 pts (BF16) and −11.36 pts (FP8) from a forced prefix; reported upstream with
  a fix submitted.
- [Zero balance overshoot](./zero-balance-overshoot.md): 64 concurrent workers, 2,560
  attempts against $0.002 of credit, overshoot 0, in one run on the local mock stack.
- [Pod CA rollover under load](./pod-ca-rollover-under-load.md): B20 passed on mock pods
  with no trust failure; C19 on real GPU pods is PASS by the driver but partly in the
  record (proxy side not read over the whole window).

## Benchmark lab

- [Llama 3.3 70B under a 50 ms TPOT SLO](./70b-fp8-on-h100.md): 4x L40S could not meet
  the SLO; FP8 on 2x H100 SXM held 2 req/s at $0.546 per 1M tokens blended and passed
  the quality gate.
  Not part of M4.
