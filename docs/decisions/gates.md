# Decisions: pass rules

What counts as a pass or a fail, for every check except C10 ([c10.md](c10.md)), and the rules that bind all checks. Older decisions on this topic are still in section 9 of the [M4 spec](../phase1-m4-spec.md) and in [PLAN.md](../PLAN.md), "Decisions so far". The form of an entry is in the [README](README.md).

## 2027-01-02: Stage B is recorded as passed

- **State:** in force. It is about the heading of M3's Stage B record only.
- **Owner's words** (typed, whole message, exact): "ok sure im good with ttaht. use ultracode as needed ofc". The operator's question, exact: 'May I change the heading to "Stage B (passed 2027-01-02; started 2026-12-02)"?'
- **Why** (the operator's wording): the old heading was out of date once B7, the last open row, passed.
- **The operator's reading, not the owner's words:** every check row of Stage B reads pass. B22 reads "keep": it is the owner's decision to keep the site up, not a check. B7's pass rests on the owner's decision of the same day ("2027-01-02: For B7, knowing Stripe's resend limit is enough", below), with the dashboard's own resend limit not measured.
- **Rule lives in:** the heading "Stage B (passed 2027-01-02; started 2026-12-02)" of the [M3 record](../phase1-m3-acceptance.md) and the table under it.
- **Replaces:** the heading "Stage B (in progress since 2026-12-02)".

## 2027-01-02: For B7, knowing Stripe's resend limit is enough

- **State:** in force. It is about M3's check B7 only.
- **Owner's words** (typed, exact): "im good with 1 tbh". The question: what does spec B7's sentence "how long an event can still be resent (dashboard and `stripe events resend`) are recorded in the runbook" ask for? Option 1, whole, in the operator's words: '"Knowing the limit is enough." Both go to the same Stripe event, the command showed the limit is 30 days, and the button also failed after 30 days. B7 passes now.' ("The command" is `stripe events resend`; "the button" is the dashboard's Resend.) Option 2 and what was shown with both options stand whole in the [M3 record](../phase1-m3-acceptance.md), "B7 in detail: close item (1), the resend limit", paragraph "Spec B7's sentence, and the owner's decision (2027-01-02)".
- **Why** (the operator's wording, shown with the options): "The only thing option 2 would catch is the button having a different limit than the command, for example working for 45 days or only 15. Nothing seen so far points to that, but one failed click cannot rule it out."
- **The operator's reading, not the owner's words:** the sentence asks for Stripe's resend limit, and its parenthesis names the two ways an operator resends, so the limit measured with `stripe events resend` meets it.
- **What this cannot catch:** a dashboard limit different from the API's. The dashboard's own limit stays not measured beyond one click.
- **Rule lives in:** M3 spec ([phase1-m3-spec.md](../phase1-m3-spec.md)) section 13, "Done when", item B7 (the sentence), and B7's row in the [M3 record](../phase1-m3-acceptance.md) (the pass that rests on this decision).
- **Replaces:** nothing.

## 2027-01-01: "Re-runs after a FAIL" is the owner's rule for M3 and the bench too

- **State:** in force. Whether it binds M5 is decided at M5.
- **Owner's words** (typed, answer 8 of a message with three, whole): "8) surei agree. so lets keep that rule". The question: is "Re-runs after a FAIL" the right rule outside M4 and the new work? The operator had suggested that it is the owner's rule for the benchmark lab and M3 too, and that M5 is decided at M5.
- **Why:** no reason on record.
- **Rule lives in:** `CLAUDE.md`, "Acceptance gates: no explained misses", bullet "Re-runs after a FAIL".
- **Replaces:** for gates outside M4 and the new work, the operator's reading of 2026-12-05 (`docs/PLAN.md`, row "Gate rule and audit answers (2026-12-05)", item (6)). For M4 the owner confirmed the rule on 2026-12-11, and for the new work on 2026-12-20 (M4 spec section 9, items 25 and 32).

## 2027-01-01: A PASS session is kept for a later release only on two more conditions

- **State:** in force.
- **Owner's words** (typed, answer 6 of a longer message, whole): "6) ok sure keep both conditions". The two conditions: every item of the session is PASS, and every release in between meets the rule too.
- **Why** (the operator's wording, shown with the question): without them, a session with a failed item could be kept.
- **Rule lives in:** `CLAUDE.md`, "M4 process rules", bullet "Kept PASS sessions"; the longer reading is in M4 spec section 9, item 30.
- **Replaces:** nothing. It adds to the owner's rule B8 (2026-12-14; M4 spec section 9, item 30). Until now the two conditions were only the operator's reading.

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
