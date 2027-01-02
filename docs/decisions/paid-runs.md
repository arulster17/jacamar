# Decisions: paid runs

What a paid run may spend, and when one may start, stop or start again. The smoke run before a paid 70B belongs here too. Older decisions on this topic, today's caps and guards included, are still in section 9 of the [M4 spec](../phase1-m4-spec.md) and in [PLAN.md](../PLAN.md), "Decisions so far". The form of an entry is in the [README](README.md).

## 2027-01-01: The M5 acceptance window keeps its $35 standing approval

- **State:** in force. The cap is not built into a serving file yet.
- **Owner's words** (typed, answer 5 of a longer message, whole): "5) sure it stays". The question: does the $35 standing approval for the M5 test window stay?
- **Why** (the operator's wording, shown with the question): no record ends it.
- **Rule lives in:** `CLAUDE.md`, "Spending money: ask first". The window may start without asking while its total, retries included, stays within $35 and the pool manager's guard or `bench plan` enforces that.
- **Replaces:** the same approval as given on 2026-11-30 (`docs/PLAN.md`, row "Remaining Phase 1 order (2026-11-30)": the M5 cap of $35, and the standing approval within it). It stays as it was: no new amount and no new condition.

## 2027-01-01: A paid session that measured nothing may start again without asking

- **State:** in force, but section 3 of the M4 spec still gives the older stop rules and amounts.
- **Owner's words** (question form): option "Yes, for all three kinds (Recommended)". The three kinds in the question: RunPod has no capacity, the model download is too slow, or the pod gives no CPU counter. The condition in the question: the session's track stays within its cap.
- **Why** (the operator's wording, shown with the option): these stops gave no result, so a new start is not a second try at a failed test, and the cap still limits the money.
- **Rule lives in:** `CLAUDE.md`, "Spending money: ask first"; the caps are `TRACK_CAP_USD` in `m4_session.py`. After two no-counter stops in a row, counted over the 8B, the 70B and the trial pod together, the operator still stops and asks.
- **Replaces:** for these three kinds only, the rule of 2026-12-20 that each paid start needs the owner's yes (M4 spec section 9, item 32, question 1). Every other new 8B or 70B session still needs that yes. A trial pod that the spec asks for has its own standing yes (question 8 there).

## 2027-01-01: The 70B may run unattended

- **State:** in force.
- **Owner's words** (question form): option "Yes, still holds". The question: once the owner has said yes to a 70B start, may that session run while the owner is away? It renews an answer of 2026-12-05 (typed, in part): "its fine if the 50 dollars can go".
- **Why** (the operator's wording): the track's cap and the monthly guard limit the money if something goes wrong while the owner is away.
- **Rule lives in:** `CLAUDE.md`, "Spending money: ask first"; `TRACK_CAP_USD` and `TRACK_GUARD_USD` in `m4_session.py`.
- **Replaces:** the same permission as given on 2026-12-05 under M4's $48 total.
