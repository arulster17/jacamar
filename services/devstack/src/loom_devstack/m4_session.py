"""The session core of `loom-m4-acceptance` and the contract its item modules follow
(docs/phase1-m4-spec.md §3, §4, §7).

The driver (`m4_acceptance.py`) owns the CLI, the plan, C0, the step order and the report.
This module holds what both the driver and the four item modules use:

- `SessionCtx`: everything an item needs (the stack, the database, Redis, the poolmgr
  container's exec, the serving file, the trickle, the clock, the report) and the stop
  rules of §3 as methods (`checkpoint`, `sleep`, `wait_ready`, `stop_and_wait`,
  `require_budget`, `manual`);
- `PoolmgrExec`: `loom-poolmgr` and stdin-piped Python scripts in the poolmgr container,
  the only place that holds the manager's RunPod key, SSH key, client certificate and the
  pod tokens (§7 "Secrets", the `pod_tool` pattern, `acceptance.py:469-472`);
- the budget arithmetic of §3 ("M4's open cap", "Before each step") in integer
  micro-dollars, as `loom_poolmgr.spend` computes a row's cost;
- `Trickle`: one short canaried request a minute between steps, paused in counter
  windows, so a pause never reaches `idle_stop_s`.

Item modules import only this module (and `acceptance.py`'s helpers), never
`m4_acceptance`, so the driver can import them without a cycle.

An item is `def cN(ctx: SessionCtx, res: ItemResult) -> None`: it fills `res.numbers` and
`res.notes`, raises (`check`, any exception) to fail, raises `NotRun` to be recorded as
not run (a MANUAL step that timed out, C19 left mid-rollover), and lets `SessionStop` (and
its `StopRequested`) through: those end the session. A NOT RUN item never passes: the
session's report is then incomplete (`M4Report.passed` false, exit 4, §3, §7). The only
item a session skips by plan is recorded `N/A` with its reason (`PLANNED_NA`: C15 on the
70B).
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import math
import re
import secrets
import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Any, Literal, Protocol

from loom_bench.providers.runpod_reaper_lambda import SERVING_MIN_AGE
from loom_devstack.acceptance import AcceptanceError, ItemResult, Report, say

# ---------------------------------------------------------------------------- constants

Phase = Literal["8b", "70b", "rehearse", "teardown", "teardown-money"]
PAID_PHASES: tuple[Phase, ...] = ("8b", "70b")
MODEL_OF: dict[str, str] = {
    "8b": "qwen3-8b",
    "70b": "llama-3.3-70b-instruct-fp8",
    # The rehearsal runs on the mock backend (serving mode m3): the 8B's request shapes.
    "rehearse": "qwen3-8b",
}
# The serving mode `loom-deploy apply --serving` must have set for the phase (§2 P10).
SERVING_MODE: dict[str, str] = {"8b": "m4-8b", "70b": "m4-70b", "rehearse": "m3"}

# The items of each phase (§4). The driver (`m4_acceptance`) re-exports these; the report
# (`M4Report`) and `check_session_report` judge completeness against them.
ITEMS = (
    "c0", "c1", "c2", "c3", "c4", "c5a", "c5b", "c6", "c7", "c8", "c9", "c10", "c11",
    "c12", "c13", "c14", "c15", "c16", "c17", "c18", "c19",
)  # fmt: skip
RENEWAL = "c14-renewal"  # C14's renewal half, overlapped with C10: its own report entry
PAID_ITEMS = {
    "8b": frozenset(ITEMS),
    "70b": frozenset(ITEMS) - {"c15"},  # §4 C15: 8B only
}
# §3 step 1: tenant, SDK calls, counters, C5a and C5b, C11's rotating probe, one pair of
# C10's paths at the 8B's rate and window on the mock engine at the 8B's C10 shape (§5,
# "The rehearsal's C10"), the report, stop and teardown logic. No RunPod, so no pod-side
# item. C11 and C10's direct path run here first so their connection handling (TCP_INFO,
# the rotation, the reuse checks) is not first run on a paid pod (§9 Q10).
REHEARSE_ITEMS = frozenset({"c0", "c1", "c4", "c5a", "c5b", "c7", "c10", "c11", "c18"})
# The only items a full session skips by plan (§4), recorded with status "N/A" and this
# reason. Nothing else may be N/A: any other skipped item is NOT RUN, and the session does
# not pass (§9 Q11, the user's rule of 2026-12-05).
PLANNED_NA: dict[str, dict[str, str]] = {"70b": {"c15": "§4 C15: the 8B only"}}


def expected_items(phase: str) -> frozenset[str]:
    """Every item a complete report of `phase` holds as PASS: the phase's items, plus
    C14's renewal half in a paid session; `teardown` and `teardown-money` (C18's money step,
    made in an M4 mode before the switch to m3, §9 Q17) are C18 alone."""
    if phase == "rehearse":
        return REHEARSE_ITEMS
    if phase in ("teardown", "teardown-money"):
        return frozenset({"c18"})
    return PAID_ITEMS[phase] | {RENEWAL}


def planned_na(phase: str, item: str) -> bool:
    return item in PLANNED_NA.get(phase, {})


# §3 step 1, §4 C5b: the slow reader's cut must come under 6 MB, measured from the
# gateway's own `stream cut` log line (never an estimate).
GATE_BYTES = 6_000_000


def c5b_problems(c5b: Any, who: str) -> list[str]:
    """A report's `session.c5b` against the gate: cut fired, the bytes at the cut an int
    from the gateway's log, under 6 MB. Missing data is a problem, never a pass."""
    if not isinstance(c5b, dict):
        return [f"{who}: no C5b record (session.c5b)"]
    out = []
    if c5b.get("cut_fired") is not True:
        out.append(f"{who}: the slow reader was not cut (client_too_slow)")
    got = c5b.get("bytes_at_cut")
    if not isinstance(got, int) or isinstance(got, bool):
        out.append(f"{who}: the bytes at the cut were not measured ({got!r})")
    elif got >= GATE_BYTES:
        out.append(f"{who}: the cut came at {got} bytes, not under 6 MB ({GATE_BYTES})")
    if c5b.get("bytes_source") != "gateway_log":
        out.append(
            f"{who}: the bytes at the cut come from {c5b.get('bytes_source')!r}, not the"
            " gateway's `stream cut` log line"
        )
    return out


MICROS_PER_USD = 1_000_000

# ---------------------------------------------------------------------------- the new work
#
# M4 closed as FAILED on 2026-12-16 (its verdict printed "M4 FAILED (exit 1)"). The owner's
# answer of 2026-12-20 to question 1 (M4 reopened, or new work with its own rules, cap and
# calendar; the operator's summary of the question, not its exact text): option chosen "New
# work (Recommended)" (its description as shown begins: "Its own cap, calendar and money
# start point; M4's record stays closed as FAILED."). So this driver now runs the new work:
# its own cap per track, its own guard, its own money start point (`START_FILE`, never M4's
# `M4_START_FILE`), and no calendar block of its own (since the owner's decision of
# 2026-12-22, spec §9 item 35, the guard is not pinned to a month; a start whose session
# could pass the end of the current UTC month is refused,
# `m4_acceptance.guard_month_problems`). M4's constants below (`M4_CAP_USD`,
# `SERVING_GUARD_USD`, `FP8_SMOKE_CAP_USD`'s hold-out) are M4's history: no step of the new
# work is admitted under them. The owner's context of the same day, exact: "I do not need
# the 8B and the 70B to go live together. The 8B launches on its own first; the 70B joins
# later."
NEW_WORK = "new-work"
NEW_WORK_DECIDED_ON = "2026-12-20"
# The tracks: the 8B track (the trial pod and the paid 8B sessions of the new work) and
# the 70B track (the FP8 smokes and the paid 70B sessions). The rehearsal and the teardowns
# are free; they read the 8B track's numbers (the operator's reading).
TRACK_OF: dict[str, str] = {
    "8b": "8b",
    "probe": "8b",
    "rehearse": "8b",
    "teardown": "8b",
    "teardown-money": "8b",
    "70b": "70b",
}
# The 8B track's cap: $11, one number for the trial pod (`loom-m4-acceptance probe`) and
# the paid 8B sessions of the new work. The owner's answer in the question form of
# 2026-12-20, to "8B track only: what is the driver's money cap for the new work's 8B track
# (a trial pod and the paid 8B sessions on the rename release)? ...": "$11 (Recommended)".
# Who needs it: the driver, to admit a step only while the track's to-date plus the step's
# plan stays within it (C0's plan, the probe's money check, the budget before each step).
# Where it comes from (the option's own text): the trial pod at its cap 2.50 + one 8B
# session at full plan 4.13 + one retry at full plan 4.13 = 10.76, rounded up; the plan was
# then 12810 s at $1.16/h = 4.127667. Since C10's shared windows (the owner's yes of
# 2026-12-24 to the new time box and plan; the cap did not move) an 8B session's plan is
# `TIME_BOX_S["8b"]` 17940 s + `lease_ttl_s` 1200 s = 19140 s at $1.16/h = 6.167334. After
# a trial pod at its cap one full plan fits (8.667334) and a second does not (14.834668): a
# later start is admitted only while the money counted so far plus its plan is at most the
# cap (test_devstack_nw_money.py recomputes all of it). No FP8 smoke money is held out of
# it: the smoke belongs to the 70B track.
#
# The 70B track's cap: $43.00. The owner's answer of 2026-12-24, exact in part: "150 s
# passes, three windows, 10 ms unchanged, cap $43.00" (spec §9 item 41). Who needs it: the
# driver's C0, the plan and the budget before each step. Where it comes from (the design's
# table): one 70B session's plan 36.96 (`TIME_BOX_S["70b"]` 13200 s + `lease_ttl_s` 1200 s =
# 14400 s at the $9.24/h ceiling) + the FP8 smoke's cap 1.25 + the 1.25 held out for the
# second counted run (`held_smoke_runs`) + one stop before the verdict at its most 3.08 =
# 42.54, up to the next $0.50. It replaces the $33.50 of the same day (item 39: 28.798 + 1.25
# + 3.08 = 33.128, at the plan before the shared windows), which the owner had put on hold
# "until the design is in".
# Each track's cap counts only that track's money (`track_to_date_micros`; the owner's answer
# of the same day, exact: "3: yes, build the per-track money counting into PR 2"). What it
# admits: test_devstack_nw_money.py pins every figure.
TRACK_CAP_USD: dict[str, Decimal] = {"8b": Decimal("11"), "70b": Decimal("43.00")}
TRACK_CAP_REASON: dict[str, str] = {
    "8b": (
        'the owner\'s answer of 2026-12-20 in the question form, "$11 (Recommended)": the'
        " new work's 8B track cap, one number for the trial pod and the 8B sessions (set as"
        " 2.50 + 4.13 + 4.13 = 10.76, rounded up, at the session plan of that day; since"
        " 2026-12-24 a full plan is 6.17: one fits after a trial pod at its cap, a second"
        " does not); no FP8 smoke money held out"
    ),
    "70b": (
        "the owner's answer of 2026-12-24, \"cap $43.00\": the new work's 70B track cap (one"
        " 70B session's plan 36.96 + the FP8 smoke's cap 1.25 + 1.25 held out for the second"
        " smoke run + one stop before the verdict at its most 3.08 = 42.54, up to the next"
        " $0.50); it replaces the $33.50 of the same day, set at the plan before C10's shared"
        " windows; it counts the 70B track's money only, and $1.25 is held out for each"
        " counted FP8 smoke run still allowed"
    ),
}
# The track whose money a `serving_pods` row is, told by the row's `model_id`: the column is
# NOT NULL, the manager writes it with the row before it asks RunPod for the pod
# (`loom_poolmgr.store.insert_creating`) and never updates it (`store._UPDATABLE` leaves it
# out), and each M4 serving file holds exactly one model, its track's. So it names the track
# of every paid pod, of one that failed before it had a pod id, a GPU type or a price too.
TRACK_OF_MODEL: dict[str, str] = {MODEL_OF[p]: TRACK_OF[p] for p in PAID_PHASES}
# When the owner set each track's cap (C0's MANUAL prompt names it).
TRACK_CAP_DECIDED_ON: dict[str, str] = {"8b": "2026-12-20", "70b": "2026-12-24"}
# The 8B serving file's monthly spend guard (`spend.monthly_cap_usd` in
# deploy/serving.m4-8b.yaml): $50.00, in any month. The owner's decision of 2026-12-22
# (spec §9 item 35): typed, "set the manager's monthly guard to $50 and remove the month
# check, so the release can start in any month; the prepaid balance stays the hard
# ceiling, as I accepted for a lost manager on 2026-12-04", and in the question form, "$50,
# as I proposed". It replaces the answer of 2026-12-20, "Equal to the cap (Recommended)"
# ($11.00, built for January 2027 only; spec §9 items 32 and 33). The driver's $11 track
# cap (`TRACK_CAP_USD`) is unchanged: it counts from the new work's start, not the month.
# Who needs it: the pool manager, whose guard is the only check on the creates it starts
# itself (a second pod after a failed bootstrap, a replacement for a lost ready pod).
# Where it comes from: the owner's number. The arithmetic (test_devstack_nw_money.py redoes
# it):
# - The wake is admitted, in December too. The manager counts every priced `serving_pods`
#   row of the UTC month, so December already holds M4's spend ($20.84, read on
#   2026-12-22). C0 admits a session only when the 8B track's to-date + its plan (6.167334)
#   <= 11, so with no 70B pod in the month (one is in the 70B's paragraph below) the
#   month-to-date before the wake is at most 20.84 + 11 - 6.167334 = 25.672666;
#   the manager reserves the listed price x `lease_ttl_s` for the create
#   (`loom_poolmgr.spend.guard_allows`, called by `manager._try_create` with the price
#   book's listed price, no disk): 1.09 x 1200 s / 3600 = 0.363333 at bench/prices.yaml's
#   l40s-x1 $1.09/h, and at most 1.16 x 1200 s / 3600 = 0.386667 at the price ceiling:
#   25.672666 + 0.386667 = 26.059 <= 50. ($11 would refuse even December's first wake.)
# - The guard no longer keeps a lost manager inside the serving balance. The manager's own
#   create passes at a month-to-date of at most 50 - 0.363333 = 49.636667, and the
#   reaper's tail adds 1.16 x 9000 s / 3600 = 2.90: 52.536667 counted, 52.80 with RunPod
#   billing 0.5% above the count (C18's limit). That is above the most the serving
#   account may hold at C0 (`SERVING_BALANCE_MAX_USD`, $50), so in such a case the prepaid
#   balance, not the guard, is the ceiling: the owner's decision of 2026-12-22. That
#   RunPod stops pods at a $0 balance is not measured. The operator's estimates told to
#   the owner with the question: one orphaned pod, about $13.97 ((11 + 2.90) x 1.005);
#   repeated manager creates after the driver is lost, about $31.86 of the new work's in
#   December 2026 ((52.536667 - 20.84) x 1.005), and the whole balance in a fresh month.
# C0 and the probe check that the 8B file holds exactly this value; they no longer refuse
# by calendar month, and no longer lower the value by the new work's spend in earlier
# months (both removed by the owner's decision of 2026-12-22: "Yes, remove it
# (Recommended)" for the earlier-months ceiling). A start whose session could run past the
# end of the current UTC month is still refused (`m4_acceptance.guard_month_problems`: the
# owner's answer of 2026-12-22, "Keep, for the current month (Recommended)").
TRACK_GUARD_USD: dict[str, Decimal] = {"8b": Decimal("50.00"), "70b": Decimal("50.00")}
TRACK_GUARD_REASON: dict[str, str] = {
    "8b": 'the owner\'s decision of 2026-12-22, "$50, as I proposed"',
    "70b": 'the owner\'s answer of 2026-12-24, "2: yes, $50 in any month."',
}
# The 70B serving file's guard (`spend.monthly_cap_usd` in deploy/serving.m4-70b.yaml):
# $50.00, in any month. The owner's answer of 2026-12-24 ("2: yes, $50 in any month.") to
# "The guard: $50 in any month, as the 8B's?" (spec §9 item 39). Copied from the 8B's guard
# above. Who needs it: the pool manager, for the creates it starts itself. The arithmetic
# (test_devstack_nw_money.py redoes it):
# - The wake is admitted, in December too: C0 admits a 70B only when its track's to-date + its
#   plan (36.96) <= 43.00, so the month before the wake holds at most M4's 20.84 (read on
#   2026-12-22) + the 8B track's whole 11 (the guard counts the month, not a track) + 43.00 -
#   36.96 = 37.88; the create reserves the listed 8.78 x 1200 s / 3600 = 2.9267 (3.08 at
#   the price ceiling): 40.96 at most <= 50.
# - The other order can be refused, in December 2026 only: an 8B wake after 70B pods that
#   cost more than 50 - 20.84 - 4.832666 - 0.363333 = 23.964 in that month (the edge at a
#   full 8B open cap). The manager then creates no pod; no money is spent. In a fresh month
#   both caps fit: 43.00 + 4.832666 + 0.386667 = 48.219 <= 50.
# - It does not keep a lost manager inside the serving balance: the manager's own create
#   passes at a month-to-date of at most 50 - 2.9267 = 47.0733, and one orphaned 70B pod's
#   reaper tail adds 9.24 x 9000 s / 3600 = 23.10. The prepaid balance (at most $50 at C0,
#   `SERVING_BALANCE_MAX_USD`) is then the only bound; that RunPod stops pods at a $0
#   balance is not measured.
# A track with no cap here refuses with this text: no plan, C0, step or smoke check admits
# it until a code change with the owner's yes sets its numbers (M4's $52.50 and $29.50 never
# apply to the new work). The 70B track refused so from 2026-12-20 to 2026-12-24.
TRACK_NOT_SET = (
    "the owner has set no cap and spend guard for this track of the new work: refused until"
    " a code change with the owner's yes sets them (M4's old $52.50 cap and $29.50 guard"
    " never apply to the new work)"
)
# The track of a phase `TRACK_OF` does not name: it has no cap and no guard.
UNKNOWN_TRACK = "unknown"


