# Decisions: how the work is done

Merging, reviews, machines, the order of work, and where text goes. Older decisions on this topic are still in [PLAN.md](../PLAN.md), "Decisions so far". The form of an entry is in the [README](README.md).

## 2027-01-01: Owner decisions live in `docs/decisions/`, in six topic files

- **State:** in force. The older rows of `docs/PLAN.md` have not been moved yet.
- **Owner's words** (typed, 2026-12-30): "i dont think plan.md is the right place for this either. let's think abnout this? i feel like there shouild be some other doc of decisions or something". Then, after a study (question form, 2027-01-01): option "Folder, six topic files (Recommended)".
- **Why** (the operator's wording): one topic fits on a short page, and a replaced entry can be deleted on its own. Section 9 of the M4 spec stays, with all 42 numbers, and takes no new items.
- **Rule lives in:** `CLAUDE.md`, "Writing a decision down"; the [README](README.md) of this folder.
- **Replaces:** new rows in the table "Decisions so far" of `docs/PLAN.md`.

## 2027-01-01: One numbered answer counts as a whole quote

- **State:** in force.
- **Owner's words** (question form): option "Yes, split by answer (Recommended)".
- **Why** (the operator's wording): an entry then holds one decision, and can be deleted when that one is replaced. No word inside an answer changes. Full messages stay in section 9 of the M4 spec where they stand there today.
- **Rule lives in:** the [README](README.md) of this folder, "The form of an entry".
- **Replaces:** nothing.

## 2027-01-01: `CLAUDE.md` has a loose size limit

- **State:** in force. The limit is twice the size of the short file when it was written. The number stands in the test.
- **Owner's words** (typed, to a proposed test that fails at 25,000 bytes): "25k is tight and a hard no is a little strong no?" Then (question form): option "Loose backstop at 2x (Recommended)".
- **Why** (the operator's wording): every session loads the whole file. Normal rule changes should never reach the limit; only runaway growth should.
- **Rule lives in:** `services/devstack/tests/test_devstack_claude_md_size.py`. Changing the number needs the owner's own yes.
- **Replaces:** nothing. The 25,000 bytes were only proposed.

## 2027-01-01: `CLAUDE.md` has two side files

- **State:** in force.
- **Owner's words** (typed): "lets do two side files but give me a prompt to get started with this in a new session with ucode"
- **Why** (the operator's wording): the CI steps and the batch-merge steps are long and still in force, and few sessions need them. History files would mostly repeat text that stands elsewhere.
- **Rule lives in:** [docs/rules/ci.md](../rules/ci.md) and [docs/rules/batch-merges.md](../rules/batch-merges.md).
- **Replaces:** a plan of 2026-12-28 for five side files, never built.

## 2026-12-30: `CLAUDE.md` holds rules and guidelines only

- **State:** in force.
- **Owner's words** (typed): "why does claude md needs dates of decisions. shouldnt it just have rules and guidelines and no other junk"
- **Why:** the owner's words above. The dates and the exact words go in this folder.
- **Rule lives in:** `CLAUDE.md`, "Writing a decision down".
- **Replaces:** nothing on record. Until then `CLAUDE.md` also held dates, quotes and history.

## 2026-12-30: Replaced text lives only in git

- **State:** in force. The older docs are being cleaned in steps, so some still hold replaced text.
- **Owner's words** (question form): option "Yes, cut it (Recommended)". The question named `CLAUDE.md`, `docs/PLAN.md` and the M4 spec, and the owner's own old quoted words. It left out acceptance records, evidence, quotes still in force, and the owner's two whole messages in M4 spec section 9, items 27 and 31. A quote stays whole or goes whole.
- **Why** (the operator's wording): a search lands on old words and misses the note beside them that says they were replaced.
- **Rule lives in:** `CLAUDE.md`, "Writing a decision down".
- **Replaces:** the habit of keeping old text beside a dated note.

## 2026-12-21: No Docker on the Mac for now

- **State:** in force. It matters only for work done on the Mac; the Windows PC has its own ban on WSL and Docker.
- **Owner's words** (typed, the answer to question 4 of a list, whole): "Docker on the Mac: no for now."
- **Why:** no reason on record. Heavy and Linux-only test runs go to GitHub CI.
- **Rule lives in:** `CLAUDE.md`, "No WSL or Docker on the user's PC".
- **Replaces:** nothing.

## 2026-12-05: No WSL or Docker on the Windows PC

- **State:** in force.
- **Owner's words** (typed, whole): "sure use EC2. just no WSL on the pc for now"
- **The operator's reading:** Docker too, because Docker Desktop starts WSL again.
- **Why:** no reason on record. Heavy and Linux-only test runs go to GitHub CI; live Linux work goes to the operator machine.
- **Rule lives in:** `CLAUDE.md`, "No WSL or Docker on the user's PC".
- **Replaces:** nothing on record.
