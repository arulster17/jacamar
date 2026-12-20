# A TensorRT-LLM tool-calling bug, reported upstream with a fix submitted

In November 2026 TensorRT-LLM was benchmarked in Jacamar as a third serving engine, next to vLLM
and SGLang. Its quality gate run found a bug in the engine's strict tool calling, which was
reported upstream with a fix submitted. Everything on this page comes from the archived
record, [TensorRT-LLM in Jacamar](../archive/tensorrt-llm.md), and adds nothing to it. That page
also holds the speed and cost findings (CUDA-graph batch sizes for FP8, attention for BF16),
which are not repeated here.

## Problem

The runs served Qwen3-8B on one AWS g6e.xlarge (1x L40S 48 GB). TensorRT-LLM 1.4.0rc2 ran in
BF16 and in FP8, with vLLM v0.30.0 BF16 as the reference. Both TensorRT-LLM configs were
gated against vLLM BF16 by the project's quality gate, and both failed. Strict tool calling
was the only failing task.

## Measurement

On strict tool calling, 135 items, against a 6-point margin
([the quality gate](../archive/tensorrt-llm.md#the-quality-gate)):

| Config | Experiment | Change against vLLM BF16 [95% CI] |
|---|---|---|
| TensorRT-LLM BF16 | 9647a23b | −13.83 pts [−19.75, −8.15] |
| TensorRT-LLM FP8 | 08204560 | −11.36 pts [−17.04, −6.17] |

GSM8K, plain tool calling,
JSON schema, logprob divergence (KL 0.0006 nats for BF16, 0.0141 for FP8) and sanity passed;
IFEval was inconclusive for both.

The stored samples showed the cause. With strict tools, the `qwen3` parser forced the prefix
`<tool_call>\n{"name":"`, with no space after `"name":`. Qwen3's chat template writes
`{"name": "`, with the space. Forced off its usual tokens, the model picked the wrong
function on multiple-tool requests.

## Fix

The bug was reported upstream as
[NVIDIA/TensorRT-LLM#21903](https://github.com/NVIDIA/TensorRT-LLM/issues/21903), and a fix
was submitted as [PR #21906](https://github.com/NVIDIA/TensorRT-LLM/pull/21906).

## Result

What is measured is the failure and its cause: the two strict tool-calling drops above, and
the forced prefix seen in the stored samples. The archived record holds no Jacamar run with the
fix in place.

TensorRT-LLM was removed from Jacamar in PR #20. The engine code is gone and the Phase 0 results
database was lost, so the archived numbers cannot be regenerated. The original write-up and
reports are in git history at `2839f55`, as the
[archived record](../archive/tensorrt-llm.md) explains.