def track_of(phase: str) -> str:
    """The new work's track a phase spends under (`TRACK_OF`); an unknown phase has a track
    with no cap, which refuses (the strict case)."""
    return TRACK_OF.get(phase, UNKNOWN_TRACK)


def track_cap_micros(phase: str) -> int | None:
    """The cap of `phase`'s track in micro-dollars; None when the owner has not set it
    (every money check then refuses, `TRACK_NOT_SET`)."""
    cap = TRACK_CAP_USD.get(track_of(phase))
    return None if cap is None else usd_micros(cap)


def track_of_row(row: PodRow) -> str:
    """The track whose money `row` is (`TRACK_OF_MODEL`); `UNKNOWN_TRACK` for a model no
    track serves (such a row counts against every track, `track_to_date_micros`)."""
    return TRACK_OF_MODEL.get(row.model_id, UNKNOWN_TRACK)


def track_cap_text(phase: str) -> str | None:
    cap = TRACK_CAP_USD.get(track_of(phase))
    return None if cap is None else str(cap)


# M4's cap: $52.50 since 2026-12-11 (M4's history: the new work's caps are
# `TRACK_CAP_USD`). The user's answer in the question form of that day (spec §9 Q23),
# to "M4's driver cap and your M4 total (one number for both; today $35 and $48). The
# 70B now plans $23.87 at RunPod's new price, so under $35 no 70B retry fits.
# Which number?": "$52.50 (Recommended)". The option's own text gave the source: "the
# most the $50 balance plus $2.50 of bench-paid smoke can back". Who needs it: the
# driver, to admit the next session's whole plan on top of M4-to-date (C0, and the
# budget before each step).
# History: $20 at first; $35 from 2026-12-01 (CLAUDE.md's standing approval: "cap $35:
# the user raised it from $20 on 2026-12-01, $5 of it for the CA rollover check C19 on
# both models and the rest as retry headroom"). A constant, not a flag: only the user
# changes it, in CLAUDE.md first (§6).
M4_CAP_USD = Decimal("52.50")
M4_CAP_REASON = (
    'CLAUDE.md "Spending money": the user\'s answer of 2026-12-11, "$52.50 (Recommended)",'
    " for M4's driver cap and M4 total, one number for both (spec §9 Q23; before: $35 from"
    " 2026-12-01, $20 before that)"
)
# runpod-smoke-fp8's cap (`bench plan`, runbook-runpod.md:111): in M4, held out of the
# open cap for each smoke run still allowed, because the bench account pays it (§3, §6;
# PR #37): the smoke and at most one retry, so $2.50 before the first run. The new work's
# 8B track holds none of it out (the owner's cap of 2026-12-20 has no smoke in it); the
# 70B track does. The new work has its own two runs, counted from its own start file, so
# M4's run of 2026-12-14 is not one of them: the owner's answer of 2026-12-24, exact: "3:
# the new work gets its own two FP8 smoke runs."
FP8_SMOKE_CAP_USD = Decimal("1.25")
MAX_SMOKE_RUNS = 2
# The pool manager's monthly spend guard in the M4 serving files (`spend.monthly_cap_usd`
# in deploy/serving.m4-8b.yaml and serving.m4-70b.yaml): $29.50 since 2026-12-11. The
# user's answer in the question form of that day (spec §9 Q24), to "The pool manager's
# monthly spend guard (today 32.5). It is the only code that stops pods the manager
# creates on its own. Which value?": "$29.50, checked by C0 (Recommended)".
# Who needs it: the pool manager. Its guard is the only check on the creates the manager
# starts itself (the second pod after a failed bootstrap, a replacement for a lost ready
# pod); the driver does not price those. Where it comes from (spec §6 "Lost manager"):
# - At least 29.06, so the 70B's wake after a passed C0 is admitted. C0 needs a balance
#   of at least the 70B's plan, $23.87, so the serving spend is then at most 50 - 23.87 =
#   26.13; the guard reserves 8.78 x 1200 s / 3600 = 2.9267 for the create (the listed
#   price x `lease_ttl_s`, `loom_poolmgr.spend.guard_allows`): 26.13 + 2.9267 = 29.0567.
# - At most 29.5779, so one lost-manager case stays inside the $50 balance. The manager's
#   create passes at a month-to-date of at most G - 2.9267, and the reaper's tail adds
#   9.24 x 9000 s / 3600 = 23.10: the month ends at most at G + 20.1733. With RunPod
#   billing 0.5% above the count (C18's limit), (G + 20.1733) x 1.005 <= 50 gives
#   G <= 29.5779.
# The 70B's plan with C10's bare arm (the package of 2026-12-12, approved 2026-12-13) is
# $28.798 (`TIME_BOX_S`): the first bound is then 50 - 28.798 + 2.9267 = 24.1287, so 29.50
# still lies between the two bounds; the guard is not changed. (Since 2026-12-24 the 70B's
# plan is 36.96, with C10's shared windows: 50 - 36.96 + 2.9267 = 15.9667, a lower first bound.)
# With 29.50 such a case ends at most at 49.6733 counted (49.92 at +0.5%). M4's history:
# since the new work (2026-12-20) C0 and the probe check the serving file against
# `TRACK_GUARD_USD`; no serving file holds this old value since 2026-12-24.
SERVING_GUARD_USD = Decimal("29.50")
# A release or a commit: 40 hex digits (the `images` workflow builds a commit of main).
SHA_RE = re.compile(r"[0-9a-f]{40}")
# The most the RunPod serving account may hold at C0 (P5, §9 Q8). The user, 2026-12-04:
# "can you just allow 50 dollars because i put that much in. tell it to keep the cap at
# 32 or 35 or whatever". A backstop, not the bound on spend: the open cap (§3), the
# guard's `monthly_cap_usd` and `plan` bound M4. The cap above is higher than this
# balance by the two FP8 smoke caps (50 + 2 x 1.25 = 52.50): the smoke runs count in
# M4-to-date, but the bench account pays them, so they never lower this balance.
# Unchanged for the new work (the owner's $20 deposit of 2026-12-20 keeps the balance at
# about 29.28 + 20 = 49.28, under it).
SERVING_BALANCE_MAX_USD = Decimal("50")
# The deposits the new work's money identity may count (`Deposit`, `record-deposit`): at
# most this much in all. Who needs it: the owner, whose money the identity counts. Why: a
# recorded deposit raises the balance C0 expects, so a deposit typed wrong (or twice) would
# hide spend; the owner has stated one deposit only. Where it comes from: the owner's answer
# of 2026-12-20 to the top-up question, typed, exact: "i can add 20, tell me when to add
# it"; kept by the owner's answer of 2026-12-21, "Keep $20 (Recommended)" (spec §9 item
# 33). More needs a small PR with the owner's yes.
DEPOSITS_MAX_USD = Decimal("20")
# §6 "Lost manager": a pod whose container has not started yet has no watchdog, so if the
# manager or the box is lost then, only the serving reaper ends it: once it is
# `SERVING_MIN_AGE` (2 h) old, on its 15-minute schedule (`reaper_serving.tf:57`), so the
# first run that may reap it comes up to 2.25 h after the create. A failed run is never
# retried (`reaper_serving.tf:51`, `maximum_retry_attempts = 0`: the next run is the
# retry), so the tail also covers one failed run: 2.5 h. Two failed runs in a row are
# outside the bound (P1a reports them, §6). A step that creates a pod counts it for at
# least this long (§3 "Before each step"), and so does `plan`.
REAPER_SCHEDULE_S = 900.0
REAPER_FAILED_RUNS_COVERED = 1
REAPER_TAIL_S = (
    SERVING_MIN_AGE.total_seconds() + (1 + REAPER_FAILED_RUNS_COVERED) * REAPER_SCHEDULE_S
)
# The highest price per hour the M4 serving files' max_price_ratio 1.05 admits, disk
# included. Used for a pod the step is about to create (no row yet), by the
# before-each-step rule and by `plan` and C0. The rule (§6): the pod's listed price in
# bench/prices.yaml x the manager's max_price_ratio (1.05, deploy/serving.m4-*.yaml), plus
# the container disk's hourly price (its GB x $0.10 per GB-month / 730 h, rounded up to a
# micro-dollar, as the manager counts it), rounded up to the cent.
# - 8B (l40s-x1, 80 GB): 1.09 x 1.05 + 0.010959 = 1.155459, so $1.16.
# - 70B (h100-sxm-x2, 120 GB), from 2026-12-11 (API read $8.78/h):
#   8.78 x 1.05 + 0.016439 = 9.235439, so $9.24. Before 2026-12-11 the row was $7.98 and
#   this ceiling was $8.42 (the exact value then was 8.395439; the comment then did not
#   say why it was $8.42 and not $8.40).
# test_devstack_m4_driver_budget.py recomputes both from those files.
PRICE_CEILING_USD_PER_H: dict[str, Decimal] = {
    "8b": Decimal("1.16"),
    "70b": Decimal("9.24"),
    "rehearse": Decimal("0"),  # the mock backend's pods cost nothing
    "teardown": Decimal("0"),
    "teardown-money": Decimal("0"),
    # `loom-m4-acceptance probe` (m4_probe): one pod of the 8B's serving file, so the 8B's
    # ceiling (copied from the "8b" entry above, not a new number).
    "probe": Decimal("1.16"),
}
# §3 "Time boxes from the first create". Each holds the session's steps and one C10 re-run,
# with the slack each box had before (8B 7200 = 6000 + 1080 + 120 s; 70B 6000 = 4650 + 900
# + 450 s). With C10's same-pod bare arm (the owner's decision of 2026-12-12T18:42Z; the
# package of 2026-12-12's §6 arithmetic, approved 2026-12-13; C10 runs each repetition
# on three arms): 8B 8235 + 3255 + 120 = 11610 s (193.5 min), 70B 6720 + 2850 + 450 =
# 10020 s (167 min); before it 8B 7140 + 2160 + 120 = 9420 s and 70B 5760 + 1890 + 450 = 8100 s.
# With C10's 3 shared windows (`m4_acceptance.Step`: C10 6420 s on the 8B, 4440 s on the 70B):
# 8B 11400 + 6420 + 120 = 17940 s (299 min), 70B 8310 + 4440 + 450 = 13200 s (220 min). Who
# needs it: C0's plan and the session's bound; the owner's yes of 2026-12-24 for the 8B, "Yes
# to the new time box and plan" (§9 item 37), and answer of the same day for the 70B, "150 s
# passes, three windows, 10 ms unchanged, cap $43.00" (item 41), whose table had this box
# (test_devstack_m4_driver_budget.py derives them from `STEPS`). The 70B's 450 s covers
# its cold start's spread (C7 is planned at the worst, 13.5 min, and still varies). Both
# boxes and a 1200 s lease are above the reaper's tail (9000 s), so `plan`'s estimate is
# the box's: 8B 19140 s at $1.16/h, $6.167334 ($4.127667 before the shared windows, $3.422
# before the bare arm); 70B 14400 s at $9.24/h, $36.96 ($28.798 before the shared windows,
# $23.87 before the bare arm; $21.75 at $8.42/h before 2026-12-11). The
# rehearsal is free (no bare arm); its box only bounds a hung run, and holds its steps
# (2815 s with C10's one pair and one shared window, 1795 s), two C10 re-runs (6405 s) and
# the 360 s of slack it had before the shared window (3600 = 1760 + 2 x 740 + 360 s).
TIME_BOX_S: dict[str, float] = {
    "8b": 17940,
    "70b": 13200,
    "rehearse": 6765,
    "teardown": 3600,
    "teardown-money": 3600,
}
MANUAL_TIMEOUT_S = 300.0  # §3: MANUAL steps in paid sessions wait at most 300 s
NO_CAPACITY_WAIT_S = 1800.0  # §3: "waits up to 30 min with the manager's backoff"
TRICKLE_EVERY_S = 60.0  # §3: "one short canaried request a minute"
WARM_EVERY_S = 15.0  # as ensure_ready (acceptance.py:505); a wake lives 600 s
POLL_S = 1.0  # §3: "polls serving_pods every second"
FALLBACK_SETTLE_S = 120.0  # after the fallback terminate: wait for the rows to settle
# On a signal stop the container's stop grace bounds the whole exit path: `loom-deploy
# acceptance --driver m4` gives it 720 s (`deploy.M4_STOP_TIMEOUT_S`, PR #38),
# so the settle after the fallback terminate at 630 s is shorter, the report is saved right
# after the stop, and C18 is left to `loom-m4-acceptance teardown` (§7).
SIGNAL_SETTLE_S = 45.0
POD_NAME_PREFIX = "loom-serve-"  # the manager's pod names (`loom_poolmgr/provider.py:26`)
# Pool reasons that hold a model (`manager.py`, "Holds"): a wait for readiness ends.
HOLD_REASONS = ("crash_loop", "spend_cap", "price_too_high", "not_configured")
ACCEPTANCE_DIR = Path("/var/lib/loom/acceptance")
# M4's start file (§3: M4's start, its baseline and each FP8 smoke run): M4's history.
# Since the new work (2026-12-20) the driver never reads or writes it.
M4_START_FILE = "m4-start.json"
# The new work's start file: its own start, its money baseline (the serving balance read
# at its first paid start, with its time) and each deposit the owner stated. Who needs it:
# the owner (Q1, "Its own cap, calendar and money start point"), so that C0, C18 and
# `teardown-money` count from the new work's start, never from M4's 2026-12-05 baseline,
# and the new work's to-date is never M4's ($21.1999).
START_FILE = "new-work-start.json"
START_FORMAT = "loom-new-work-start/1"


