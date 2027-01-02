# Decisions: pass rules

What counts as a pass or a fail, for every check except C10 ([c10.md](c10.md)), and the rules that bind all checks. Older decisions on this topic are still in section 9 of the [M4 spec](../phase1-m4-spec.md) and in [PLAN.md](../PLAN.md), "Decisions so far". The form of an entry is in the [README](README.md).

## 2027-01-01: C18 is to pass on the API checks alone, once built

- **State:** decided, not built yet. Until the PR that changes C18 merges, the reads of RunPod's billing page and volumes page stay part of the rule.
- **Owner's words** (question form): option "API only + a late API re-read (Recommended)".
- **Why** (the operator's wording): in 14 looks on record, the billing page never showed a charge, volume or balance that the API did not also give. The largest gap was $0.000767, from rounding. Waiting for the page cost hours.
- **Limit of that evidence:** no session had a network volume or a data-transfer charge, so the pages were never tested on what they were there to catch.
- **Rule lives in:** M4 spec section 4, row C18; `m4_c18.py`; `CLAUDE.md`, "Acceptance gates: no explained misses". All three hold today's rule, with the page reads. Once built: the page reads and the console watch are dropped, and the balance is read again through the API a day later.
- **Replaces:** once built, option "Later look + money identity (Recommended)" (D7, 2026-12-09; M4 spec section 9, item 16), in the half about the look; the money identity stays. Also, in item 17, who makes the look and option "When the page shows the hours (Recommended)" (D8); and, for these reads and the console watch only, the operator's summary of 2026-12-05 that a console check may be skipped and then counts as not run.

## 2026-12-25: The owner may drop or merge a limit by name

- **State:** in force. It names no limit: each one needs its own decision.
- **Owner's words** (typed, answer Q1 of a message that also answers Q2 and Q5, whole): "Q1: yes. A limit may be dropped or merged by my decision by name, fixed before the next run's data, stored verdicts stay."
- **Why** (the operator's wording): the owner was asked whether the sentence "The limit's number does not move with it" stops a redesigned check from merging two limits into one.
- **Rule lives in:** `CLAUDE.md`, "Acceptance gates: no explained misses", *The rule*.
- **Replaces:** nothing. It adds to "When a test may change" (2026-12-24; M4 spec section 9, item 36).
