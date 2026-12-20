# Using the API

The API works with the OpenAI SDKs. The base URL is `https://api.jacamar.dev/v1`; use a key from the dashboard's API keys page.

## Getting an account

- Sign in at [jacamar.dev](https://jacamar.dev) with an email link.
- Each sign-up is reviewed manually, and approved accounts start with $5 of free credit ([record](phase1-m3-acceptance.md)).

## A first call

```bash
curl https://api.jacamar.dev/v1/chat/completions \
  -H "Authorization: Bearer $JACAMAR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "qwen3-8b", "messages": [{"role": "user", "content": "Hello"}]}'
```

For a streaming example with the OpenAI Python SDK, see the [README](../README.md#quickstart).

## Models

| Model id | Precision | GPU (paid test sessions) |
|---|---|---|
| `qwen3-8b` | BF16 | 1x L40S |
| `llama-3.3-70b-instruct-fp8` | FP8 | 2x H100 |

- Today every reply an outside API key gets comes from a mock engine, not a real model.
- In paid test sessions the models run on real GPUs, but only the test driver's own account can call them then.
- Before each acceptance session, every other account's API keys are revoked: a key made earlier stops working, and a new one is needed afterwards ([spec](phase1-m4-spec.md), §4, the preflight item C0, and §8).

## Prices, status and cold starts

- Prices and live status: `GET https://api.jacamar.dev/v1/models` needs no key.
- Prices come from the lab's measured cost at the latency target ([how a model is priced](how-to/price-a-model.md)).
- Models start on demand. A model that is asleep or starting answers 503 with Retry-After.

## Cost and usage

- A non-streaming response carries its cost in the `X-Loom-Cost-USD` header (Loom is the code name).
- A stream carries it as `usage.cost_micros` in its final usage chunk when the client asks for usage ([contracts](phase1-contracts.md)).
- A key can have a spend limit.
- The dashboard shows usage by day, model and key, and has a playground.