def usd_micros(usd: Decimal | float | str) -> int:
    """Dollars to micro-dollars, rounded up (as `loom_poolmgr.spend.usd_micros`)."""
    value = Decimal(str(usd)) * MICROS_PER_USD
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def usd(micros: int) -> str:
    """Micro-dollars as a dollar string for the report, to the cent's hundredth."""
    return f"{Decimal(micros) / MICROS_PER_USD:.4f}"


# ---------------------------------------------------------------------------- stops


class SessionStop(AcceptanceError):
    """Ends the session: the driver stops the model, waits for no live pod, runs C18,
    writes the report and exits non-zero. `reason` is one of: budget, time_box,
    bootstrap_failed, bootstrap_timeout, no_capacity, hold, signal, preflight, error,
    no_cgroup_counter (`CGROUP_STOP`: D's stop right after the wake, NOT RUN, exit 4 when
    its cleanup held, `not_run_stop`)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


class StopRequested(SessionStop):
    """A signal (SIGINT, SIGTERM or SIGHUP) asked the driver to stop (§3, §7)."""

    def __init__(self, signal_name: str) -> None:
        super().__init__("signal", signal_name)
        self.signal_name = signal_name


# D (the owner's rule of 2026-12-13T09:51:27.958Z, M4 spec §3 stop rules, "No cgroup
# counter after the wake (D)", §9 item 29): right after the wake the driver checks that the
# pod sampler reads the engine cgroup's `nr_throttled` (`m4_items_pod.cgroup_check`), and
# with no counter it stops the session with this reason. By the owner's answer of
# 2026-12-13T14:39:32.669Z the same reason is used when the sampler wrote no line within 60 s
# after the wake (`cgroup_check` outcome "no_sampler_lines"). Such a session never started
# measuring: NOT RUN, not a pass and not a FAIL; nothing of it counts for any item (reading
# 1); its money counts in M4's total; a new session may start once C0's money check allows
# (reading 2). The probe's bare trial stops the same way (`exit_reason`).
CGROUP_STOP = "no_cgroup_counter"
NOT_RUN_STOPS = frozenset({CGROUP_STOP})
# "after two such stops in a row, stop and ask me" (the owner, 2026-12-13T09:51:27.958Z):
# C0 of a paid session and the probe's preflight count the D stops in a row from the
# session and probe reports in the acceptance directory (`m4_acceptance.cgroup_row`). Who
# needs the number: the owner, whose money each stop costs. Where it comes from: the
# owner's "two". Only a check that found a counter, or the owner's word given at the
# MANUAL step `CGROUP_REOPEN` (kept in `CGROUP_REOPENS_FILE`; absent: no reopen, the strict
# case), ends a row.
CGROUP_STOPS_IN_ROW_MAX = 2
CGROUP_REOPEN = "cgroup-reopen"
CGROUP_REOPENS_FILE = "m4-cgroup-reopens.json"
CGROUP_REOPENS_FORMAT = "loom-m4-cgroup-reopens/1"


def not_run_stop(doc: Mapping[str, Any]) -> bool:
    """A session report (its JSON) stopped by D right after the wake: `stop.reason` is one
    of `NOT_RUN_STOPS`, or its `session.cgroup_check` record says the check made the stop
    (`stops` true: a report saved before the stop by a driver that was then killed holds
    the record but no `stop`). Never a pass and never a FAIL (reading 1)."""
    stop = doc.get("stop")
    if isinstance(stop, Mapping) and stop.get("reason") in NOT_RUN_STOPS:
        return True
    session = doc.get("session")
    record = session.get("cgroup_check") if isinstance(session, Mapping) else None
    return isinstance(record, Mapping) and record.get("stops") is True


class NotRun(Exception):
    """An item that did not run, with the reason (a MANUAL step's timeout, C19 left
    mid-rollover). The session goes on, but it does not pass: NOT RUN makes the report
    incomplete (`M4Report.passed` false, exit 4, §3, §7)."""


# §4 C18, §9 Q16 and Q17 (the user's D7 and D8, 2026-12-09): an item whose own checks all
# passed but whose verdict waits for a step made later (C18's console look at the billing
# page, made once the page lists the hours RunPod billed; for the teardown also the late
# re-read a day later; `loom-m4-acceptance c18-look`). Never a pass: the report is
# incomplete (exit 4) until that step writes PASS or FAIL.
PENDING = "PENDING"


class Pending(Exception):
    """Raised by an item whose verdict waits for a later step (status `PENDING`)."""


# C10's noise rule (the owner's decision B, item 1, at 2026-12-14T00:44:10.460Z, exact: "1. A
# C10 miss smaller than the run's own measured noise is INCONCLUSIVE, not FAIL, and may be
# measured again on the same release. A pass still needs a run under the limit."; its
# formula, `m4_c10_judge.term_inconclusive`, approved by the owner's yes of
# 2026-12-14T04:28:36.556Z, `m4_c10_judge.NOISE_RULE_APPROVED_ON`):
# C10's status when its verdict is "inconclusive". Never a pass and never a FAIL: the
# session cannot pass (`M4Report.passed`) and exits `EXIT_INCONCLUSIVE` when nothing failed
# and no stop fired. The two-in-a-row stop on one release is counted by the operator's kit
# from the release's reports, not by this driver.
INCONCLUSIVE = "INCONCLUSIVE"
# The session's and the verdict script's exit code for it. Who needs it: the operator's kit
# (its report check) and the operator, to tell an INCONCLUSIVE session from one that failed
# (1) or is incomplete (4, a NOT RUN or C18 waiting for its look). Where it comes from: the
# first code neither the driver nor the verdict script used (they use 0 to 4; the kit's
# report check uses 5 for a D stop), the operator's choice, a B3 constant (it changes no
# verdict: the item status does).
EXIT_INCONCLUSIVE = 6


class Inconclusive(Exception):
    """Raised by C10 when its verdict is inconclusive (status `INCONCLUSIVE`): a miss
    smaller than the run's own noise and than the term's allowance, and no other miss."""


# ---------------------------------------------------------------------------- the clock


class Clock(Protocol):
    """Time, injected so tests run the stop rules without waiting."""

    def now(self) -> dt.datetime:
        """Aware UTC wall time (compared with `serving_pods` timestamps)."""
        ...

    def monotonic(self) -> float: ...

    def sleep(self, seconds: float) -> None: ...


class SystemClock:
    def now(self) -> dt.datetime:
        return dt.datetime.now(dt.UTC)

    def monotonic(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(max(0.0, seconds))


# ---------------------------------------------------------------------------- serving_pods


@dataclass(frozen=True)
class PodRow:
    """The `serving_pods` columns the driver and the items read."""

    id: str
    model_id: str
    state: str
    created_at: dt.datetime
    pod_id: str | None = None
    pod_name: str = ""
    cost_per_hr_micros: int | None = None
    terminated_at: dt.datetime | None = None
    terminated_by: str | None = None
    failure: str | None = None
    ready_at: dt.datetime | None = None
    lease_until: dt.datetime | None = None
    public_ip: str | None = None
    proxy_port: int | None = None
    ssh_port: int | None = None
    data_center: str | None = None
    gpu_type_id: str | None = None
    gpu_count: int | None = None
    stages: dict[str, float] = field(default_factory=dict)

    @property
    def live(self) -> bool:
        """Counts toward `max_replicas`: every state but terminated (as `store.PodRow`)."""
        return self.state != "terminated"


POD_COLUMNS = (
    "id::text, model_id, state, created_at, pod_id, pod_name, cost_per_hr_micros,"
    " terminated_at, terminated_by, failure, ready_at, lease_until, public_ip, proxy_port,"
    " ssh_port, data_center, gpu_type_id, gpu_count, stages"
)


def pod_row(values: Sequence[Any]) -> PodRow:
    """A `serving_pods` row selected with `POD_COLUMNS`."""
    names = [c.strip().split("::")[0] for c in POD_COLUMNS.split(",")]
    d = dict(zip(names, values, strict=True))
    stages = d.pop("stages") or {}
    if isinstance(stages, str):
        stages = json.loads(stages)
    return PodRow(**d, stages={str(k): float(v) for k, v in dict(stages).items()})


# ---------------------------------------------------------------------------- money (§3)


def billed_micros(row: PodRow, *, since: dt.datetime, now: dt.datetime) -> int:
    """What `row` cost between `since` and `now`, rounded up: `loom_poolmgr.spend.
    billed_micros` (the row's price includes disk, `manager.py:1304-1306`)."""
    if row.cost_per_hr_micros is None:
        return 0
    start = max(row.created_at, since)
    end = min(row.terminated_at or now, now)
    if end <= start:
        return 0
    seconds = Decimal(str((end - start).total_seconds()))
    cost = Decimal(row.cost_per_hr_micros) * seconds / 3600
    return int(cost.to_integral_value(rounding=ROUND_CEILING))


def m4_to_date_micros(
    rows: Sequence[PodRow],
    *,
    started_at: dt.datetime | None,
    smoke_micros: int | None,
    now: dt.datetime,
) -> int:
    """§3: the to-date of the work whose start is `started_at` (the new work's since
    2026-12-20, `START_FILE`; the name is M4's): the cost of each of `rows` since that
    start (not month to date: the guard's month resets on the 1st, `spend.py:33-36`), plus
    the FP8 smoke's reported cost once it has run. Before the start no row counts. A track's
    cap counts its own rows and smoke money only (`track_to_date_micros`)."""
    spent = (
        0 if started_at is None else sum(billed_micros(r, since=started_at, now=now) for r in rows)
    )
    return spent + (smoke_micros or 0)


def new_work_to_date_micros(rows: Sequence[PodRow], start: M4Start, now: dt.datetime) -> int:
    """The whole new work's to-date, both tracks and every smoke run: what the reports show
    beside the track's own; no cap counts it."""
    return m4_to_date_micros(
        rows, started_at=start.started_at, smoke_micros=start.smoke_micros, now=now
    )


def track_to_date_micros(
    phase: str, rows: Sequence[PodRow], start: M4Start, now: dt.datetime
) -> int:
    """The to-date `phase`'s track cap counts: only that track's money since the new work's
    start (the owner's answer of 2026-12-24: "3: yes, build the per-track money counting into
    PR 2"). The 8B track: the trial pod's and the 8B sessions' pods. The 70B track: the 70B
    sessions' pods and every FP8 smoke run, a refused one too (the bench pays them, so they
    have no row). A row no track's model names counts against EVERY track: it can be counted
    twice, never hidden."""
    track = track_of(phase)
    mine = [r for r in rows if track_of_row(r) in (track, UNKNOWN_TRACK)]
    smoke = start.smoke_micros if track != "8b" else None
    return m4_to_date_micros(mine, started_at=start.started_at, smoke_micros=smoke, now=now)


def held_smoke_runs(phase: str, start: M4Start) -> int:
    """The FP8 smoke runs whose cap is held out of the open cap: none in the new work's 8B
    track (the owner's $11 holds no smoke money); in the 70B track the counted runs of the
    new work's own two that are not yet used (`start.smoke_runs_left`, M4's rule)."""
    return start.smoke_runs_left if track_of(phase) == "70b" else 0


def open_cap_micros(to_date_micros: int, *, smoke_runs_left: int, cap_micros: int) -> int:
    """§3's open cap, for the new work: the track's cap (`track_cap_micros`) − that track's
    to-date (`track_to_date_micros`) − $1.25 x r, r the FP8 smoke runs held out
    (`held_smoke_runs`: 0 in the 8B track). With the per-step rule (`step_need_micros`, which
    counts a new pod's reaper tail) this keeps the creates the driver starts within the cap. The
    exceptions are the creates the manager starts on its own (§6 "Lost manager"): a second create
    after a failed bootstrap, and a replacement after a ready pod is lost mid-session. If the
    manager is then lost before that pod reaches `ssh_online`, its reaper tail is not priced
    here. Since the owner's decision of 2026-12-22 (spec §9 item 35) the serving file's guard
    (`TRACK_GUARD_USD`, $50.00) no longer keeps such a case inside the serving balance: the
    prepaid balance is then the ceiling (P5). (M4's rule was the same with M4's $52.50 cap and
    its smoke runs held out.)"""
    held = smoke_runs_left * usd_micros(FP8_SMOKE_CAP_USD)
    return cap_micros - to_date_micros - held


def step_need_micros(
    live_rows: Sequence[PodRow],
    planned_s: float,
    lease_ttl_s: float,
    *,
    create_per_hr_micros: int = 0,
) -> int:
    """§3 "Before each step": each live pod's `cost_per_hr_micros` x (the step's planned
    length, MANUAL waits included, + `lease_ttl_s`); the `lease_ttl_s` term covers a driver
    or manager that dies mid-step. A step that creates a pod (the wake, C6's replacement)
    adds that pod at `create_per_hr_micros` (the phase's price ceiling): it has no row yet.
    The new pod counts for at least `REAPER_TAIL_S` (2.5 h): until its container starts it
    has no watchdog, and a lost manager leaves it to the reaper (§6 "Lost manager")."""
    hours = Decimal(str(planned_s + lease_ttl_s)) / 3600
    total = Decimal(0)
    for r in live_rows:
        total += Decimal(r.cost_per_hr_micros or 0) * hours
    create_hours = Decimal(str(max(planned_s + lease_ttl_s, REAPER_TAIL_S))) / 3600
    total += Decimal(create_per_hr_micros) * create_hours
    return int(total.to_integral_value(rounding=ROUND_CEILING))


@dataclass(frozen=True)
class BudgetVerdict:
    """One application of §3's rule, as the report records it."""

    label: str
    to_date_micros: int  # the track's own (`track_to_date_micros`)
    new_work_micros: int  # the whole new work's, for the record; no cap counts it
    need_micros: int
    open_cap_micros: int  # what is left: the track's cap − the track's to-date − held
    smoke_runs_left: int  # FP8 smoke runs held out (0 in the 8B track)
    # The track's cap; None: the owner has not set it, so nothing fits.
    cap_micros: int | None = None

    @property
    def ok(self) -> bool:
        return self.cap_micros is not None and self.need_micros <= self.open_cap_micros

    def to_json(self) -> dict[str, Any]:
        return {
            "step": self.label,
            "ok": self.ok,
            "work": NEW_WORK,
            "track_to_date_usd": usd(self.to_date_micros),
            "new_work_to_date_usd": usd(self.new_work_micros),
            "need_usd": usd(self.need_micros),
            "open_cap_usd": usd(self.open_cap_micros),
            "cap_usd": None if self.cap_micros is None else usd(self.cap_micros),
            "fp8_smoke_held_out": self.smoke_runs_left > 0,
            "fp8_smoke_runs_left": self.smoke_runs_left,
            "refused": None if self.cap_micros is not None else TRACK_NOT_SET,
        }


# ---------------------------------------------------------------------------- the start file


@dataclass(frozen=True)
class SmokeRun:
    """One `runpod-smoke-fp8` run (§3 step 3): its run id and reported cost.

    `refused_pods` is set for a run whose pods were all refused before any engine started,
    as the bench's own record of the run shows it (`refused-before-engine.json`,
    `loom_bench.refused_pods`; never the operator's word). The owner's rule of 2026-12-11
    (§9 answer 20): such a run "is not one of the two FP8 smoke runs"; its cost still
    counts in M4-to-date.

    `commit` and `passed` come only from the bench's own record of a counted run
    (`run-record.json`, `--fp8-smoke-record`; `loom_bench.run_record`): the commit the run
    ran on (None when the bench recorded none, or recorded a tree with changes), and
    whether it passed §3 step 3's pass rule (`smoke_checks`). A run given by its id and
    cost alone (`--fp8-smoke`) has both None: not recorded. `failed_checks` are the pass
    rule's checks the record failed. §9 answer 21 (the owner, 2026-12-11) reads them: a
    second counted run may start after a pass only for a new 70B release.

    `started_at` and `ended_at` are the run's own times from the bench's record (None for
    a run given by id and cost alone, or a record written before the bench kept them).
    The driver matches each run to the start it answered, and orders its list of runs, by
    them (`M4Start.start_problems`, `M4Start.order_problems`). `no_pod` marks a run whose
    record shows that it got no pod and spent nothing (it only waited for stock, or the
    bench's planner refused it): not one of the two runs, and its record still answers the
    start the check allowed."""

    run_id: str
    usd: Decimal
    refused_pods: tuple[dict[str, Any], ...] = ()
    commit: str | None = None
    passed: bool | None = None
    failed_checks: tuple[str, ...] = ()
    started_at: dt.datetime | None = None
    ended_at: dt.datetime | None = None
    no_pod: bool = False

    @property
    def counted(self) -> bool:
        """One of the two runs `MAX_SMOKE_RUNS` allows: every run but a refused one, and
        one that got no pod."""
        return not self.refused_pods and not self.no_pod

    @property
    def recorded(self) -> bool:
        """The run came from one of the bench's own records (`run-record.json`, which
        always gives `passed`, or `refused-before-engine.json`, which names its refused
        pods), not from the operator's typing (`--fp8-smoke <id> --fp8-smoke-usd <usd>`)."""
        return self.passed is not None or bool(self.refused_pods) or self.no_pod


def smoke_run_json(run: SmokeRun) -> dict[str, Any]:
    """One smoke run as m4-start.json and the reports keep it."""
    doc: dict[str, Any] = {"run_id": run.run_id, "usd": str(run.usd)}
    if run.refused_pods:
        doc["refused_before_engine"] = [dict(p) for p in run.refused_pods]
    if run.no_pod:
        doc["no_pod"] = True
    if run.counted or run.passed is not None:
        doc["commit"] = run.commit
        doc["passed"] = run.passed
        if run.failed_checks:
            doc["failed_checks"] = list(run.failed_checks)
    for key in ("started_at", "ended_at"):
        at = getattr(run, key)
        if at is not None:
            doc[key] = at.isoformat()
    return doc


def _when(value: Any) -> dt.datetime | None:
    """An ISO time with its zone as the records keep it; None when missing or not one."""
    if not isinstance(value, str) or not value:
        return None
    try:
        at = dt.datetime.fromisoformat(value)
    except ValueError:
        return None
    return at if at.tzinfo is not None else None


def smoke_run_of(doc: Mapping[str, Any]) -> SmokeRun:
    """A smoke run as `smoke_run_json` keeps it (an older entry without `commit` and
    `passed` reads as not recorded)."""
    passed = doc.get("passed")
    commit = doc.get("commit")
    return SmokeRun(
        str(doc["run_id"]),
        Decimal(str(doc["usd"])),
        tuple(dict(p) for p in doc.get("refused_before_engine") or ()),
        commit if isinstance(commit, str) and commit else None,
        passed if isinstance(passed, bool) else None,
        tuple(str(c) for c in doc.get("failed_checks") or ()),
        _when(doc.get("started_at")),
        _when(doc.get("ended_at")),
        doc.get("no_pod") is True,
    )


@dataclass(frozen=True)
class SmokeStart:
    """A start of an FP8 smoke run that the check before it allowed (`plan
    --before-fp8-smoke` exit 0): the release on the box then, and when. The driver keeps
    every such start in m4-start.json for good (never dropped once a record answers it),
    so that every counted run can be matched to the start it answered whatever the order
    its record is given in (`M4Start.start_problems`, the review of d884ea4)."""

    release: str | None
    at: dt.datetime


@dataclass(frozen=True)
class Deposit:
    """One deposit to the RunPod serving account, as stated (`loom-m4-acceptance
    record-deposit`): its amount, when RunPod credited it (`at`, as stated), who stated it,
    their words when given, and when the driver recorded it. The money identity of the new
    work counts every deposit made after a window's start (`M4Start.deposits_after`): the
    balance is expected at the window's base + those deposits − RunPod's bill. A deposit at
    or before a window's start is already in that start's balance, so it is not added. A
    deposit that is not recorded leaves the balance above what the identity expects, so C0
    and C18 refuse to call it settled (the operator's reading of the owner's answers of
    2026-12-20 on the deposit, spec §9 item 32: an unrecorded deposit never passes as
    settled)."""

    usd: Decimal
    at: dt.datetime
    stated_by: str
    recorded_at: dt.datetime
    words: str | None = None

    def to_json(self) -> dict[str, Any]:
        doc: dict[str, Any] = {
            "usd": str(self.usd),
            "at": self.at.isoformat(),
            "stated_by": self.stated_by,
            "recorded_at": self.recorded_at.isoformat(),
        }
        if self.words is not None:
            doc["words"] = self.words
        return doc

    @classmethod
    def of(cls, doc: Mapping[str, Any]) -> Deposit:
        """A deposit as the start file keeps it; ValueError on anything else (a start file
        whose deposits cannot be read refuses every money check, the strict case)."""
        try:
            amount = Decimal(str(doc["usd"]))
        except (KeyError, ArithmeticError, ValueError):
            raise ValueError(f"a deposit without a readable amount: {dict(doc)!r}") from None
        at, recorded = _when(doc.get("at")), _when(doc.get("recorded_at"))
        who = doc.get("stated_by")
        words = doc.get("words")
        if not amount.is_finite() or amount <= 0 or at is None or recorded is None:
            raise ValueError(f"a deposit with a bad amount or time: {dict(doc)!r}")
        if not isinstance(who, str) or not who.strip():
            raise ValueError(f"a deposit with no one who stated it: {dict(doc)!r}")
        return cls(amount, at, who, recorded, words if isinstance(words, str) else None)


def _run_key(run: SmokeRun) -> tuple[bool, float, str]:
    """Runs in the order they began (a run with no recorded start time last), then by id:
    the problems below read the same whatever order the records were given in."""
    at = run.started_at
    return (at is None, 0.0 if at is None else at.timestamp(), run.run_id)


@dataclass
class M4Start:
    """The start file, `/var/lib/loom/acceptance/new-work-start.json` since the new work
    (`START_FILE`; M4's was `m4-start.json`, §3): when the work started (written by the
    first session's C0, before its first create) and every FP8 smoke run given to the
    driver (the failed one too, at most two counted; a run whose pods were all refused
    before any engine started, or that got no pod, is kept but not counted, §9 answer
    20) with its reported cost and, from the bench's record, its commit, its times and
    whether it passed. The driver keeps this list itself: each run is saved when it is
    first given, by the check before an FP8 smoke run (`plan --before-fp8-smoke`) or by
    the 70B's C0, a failed C0 too. With it, `fp8_smoke_starts`: every start a check
    allowed (the box's release then, and when), kept for good (§9 answer 21). The list
    holds only the runs whose records were given: a run started without the check, whose
    record is then not given either, is not in it.

    `fp8_smoke_passed` is the file's old flag (a pass with no run or commit named). Since
    §9 answer 21 a pass is read from the runs alone (`passed_runs`); a file whose flag is
    set while no run records a pass is read as a pass whose commit is not recorded, which
    allows no further counted run (the stricter reading)."""

    started_at: dt.datetime | None = None
    fp8_smoke_runs: list[SmokeRun] = field(default_factory=list)
    fp8_smoke_passed: bool = False
    # The RunPod serving balance the first paid C0 recorded, and when (§4 C18: the
    # teardown reconciles M4's spend since then against the balance's drop since then).
    balance_baseline_usd: Decimal | None = None
    balance_baseline_at: dt.datetime | None = None
    # Every start a check before an FP8 smoke run allowed, in the order they were allowed
    # (`start_problems`).
    fp8_smoke_starts: list[SmokeStart] = field(default_factory=list)
    # The new work's deposits to the serving account, as stated (`Deposit`).
    deposits: list[Deposit] = field(default_factory=list)

    def deposits_after(self, since: dt.datetime) -> Decimal:
        """Every recorded deposit made after `since` (a window's start, whose balance holds
        the deposits made before it): what the money identity adds to that start's
        balance."""
        return sum((d.usd for d in self.deposits if d.at > since), Decimal(0))

    def deposit_problem(self, deposit: Deposit, now: dt.datetime) -> str | None:
        """Why `deposit` cannot be recorded (None: it may). Refused: a time in the future
        (later than the driver's clock), a time before the new work's baseline when one is
        recorded (that balance already holds it; recording it would add nothing, so it is
        a typing mistake or a deposit the owner did not mean), the same amount at the same
        time as one already kept (typed twice), and a total above `DEPOSITS_MAX_USD`. The
        time rules are the operator's readings, with the owner's yes of 2026-12-21 ("Yes,
        all three", spec §9 item 33)."""
        if deposit.at > now:
            return f"its time {deposit.at.isoformat()} is later than now ({now.isoformat()})"
        base_at = self.balance_baseline_at
        if base_at is not None and deposit.at <= base_at:
            return (
                f"its time {deposit.at.isoformat()} is not after the new work's baseline"
                f" ({base_at.isoformat()}), whose balance already holds it"
            )
        if any(d.usd == deposit.usd and d.at == deposit.at for d in self.deposits):
            return f"${deposit.usd} at {deposit.at.isoformat()} is already recorded"
        total = sum((d.usd for d in self.deposits), Decimal(0)) + deposit.usd
        if total > DEPOSITS_MAX_USD:
            return (
                f"the recorded deposits would total ${total}, above ${DEPOSITS_MAX_USD} (the"
                ' owner\'s stated deposit, 2026-12-20: "i can add 20, tell me when to add it");'
                " more needs a code change with the owner's yes"
            )
        return None

    def with_deposit(self, deposit: Deposit) -> M4Start:
        return replace(self, deposits=[*self.deposits, deposit])

    @property
    def smoke_micros(self) -> int:
        """Every smoke run's reported cost, a refused run's too (§3: part of M4-to-date)."""
        return sum(usd_micros(r.usd) for r in self.fp8_smoke_runs)

    @property
    def counted_smoke_runs(self) -> list[SmokeRun]:
        """The runs that are among the two allowed: not the refused ones (§9 answer 20)."""
        return [r for r in self.fp8_smoke_runs if r.counted]

    @property
    def smoke_runs_left(self) -> int:
        """r of §3's open cap: the counted runs not yet used (2 before the first, 1 after
        one, 0 after two). Since §9 answer 21 a counted run may start after a pass (for a
        new 70B release), so a pass no longer sets r to 0: the open cap keeps holding out
        $1.25 for a run that may still start."""
        return max(0, MAX_SMOKE_RUNS - len(self.counted_smoke_runs))

    @property
    def passed_runs(self) -> list[SmokeRun]:
        """The counted runs the bench's record shows as passed (§3 step 3's pass rule)."""
        return [r for r in self.counted_smoke_runs if r.passed is True]

    def release_pass(self, release: str | None) -> SmokeRun | None:
        """The counted run that passed on `release` (its recorded commit), or None: the
        70B's C0 needs one (§3 step 3: the smoke on the M4 release's commit)."""
        if not release:
            return None
        return next(
            (r for r in sorted(self.passed_runs, key=_run_key) if r.commit == release), None
        )

    def next_smoke_refusal(self, release: str | None) -> str | None:
        """Why no counted FP8 smoke run may start now, on the box's `release`; None: one
        may. §3 step 3 and the owner's answer of 2026-12-11 (§9 answer 21, "One more after
        a pass"): at most `MAX_SMOKE_RUNS` counted runs in all; after a pass, a counted run
        may start only for a new release, so the release now on the box must differ from
        the commit the passed run was made on. By recorded facts only: a counted run whose
        result or commit the bench's record does not show cannot let a run start after it
        (the stricter reading). The match of each run to the start it answered is
        `start_problems`, which the check reads besides this."""
        counted = self.counted_smoke_runs
        if len(counted) >= MAX_SMOKE_RUNS:
            return (
                f"{len(counted)} counted FP8 smoke runs have run, at most {MAX_SMOKE_RUNS}"
                " (§3): stop and go to the owner"
            )
        order = self.order_problems()
        if order:
            return "; ".join(order)
        unknown = [r.run_id for r in sorted(counted, key=_run_key) if r.passed is None]
        if unknown:
            return (
                f"FP8 smoke run(s) {', '.join(unknown)} were given without the bench's record"
                " (--fp8-smoke), so whether each passed, and on which commit, is not recorded:"
                " give each one's run-record.json with --fp8-smoke-record, or go to the owner"
            )
        if self.fp8_smoke_passed and not self.passed_runs:
            return (
                f"{START_FILE} records a passed FP8 smoke run but no run with its commit: a"
                " second counted run needs the passed run's recorded commit (§9 answer 21);"
                " go to the owner"
            )
        passed = sorted(self.passed_runs, key=_run_key)
        if not passed:
            return None
        no_commit = [r.run_id for r in passed if r.commit is None]
        if no_commit:
            return (
                f"FP8 smoke run(s) {', '.join(no_commit)} passed, but the bench recorded no"
                " clean commit for it: a second counted run may start after a pass only for a"
                " new 70B release, which cannot be shown (§9 answer 21); go to the owner"
            )
        if not release or not SHA_RE.fullmatch(release):
            return (
                f"the release on the box ({release!r}) is not known, so it cannot be shown to"
                " differ from the passed run's commit (§9 answer 21)"
            )
        same = [r.run_id for r in passed if r.commit == release]
        if same:
            return (
                f"FP8 smoke run(s) {', '.join(same)} already passed on this release"
                f" {release[:12]}: a second counted run may start after a pass only for a new"
                " 70B release (§9 answer 21)"
            )
        return None

    def order_problems(self) -> list[str]:
        """§9 answer 21 read from the runs' own times: after a pass, a counted run may
        start only for a new release, so no counted run may have begun on the commit of
        a passed run after that run began. A counted run on that commit whose start time,
        or the pass's, is not recorded cannot be shown to have come first: refused too
        (the stricter reading)."""
        out: list[str] = []
        counted = sorted(self.counted_smoke_runs, key=_run_key)
        for p in sorted(self.passed_runs, key=_run_key):
            if p.commit is None:
                continue
            for q in counted:
                if q.run_id == p.run_id or q.commit != p.commit:
                    continue
                if p.started_at is None or q.started_at is None:
                    out.append(
                        f"FP8 smoke runs {p.run_id} (passed) and {q.run_id} ran on the same"
                        f" commit {p.commit[:12]} and one of them has no recorded start time,"
                        " so which came first is not known (§9 answer 21); go to the owner"
                    )
                elif q.started_at > p.started_at:
                    out.append(
                        f"FP8 smoke run {q.run_id} began at {q.started_at.isoformat()} on"
                        f" commit {p.commit[:12]}, after run {p.run_id} passed on it (began"
                        f" {p.started_at.isoformat()}): after a pass a counted run may start"
                        " only for a new 70B release (§9 answer 21); go to the owner"
                    )
        return out

    def start_of(self, run: SmokeRun) -> SmokeStart | None:
        """The start `run` answered: the latest allowed start at or before the time the
        bench recorded for the run's start. None for a run with no recorded start time,
        or one that began before any allowed start. The two times come from two machines
        (the box and the bench's host), both on AWS's clock service; the run begins after
        the operator has read the check's answer."""
        at = run.started_at
        if at is None:
            return None
        before = [s for s in self.fp8_smoke_starts if s.at <= at]
        return max(before, key=lambda s: (s.at, s.release or "")) if before else None

    def start_problems(self) -> list[str]:
        """Each FP8 smoke run matched to the start the check allowed for it (§3 step 3, §9
        answer 21), from the whole list of starts and runs, so the result is the same
        whatever order the records were given in and whichever command (the check, the
        70B's C0; M4's `verdict` too, until it was deleted on 2026-12-21) saw them first
        (the review of d884ea4). Empty: no problem.

        - Every allowed start must be answered by a run the bench recorded (`run-record
          .json` or `refused-before-engine.json`) that began at or after it and before the
          next allowed start. Until then the next check and the 70B's C0 are
          refused (a run given by id and cost alone has no recorded start time, so it
          answers nothing).
        - Every counted run must have answered an allowed start (`start_of`): one with no
          recorded start time, or that began before any allowed start, cannot be shown to
          have started after the check.
        - Its recorded commit must be the release that start was allowed for (the box's
          release then). Otherwise (the smoke ran from a checkout at another commit, or a
          tree with changes) a pass on another commit would look like a pass on an older
          release, and the after-a-pass rule would allow a second counted run on one
          release (the review of 9d6cca0).
        - At most one run per allowed start, counted or not: a second run the bench
          recorded that began after the same start (and before the next) was started
          without its own check. One run of any kind, not only one counted run, is the
          operator's reading (the stricter one): a run after a refused or no-pod run also
          needs a new check.
        Each problem stays until the owner decides; nothing here is dropped once seen."""
        out: list[str] = []
        recorded = [r for r in self.fp8_smoke_runs if r.started_at is not None]
        starts = sorted(set(self.fp8_smoke_starts), key=lambda s: (s.at, s.release or ""))
        for start in starts:
            if not any(self.start_of(r) == start for r in recorded):
                out.append(
                    f"the check before an FP8 smoke run allowed a start at"
                    f" {start.at.isoformat()} on release {str(start.release)[:12]}, and no run"
                    " record that began after it"
                    " (and before the next allowed start) was given: give that run's"
                    " run-record.json (--fp8-smoke-record) or refused-before-engine.json"
                    " (--fp8-smoke-refused); if the bench wrote no record, go to the owner"
                    " (§9 answer 21: the driver keeps its own list of smoke runs)"
                )
        on_start: dict[SmokeStart, list[str]] = {}
        for r in sorted(recorded, key=_run_key):
            s = self.start_of(r)
            if s is not None:
                on_start.setdefault(s, []).append(r.run_id)
        for r in sorted(self.counted_smoke_runs, key=_run_key):
            s = self.start_of(r)
            if r.started_at is None:
                out.append(
                    f"FP8 smoke run {r.run_id} has no recorded start time (given by id and"
                    " cost alone, or a record written before the bench kept times), so it"
                    " cannot be shown to have answered a start the check allowed (§9 answer"
                    " 21); give its run-record.json, or go to the owner"
                )
                continue
            if s is None:
                out.append(
                    f"FP8 smoke run {r.run_id} began at {r.started_at.isoformat()}, before any"
                    " start the check before an FP8 smoke run allowed: every counted run"
                    " needs its own check (§9 answer 21); go to the owner"
                )
                continue
            if r.commit != s.release:
                out.append(
                    f"FP8 smoke run {r.run_id} ran on "
                    + (
                        f"commit {r.commit[:12]}"
                        if r.commit
                        else "no recorded clean commit (the bench recorded none, or a tree"
                        " with changes)"
                    )
                    + f", not on the box's release {str(s.release)[:12]} that the check"
                    f" before it allowed at {s.at.isoformat()}: the smoke must run from a"
                    " clean checkout of the box's release commit (§3 step 3, §9 answer 21);"
                    " go to the owner"
                )
        for start in starts:
            ids = on_start.get(start, [])
            if len(ids) > 1:
                out.append(
                    f"FP8 smoke runs {', '.join(ids)} all began after the one start the check"
                    f" allowed at {start.at.isoformat()} on release {str(start.release)[:12]}"
                    " (and before the next): each run, counted or not, needs its own check"
                    " (§9 answer 21); go to the owner"
                )
        return out

    def with_start(self, start: SmokeStart) -> M4Start:
        """A copy with one more allowed start."""
        return replace(self, fp8_smoke_starts=[*self.fp8_smoke_starts, start])

    def _merged(self, given: Sequence[SmokeRun]) -> tuple[list[SmokeRun], list[str]]:
        """The kept runs with `given` added, and the given runs refused. A given run whose
        id is already kept changes nothing if it is the same entry; a bench record replaces
        a typed entry (`--fp8-smoke`) only at a cost at least as high; anything else is
        refused and the kept run stays: a typed entry never replaces a run that came from
        a bench record, and a lower cost never replaces a kept one (the review of d884ea4:
        a typed `--fp8-smoke <id> --fp8-smoke-usd 0` had replaced a recorded run's cost)."""
        runs = list(self.fp8_smoke_runs)
        refused: list[str] = []
        for g in given:
            i = next((n for n, r in enumerate(runs) if r.run_id == g.run_id), None)
            if i is None:
                runs.append(g)
                continue
            kept = runs[i]
            if kept == g:
                continue
            if not kept.recorded and g.recorded and g.usd >= kept.usd:
                runs[i] = g
                continue
            if kept.recorded and not g.recorded:
                why = "a typed --fp8-smoke entry never replaces a run from the bench's record"
            elif kept.recorded:
                why = "it differs from the bench record kept for that run"
            elif g.recorded:
                why = "a lower cost never replaces a kept one"
            else:
                why = "a typed entry never replaces a kept one"
            was = "from the bench's record" if kept.recorded else "typed"
            now = "from a bench record" if g.recorded else "typed"
            refused.append(
                f"FP8 smoke run {g.run_id} is already kept in {START_FILE} at ${kept.usd}"
                f" ({was}); given again at ${g.usd} ({now}): refused, {why}; the kept run"
                " stays (go to the owner)"
            )
        return runs, refused

    def run_conflicts(self, given: Sequence[SmokeRun]) -> list[str]:
        """Why some of `given` cannot be added (`with_runs` leaves them out)."""
        return self._merged(given)[1]

    def with_runs(self, given: Sequence[SmokeRun]) -> M4Start:
        """A copy with `given` added, by `_merged`'s rule: a run whose id is already kept
        is replaced only by a bench record replacing a typed entry at no lower cost."""
        return replace(self, fp8_smoke_runs=self._merged(given)[0])

    @classmethod
    def load(cls, path: Path) -> M4Start:
        """The new work's start file (`START_FILE`); an absent file is a work not started.
        A file that is not of `START_FORMAT` (M4's `m4-start.json` copied over it, say) is
        refused (ValueError): the new work never counts from M4's start or baseline."""
        if not path.is_file():
            return cls()
        doc = json.loads(path.read_text())
        if not isinstance(doc, dict) or doc.get("format") != START_FORMAT:
            raise ValueError(
                f"{path.name} is not the new work's start file (format {START_FORMAT}): the"
                f" new work never counts from M4's start ({M4_START_FILE})"
            )
        smoke = doc.get("fp8_smoke") or []
        if isinstance(smoke, dict):  # the first layout: one run
            smoke = [smoke]
        started = doc.get("started_at")
        base = doc.get("balance_baseline") or {}
        starts = [s for s in doc.get("fp8_smoke_starts") or () if isinstance(s, dict)]
        old = doc.get("fp8_smoke_pending")  # round 7's layout: the last start only
        if isinstance(old, dict):
            starts.append(old)
        return cls(
            started_at=dt.datetime.fromisoformat(started) if started else None,
            fp8_smoke_runs=[smoke_run_of(r) for r in smoke if "usd" in r],
            fp8_smoke_passed=bool(doc.get("fp8_smoke_passed")),
            balance_baseline_usd=Decimal(str(base["usd"])) if base.get("usd") else None,
            balance_baseline_at=dt.datetime.fromisoformat(base["at"]) if base.get("at") else None,
            fp8_smoke_starts=[
                SmokeStart(s.get("release"), dt.datetime.fromisoformat(s["at"])) for s in starts
            ],
            deposits=[Deposit.of(d) for d in doc.get("deposits") or ()],
        )

    def save(self, path: Path) -> None:
        doc: dict[str, Any] = {
            "format": START_FORMAT,
            "work": NEW_WORK,
            "started_at": None if self.started_at is None else self.started_at.isoformat(),
            "fp8_smoke": [smoke_run_json(r) for r in self.fp8_smoke_runs],
            "fp8_smoke_passed": self.fp8_smoke_passed,
        }
        if self.balance_baseline_usd is not None and self.balance_baseline_at is not None:
            doc["balance_baseline"] = {
                "usd": str(self.balance_baseline_usd),
                "at": self.balance_baseline_at.isoformat(),
            }
        if self.fp8_smoke_starts:
            doc["fp8_smoke_starts"] = [
                {"release": s.release, "at": s.at.isoformat()} for s in self.fp8_smoke_starts
            ]
        doc["deposits"] = [d.to_json() for d in self.deposits]
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, indent=2) + "\n")
        tmp.replace(path)


