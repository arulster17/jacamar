# Decisions: pass rules

What counts as a pass or a fail, for every check except C10 ([c10.md](c10.md)), and the rules that bind all checks. Older decisions on this topic are still in section 9 of the [M4 spec](../phase1-m4-spec.md) and in [PLAN.md](../PLAN.md), "Decisions so far". The form of an entry is in the [README](README.md).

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

## 2027-01-01: C18 passes on the API checks alone

- **State:** in force, from the first release built from `main` with this change. Stored verdicts stay.
- **Owner's words** (question form): option "API only + a late API re-read (Recommended)". Later the same day, to the plan for it (typed, whole): "build it now sure".
- **Why** (the operator's wording): in 14 looks on record, the billing page never showed a charge, volume or balance that the API did not also give. The largest gap was $0.000767, from rounding. Waiting for the page cost hours.
- **Limit of that evidence:** no session had a network volume or a data-transfer charge, so the pages were never tested on what they were there to catch.
- **What changes** (the operator's wording): the page reads and the console watch are dropped. The driver reads the balance and the volume lists again through the API at least 25 h after the last pod; that this is at the teardown only was the operator's pick, accepted like the two below.
- **The operator's pick** (a question in the plan, accepted with "build it now sure"): global volumes are also listed at each session's end, not only at the teardown.
- **The operator's pick** (the same): the late re-read compares the balance within $0.0001, not to the cent.
- **Rule lives in:** M4 spec section 4, row C18; `m4_c18.py`; `CLAUDE.md`, "Acceptance gates: no explained misses".
- **Replaces:** option "Later look + money identity (Recommended)" (D7, 2026-12-09; M4 spec section 9, item 16), in the half about the look; the money identity stays. Also, in item 17, who makes the look and option "When the page shows the hours (Recommended)" (D8); and, for these reads and the console watch only, the operator's summary of 2026-12-05 that a console check may be skipped and then counts as not run. Also the owner's answer of 2026-12-10 that the operator's read of the network-volumes page counts for C18's volume check (`docs/PLAN.md`, row "M4 on release a0f7154 (2026-12-10)").

## 2026-12-25: The owner may drop or merge a limit by name

- **State:** in force. It names no limit: each one needs its own decision.
- **Owner's words** (typed, answer Q1 of a message that also answers Q2 and Q5, whole): "Q1: yes. A limit may be dropped or merged by my decision by name, fixed before the next run's data, stored verdicts stay."
- **Why** (the operator's wording): the owner was asked whether the sentence "The limit's number does not move with it" stops a redesigned check from merging two limits into one.
- **Rule lives in:** `CLAUDE.md`, "Acceptance gates: no explained misses", *The rule*.
- **Replaces:** nothing. It adds to "When a test may change" (2026-12-24; M4 spec section 9, item 36).
