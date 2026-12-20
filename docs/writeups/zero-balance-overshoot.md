# Zero balance overshoot under 64 concurrent requests

In Jacamar's design, customers pay in advance, and each request is charged to that prepaid
balance. This page
covers how many requests in flight at once are kept from spending more than the balance
holds. The measurement is item c of the
[M1 acceptance record](../phase1-m1-acceptance.md#c-concurrent-load-cannot-overshoot-the-balance).
The design and its documented bound are in the
[contracts, §6](../phase1-contracts.md#6-redis).

## Problem

A request's price is not known when it arrives. It depends on how many tokens the model
reads and writes, and for a streaming request the count is only final when the stream
ends. The simple approach, check the balance on arrival and charge at the end, breaks
under concurrency: 64 requests that arrive together all see the same balance, all pass,
and together can spend far more than the account holds. With prepaid credit, every
micro-dollar past zero is service given away.

The M1 brief asked that the balance "cannot go meaningfully negative under concurrent
load", with the worst case documented.

## Measurement

M1 is the whole platform running on a laptop with mock GPU pods, so this was measured on
the local stack, not on real GPUs. The run was on commit `639f412`, snapshot 2026-11-01
([record](../phase1-m1-acceptance.md)).

The test made a new organisation, approved it with $5 of credit, then applied an admin
correction of -$4.998, leaving 2,000 micro-dollars ($0.002). Its request-rate, token-rate
and concurrency limits were raised in Postgres (rpm 100,000, tpm 10^9, concurrency 256),
so that only money could refuse a request. Then 64 concurrent workers sent 40 requests
each, mixing both models, streaming and not, with `max_tokens` 48. A third of the streams
hung up after the first line. A sampler read the balance in Redis every 5 ms.

| | |
|---|---|
| Attempts | 2,560 in 21.3 s: 91 admitted (200), 2,469 refused (402) |
| Reservations | 108 to 735 micros each |
| Spent | 1,899 micros (7 aborted streams included) |
| Final balance | 101 micros in Redis, Postgres and (after the batch) the posted ledger |
| Lowest Redis `available` seen | 8 micros |
| Overshoot | **0** |

Overshoot here is how far settled usage went past credit at the end of the run; the test
also failed if any 5 ms sample of the Redis balance went below zero, or if the posted
ledger balance did.

## Fix

Here the fix is the design itself: credit is reserved before a request runs and settled
after it ends, each step one atomic Redis script
([contracts, "Reserve and settle"](../phase1-contracts.md#reserve-and-settle-one-lua-call-each)).

The balance is `available = credit - usage - rsum`
([contracts, "Balance model"](../phase1-contracts.md#balance-model)): `credit` comes from
Postgres purchases and adjustments, `usage` is everything already settled, and `rsum` is
the sum of reservations still live.

1. **Reserve.** Before the request goes to a pod, the gateway computes `max_cost`, the
   most the request can cost: an upper bound on the prompt's tokens (for a plain chat
   request, the body's bytes plus 1,024 template tokens) plus `max_tokens`, at the
   model's price.
   [`reserve.lua`](../../services/platform_common/src/loom_platform/lua/reserve.lua)
   refuses with a 402 if `available < max_cost`; otherwise it adds `max_cost` to `rsum`
   and stores the reservation with an expiry. The check and the write are one Lua call,
   which Redis runs with nothing in between, so two requests can never both claim the
   same last micro-dollars.
2. **Dispatch** always with `max_tokens` set, so the engine cannot write more than was
   reserved.
3. **Settle.** Exactly once when the response ends, whether it completed, the client
   aborted or the pod was lost,
   [`settle.lua`](../../services/platform_common/src/loom_platform/lua/settle.lua)
   releases the reservation, adds the real cost to `usage` and writes the usage event.
4. **Expiry.** A reservation lives for the request timeout plus 60 s; each reserve first
   purges up to 64 expired reservations of the org, so a lost request cannot hold credit
   forever.

The price of this safety is refusals: a request is refused when its worst case does not
fit, even if its real cost would have. That is why 2,469 of 2,560 attempts got a 402,
and why 101 micros were left unspent, less than the smallest reservation seen (108).

## Result

Observed overshoot: **0** micro-dollars, against a documented bound of 0
([contracts, "Worst-case overshoot"](../phase1-contracts.md#worst-case-overshoot)). The
bound holds under four assumptions: (a) the prompt bound holds, (b) the engine honours
`max_tokens`, (c) the gateway settles within the reservation's lifetime, and (d) Redis
keeps its writes. When one fails, the contracts state how far the balance can go
negative: by a request's excess over its reservation for (a) or (b); by that request's
reservation for (c), at most 22,414 micros ($0.022) on the 70B FP8 and 7,291 on the 8B;
and for (d) by the cost settled in the last second before a Redis crash, plus events settled
after the restart before the org reloads and not yet consumed by billing. A gateway crash mid-request errs the other
way: the reservation expires and the tokens go unbilled, an under-charge, never an
overshoot.

The figures above are from that one recorded run on the mock stack. The same driver
still runs item c in CI's `m1` acceptance leg on the dev stack
([ci.yml](../../.github/workflows/ci.yml)), but no later record states its figures, and no
record measures item c on the AWS box or on real GPUs. Reserve and settle under
concurrency also have unit tests in
[`test_platform_limiter.py`](../../services/platform_common/tests/test_platform_limiter.py).
