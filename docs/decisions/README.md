# The owner's decisions

What the owner decided, when, and in which words. One short entry per decision, in six files by topic. Only decisions that still count are here. The rule itself stands where it is used: `CLAUDE.md`, a spec, a runbook or a constant.

Older decisions still stand in [PLAN.md](../PLAN.md), "Decisions so far", and in section 9 of the [M4 spec](../phase1-m4-spec.md), until they are moved. Look there too.

## Which file

Go down the list. The first "yes" wins.

| File | Question |
|---|---|
| [lab.md](lab.md) | Is it about the benchmark lab, its hardware, quality gate and spending cap included? Not the smoke run before a paid 70B: that goes in `paid-runs.md` |
| [c10.md](c10.md) | Does it change how C10, the speed check, measures or judges? |
| [paid-runs.md](paid-runs.md) | Does it say what a paid run may spend, or when one may start, stop or start again? |
| [gates.md](gates.md) | Does it change any other pass rule, or what a pass or a fail means? |
| [product.md](product.md) | Is it about the live service, its AWS box and bill, customer prices, the name or the site? |
| [working.md](working.md) | Anything else: merging, reviews, machines, order of work, where text goes |

If a decision fits two files, first check whether it is two decisions. One entry is one thing that could be replaced on its own.

## The form of an entry

Newest entry at the top of its file.

```
## <date>: <the decision in plain words>

- **State:** in force.
- **Owner's words** (<typed, or an option in the question form>): "<exact words>"
- **Why:** <one line>
- **Rule lives in:** <file and section, or the constant>
- **Replaces:** <the old number or title and its date, or "nothing">
- **Waiting for the owner:** <only when the owner owes an answer>
```

- **Date:** the day the first record of the decision gives. A local day and a UTC day can differ by one.
- **State:** one of "in force", "in force, but ...", "decided, not built yet" and "open".
- **Owner's words:** exact, typing errors included. One numbered answer of a longer message counts as a whole quote, marked like `answer 1 of 4, whole`. Part of an answer is marked "in part". For a choice in the question form, give the label: option "...". If there are no words on record, write `No quote on record; the operator's summary:`.
- **The operator's wording or reading:** at most one line, and labelled so.

## When a decision changes

- Add the new entry and delete the old one whole, in the same PR. Name the old one under "Replaces", with its old number, so that a search for that number finds today's entry. Carry over the names the old entry had under "Replaces".
- Search the whole repository for the old number or phrase. Fix every hit that is not a record.
- Delete an entry that is used up, and say so in the PR.
- A yes for one merge, deploy or run is not an entry. It goes in that PR or run record.

## How to search

One search over the folder finds a date, an amount or a word.

- A day: `git grep -n "^## 2026-12-24" -- docs/decisions`
- An amount or a word: `git grep -n -F '$43.00' -- docs/decisions`
- What waits for the owner: `git grep -n -F "**Waiting for the owner" -- docs/decisions`
- What is decided but not built: `git grep -n "decided, not built yet" -- docs/decisions`
- Old wording: `git log -S "<words>" -- docs/decisions docs/PLAN.md CLAUDE.md`

This page is the form, so some searches also find it.