# ---------------------------------------------------------------------------- serving timing


@dataclass(frozen=True)
class Timing:
    """The serving file's values the stop rules use; defaults are the M4 files' (§3)."""

    lease_ttl_s: float = 1200
    drain_max_s: float = 600
    reconcile_every_s: float = 15
    bootstrap_timeout_s: float = 1200
    lease_renew_every_s: float = 300
    pod_state_every_s: float = 30

    @property
    def stop_fallback_s(self) -> float:
        """§3: `drain_max_s` + 2 x `reconcile_every_s` (630 s) before the fallback
        terminate."""
        return self.drain_max_s + 2 * self.reconcile_every_s

    @classmethod
    def from_serving(cls, cfg: Any) -> Timing:
        """From a `loom_platform.serving.ServingConfig`."""
        lc, h = cfg.lifecycle, cfg.health
        return cls(
            lease_ttl_s=lc.lease_ttl_s,
            drain_max_s=lc.drain_max_s,
            reconcile_every_s=lc.reconcile_every_s,
            bootstrap_timeout_s=h.bootstrap_timeout_s,
            lease_renew_every_s=lc.lease_renew_every_s,
            pod_state_every_s=h.pod_state_every_s,
        )


# ---------------------------------------------------------------------------- the poolmgr container

# (argv, stdin, timeout) -> (returncode, stdout, stderr)
Runner = Callable[[Sequence[str], str | None, float], tuple[int, str, str]]


