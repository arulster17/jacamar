# Check A2: the CPU cost of one streamed chunk in vLLM v0.30.0, by usage form

A free diagnosis, not a test and not a gate. When a request sets
`stream_options.continuous_usage_stats`, vLLM puts the token counts in every chunk. This
measures what that costs on a CPU, without a GPU, a model or a server.

Workflow: `.github/workflows/a2-vllm-usage-chunk.yml` (push to branch `a2-vllm-usage-chunk`
only; three identical jobs on `ubuntu-24.04`, x86_64). It checks out vLLM at exactly
`ced6857afa0ea7b2e3f0846a62e1394e90f15607` (v0.30.0) and fails on any other commit.

## What is timed

One pass of vLLM's stream generator per token, from "the engine's output for this token is
here" to "the `data: {...}` text is ready": the running counters, the pydantic objects of the
chunk, `model_dump_json`, the f-string. Prompt 1025 / output 1024 tokens for the 70B shape,
1010 / 320 for the 8B shape, one token per chunk.

- **70b, `/v1/completions`**: vLLM's own classes and its whole method
  `OpenAIServingCompletion.completion_stream_generator`, taken from the source by AST and
  compiled unchanged. Only `self`, the request object and the engine's outputs are stand-ins.
- **8b, `/v1/chat/completions`**: vLLM's own classes, but the per-chunk statements are
  **replayed by hand** (`chat_generator`), without a tool or reasoning parser. Weaker
  evidence than the 70B's. Statements the real loop runs in every form (parser, reasoning
  token count, tool call filter) are missing, so the absolute figures are a lower bound.

| form | `stream_options` | who sends it |
|---|---|---|
| `none` | absent | nobody here; a base line |
| `end` | `include_usage` | the bare arm |
| `continuous` | `include_usage` and `continuous_usage_stats` | the direct and gateway arms |

Each job makes 10 passes. A pass is 10 warm-up streams per form (left out), then 100 timed
streams per form, the three forms in a new random order for each stream.

## What is left out, and why

- ZMQ receive, detokenizer, tokenizer, metrics and statistics, HTTP middleware, access log:
  the same work in every form, so they cancel in the difference.
- The socket write. It is not quite the same: a `continuous` chunk has about 75 more bytes.
  On the pod the receiver differs too: vLLM writes over loopback to the pod proxy in the
  direct and gateway arms, but to the load client itself in the bare arm. Linux may do part of
  the receiver's work inside the sender's send call, so the API thread's CPU per chunk could
  differ between the arms with no usage code involved. By how much is not known.
- The one final usage chunk of `end` and `continuous`: once per stream, not per chunk; its
  size is recorded, its time is not.
- Many open streams, a colder CPU cache, threads sharing the GIL, and so any effect on time
  to first token.
- `--http`: the script can also put the generator behind uvicorn with 55 open streams. That
  part was **not run** for A2 (it is outside the check) and has not been tested on Linux.

The exact pydantic version in the vLLM image is not known: 2.13.5 with pydantic-core 2.46.5 is
what its unpinned requirement resolves to at the image's build time. Python is the runner's
own 3.12. The pod's CPU model is not the runner's.

## How to read the result

- It is the cost of the usage code alone, in a tight loop on a warm cache on the runner's CPU.
  If a pod's API server shows a larger extra cost per chunk, this does not say why: the same
  code running slower there, or something else that differs between the arms, are both open.
- So a small figure here does **not** clear per-chunk usage as the trigger of a pod's extra
  CPU. A difference between the pod's arms is not a clean "usage on or off" comparison either.
- The byte check is evidence from the pod for `continuous` only. The `none` and `end` sizes
  come from an earlier run of the same vLLM code, so a match there shows only that the code
  repeats itself; that the bare arm's chunks have that size rests on reading the code. The
  pod's 333.5 is a whole response's bytes over its tokens, final chunks included.

## Which run counts

The first run of the final script in which all three jobs finish. The script and the workflow
have not changed since run 51516076051, the first run on this branch, so that run counts.
Later runs of the same script, such as the one the push of this text starts, are repeats:
reported beside it, never instead of it.

## Output (`a2.json`)

- `host`, `versions`, `settings`; `vllm_code`: file and line of each piece taken from vLLM.
- `clock`: what one time stamp costs. It is inside every form's figures alike.
- `micro.<shape>`:
  - `path`: the endpoint, and whether the code is vLLM's or replayed by hand.
  - `forms.<form>.cpu_ns_per_chunk`: thread CPU time per chunk. Mean, min, max and sd are
    over the passes' means.
  - `forms.<form>.wall_ns_per_chunk`: mean, p50 and p99 over every timed chunk of the job.
  - `forms.<form>.bytes_per_chunk_mean`: of the text sent, `data: ` and the blank line in it.
  - `forms.<form>.bytes_of_untimed_chunks_after_the_last_token`: usage chunk and `[DONE]`.
  - `continuous_minus_end_cpu_ns_over_passes`: the answer; each pass gives one difference.
  - `cpu_points_at_shape_rate`: that mean x `rate_chunks_per_s`, in percent of one CPU.
  - `continuous_wall_p50_ns_first_tenth_vs_last_tenth`: equal if nothing grows with length.
  - `bytes_check`: `ok`, or the forms whose chunk size is more than 2 bytes from what is
    expected; then the job fails, since the timed code would not be what the pod ran. What
    `ok` does and does not show: "How to read the result".
  - `passes`: every pass's own figures; `..._of_medians` uses the median stream, not the mean.
  - `cpu_ns_per_chunk_of_every_stream`: every timed stream, by pass and form.