def with_data(source: str, data: Any) -> str:
    """`source` with `M4_DATA = <data>` defined after its `from __future__` imports (which
    must stay the first statements), so the data travels on stdin, not in argv."""
    line = f"M4_DATA = __import__('json').loads({json.dumps(json.dumps(data))})\n"
    lines = source.splitlines(keepends=True)
    at = 0
    for i, text in enumerate(lines):
        if text.startswith("from __future__ import"):
            at = i + 1
    return "".join([*lines[:at], line, *lines[at:]])


# An AWS ARN's partition, service, region and account id (`arn:aws:iam::<12 digits>:`),
# then any 12-digit run left (the lease bucket is `loom-platform-leases-<account id>`,
# infra/aws/platform/s3.tf): `redact` keeps the rest.
_ARN = re.compile(r"arn:aws[\w-]*:[^:\s]*:[^:\s]*:\d{12}:(\S+)")
_ACCOUNT_ID = re.compile(r"(?<!\d)\d{12}(?!\d)")


def redact(text: str) -> str:
    """`text` without the AWS account id (§4 C0, §7 "Secrets"): an ARN becomes its
    resource part (`user/loom-poolmgr-lease-writer`) and any other 12-digit run
    `<account>`. A failed S3 or STS call's message names the caller's ARN and the lease
    bucket; `PoolmgrExec` passes every failed script's stderr through this, and the
    driver every item note and stop detail it prints or records."""
    return _ACCOUNT_ID.sub("<account>", _ARN.sub(lambda m: m.group(1), text))


def run_process(argv: Sequence[str], stdin: str | None, timeout: float) -> tuple[int, str, str]:
    r = subprocess.run(list(argv), input=stdin, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


class PoolmgrExec:
    """Commands in the poolmgr container (§7 "Secrets").

    - `cli(*args)`: `loom-poolmgr <args>` (warm, stop, reset, rekey, status, ...).
    - `script(source, *args, data=...)`: `python -` with `source` on stdin (the `pod_tool`
      pattern). `data` (any JSON value) reaches the script as the global `M4_DATA`, inside
      the program text on stdin, never in argv. Use it for anything that is not a plain
      identifier (prompts, canaries, CSRs may go either way; secrets never come from the
      driver at all: the script reads them inside the container).
    - `module(name, *args, data=...)`: `script` of `loom_devstack/<name>.py`.
    - `stop()`, `start()`: `docker stop|start` of the container (C15).

    Every argv is checked against `forbidden` (the tenant's API key and any other value
    the driver holds that must stay secret); a hit refuses the call. A script must print
    no secret and never the pool hash (it holds the pod token): print counts, ids, times.
    """

    def __init__(
        self,
        project: str,
        *,
        runner: Runner = run_process,
        service: str = "poolmgr",
        container_id: str | None = None,
    ) -> None:
        self.project = project
        self.service = service
        self.runner = runner
        self._cid = container_id
        self.forbidden: set[str] = set()

    def _run(self, argv: Sequence[str], stdin: str | None = None, timeout: float = 600) -> str:
        for a in argv:
            if any(s and s in a for s in self.forbidden):
                raise AcceptanceError(f"refused: a secret in the argv of docker {argv[0]}")
        code, out, err = self.runner(["docker", *argv], stdin, timeout)
        if code != 0:
            # A script's traceback can name the bucket or an ARN: never the account id.
            # Redact before cutting: a cut inside the ARN leaves digits no pattern matches.
            raise AcceptanceError(f"docker {' '.join(argv[:3])}: exit {code}: {redact(err)[-500:]}")
        return out

    def container(self) -> str:
        if self._cid is None:
            out = self._run(
                [
                    "ps",
                    "-aq",
                    "--filter",
                    f"label=com.docker.compose.project={self.project}",
                    "--filter",
                    f"label=com.docker.compose.service={self.service}",
                ]
            ).split()
            if len(out) != 1:
                raise AcceptanceError(f"compose service {self.service} of {self.project}: {out}")
            self._cid = out[0]
        return self._cid

    def forget(self) -> None:
        """Look the container up again on the next call: `loom-deploy apply` recreates the
        manager's container (C19's runbook steps), so a cached id goes stale."""
        self._cid = None

    def _exec(
        self, build: Callable[[str], list[str]], stdin: str | None = None, timeout: float = 600
    ) -> str:
        """`docker exec` in the container; when the cached id names a container that is
        gone (recreated since), look it up once more and retry."""
        cached = self._cid is not None
        try:
            return self._run(build(self.container()), stdin=stdin, timeout=timeout)
        except AcceptanceError as e:
            if not cached or "No such container" not in str(e):
                raise
        self.forget()
        return self._run(build(self.container()), stdin=stdin, timeout=timeout)

    def cli(self, *args: str, timeout: float = 120) -> str:
        return self._exec(lambda cid: ["exec", cid, "loom-poolmgr", *args], timeout=timeout)

    def script(self, source: str, *args: str, data: Any = None, timeout: float = 600) -> str:
        program = with_data(source, data)
        return self._exec(
            lambda cid: ["exec", "-i", cid, "python", "-", *args], stdin=program, timeout=timeout
        )

    def module(self, name: str, *args: str, data: Any = None, timeout: float = 600) -> str:
        source = (Path(__file__).parent / f"{name}.py").read_text()
        return self.script(source, *args, data=data, timeout=timeout)

    def cat(self, path: str) -> str:
        """A file in the container that holds no secret (the serving file, a log size is
        not this: logs go through a counting script)."""
        return self._exec(lambda cid: ["exec", cid, "cat", path], timeout=60)

    def printenv_set(self, *names: str) -> dict[str, bool]:
        """Which of these environment variables are set (non-empty) in the container;
        their values never leave it."""
        out = self.module("m4_pod_ops", "env-set", data=list(names))
        got: dict[str, bool] = json.loads(out)
        return got

    def stop(self) -> None:
        self._run(["stop", self.container()], timeout=120)

    def start(self) -> None:
        """`docker start` (a no-op on a running container); a cached id of a container
        that is gone is looked up once more, as `_exec` does."""
        cached = self._cid is not None
        try:
            self._run(["start", self.container()], timeout=120)
            return
        except AcceptanceError as e:
            if not cached or "No such container" not in str(e):
                raise
        self.forget()
        self._run(["start", self.container()], timeout=120)


# ---------------------------------------------------------------------------- the box


class Platform(Protocol):
    """The box state the stop rules read and write; `ComposePlatform` in a session, a
    fake in tests."""

    def pod_rows(self, model: str | None = None) -> list[PodRow]:
        """`serving_pods` rows (one model's, or all), oldest first."""
        ...

    def pool(self, model: str) -> dict[str, Any]:
        """`loom:pool:<model>` as `acceptance.pool_of` reads it (`{}` when absent)."""
        ...

    def delete_wake(self, model: str) -> None:
        """Delete `loom:pool:<model>:wake` (`loom_platform/pool.py:35`)."""
        ...

    def orgs_with_live_keys(self) -> list[tuple[str, str]]:
        """(org id, org name) of every org holding an unrevoked API key."""
        ...

    def reconnect(self) -> None:
        """A fresh database connection after a read failed (a signal that interrupted a
        query, a Postgres restart): the stop path must still read `serving_pods`."""
        ...


class ComposePlatform:
    def __init__(self, db: Any, redis_client: Any, database_url: str | None = None) -> None:
        self.db = db  # acceptance.Db
        self.redis = redis_client
        self.database_url = database_url

    def reconnect(self) -> None:
        """Replace the shared `Db`'s connection (the items and `box_finish` use the same
        object, so they get the fresh one too)."""
        import psycopg

        if not self.database_url:
            return
        old = self.db.conn
        self.db.conn = psycopg.connect(self.database_url, autocommit=True)
        with contextlib.suppress(Exception):
            old.close()

    def pod_rows(self, model: str | None = None) -> list[PodRow]:
        sql = f"SELECT {POD_COLUMNS} FROM serving_pods"
        rows = (
            self.db.rows(sql + " WHERE model_id = %s ORDER BY created_at", model)
            if model is not None
            else self.db.rows(sql + " ORDER BY created_at")
        )
        return [pod_row(r) for r in rows]

    def pool(self, model: str) -> dict[str, Any]:
        from loom_devstack.acceptance import pool_of

        return pool_of(self.redis, model)

    def delete_wake(self, model: str) -> None:
        self.redis.delete(f"loom:pool:{model}:wake")

    def orgs_with_live_keys(self) -> list[tuple[str, str]]:
        rows = self.db.rows(
            "SELECT DISTINCT o.id::text, o.name FROM orgs o JOIN api_keys k ON k.org_id = o.id"
            " WHERE k.revoked_at IS NULL ORDER BY 1"
        )
        return [(str(a), str(b)) for a, b in rows]


# ---------------------------------------------------------------------------- the trickle


class Trickle:
    """§3: between steps, one short canaried request a minute, so a pause never reaches
    `idle_stop_s`. Paused in counter windows (C4, C5a, C5b: `with ctx.trickle.paused()`);
    `stop()` ends it for good (C6 on the 70B, C15, every exit path).

    `tick()` sends when a minute has passed since the last request and it is neither
    paused nor stopped; the thread `start()` starts calls it every second. Tests call
    `tick()` with a fake clock.

    A request in flight holds `_send_lock` (taken before the paused/stopped check, so a
    window cannot open between the check and the send): `paused()` takes and releases it
    after raising the pause count, so a counter window opens only once no trickle request
    is in flight, and none starts inside it.
    """

    def __init__(
        self, send: Callable[[], None], clock: Clock, every_s: float = TRICKLE_EVERY_S
    ) -> None:
        self._send = send
        self.clock = clock
        self.every_s = every_s
        self._lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._paused = 0
        self._stopped = threading.Event()
        self._last = -math.inf
        self._thread: threading.Thread | None = None
        self.sent = 0
        self.attempts = 0  # requests started, failed ones included
        self.errors: list[str] = []

    @property
    def stopped(self) -> bool:
        return self._stopped.is_set()

    @property
    def is_paused(self) -> bool:
        with self._lock:
            return self._paused > 0

    @property
    def in_flight(self) -> bool:
        """A tick holds the send lock (a request may be on its way)."""
        return self._send_lock.locked()

    @contextlib.contextmanager
    def paused(self) -> Iterator[None]:
        with self._lock:
            self._paused += 1
        try:
            # Wait for a request already in flight: its tokens would land in the window.
            with self._send_lock:
                pass
            yield
        finally:
            with self._lock:
                self._paused -= 1
                # The minute restarts after a window: a request right at its end would
                # land in the next counter read.
                self._last = self.clock.monotonic()

    def tick(self) -> bool:
        """Send one request if one is due; True when it sent."""
        with self._send_lock:
            with self._lock:
                if self._stopped.is_set() or self._paused:
                    return False
                now = self.clock.monotonic()
                if now - self._last < self.every_s:
                    return False
                self._last = now
                self.attempts += 1
            try:
                self._send()
                self.sent += 1
            except Exception as e:  # a trickle failure is recorded, never fatal
                self.errors.append(f"{type(e).__name__}: {e}"[:300])
        return True

    def start(self) -> None:
        def loop() -> None:
            while not self._stopped.wait(1.0):
                self.tick()

        self._thread = threading.Thread(target=loop, name="m4-trickle", daemon=True)
        self._thread.start()

    def stop(self, *, wait: bool = True) -> None:
        """End the trickle for good. `wait=False` only sets the flag (no request starts
        after it); `join()` then waits for one in flight."""
        self._stopped.set()
        if wait:
            self.join()

    def join(self, timeout: float = 30) -> bool:
        """Wait for the thread to end; True when it has (or never started)."""
        t = self._thread
        if t is None or t is threading.current_thread():
            return True
        t.join(timeout=timeout)
        return not t.is_alive()


# ---------------------------------------------------------------------------- the report


class M4Report(Report):
    """M1's `Report` plus M4's session record (§4 "Every item writes its numbers to the
    JSON report"). Never holds a secret: items put counts, ids, times and sizes in
    `numbers`, never log text, keys, tokens or the pool hash."""

    def __init__(self, phase: str, model: str) -> None:
        super().__init__()
        self.phase = phase
        self.model = model
        self.release: str | None = None
        self.steps: list[dict[str, Any]] = []
        self.budget: list[dict[str, Any]] = []
        self.manual: list[dict[str, Any]] = []
        self.stop: dict[str, Any] | None = None
        self.stopping: dict[str, Any] | None = None
        self.session: dict[str, Any] = {}

    def _ok(self, i: ItemResult) -> bool:
        return i.status == "PASS" or (i.status == "N/A" and planned_na(self.phase, i.item))

    @property
    def not_run(self) -> list[str]:
        """Items recorded NOT RUN, or N/A that the plan does not skip."""
        return [
            i.item
            for i in self.items
            if i.status == "NOT RUN" or (i.status == "N/A" and not planned_na(self.phase, i.item))
        ]

    @property
    def pending(self) -> list[str]:
        """Items whose verdict waits for a later step (`PENDING`: C18's console look)."""
        return [i.item for i in self.items if i.status == PENDING]

    @property
    def inconclusive(self) -> list[str]:
        """Items recorded INCONCLUSIVE (C10's noise rule): never a pass, never a FAIL."""
        return [i.item for i in self.items if i.status == INCONCLUSIVE]

    @property
    def missing(self) -> list[str]:
        """Items of the phase the report does not hold at all (an `--only` run, a stop)."""
        got = {i.item for i in self.items}
        return sorted(expected_items(self.phase) - got)

    @property
    def complete(self) -> bool:
        return not self.missing and not self.not_run and not self.pending

    @property
    def not_run_stop(self) -> bool:
        """Stopped by D right after the wake (`not_run_stop`): NOT RUN, whatever an item
        recorded (reading 1)."""
        return not_run_stop({"stop": self.stop, "session": self.session})

    @property
    def d_stop_problems(self) -> list[str]:
        """A D stop whose own cleanup failed (empty unless `not_run_stop`): its C18 not
        PASS or PENDING (a FAIL, a NOT RUN, or no C18 at all: a driver killed before it),
        a stop of another reason (a signal during the save before the stop: its C18 is NOT
        RUN and `teardown-money` is owed), pods still live after the stop, or the pod rows
        unreadable at the stop's end. Such a stop exits 1 ("stop and look", not a
        restart); it is still not an item FAIL."""
        if not self.not_run_stop:
            return []
        out: list[str] = []
        c18 = [i for i in self.items if i.item == "c18"]
        for i in c18:
            if i.status not in ("PASS", PENDING):
                out.append(f"C18 {i.status}: {i.notes[0] if i.notes else '(no note)'}")
        if not c18:
            out.append("C18 not recorded: M4's money was not checked after the stop")
        stop = self.stop
        if isinstance(stop, dict) and stop.get("reason") not in NOT_RUN_STOPS:
            out.append(
                f"the run ended as a {stop.get('reason')} stop, not D's own:"
                f" {str(stop.get('detail') or '')[:200]}"
            )
        stopping = self.stopping
        if isinstance(stopping, dict) and "still_live" in stopping:
            live = stopping["still_live"]
            if live is None:
                out.append("the pod rows could not be read at the end of the stop")
            elif isinstance(live, list) and live:
                out.append(f"pods still live after the stop: {live}")
        return out

    @property
    def failed(self) -> bool:
        """An item FAILed or a stop rule fired. Never for a D stop (`not_run_stop`): the
        session never started measuring, so it is NOT RUN, not a FAIL, whatever an item
        recorded, and its cleanup problems are not an item FAIL either (reading 1)."""
        if self.not_run_stop:
            return False
        return self.stop is not None or any(i.status == "FAIL" for i in self.items)

    @property
    def passed(self) -> bool:
        """Every item of the phase PASS (or N/A where the plan skips it, `PLANNED_NA`), no
        other status anywhere, and no stop. NOT RUN, a missing item and an `--only` run
        never pass (§3, §9 Q11), and neither does a D stop (`not_run_stop`)."""
        return (
            bool(self.items)
            and self.stop is None
            and not self.not_run_stop
            and self.complete
            and all(self._ok(i) for i in self.items)
        )

    @property
    def exit_code(self) -> int:
        """0 passed; 1 an item failed or a stop rule fired; 6 (`EXIT_INCONCLUSIVE`) C10
        INCONCLUSIVE and nothing failed and no stop fired, decided before 4; 4 incomplete
        (an item NOT RUN, PENDING, an unplanned N/A or missing, and nothing failed). A D
        stop (`not_run_stop`) exits 4 when its cleanup held, 1 when it failed
        (`d_stop_problems`: stop and look, not a restart), whatever an item recorded."""
        if self.passed:
            return 0
        if self.not_run_stop:
            return 1 if self.d_stop_problems else 4
        if self.failed or not all(
            self._ok(i) or i.status in ("NOT RUN", "N/A", PENDING, INCONCLUSIVE) for i in self.items
        ):
            return 1
        if self.inconclusive:
            return EXIT_INCONCLUSIVE
        return 4

    def to_json(self) -> dict[str, Any]:
        doc = super().to_json()
        doc.update(
            driver="loom-m4-acceptance",
            work=NEW_WORK,
            track=track_of(self.phase),
            phase=self.phase,
            model=self.model,
            release=self.release,
            cap_usd=track_cap_text(self.phase),
            cap_reason=TRACK_CAP_REASON.get(track_of(self.phase), TRACK_NOT_SET),
            steps=self.steps,
            budget=self.budget,
            manual=self.manual,
            stop=self.stop,
            stopping=self.stopping,
            session=self.session,
            passed=self.passed,
            complete=self.complete,
            not_run=self.not_run,
            pending=self.pending,
            inconclusive=self.inconclusive,
            missing=self.missing,
            not_run_stop=self.not_run_stop,
            d_stop_problems=self.d_stop_problems,
        )
        return doc

    @classmethod
    def judged(cls, doc: dict[str, Any]) -> M4Report:
        """A written report's phase, items, stop, stopping and session read back, for its
        verdict (`passed`, `complete`, `not_run`, `pending`, `inconclusive`, `missing`,
        `not_run_stop`, `d_stop_problems`, `exit_code`): `c18-look` rewrites a report and
        recomputes these from its items, never from the stored values."""
        r = cls(str(doc.get("phase")), str(doc.get("model")))
        r.items = [
            ItemResult(
                item=str(i.get("item")),
                title=str(i.get("title") or ""),
                status=str(i.get("status")),
                notes=[str(n) for n in i.get("notes") or [] if isinstance(n, str)],
            )
            for i in doc.get("items") or []
            if isinstance(i, dict)
        ]
        r.stop = doc.get("stop")
        stopping = doc.get("stopping")
        r.stopping = stopping if isinstance(stopping, dict) else None
        session = doc.get("session")
        r.session = session if isinstance(session, dict) else {}
        return r


# ---------------------------------------------------------------------------- the context


@dataclass
class Tenant:
    """The test tenant (as M2's `_tenant`, §5): `key` is secret and never printed."""

    org_id: str
    key: str


@dataclass
class Lead:
    """Given to a companion (an item overlapped with C10, §3): `done` is set when the lead
    item ends; a standalone companion (its lead not selected) gets `standalone=True` and
    a `done` that is never set, and returns once it has what it needs."""

    item: str
    done: threading.Event = field(default_factory=threading.Event)
    standalone: bool = False


# How long the driver waits for each companion once its lead has ended
# (`m4_acceptance.run_with_companions`): `manual_timeout_s` plus this. A companion still
# running then is recorded FAIL "did not return", so a companion's work after `done`
# (C9's pod-log copy) must fit in it.
COMPANION_JOIN_EXTRA_S = 120.0


def companion_join_s(manual_timeout_s: float) -> float:
    return manual_timeout_s + COMPANION_JOIN_EXTRA_S


@dataclass
class SessionCtx:
    """Everything an item needs. Built by `m4_acceptance`; tests build it with fakes.

    Read-only for items unless noted: phase, model, args, clock, timing, stack, db, redis,
    platform, poolmgr, serving, rehearsal, other_ip, c3_csr, acceptance_dir,
    manual_timeout_s, c5b_enabled. Items write: `shared` (documented keys, below), their
    own `ItemResult`, `report.canaries` (through `canary()`).

    `shared` keys (writer -> readers):
      "wake": {"status", "code", "retry_after_s", "at"} (driver -> C1, C7)
      "c1_calls": list of acceptance.Call (C1 -> C4)
      "c1_stream_usage": per streamed call, chunk counts with and without usage (C1 -> C4)
      "c10_substrings": list[str], 20 distinctive 40-character substrings (C10 -> C12)
      "c10_windows": list of (start, end) aware UTC datetimes of C10's measured windows,
                     both paths' and the shared windows' (C10 -> C8, C9); never the bare
                     arm's
      "c10_bare_windows": list of (start, end) ISO times of the bare arm's measured
                          windows, the pod's clock (C10's record only)
      "c10_rtt": per gateway window, the gateway's RTT histogram deltas by replica
                 (C10 -> C8)
      "c10_direct_rtt": per direct window, {"start", "end", "ms": per-request min_rtt,
                        "per_connection": per-connection min_rtt}, raw (C10 -> C8)
                        (neither RTT list holds a shared window)
      "c10_gateway_load_end": when the last gateway load request ended, unix s (C10 only)
      "pod_engine_log_bytes": {"pod_id", "bytes"} of engine.log (C13 -> C12)
      "c1_window", "c10_window": (start, end) of the item (driver, from `windows`)
      "c6_replacement": PodRow of the replacement (C6 -> C15, 8B)
      "c5b": {"cut_fired": bool, "bytes_at_cut": int, ...} (C5b -> the report's gate)
    """

    phase: str
    model: str
    args: Any
    report: M4Report
    clock: Clock
    platform: Platform
    poolmgr: PoolmgrExec
    acceptance_dir: Path = ACCEPTANCE_DIR
    timing: Timing = field(default_factory=Timing)
    serving: Any = None  # loom_platform.serving.ServingConfig, read from the poolmgr container
    stack: Any = None  # acceptance.Stack: the public URLs (gateway = https://api.<domain>/v1)
    db: Any = None  # acceptance.Db
    redis: Any = None  # redis.Redis
    http: Any = None  # httpx.Client on the public gateway URL with the tenant's key
    tenant: Tenant | None = None
    trickle: Trickle | None = None
    rehearsal: bool = False
    other_ip: str | None = None
    c3_csr: str | None = None  # base64 DER/PEM CSR from the laptop (public)
    c5b_enabled: bool = False
    c5b_gate: dict[str, Any] = field(default_factory=dict)
    manual_timeout_s: float = MANUAL_TIMEOUT_S
    start: M4Start = field(default_factory=M4Start)
    results: dict[str, ItemResult] = field(default_factory=dict)
    shared: dict[str, Any] = field(default_factory=dict)
    windows: dict[str, tuple[dt.datetime, dt.datetime]] = field(default_factory=dict)
    first_create_at: dt.datetime | None = None
    stop_event: threading.Event = field(default_factory=threading.Event)
    stop_signal: str | None = None
    stopping: bool = False
    woke: bool = False  # the session began its steps: its exit path stops the model
    # The time box from the first create, when not the phase's `TIME_BOX_S` (None, every
    # session): only `loom-m4-acceptance probe` sets it (its own `--time-box-min`).
    time_box_s: float | None = None

    # -- the stop rules every loop goes through

    def checkpoint(self) -> None:
        """Raise when the session must end: a signal arrived (`StopRequested`), or the
        time box from the first create has passed (`SessionStop('time_box')`). Items call
        it (or `sleep`) in every loop."""
        if self.stopping:
            return
        if self.stop_event.is_set():
            raise StopRequested(self.stop_signal or "stop")
        if self.first_create_at is not None:
            elapsed = (self.clock.now() - self.first_create_at).total_seconds()
            box = TIME_BOX_S[self.phase] if self.time_box_s is None else self.time_box_s
            if elapsed > box:
                raise SessionStop(
                    "time_box", f"{elapsed:.0f} s since the first create > {box:.0f} s"
                )

    def sleep(self, seconds: float) -> None:
        self.checkpoint()
        self.clock.sleep(seconds)
        self.checkpoint()

    def canary(self) -> str:
        """A fresh prompt marker, registered for C12's scans."""
        c = f"m4canary{secrets.token_hex(8)}"
        self.report.canaries.add(c)
        return c

    # -- serving_pods and the pool

    def rows(self, model: str | None = None) -> list[PodRow]:
        return self.platform.pod_rows(model)

    def live_rows(self, model: str | None = None) -> list[PodRow]:
        return [r for r in self.platform.pod_rows(model) if r.live]

    def ready_replica(self, model: str | None = None) -> dict[str, Any] | None:
        """The model's first ready replica in its pool hash (holds the pod token: never
        print or record it whole; use its `id`)."""
        pool = self.platform.pool(model or self.model)
        if pool.get("state") == "ready" and pool.get("replicas"):
            rep: dict[str, Any] = pool["replicas"][0]
            return rep
        return None

    def ready_pod(self) -> PodRow:
        """The `serving_pods` row of the model's ready replica."""
        rep = self.ready_replica()
        if rep is None:
            raise AcceptanceError(f"{self.model} has no ready replica")
        for r in self.rows(self.model):
            if r.pod_id == rep["id"] or r.pod_name == rep["id"]:
                return r
        raise AcceptanceError(f"no serving_pods row for the ready replica {rep['id']}")

    def note_first_create(self, rows: Sequence[PodRow]) -> None:
        if self.first_create_at is None and rows:
            self.first_create_at = min(r.created_at for r in rows)
            self.report.session["first_create_at"] = self.first_create_at.isoformat()

    # -- §3 budget

    def budget_verdict(
        self, label: str, planned_s: float, *, creates: bool = False
    ) -> BudgetVerdict:
        now = self.clock.now()
        rows = self.rows()
        to_date = track_to_date_micros(self.phase, rows, self.start, now)
        left = held_smoke_runs(self.phase, self.start)
        create = usd_micros(PRICE_CEILING_USD_PER_H[self.phase]) if creates else 0
        need = step_need_micros(
            [r for r in rows if r.live],
            planned_s,
            self.timing.lease_ttl_s,
            create_per_hr_micros=create,
        )
        cap = track_cap_micros(self.phase)
        return BudgetVerdict(
            label,
            to_date,
            new_work_to_date_micros(rows, self.start, now),
            need,
            open_cap_micros(to_date, smoke_runs_left=left, cap_micros=cap or 0),
            left,
            cap,
        )

    def require_budget(self, label: str, planned_s: float, *, creates: bool = False) -> None:
        """§3 "Before each step" (and before an item's re-run, e.g. C10's): raise
        `SessionStop('budget')` when the live pods for the step's planned length plus
        `lease_ttl_s` would not fit in the track's open cap (`TRACK_CAP_USD` less the track's
        own to-date; a track with no cap fits nothing). Every live pod counts in the need,
        whatever its model."""
        v = self.budget_verdict(label, planned_s, creates=creates)
        self.report.budget.append(v.to_json())
        if v.cap_micros is None:
            raise SessionStop("budget", f"{label}: {TRACK_NOT_SET}")
        if not v.ok:
            raise SessionStop(
                "budget",
                f"{label}: the {track_of(self.phase)} track's to-date"
                f" ${usd(v.to_date_micros)} + need"
                f" ${usd(v.need_micros)} > the {track_of(self.phase)} track's cap"
                f" ${usd(v.cap_micros)}"
                + (
                    f" less ${FP8_SMOKE_CAP_USD} x {v.smoke_runs_left} FP8 smoke run(s) still"
                    " allowed"
                    if v.smoke_runs_left
                    else ""
                ),
            )

    # -- MANUAL steps

    def manual_path(self, name: str) -> Path:
        return self.acceptance_dir / "manual" / f"{self.phase}-{name}.json"

    def manual(self, name: str, prompt: str, *, timeout_s: float | None = None) -> dict[str, Any]:
        """A MANUAL step (§3: at most `--manual-timeout-s`, 300 s in paid sessions): print
        what the operator must do and the file that answers it, then poll every 2 s for
        `<acceptance dir>/manual/<phase>-<name>.json` (a JSON object the operator writes
        on the box). Returns it; raises `NotRun` on timeout (the item is recorded as not
        run and the session goes on)."""
        timeout = self.manual_timeout_s if timeout_s is None else timeout_s
        path = self.manual_path(name)
        with contextlib.suppress(FileNotFoundError):
            path.unlink()  # a stale answer from an earlier run never counts
        entry: dict[str, Any] = {"name": name, "prompt": prompt, "answered": False}
        self.report.manual.append(entry)
        say(f"   MANUAL {name}: {prompt}")
        say(f"   answer by writing a JSON object to {path} (waiting up to {timeout:.0f} s)")
        t0 = self.clock.monotonic()
        while True:
            if path.is_file():
                try:
                    doc = json.loads(path.read_text())
                except json.JSONDecodeError:
                    doc = None  # half written: read it again
                if isinstance(doc, dict):
                    entry.update(answered=True, after_s=round(self.clock.monotonic() - t0, 1))
                    path.unlink()
                    return doc
            if self.clock.monotonic() - t0 >= timeout:
                raise NotRun(f"MANUAL {name}: no answer within {timeout:.0f} s")
            self.sleep(2)

    # -- waiting for a pod (§3)

    def abandon_warm(self, model: str | None = None) -> None:
        """Stop warming: delete the wake key and `loom-poolmgr stop` (§3)."""
        m = model or self.model
        self.platform.delete_wake(m)
        self.poolmgr.cli("stop", m)

    def pod_ids(self, model: str | None = None) -> set[str]:
        """The ids of the model's `serving_pods` rows now: a caller takes this before the
        request that wakes the model and passes it to `wait_ready(before=...)`."""
        return {r.id for r in self.rows(model or self.model)}

    def wait_ready(
        self, *, not_pod: str | None = None, warm: bool = True, before: set[str] | None = None
    ) -> float:
        """Wait until the model's pool is ready (with a replica other than `not_pod`),
        keeping a wake alive (`loom-poolmgr warm` every 15 s, as `ensure_ready`), and
        apply §3's rules while waiting, polling `serving_pods` every second, to the rows
        created for this wait (every row whose id is not in `before`):

        - a `failed` row, or a `terminated` one not for `no_capacity`: stop warming,
          delete the wake key, `loom-poolmgr stop`, raise `SessionStop('bootstrap_failed')`;
          a hold (crash_loop, spend_cap, price_too_high, not_configured) likewise
          (`'hold'`);
        - a live row not yet ready `bootstrap_timeout_s` after its create: the same,
          `'bootstrap_timeout'`;
        - no live row (RunPod refused the creates: no capacity costs nothing) for 30 min:
          the same, `'no_capacity'`.

        `before` is the caller's `pod_ids()` from before its wake request: the gateway
        publishes the wake before it answers 503 and the manager inserts the `creating`
        row at once, so a snapshot taken here, after the request, can already hold the
        new pod's row. Without it, only rows that are already terminated, and `not_pod`'s,
        count as old (C0 leaves no live row, and C6 waits for its killed row first). The
        time box (§3) starts from the first new row, or else from any live row of the
        model, so it is never left off. Returns the seconds it took."""
        model = self.model
        t0 = self.clock.monotonic()
        if before is None:
            before = {
                r.id
                for r in self.rows(model)
                if not r.live or (not_pod is not None and not_pod in (r.pod_id, r.pod_name))
            }
        last_warm = -math.inf
        no_live_since: float | None = None
        while True:
            self.checkpoint()
            every = self.rows(model)
            rows = [r for r in every if r.id not in before]
            self.note_first_create(rows or [r for r in every if r.live])
            rep = self.ready_replica()
            if rep is not None and rep.get("id") != not_pod:
                self.report.session.setdefault("creates", 0)
                self.report.session["creates"] += len(rows)
                return self.clock.monotonic() - t0
            failed = [
                r
                for r in rows
                if r.state == "failed" or (r.state == "terminated" and r.failure != "no_capacity")
            ]
            if failed:
                self.abandon_warm()
                raise SessionStop(
                    "bootstrap_failed",
                    f"{model}: pod {failed[0].pod_id or failed[0].pod_name} {failed[0].state}"
                    f" ({failed[0].failure})",
                )
            pool = self.platform.pool(model)
            if pool.get("state") == "unavailable" and pool.get("reason") in HOLD_REASONS:
                self.abandon_warm()
                raise SessionStop("hold", f"{model}: unavailable ({pool.get('reason')})")
            live = [r for r in rows if r.live]
            booting = [r for r in live if r.state != "ready" and r.ready_at is None]
            now_m = self.clock.monotonic()
            if live:
                no_live_since = None
            else:
                if no_live_since is None:
                    no_live_since = now_m
                if now_m - no_live_since >= NO_CAPACITY_WAIT_S:
                    self.abandon_warm()
                    raise SessionStop(
                        "no_capacity",
                        f"{model}: no pod for {NO_CAPACITY_WAIT_S:.0f} s"
                        f" (pool {pool.get('state')} {pool.get('reason')})",
                    )
            if booting:
                age = (self.clock.now() - min(r.created_at for r in booting)).total_seconds()
                if age > self.timing.bootstrap_timeout_s:
                    self.abandon_warm()
                    raise SessionStop(
                        "bootstrap_timeout",
                        f"{model}: not ready {age:.0f} s after its create"
                        f" (bootstrap_timeout_s {self.timing.bootstrap_timeout_s:.0f})",
                    )
            if warm and now_m - last_warm >= WARM_EVERY_S:
                self.poolmgr.cli("warm", model)
                last_warm = now_m
            self.sleep(POLL_S)

    # -- stopping (every exit path, §3)

    def stop_and_wait(self, reason: str, *, settle_s: float = FALLBACK_SETTLE_S) -> dict[str, Any]:
        """Stop the model (and any other with a live pod), wait for no live pod; after
        `drain_max_s` + 2 x `reconcile_every_s` (630 s) terminate what is left from the
        poolmgr container (`m4_pod_ops`) and report it. Never raises: it is the last thing
        every exit path does.

        Order: the trickle's flag (no request starts after it, and nothing waits for one
        in flight yet); `docker start` of the poolmgr container (C15 may have left it
        stopped, and the stop and the fallback both exec in it; a no-op otherwise); the
        wake key deleted and `loom-poolmgr stop` for every model with a live row; then the
        join of a trickle request that was in flight, and the stop once more if there was
        one (it may have woken the model after the stop).

        A failed `serving_pods` read is "unknown", never "none left": the driver opens a
        fresh connection (`Platform.reconnect`) and keeps polling until the 630 s deadline.
        At the deadline, with rows still live or unreadable, the fallback lists RunPod's
        pods (`m4_pod_ops list-pods`; the serving account holds only M4's pods, C0) and
        terminates each `loom-serve-` pod that is not TERMINATED, and each live row's pod
        id, so a row with no pod id yet (a create in flight) is covered too. Then it
        waits up to `settle_s` for the rows to settle. `still_live` is None when the rows
        could not be read at the end."""
        self.stopping = True
        out: dict[str, Any] = {"reason": reason, "fallback_terminated": [], "errors": []}

        def err(what: str, e: BaseException) -> None:
            msg = f"{what}: {type(e).__name__}: {e}"[:300]
            if msg not in out["errors"]:
                out["errors"].append(msg)

        t0 = self.clock.monotonic()
        trickle = self.trickle
        in_flight = False
        if trickle is not None:
            in_flight = trickle.in_flight
            trickle.stop(wait=False)
        try:
            self.poolmgr.start()
        except Exception as e:
            err("start poolmgr", e)

        def live() -> list[PodRow] | None:
            try:
                return self.live_rows()
            except Exception as e:
                err("rows", e)
                try:
                    self.platform.reconnect()
                except Exception as e2:
                    err("reconnect", e2)
                return None

        def stop_models(rows: list[PodRow] | None) -> None:
            for m in sorted({self.model} | {r.model_id for r in rows or []}):
                try:
                    self.abandon_warm(m)
                except Exception as e:
                    err(f"stop {m}", e)

        stop_models(live())
        if trickle is not None:
            ended = trickle.join()
            if in_flight or not ended:
                out["stopped_again"] = "a trickle request was in flight at the stop"
                stop_models(live())

        left = live()
        while (left is None or left) and self.clock.monotonic() - t0 < self.timing.stop_fallback_s:
            self.clock.sleep(POLL_S)
            left = live()
        if left is None or left:
            if self.rehearsal:
                out["errors"].append(
                    "pods still live or unknown; no RunPod fallback on the mock backend"
                )
            else:
                self._fallback_terminate(left, out, err)
                t1 = self.clock.monotonic()
                left = live()
                while (left is None or left) and self.clock.monotonic() - t1 < settle_s:
                    self.clock.sleep(POLL_S)
                    left = live()
        out["stopped_after_s"] = round(self.clock.monotonic() - t0, 1)
        out["still_live"] = None if left is None else [r.pod_id or r.pod_name for r in left]
        if out["fallback_terminated"]:
            say(f"   fallback: terminated {out['fallback_terminated']} from the poolmgr container")
        return out

    def _fallback_terminate(
        self,
        left: list[PodRow] | None,
        out: dict[str, Any],
        err: Callable[[str, BaseException], None],
    ) -> None:
        """§3's fallback: RunPod's view (every `loom-serve-` pod not TERMINATED) and every
        live row's pod id, terminated from the poolmgr container."""
        targets: list[str] = []
        for r in left or []:
            if not r.pod_id:
                out["errors"].append(
                    f"row {r.id} ({r.state}) has no pod id: terminated through RunPod's list"
                )
        try:
            pods = json.loads(self.poolmgr.module("m4_pod_ops", "list-pods"))
            out["runpod_listed"] = [
                {"id": p.get("id"), "name": p.get("name"), "desiredStatus": p.get("desiredStatus")}
                for p in pods
            ]
            for p in pods:
                name = str(p.get("name") or "")
                if p.get("desiredStatus") == "TERMINATED" or not p.get("id"):
                    continue
                if name.startswith(POD_NAME_PREFIX):
                    targets.append(str(p["id"]))
                else:
                    out["errors"].append(
                        f"RunPod lists {p.get('id')} ({name}): not a {POD_NAME_PREFIX} pod,"
                        " left alone"
                    )
        except Exception as e:
            err("list-pods", e)
        for r in left or []:
            if r.pod_id and r.pod_id not in targets:
                targets.append(r.pod_id)
        if left is None:
            out["errors"].append("serving_pods could not be read: RunPod's list decided")
        for pod in targets:
            try:
                self.poolmgr.module("m4_pod_ops", "terminate", pod)
                out["fallback_terminated"].append(pod)
            except Exception as e:
                err(f"terminate {pod}", e)
