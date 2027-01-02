"""M4's C18, "Teardown verified" (docs/phase1-m4-spec.md §4 C18, §9 Q16 and Q17), and
C0's settled balance (§4 C0).

C18 passes on what the driver reads, most of it from RunPod's API (the owner's decision of
2027-01-01; nobody opens a RunPod page for it). It has four halves, and passes only when all
four are clean:

1. **Automated**: no live `serving_pods` row, every terminated row marked, RunPod lists no
   pod and no lease record is left, and in the teardown the box in mode m3.
2. **Volumes**: RunPod lists no network volume and no global volume (`m4_billing_ops
   volumes-read`, in the poolmgr container), read for at most `VOLUMES_RETRY_S`. A volume is
   a FAIL. A list that cannot be read does not stop the item: the other halves still run,
   the lists are read once more after the money half, and only then is C18 NOT RUN. So a
   FAIL of another half is never hidden by it.
3. **MANUAL** (the operator, at the stop, 300 s): the serving reaper's dry run, the P1a and
   P1b alarms.
4. **Money** (the user's D4, D5, D6, 2026-12-09): the driver reads the serving balance and
   RunPod's per-pod bill itself (`m4_billing_ops billing-read`) until they agree: the
   balance's drop over the window equals RunPod's GPU + disk + CPU bill for the window's
   pods within $0.0001 ("settled": two separate RunPod pipelines agreeing; equal repeated
   reads are not settlement). It reads every minute, for at most 2 h after the window's last
   pod RunPod can bill is gone (a mock-backend row never moves that time, `last_gone_at`); a
   read after that never counts, and still unsettled then is a FAIL. On the settled balance:
   over-count (the driver's accrual above the drop) at most max($0.05, 2% of the spend),
   under-count (the drop above the accrual) at most max($0.005, 0.5%).
   A pod RunPod billed in the window that no `serving_pods` row holds fails too. The
   `earlier_session_lag` line items are retired: every session's C0 reads a settled
   balance (C0 refuses otherwise), so no earlier session's charge can land in a window.

A session's C18 is decided there: PASS, FAIL or NOT RUN, never `PENDING`.

The teardown (D9, "Check money before the switch") is two runs and a later read:

- `loom-m4-acceptance teardown-money`, while the box is still in an M4 mode (the poolmgr
  container holds the RunPod key and the lease writer): the stop, RunPod's pods, the
  lease prefix and both volume lists empty, and the money half over all of M4 (from
  `new-work-start.json`'s baseline, the same settled rule, limits and 2 h bound). Its
  report, `m4-teardown-money.json`, is the money step's record.
- `loom-m4-acceptance teardown`, after `loom-deploy apply --serving m3`: mode m3, no live
  row, every terminated row marked, the MANUAL half, and the money step's record: it
  exists, is of this release and this M4 start, passed, saw both volume lists empty, was
  made after the last pod row ended, and no `serving_pods` row was created after it (a later
  row makes it stale). A record that failed fails C18; no record, or one that does not cover
  the teardown, leaves C18 NOT RUN (the check was not made; never a pass). C18 then ends
  `PENDING` (never a pass: the report is incomplete, exit 4).
- `loom-m4-acceptance c18-late`, the work's **late re-read**, at least 25 h after the last
  pod was gone: the driver reads the balance and both volume lists again. The balance
  within $0.0001 of the money step's settled balance and both lists empty: PASS. Another
  balance, or a volume: FAIL, whenever it is read. A clean read before the 25 h, or a
  failed read, decides nothing and is made again. The 25 h run from the last pod RunPod can
  bill, one made after the money step included, so the pod rows must be read too. RunPod's
  per-pod bill is recorded; it decides nothing there.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation
from typing import Any

from loom_devstack.acceptance import AcceptanceError, ItemResult, check
from loom_devstack.m4_items_pod import pod_ops, probe
from loom_devstack.m4_session import (
    PENDING,
    M4Report,
    NotRun,
    Pending,
    PodRow,
    SessionCtx,
    billed_micros,
    redact,
    usd,
)

BILLING = "m4_billing_ops"  # the piped script (loom_devstack/m4_billing_ops.py)
# How long RunPod's list and the lease prefix may take to empty after the stop.
SETTLE_S = 120.0
SETTLE_POLL_S = 10.0
# How long the volume lists may take to be read before the other halves go on. C18 and the
# money step need it: one short API outage must not leave the check unmade. Copied from
# `SETTLE_S`, which waits for the same API at the same moment. It never turns a volume into
# a pass.
VOLUMES_RETRY_S = SETTLE_S
# One `volumes-read` command's time limit. C18 needs it: a command cut short prints nothing,
# so a volume it had already read would be lost. From `RunpodApi`: a call is tried 3 times,
# 30 s each, with two waits of at most 30 s (150 s); two lists are 300 s, and 30 s to start.
VOLUMES_TIMEOUT_S = 330.0
C18_MANUAL_PROMPT = (
    "C18's MANUAL half, with your credentials: invoke the serving reaper with"
    ' {"dry_run": true}; check the P1a and P1b alarms. Answer {"reaper_error": <bool>,'
    ' "reaper_targets": <n>, "p1a_ok": <bool>, "p1b_ok": <bool>}. The driver reads the'
    " balance, RunPod's pod bill and the volume lists itself."
)
# §4 C18, §9 Q16 (D6): settled = the balance drop equals RunPod's per-pod bill within this.
IDENTITY_USD = Decimal("0.0001")
# D6: read until settled, at most this long after the window's last pod is gone.
SETTLE_BOUND_S = 7200.0
BILLING_POLL_S = 60.0
# The mock backend's rows (`loom_poolmgr.local.LocalServing`): never billed by RunPod, so
# they never move D6's bound (`last_gone_at`).
MOCK_DATA_CENTER = "local"
MOCK_POD_ID = re.compile(r"local[0-9a-f]{12}")
# D4: the driver's accrual above the settled drop (over-count) at most max($0.05, 2%).
OVER_USD, OVER_SHARE = Decimal("0.05"), Decimal("0.02")
# D5: the settled drop above the accrual (under-count) at most max($0.005, 0.5%).
UNDER_USD, UNDER_SHARE = Decimal("0.005"), Decimal("0.005")
AMOUNTS = ("gpuAmount", "diskAmount", "cpuAmount")
# D9 (§9 Q17): the teardown's money step, run in an M4 mode before the switch to m3.
MONEY_PHASE = "teardown-money"
MONEY_FILE = "m4-teardown-money.json"
TEARDOWNS = ("teardown", MONEY_PHASE)
# D8 (§9 Q17): the work's late re-read, at least this long after its last pod was gone:
# RunPod's page says Global Volumes are billed about a day after they are used (24 h), plus
# the page's stated hour of lag. Never measured: no such charge has happened.
LATE_AFTER = dt.timedelta(hours=25)
# The late re-read's balance equals the money step's settled balance within this. The
# teardown needs it to see a late charge. Copied from the settled rule; RunPod's API gives
# the balance with 10 decimals.
LATE_BALANCE_USD = IDENTITY_USD
LATE_FIELDS = (
    "not_before",
    "last_pod_gone_at",
    "money_checked_at",
    "balance_usd",
    "billed_usd",
    "window_from",
    "window_pods",
)
NO_BASELINE = (
    "no baseline yet: the new work has no pod before this read, so it is not checked against"
    " a bill here; it becomes the new work's baseline, and the session's C18 identity checks"
    " it"
)


def with_deposits(
    ctx: SessionCtx, base: Decimal, since: dt.datetime, record: dict[str, Any]
) -> Decimal:
    """A window's base for the money identity: the balance at its start plus every deposit
    the driver recorded after that start (`M4Start.deposits_after`; the operator's reading
    of the owner's answers of 2026-12-20, "i can add 20, tell me when to add it" and
    "Tell me when the deposit-counting change has shipped; I add it then.": the balance is
    checked against the baseline + the recorded deposits − the spend). Records both in `record`. A
    deposit that is not recorded leaves the balance above this base, so the identity never
    settles and C0 and C18 refuse."""
    added = ctx.start.deposits_after(since)
    record.update(
        balance_at_window_start_usd=str(base),
        deposits_in_window_usd=str(added),
        deposits_in_window=[d.to_json() for d in ctx.start.deposits if d.at > since],
    )
    return base + added


# ---------------------------------------------------------------------------- reading RunPod


def utc(value: Any) -> dt.datetime | None:
    """An ISO time as aware UTC (a naive one read as UTC); None when absent or bad."""
    if not isinstance(value, str) or not value:
        return None
    try:
        t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.UTC)).astimezone(dt.UTC)


def floor_hour(t: dt.datetime) -> dt.datetime:
    return t.replace(minute=0, second=0, microsecond=0)


def hour_text(t: dt.datetime) -> str:
    """`t` cut to its UTC hour, as `billing-read` takes the bill's start."""
    return floor_hour(t.astimezone(dt.UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")


def money(value: Any) -> Decimal | None:
    """A RunPod amount (its exact text, or an int) as a finite Decimal; None otherwise."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    try:
        d = Decimal(str(value))
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


@dataclass(frozen=True)
class BillingRead:
    """One `billing-read`, judged against a window: the balance, RunPod's GPU + disk + CPU
    bill for the window's pods (`pods`), and why the answer cannot decide (`problems`)."""

    at: dt.datetime
    balance: Decimal | None
    billed: Decimal
    per_pod: dict[str, Decimal]
    hours: tuple[dt.datetime, dt.datetime] | None  # first bucket start, last bucket end
    unknown: dict[str, Decimal]  # pods no serving_pods row holds, billed from the window
    problems: list[str] = field(default_factory=list)


def parse_read(
    raw: Any,
    *,
    at: dt.datetime,
    pods: set[str],
    known: set[str],
    since: dt.datetime,
) -> BillingRead:
    """`raw` (the script's JSON) against the window from `since` whose pods are `pods`
    (`known`: every pod id `serving_pods` holds). Anything that would make the per-pod
    bill incomplete is a problem, never a smaller bill: a partial list, a window that
    starts after `since` (RunPod cut what was asked for), a record without its pod,
    its hour or one of its three amounts."""
    problems: list[str] = []
    doc = raw if isinstance(raw, dict) else {}
    balance = money(doc.get("balance"))
    if balance is None:
        problems.append(f"no balance in the answer ({doc.get('balance')!r})")
    body = doc.get("billing_pods")
    records = body.get("records") if isinstance(body, dict) else None
    if not isinstance(records, list):
        why = doc.get("billing_error")
        problems.append(f"the per-pod bill has no list of records ({why or 'no error given'})")
        records = []
    meta = (body or {}).get("metadata") if isinstance(body, dict) else None
    meta = meta if isinstance(meta, dict) else {}
    if meta.get("recordCount") != len(records):
        problems.append(
            f"the per-pod bill lists {len(records)} records, its metadata says"
            f" {meta.get('recordCount')!r}: a partial list"
        )
    begins = utc((meta.get("query") or {}).get("startTime"))
    if begins is None or begins > since:
        problems.append(
            f"the per-pod bill starts at {begins.isoformat() if begins else None}, after the"
            f" window's start {since.isoformat()}: it cannot hold the window's whole bill"
        )
    billed = Decimal(0)
    per_pod: dict[str, Decimal] = {}
    unknown: dict[str, Decimal] = {}
    first: dt.datetime | None = None
    last: dt.datetime | None = None
    for rec in records:
        if not isinstance(rec, dict) or not isinstance(rec.get("podId"), str):
            problems.append(f"a record without its pod id: {str(rec)[:200]}")
            continue
        pod = rec["podId"]
        start, end = utc(rec.get("startTime")), utc(rec.get("endTime"))
        amounts = [money(rec.get(k)) for k in AMOUNTS]
        if start is None or end is None or any(a is None for a in amounts):
            problems.append(f"record of {pod} without its hour or one of {AMOUNTS}")
            continue
        amount = sum((a for a in amounts if a is not None), Decimal(0))
        if pod in pods:
            billed += amount
            per_pod[pod] = per_pod.get(pod, Decimal(0)) + amount
            first = start if first is None or start < first else first
            last = end if last is None or end > last else last
        elif pod not in known and start >= floor_hour(since) and amount:
            unknown[pod] = unknown.get(pod, Decimal(0)) + amount
    hours = None if first is None or last is None else (first, last)
    return BillingRead(at, balance, billed, per_pod, hours, unknown, problems)


def identity_gap(base: Decimal, read: BillingRead) -> Decimal | None:
    """(the balance's drop since `base`) − (RunPod's bill for the window's pods); None when
    the read cannot decide."""
    if read.problems or read.balance is None:
        return None
    return (base - read.balance) - read.billed


def settled(base: Decimal, read: BillingRead) -> bool:
    gap = identity_gap(base, read)
    return gap is not None and abs(gap) <= IDENTITY_USD


def money_problems(spend_micros: int, drop: Decimal) -> tuple[list[str], dict[str, str]]:
    """D4 and D5 on a settled drop: the accrual (`spend_micros`) above the drop at most
    max($0.05, 2%), the drop above the accrual at most max($0.005, 0.5%); exact, no
    rounding in the limits' favour."""
    spend = Decimal(spend_micros) / 1_000_000
    over, under = spend - drop, drop - spend
    over_limit = max(OVER_USD, spend * OVER_SHARE)
    under_limit = max(UNDER_USD, spend * UNDER_SHARE)
    numbers = {
        "over_count_usd": str(over),
        "over_count_limit_usd": str(over_limit),
        "under_count_usd": str(under),
        "under_count_limit_usd": str(under_limit),
    }
    problems = []
    if over > over_limit:
        problems.append(
            f"the driver counted ${over} more than RunPod charged (spend ${spend}, settled drop"
            f" ${drop}): over max($0.05, 2%) = ${over_limit}: fix the accrual"
        )
    if under > under_limit:
        problems.append(
            f"RunPod charged ${under} more than the driver counted (spend ${spend}, settled"
            f" drop ${drop}): over max($0.005, 0.5%) = ${under_limit}"
        )
    return problems, numbers


# ---------------------------------------------------------------------------- the reads


def read_once(
    ctx: SessionCtx, *, pods: set[str], known: set[str], since: dt.datetime
) -> tuple[BillingRead, Any]:
    """One `billing-read`: the balance, and RunPod's per-pod bill from `since`'s hour on."""
    data = {"start_time": hour_text(since)}
    out = ctx.poolmgr.module(BILLING, "billing-read", data=data, timeout=180)
    lines = [ln for ln in out.strip().splitlines() if ln.strip()]
    if not lines:
        raise AcceptanceError(f"{BILLING} billing-read: no output")
    raw = json.loads(lines[-1], parse_float=str)
    return parse_read(raw, at=ctx.clock.now(), pods=pods, known=known, since=since), raw


def _summary(base: Decimal, read: BillingRead) -> dict[str, Any]:
    gap = identity_gap(base, read)
    return {
        "at": read.at.isoformat(),
        "balance_usd": None if read.balance is None else str(read.balance),
        "drop_usd": None if read.balance is None else str(base - read.balance),
        "billed_usd": str(read.billed),
        "identity_gap_usd": None if gap is None else str(gap),
        "unknown_pods_usd": {p: str(a) for p, a in sorted(read.unknown.items())},
        "problems": read.problems,
    }


def settle(
    ctx: SessionCtx,
    record: dict[str, Any],
    *,
    base: Decimal,
    since: dt.datetime,
    pods: set[str],
    known: set[str],
    last_gone: dt.datetime,
    bound: bool,
    on_signal: str | None = None,
) -> BillingRead | None:
    """Read the balance and the per-pod bill every `BILLING_POLL_S` until the balance's
    drop from `base` equals the window's per-pod bill within `IDENTITY_USD`, and at most
    until `SETTLE_BOUND_S` after `last_gone` (at least once; the last wait is cut so a
    read falls on the deadline). Returns the settled read, or None.

    `bound` (C18, D6): the deadline is the rule, so a read taken after it never counts
    as settled, even when it agrees: the balance was not shown settled 2 h after the last
    pod (recorded as `settled_after_bound_at`). A read's time is taken when the piped
    script has returned, never earlier than RunPod answered. Without `bound` (C0, which
    only needs a settled base), the deadline only ends the wait.

    `record` gets every read's summary, each distinct answer whole (RunPod's per-pod
    records: no key or token is in them), the errors, and the outcome. `on_signal`: after
    a signal the wait ends as NOT RUN with this reason (C18 in the exit path, where the
    container's stop grace leaves no time)."""
    deadline = last_gone + dt.timedelta(seconds=SETTLE_BOUND_S)
    reads: list[dict[str, Any]] = record.setdefault("reads", [])
    answers: list[dict[str, Any]] = record.setdefault("answers", [])
    errors: list[str] = record.setdefault("read_errors", [])
    record.update(
        base_usd=str(base),
        window_from=since.isoformat(),
        window_pods=sorted(pods),
        last_pod_gone_at=last_gone.isoformat(),
        settle_deadline=deadline.isoformat(),
    )
    while True:
        read: BillingRead | None = None
        try:
            read, raw = read_once(ctx, pods=pods, known=known, since=since)
        except Exception as e:  # a failed read is recorded, never a balance
            errors.append(f"{ctx.clock.now().isoformat()} {type(e).__name__}: {e}"[:400])
        if read is not None:
            reads.append(_summary(base, read))
            if answers and answers[-1]["answer"] == raw:
                answers[-1]["last_at"] = read.at.isoformat()
            else:
                answers.append(
                    {"first_at": read.at.isoformat(), "last_at": read.at.isoformat(), "answer": raw}
                )
            if settled(base, read):
                if bound and read.at > deadline:
                    record.update(settled=False, settled_after_bound_at=read.at.isoformat())
                    return None
                record.update(
                    settled=True,
                    settled_at=read.at.isoformat(),
                    settled_after_last_pod_s=round((read.at - last_gone).total_seconds(), 1),
                )
                return read
        now = ctx.clock.now()
        if now >= deadline:
            record["settled"] = False
            return None
        if on_signal is not None and ctx.stop_event.is_set():
            record["settled"] = False
            raise NotRun(on_signal)
        ctx.sleep(min(BILLING_POLL_S, (deadline - now).total_seconds()))


def window_pods(rows: Sequence[PodRow], since: dt.datetime) -> tuple[set[str], set[str]]:
    """(the pods created in the window, every pod id serving_pods holds)."""
    pods = {r.pod_id for r in rows if r.pod_id and r.created_at >= since}
    return pods, {r.pod_id for r in rows if r.pod_id}


def mock_row(row: PodRow) -> bool:
    """A pod of the mock backend or the dev stack's local provider (`loom_poolmgr.local`:
    data center "local", pod id `local` + 12 hex digits), which RunPod never bills. Either
    mark is enough, so a row is counted as RunPod's only when it has neither."""
    return row.data_center == MOCK_DATA_CENTER or bool(
        row.pod_id and MOCK_POD_ID.fullmatch(row.pod_id)
    )


def last_gone_at(rows: Sequence[PodRow], since: dt.datetime, now: dt.datetime) -> dt.datetime:
    """When the window's last pod RunPod can bill was gone: the latest `terminated_at` of
    the rows created in it that are not mock rows (C18 has already checked that none is
    live); `now` when it created none. D6's 2 h bound runs from here: a free mock pod (a
    rehearsal in mode m3 after the last paid session) never moves it later."""
    ends = [
        r.terminated_at
        for r in rows
        if r.created_at >= since and r.terminated_at and not mock_row(r)
    ]
    return max(ends, default=now)


# ---------------------------------------------------------------------------- the volumes


@dataclass(frozen=True)
class VolumesRead:
    """One `volumes-read`: RunPod's network and global volumes. None: that list was not read
    in full, which is never an empty one. A list that failed after a volume was seen holds
    that volume, with its error in `errors`."""

    at: dt.datetime
    network: list[dict[str, Any]] | None
    global_: list[dict[str, Any]] | None
    errors: list[str]

    @property
    def found(self) -> list[str]:
        lists = (("network volumes", self.network), ("global volumes", self.global_))
        return [f"{name}: {volumes}" for name, volumes in lists if volumes]

    @property
    def complete(self) -> bool:
        return self.network is not None and self.global_ is not None


def volumes_once(ctx: SessionCtx) -> VolumesRead:
    """Both volume lists, read once. Never raises on a failed call: an answer that is
    missing or not a list of objects is None, with its error."""
    try:
        out = ctx.poolmgr.module(BILLING, "volumes-read", timeout=VOLUMES_TIMEOUT_S)
        lines = [ln for ln in out.strip().splitlines() if ln.strip()]
        if not lines:
            raise AcceptanceError(f"{BILLING} volumes-read: no output")
        doc = json.loads(lines[-1])
        if not isinstance(doc, dict):
            raise AcceptanceError(f"{BILLING} volumes-read: not an object")
    except Exception as e:  # a failed read is recorded, never an empty list
        return VolumesRead(ctx.clock.now(), None, None, [redact(f"{type(e).__name__}: {e}")[:400]])
    said = doc.get("errors")
    said = said if isinstance(said, dict) else {}
    errors: list[str] = []

    def volumes(key: str) -> list[dict[str, Any]] | None:
        value = doc.get(key)
        if (
            isinstance(value, list)
            and all(isinstance(v, dict) for v in value)
            and (value or key not in said)  # empty with an error: not read in full
        ):
            if key in said:  # volumes were seen, then the list failed
                errors.append(redact(f"{key}: {said[key]}")[:400])
            return [{"id": v.get("id"), "name": v.get("name")} for v in value]
        why = said.get(key) or f"not a list of volumes: {value!r}"
        errors.append(redact(f"{key}: {why}")[:400])
        return None

    network, global_ = volumes("network_volumes"), volumes("global_volumes")
    return VolumesRead(ctx.clock.now(), network, global_, errors)


def volumes_half(ctx: SessionCtx, res: ItemResult, *, wait_s: float) -> bool:
    """RunPod's volume lists (§4 C18), read until both are read or a volume is seen, at most
    `wait_s` (at least once; a signal ends the wait). True: both read and empty. False: a
    list was not read. Raises on a volume, also when the other list was not read."""
    n = res.numbers
    t0 = ctx.clock.monotonic()
    while True:
        read = volumes_once(ctx)
        n.update(
            network_volumes=read.network,
            global_volumes=read.global_,
            volumes_read_at=read.at.isoformat(),
            volume_reads=n.get("volume_reads", 0) + 1,
        )
        n.setdefault("volume_read_errors", []).extend(read.errors)
        if read.found:
            raise AcceptanceError("C18 volumes: " + "; ".join(read.found))
        if read.complete:
            return True
        left = wait_s - (ctx.clock.monotonic() - t0)
        if left <= 0 or ctx.stop_event.is_set():
            return False
        ctx.sleep(min(SETTLE_POLL_S, left))
        if ctx.stop_event.is_set():
            return False


def volumes_after_money(ctx: SessionCtx, res: ItemResult, complete: bool) -> None:
    """The last step of C18 when the lists were not read before (`complete` false): one more
    read. Still not read: NOT RUN, never a pass. It comes last, so every FAIL wins over it."""
    if complete or volumes_half(ctx, res, wait_s=0):
        return
    errors = res.numbers.get("volume_read_errors") or ["no error recorded"]
    raise NotRun(
        f"C18's volume check was not made: RunPod's volume lists could not be read ({errors[-1]})"
    )


# ---------------------------------------------------------------------------- C0


def c0_balance(
    ctx: SessionCtx, res: ItemResult, baseline: tuple[Decimal, dt.datetime] | None
) -> Decimal:
    """C0's settled balance (§4 C0, rule 6 of §9 Q16). With the new work's baseline (its
    start file, or the one this C0 is about to record from a report or the operator), the
    balance's drop from it plus the deposits recorded since (`with_deposits`) must equal
    RunPod's per-pod bill for every pod created since, within $0.0001, read until it does,
    at most 2 h after the work's last pod was gone: a C0 long after the last session reads
    once. Without a baseline the new work has spent nothing: the read is recorded as the
    baseline, and C18's identity checks it at the session's end. Raises (C0 refuses) when
    the balance cannot be read or does not settle; a balance above the baseline plus the
    recorded deposits is named as a deposit that is not recorded."""
    record: dict[str, Any] = {}
    res.numbers["balance_read"] = record
    rows = ctx.rows()
    now = ctx.clock.now()
    if baseline is None:
        known = {r.pod_id for r in rows if r.pod_id}
        first, raw = read_once(ctx, pods=set(), known=known, since=now)
        at = first.at.isoformat()
        record.update(
            reads=[{"at": at, "balance_usd": str(first.balance), "problems": first.problems}],
            answers=[{"first_at": at, "last_at": at, "answer": raw}],
            settled=None,
            basis=NO_BASELINE,
        )
        if first.balance is None or first.problems:
            raise AcceptanceError(
                f"preflight refused: the balance was not read cleanly: {first.problems}"
            )
        return first.balance
    base0, since = baseline
    base = with_deposits(ctx, base0, since, record)
    pods, known = window_pods(rows, since)
    gone = last_gone_at(rows, since, now)
    read = settle(
        ctx, record, base=base, since=since, pods=pods, known=known, last_gone=gone, bound=False
    )
    if read is None or read.balance is None:
        last = (record.get("reads") or [{}])[-1]
        above = money(last.get("balance_usd"))
        unrecorded = (
            " The balance is above the baseline plus the recorded deposits: a deposit that is"
            " not recorded (record it with `loom-m4-acceptance record-deposit`, then run C0"
            " again)."
            if above is not None and above > base + IDENTITY_USD
            else ""
        )
        raise AcceptanceError(
            "preflight refused: the serving balance is not settled: its drop since the new"
            f" work's baseline (${base0} at {since.isoformat()}, plus ${base - base0} of"
            " recorded deposits since) does not equal RunPod's per-pod bill within"
            f" ${IDENTITY_USD} by {record['settle_deadline']} (last read: {last}; errors:"
            f" {record.get('read_errors') or 'none'}).{unrecorded}"
        )
    if read.unknown:
        raise AcceptanceError(
            f"preflight refused: RunPod billed pods no serving_pods row holds: "
            f"{ {p: str(a) for p, a in read.unknown.items()} }"
        )
    record["basis"] = "the new work's baseline and recorded deposits"
    return read.balance


def last_read_at(res: ItemResult) -> dt.datetime:
    """When the last balance read `c0_balance` recorded in `res` was answered (its `at`):
    the time a baseline taken from that read is dated at, so that a deposit credited
    between the start of C0 (or of the probe's preflight) and the read, which the read's
    balance already holds, is dated before the baseline and cannot be recorded again
    (`M4Start.deposit_problem`). Raises AcceptanceError when no read time is recorded."""
    reads = (res.numbers.get("balance_read") or {}).get("reads") or []
    last = reads[-1] if reads and isinstance(reads[-1], dict) else {}
    try:
        at = dt.datetime.fromisoformat(str(last["at"])) if last.get("at") else None
    except ValueError:
        at = None
    if at is None or at.tzinfo is None:
        raise AcceptanceError("preflight refused: the balance read has no time recorded")
    return at


# ---------------------------------------------------------------------------- C18


def session_since(ctx: SessionCtx) -> dt.datetime | None:
    """Where this session's spend starts: its C0 (rows of earlier sessions are
    terminated by then), else the first create; for the teardown's two runs, M4's start."""
    if ctx.phase in TEARDOWNS:
        # From the balance recorded at the new work's first paid start (the window C18
        # reconciles).
        return ctx.start.balance_baseline_at or ctx.start.started_at
    if "c0" in ctx.windows:
        return ctx.windows["c0"][0]
    return ctx.first_create_at


def spend_micros(rows: Sequence[PodRow], since: dt.datetime | None, now: dt.datetime) -> int:
    if since is None:
        return 0
    return sum(billed_micros(r, since=since, now=now) for r in rows)


def wait_empty(ctx: SessionCtx, read: Any, empty: Any) -> tuple[Any, float]:
    """`read()` until `empty(value)` or `SETTLE_S`; returns the last value and the wait."""
    t0 = ctx.clock.monotonic()
    value = read()
    while not empty(value) and ctx.clock.monotonic() - t0 < SETTLE_S:
        ctx.sleep(SETTLE_POLL_S)
        value = read()
    return value, round(ctx.clock.monotonic() - t0, 1)


def rows_half(
    ctx: SessionCtx, res: ItemResult, rows: Sequence[PodRow], flags: dict[str, Any], spend: int
) -> list[str]:
    """What every C18 records about the box and `serving_pods`: the stop, the rows, the
    mode. Returns the problems: a live row, a terminated row without its mark."""
    stopping = ctx.report.stopping or {}
    live = [r for r in rows if r.live]
    unmarked = [r for r in rows if not r.live and (r.terminated_at is None or not r.terminated_by)]
    mock = bool(flags.get("mock_backend"))
    res.numbers.update(
        checked_at=ctx.clock.now().isoformat(),
        stopped_after_s=stopping.get("stopped_after_s"),
        fallback_terminated=stopping.get("fallback_terminated"),
        still_live_after_stop=stopping.get("still_live"),
        rows=len(rows),
        live_rows=[r.pod_id or r.pod_name for r in live],
        rows_without_termination=[r.pod_id or r.pod_name for r in unmarked],
        session_spend_usd=usd(spend),
        # the dev stack's local provider (`rehearse --local`) is mock pods too
        serving_mode="m3" if mock else ("dev" if flags.get("dev_env") else "m4"),
        serving_yaml=flags.get("serving_yaml"),
    )
    problems: list[str] = []
    if live:
        problems.append(f"serving_pods rows still live: {res.numbers['live_rows']}")
    if unmarked:
        problems.append(
            f"terminated rows without terminated_by/at: {res.numbers['rows_without_termination']}"
        )
    return problems


def runpod_half(
    ctx: SessionCtx, res: ItemResult, flags: dict[str, Any], *, need: bool
) -> list[str]:
    """RunPod's pod list and the lease prefix, each read until empty (at most `SETTLE_S`).
    `need`: a missing RunPod key or lease bucket is a problem (a paid session, the money
    step); otherwise it is recorded as not listed (None)."""
    problems: list[str] = []
    if flags.get("p6_runpod_key"):
        pods, waited = wait_empty(ctx, lambda: pod_ops(ctx, "list-pods"), lambda v: v == [])
        res.numbers.update(runpod_pods=pods, runpod_settled_after_s=waited)
        if pods:
            problems.append(f"RunPod still lists pods: {pods}")
    else:
        res.numbers["runpod_pods"] = None
        if need:
            problems.append("no RunPod key in the poolmgr container: RunPod's pods not listed")
    if flags.get("p10_lease_bucket"):
        rec, waited = wait_empty(
            ctx,
            lambda: probe(ctx, "lease-prefix", timeout=60),
            lambda v: not v.get("available") or v.get("keys") == [],
        )
        res.numbers["lease_keys"] = rec.get("keys") if rec.get("available") else None
        res.numbers["lease_settled_after_s"] = waited
        if not rec.get("available"):
            problems.append("the lease prefix cannot be listed from the poolmgr container")
        elif rec.get("error") or not isinstance(rec.get("keys"), list):
            res.numbers["lease_keys"] = None
            problems.append(f"listing the lease prefix failed: {rec.get('error')}")
        elif rec.get("keys"):
            problems.append(f"lease records left: {rec['keys']}")
    else:
        res.numbers["lease_keys"] = None
        if need:
            problems.append("no lease bucket in the poolmgr container: prefix not listed")
    return problems


def manual_half(ctx: SessionCtx, res: ItemResult, spend: int) -> None:
    since = (
        " since the new work's first paid start (new-work-start.json)"
        if ctx.phase in TEARDOWNS
        else " over this session"
    )
    prompt = C18_MANUAL_PROMPT + f" Serving spend from serving_pods{since}: ${usd(spend)}."
    a = ctx.manual("c18", prompt)
    res.numbers["manual"] = a
    problems: list[str] = []
    if a.get("reaper_error") is not False or a.get("reaper_targets") != 0:
        problems.append(
            f"the reaper's dry run: error {a.get('reaper_error')}, "
            f"targets {a.get('reaper_targets')}"
        )
    if a.get("p1a_ok") is not True or a.get("p1b_ok") is not True:
        problems.append(f"P1a {a.get('p1a_ok')}, P1b {a.get('p1b_ok')}")
    old = ("volumes", "balance_usd", "data_transfer_line", "line_items")
    ignored = [k for k in old if k in a]
    if ignored:
        res.notes.append(
            f"MANUAL keys not read: {ignored} (the driver reads the volumes and the balance itself)"
        )
    check(not problems, "C18 MANUAL: " + "; ".join(problems))


def money_window(ctx: SessionCtx, res: ItemResult) -> tuple[Decimal, dt.datetime]:
    """(the balance at the window's start, the start): this session's C0, whose balance
    must be a settled read (§9 Q16 rule 6), or for the teardown's money step the new work's
    baseline. The money half adds the deposits recorded after that start (`with_deposits`)."""
    if ctx.phase in TEARDOWNS:
        base, at = ctx.start.balance_baseline_usd, ctx.start.balance_baseline_at
        if base is None or at is None:
            raise AcceptanceError(
                "no balance recorded at the new work's first paid start (new-work-start.json)"
            )
        res.numbers.update(balance_baseline_usd=str(base), balance_window_from=at.isoformat())
        return base, at
    c0 = ctx.results.get("c0")
    n = {} if c0 is None else c0.numbers
    base = money(n.get("balance_usd"))
    since = session_since(ctx)
    if base is None or since is None:
        raise AcceptanceError(
            f"no balance recorded at this session's C0 ({n.get('balance_usd')!r})"
        )
    read = n.get("balance_read") or {}
    if read.get("settled") is not True and not (
        read.get("settled") is None and read.get("basis") == NO_BASELINE
    ):
        raise AcceptanceError(
            "this session's C0 balance was not a settled read (§9 Q16): the window's base"
            " is not known"
        )
    if read.get("basis") == NO_BASELINE:
        res.notes.append(
            "C0 had no baseline to check its balance against (the new work had spent"
            " nothing): this C18's identity is that check, and it settles only if C0's balance"
            " was right"
        )
    res.numbers.update(balance_at_c0_usd=str(base), balance_window_from="this session's C0")
    return base, since


def money_half(ctx: SessionCtx, res: ItemResult, rows: Sequence[PodRow], spend: int) -> None:
    """§4 C18's money half (D4, D5, D6): settle, then the two limits; raises on a problem.
    Records under `money` every read, each distinct answer whole, and the verdict."""
    base0, since = money_window(ctx, res)
    record: dict[str, Any] = {}
    res.numbers["money"] = record
    base = with_deposits(ctx, base0, since, record)
    pods, known = window_pods(rows, since)
    gone = last_gone_at(rows, since, ctx.clock.now())
    # recorded: the window's mock rows, which D6's bound does not run from
    record["mock_rows"] = sorted(
        r.pod_id or r.pod_name or r.id for r in rows if r.created_at >= since and mock_row(r)
    )
    if ctx.phase == MONEY_PHASE:
        on_signal = (
            "a signal stopped the money step's wait for a settled balance: no money record;"
            " run `loom-m4-acceptance teardown-money` again in the M4 mode (a read after"
            " the 2 h bound never counts, §9 Q16, D6)"
        )
    else:
        on_signal = (
            "a signal stopped C18's wait for a settled balance: this session's money check"
            " was not made and its report stays incomplete; no later command makes it"
            " (`teardown-money` checks the work's whole window, §9 Q17)"
        )
    read = settle(
        ctx,
        record,
        base=base,
        since=since,
        pods=pods,
        known=known,
        last_gone=gone,
        bound=True,
        on_signal=on_signal,
    )
    if read is None or read.balance is None:
        last = (record.get("reads") or [None])[-1]
        late = record.get("settled_after_bound_at")
        raise AcceptanceError(
            f"the balance did not settle within {SETTLE_BOUND_S / 3600:g} h after the last pod"
            f" was gone ({gone.isoformat()}, deadline {record['settle_deadline']}):"
            + (
                f" its drop first equalled RunPod's per-pod bill on a read at {late}, after"
                " the deadline, which does not count"
                if late
                else f" its drop never equalled RunPod's per-pod bill within ${IDENTITY_USD}"
            )
            + f" (last read: {last}; errors: {len(record.get('read_errors') or [])})"
            " (§9 Q16, D6)"
        )
    drop = base - read.balance
    problems, numbers = money_problems(spend, drop)
    record.update(numbers)
    record.update(
        balance_usd=str(read.balance),
        balance_drop_usd=str(drop),
        billed_usd=str(read.billed),
        per_pod_usd={p: str(a) for p, a in sorted(read.per_pod.items())},
        billed_hours=None
        if read.hours is None
        else [read.hours[0].isoformat(), read.hours[1].isoformat()],
    )
    res.numbers.update(balance_usd=str(read.balance), balance_drop_usd=str(drop))
    if read.unknown:
        problems.append(
            "RunPod billed pods no serving_pods row holds in the window: "
            + ", ".join(f"{p} ${a}" for p, a in sorted(read.unknown.items()))
        )
    check(not problems, "C18 money: " + "; ".join(problems))


def c18(ctx: SessionCtx, res: ItemResult) -> None:
    """C18: teardown verified. The driver has already run `ctx.stop_and_wait` (its result
    is `ctx.report.stopping`); `ctx.stopping` is True, so `checkpoint` never raises.
    Also the body of `loom-m4-acceptance teardown` (`ctx.phase == "teardown"`, in mode m3)
    and `teardown-money` (in an M4 mode). A session's C18 passes when every half is clean;
    volume lists that could not be read are NOT RUN, decided last."""
    if ctx.phase == MONEY_PHASE:
        teardown_money(ctx, res)
        return
    if ctx.phase == "teardown":
        teardown_c18(ctx, res)
        return
    rows = ctx.rows()
    spend = spend_micros(rows, session_since(ctx), ctx.clock.now())
    flags = pod_ops(ctx, "preflight")
    problems = rows_half(ctx, res, rows, flags, spend)
    if ctx.rehearsal:
        res.notes.append(
            "rehearsal (mock backend): no RunPod list, volume lists, lease prefix, MANUAL or"
            " money half"
        )
    else:
        problems += runpod_half(ctx, res, flags, need=True)
    check(not problems, "; ".join(problems))
    if ctx.rehearsal:
        return
    volumes_read = volumes_half(ctx, res, wait_s=VOLUMES_RETRY_S)
    manual_half(ctx, res, spend)
    if not flags.get("p6_runpod_key"):  # runpod_half already failed a paid session
        raise NotRun(
            "C18's money check was not made: the poolmgr container holds no RunPod key"
            f" (serving mode {res.numbers['serving_mode']}), so the driver cannot read the"
            " serving balance or RunPod's per-pod bill (§4 C18)"
        )
    money_half(ctx, res, rows, spend)
    volumes_after_money(ctx, res, volumes_read)


# ---------------------------------------------------------------------------- the teardown


def teardown_money(ctx: SessionCtx, res: ItemResult) -> None:
    """`loom-m4-acceptance teardown-money` (D9, §9 Q17): C18's money step for all of M4,
    while the box is still in an M4 mode (the poolmgr container holds the RunPod key and
    the lease writer). The stop has run; no live row, every terminated row marked,
    RunPod's pods, the lease prefix and both volume lists empty, and the money half from
    M4's baseline (`new-work-start.json`): the same settled rule, limits D4 and D5 and 2 h
    bound D6 as a session's. Passes when all of that is clean; its report
    (`m4-teardown-money.json`) is the record the teardown in mode m3 checks. No MANUAL step
    here: the teardown in mode m3 asks it."""
    rows = ctx.rows()
    since = session_since(ctx)
    spend = spend_micros(rows, since, ctx.clock.now())
    flags = pod_ops(ctx, "preflight")
    problems = rows_half(ctx, res, rows, flags, spend)
    res.numbers.update(
        release=ctx.report.release,
        new_work_started_at=(
            None if ctx.start.started_at is None else ctx.start.started_at.isoformat()
        ),
    )
    if res.numbers["serving_mode"] != "m4":
        problems.append(
            f"the money step runs in an M4 mode, before the switch to m3; the box runs"
            f" {res.numbers['serving_mode']} (§9 Q17)"
        )
    if since is None:
        problems.append(
            "no balance recorded at the new work's first paid start (new-work-start.json)"
        )
    check(not problems, "; ".join(problems))
    problems += runpod_half(ctx, res, flags, need=True)
    check(not problems, "; ".join(problems))
    volumes_read = volumes_half(ctx, res, wait_s=VOLUMES_RETRY_S)
    created = [r.created_at for r in rows]
    res.numbers["latest_row_created_at"] = max(created).isoformat() if created else None
    money_half(ctx, res, rows, spend)
    volumes_after_money(ctx, res, volumes_read)
    res.notes.append(
        "the money step passed; next: `loom-deploy apply --serving m3`, then"
        " `loom-m4-acceptance teardown` (it checks this record), and `c18-late` at least 25 h"
        " after the last pod (§9 Q17)"
    )


def text_list(value: Any) -> list[str] | None:
    """`value` when it is a list of texts; None otherwise."""
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return value
    return None


def money_step(
    ctx: SessionCtx, rows: Sequence[PodRow]
) -> tuple[dict[str, Any] | None, list[str], str | None]:
    """The money step's record (`m4-teardown-money.json`) as the teardown in mode m3
    takes it (D9, §9 Q17): (what the teardown copies from it, the problems, the record's
    C18 status or None when there is no record). It must exist, be the driver's
    `teardown-money` report with C18 PASS, of this release and of this M4 start and baseline,
    have seen RunPod's pods, the lease prefix and both volume lists empty, hold the settled
    balance and RunPod's bill for its window's pods, have been made after the last
    `serving_pods` row ended, and no row may have been created after it or be missing from
    its window (a later row makes it stale)."""
    path = ctx.acceptance_dir / MONEY_FILE
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        doc = None
    if not isinstance(doc, dict):
        return (
            None,
            [
                f"no {MONEY_FILE}: run `loom-m4-acceptance teardown-money` in the M4 mode"
                " before the switch to m3 (§9 Q17)"
            ],
            None,
        )
    item: dict[str, Any] = next(
        (i for i in doc.get("items") or [] if isinstance(i, dict) and i.get("item") == "c18"), {}
    )
    n = item.get("numbers") or {}
    m = n.get("money") or {}
    out: list[str] = []
    if doc.get("driver") != "loom-m4-acceptance" or doc.get("phase") != MONEY_PHASE:
        out.append(f"{MONEY_FILE} is not loom-m4-acceptance's teardown-money report")
    if item.get("status") != "PASS":
        out.append(f"{MONEY_FILE}: the money step did not pass (C18 {item.get('status')})")
    release = ctx.report.release
    if not release or doc.get("release") != release:
        out.append(
            f"{MONEY_FILE} is of release {str(doc.get('release'))[:12]}, not this teardown's"
            f" {str(release)[:12]}"
        )
    started = ctx.start.started_at
    if started is None or n.get("new_work_started_at") != started.isoformat():
        out.append(
            f"{MONEY_FILE} is of the work started {n.get('new_work_started_at')!r} (M4's"
            f" records name m4_started_at), not the new work's {started}"
        )
    base, base_at = ctx.start.balance_baseline_usd, ctx.start.balance_baseline_at
    if (
        base is None
        or base_at is None
        or n.get("balance_window_from") != base_at.isoformat()
        or money(n.get("balance_baseline_usd")) != base
    ):
        out.append(
            f"{MONEY_FILE}'s window ({n.get('balance_baseline_usd')!r} at"
            f" {n.get('balance_window_from')!r}) is not the new work's baseline in"
            " new-work-start.json"
        )
    if n.get("runpod_pods") != [] or n.get("lease_keys") != []:
        out.append(f"{MONEY_FILE} did not see RunPod's pods and the lease prefix empty")
    if n.get("network_volumes") != [] or n.get("global_volumes") != []:
        out.append(f"{MONEY_FILE} did not see RunPod's network and global volumes empty")
    checked = utc(n.get("checked_at"))
    settled_at = utc(m.get("settled_at"))
    gone = utc(m.get("last_pod_gone_at"))
    balance = money(m.get("balance_usd"))
    billed = money(m.get("billed_usd"))
    window = text_list(m.get("window_pods"))
    if checked is None or settled_at is None or gone is None or balance is None:
        out.append(f"{MONEY_FILE} records no check time, settled read or last pod")
    if billed is None or window is None:
        out.append(f"{MONEY_FILE} records no pod bill or window pods")
    ended = max((r.terminated_at for r in rows if r.terminated_at), default=None)
    if checked is not None and ended is not None and checked < ended:
        out.append(
            f"{MONEY_FILE} was made at {checked.isoformat()}, before the last pod row ended"
            f" ({ended.isoformat()}): run `teardown-money` again in the M4 mode"
        )
    covered = set(window or [])
    stale = sorted(
        r.pod_id or r.pod_name or r.id
        for r in rows
        if (checked is not None and r.created_at >= checked)
        or (
            r.pod_id and base_at is not None and r.created_at >= base_at and r.pod_id not in covered
        )
    )
    if stale:
        out.append(
            f"serving_pods rows created after {MONEY_FILE} or outside its window: {stale}:"
            " the money record is stale (§9 Q17)"
        )
    status = str(item.get("status"))
    if out or checked is None or settled_at is None or gone is None or balance is None:
        return None, out, status
    last_gone = max(gone, ended) if ended is not None else gone
    return (
        {
            "file": MONEY_FILE,
            "checked_at": checked.isoformat(),
            "release": doc.get("release"),
            "settled_at": settled_at.isoformat(),
            "balance_usd": str(balance),
            "last_pod_gone_at": last_gone.isoformat(),
            "billed_usd": str(billed),
            "window_pods": window,
            "network_volumes": n.get("network_volumes"),
            "global_volumes": n.get("global_volumes"),
            "runpod_pods": n.get("runpod_pods"),
            "lease_keys": n.get("lease_keys"),
            "balance_window_from": n.get("balance_window_from"),
        },
        [],
        status,
    )


def teardown_c18(ctx: SessionCtx, res: ItemResult) -> None:
    """`loom-m4-acceptance teardown` in mode m3 (D9, §9 Q17): mode m3, no live row, every
    terminated row marked, the money step's record (`money_step`: a failed one fails C18,
    none or a stale one is NOT RUN), then the MANUAL half. Ends PENDING: the work's late
    re-read, at least `LATE_AFTER` after the last pod was gone, decides (`c18-late`)."""
    rows = ctx.rows()
    spend = spend_micros(rows, session_since(ctx), ctx.clock.now())
    flags = pod_ops(ctx, "preflight")
    problems = rows_half(ctx, res, rows, flags, spend)
    if res.numbers["serving_mode"] != "m3":
        problems.append(
            "the box is not in mode m3 yet: run `loom-m4-acceptance teardown-money` in the M4"
            " mode (the money step), then `loom-deploy apply --serving m3`, then"
            " `loom-m4-acceptance teardown` again (this run checks the mode)"
        )
    step, why, status = money_step(ctx, rows)
    if status == "FAIL":  # the money step was made and failed: the work's money failed
        problems += why
    check(not problems, "; ".join(problems))
    if why or step is None:  # no record that covers this teardown: the check was not made
        raise NotRun(
            "the work's money check before the switch was not made for this teardown: "
            + "; ".join(why)
            + " (§9 Q17, D9)"
        )
    gone = utc(step["last_pod_gone_at"])
    assert gone is not None
    res.numbers.update(
        money_step={k: step[k] for k in ("file", "checked_at", "release", "settled_at")},
        runpod_pods=step["runpod_pods"],
        lease_keys=step["lease_keys"],
        network_volumes=step["network_volumes"],
        global_volumes=step["global_volumes"],
        balance_window_from=step["balance_window_from"],
        balance_usd=step["balance_usd"],
        late_needed={
            "not_before": (gone + LATE_AFTER).isoformat(),
            "last_pod_gone_at": gone.isoformat(),
            "money_checked_at": step["checked_at"],
            "balance_usd": step["balance_usd"],
            "billed_usd": step["billed_usd"],
            "window_from": step["balance_window_from"],
            "window_pods": step["window_pods"],
        },
    )
    res.notes.append(
        f"RunPod's pods and volumes, the lease prefix and the work's money: from {MONEY_FILE} at"
        f" {step['checked_at']} (settled at {step['settled_at']})"
    )
    manual_half(ctx, res, spend)
    late = res.numbers["late_needed"]
    raise Pending(
        f"C18 waits for the work's late re-read: from {late['not_before']} on (25 h after the"
        " last pod) run `loom-deploy acceptance --driver m4 -- c18-late`"
    )


# ---------------------------------------------------------------------------- the late re-read


class LateRefused(AcceptanceError):
    """The report cannot take a late re-read: not a teardown's, no C18, a C18 that is not
    PENDING, or one that does not record what to compare with."""


@dataclass(frozen=True)
class LateNeed:
    """What the late re-read is compared with: the teardown's `late_needed`."""

    not_before: dt.datetime
    money_checked_at: dt.datetime
    window_from: dt.datetime
    balance: Decimal
    billed: Decimal
    window_pods: set[str]


@dataclass(frozen=True)
class LateRead:
    started_at: dt.datetime  # before the first call
    read_at: dt.datetime  # after the last one
    balance: Decimal | None
    volumes: VolumesRead
    billing: BillingRead | None  # for the record only
    answer: Any  # billing-read's whole answer, or None
    errors: list[str]
    causes: list[str]  # what could explain a change; decides nothing
    rows_read: bool  # without the rows, when the last pod was gone is not known
    not_gone: list[str]  # pods RunPod can bill whose row is live or has no end
    last_gone: dt.datetime | None  # the last of the others


def c18_item(doc: dict[str, Any]) -> dict[str, Any]:
    for item in doc.get("items") or []:
        if isinstance(item, dict) and item.get("item") == "c18":
            return item
    raise LateRefused("the report has no C18")


def late_need(doc: dict[str, Any]) -> tuple[dict[str, Any], LateNeed]:
    """(the teardown report's C18, what the late re-read is compared with); raises
    LateRefused. A report from before this rule lacks some of the fields and is refused."""
    if doc.get("driver") != "loom-m4-acceptance" or doc.get("phase") != "teardown":
        raise LateRefused("not loom-m4-acceptance's teardown report (§9 Q17)")
    item = c18_item(doc)
    if item.get("status") != PENDING:
        raise LateRefused(f"C18 is {item.get('status')}, not {PENDING}: no read can change it")
    late = (item.get("numbers") or {}).get("late_needed")
    late = late if isinstance(late, dict) else {}
    not_before, gone = utc(late.get("not_before")), utc(late.get("last_pod_gone_at"))
    checked, since = utc(late.get("money_checked_at")), utc(late.get("window_from"))
    balance, billed = money(late.get("balance_usd")), money(late.get("billed_usd"))
    pods = text_list(late.get("window_pods"))
    if (
        not_before is None
        or gone is None
        or checked is None
        or since is None
        or balance is None
        or billed is None
        or pods is None
    ):
        got = (not_before, gone, checked, balance, billed, since, pods)
        bad = [name for name, value in zip(LATE_FIELDS, got, strict=True) if value is None]
        raise LateRefused(f"C18's late_needed has no readable {', '.join(bad)}")
    return item, LateNeed(not_before, checked, since, balance, billed, set(pods))


def late_read(ctx: SessionCtx, need: LateNeed) -> LateRead:
    """The late re-read's calls, each once (`RunpodApi` tries each again itself): the rows,
    the balance with RunPod's bill, both volume lists. A failed call is recorded in
    `errors`, never taken as an answer. Mock rows do not count: RunPod never bills them."""
    started = ctx.clock.now()
    errors: list[str] = []
    causes: list[str] = []
    rows: list[PodRow] | None = None
    try:
        rows = ctx.rows()
    except Exception as e:
        errors.append(redact(f"serving_pods: {type(e).__name__}: {e}")[:400])
    known = need.window_pods | {r.pod_id for r in rows or [] if r.pod_id}
    billing: BillingRead | None = None
    answer: Any = None
    try:
        billing, answer = read_once(ctx, pods=need.window_pods, known=known, since=need.window_from)
    except Exception as e:
        errors.append(redact(f"billing-read: {type(e).__name__}: {e}")[:400])
    if billing is not None and billing.balance is None:
        errors.append("billing-read: no balance in the answer")
    volumes = volumes_once(ctx)
    errors += [f"volumes-read: {e}" for e in volumes.errors]
    real = [r for r in rows or [] if not mock_row(r)]
    new = [r.pod_id or r.pod_name or r.id for r in real if r.created_at >= need.money_checked_at]
    not_gone = [r.pod_id or r.pod_name or r.id for r in real if r.live or r.terminated_at is None]
    last_gone = max((r.terminated_at for r in real if r.terminated_at), default=None)
    if new:
        causes.append(f"serving_pods rows created since the money step: {sorted(new)}")
    if billing is not None and rows is None:  # without the rows no pod can be called unknown
        billing = replace(billing, unknown={})
    if billing is not None and billing.unknown:
        causes.append(
            "RunPod billed pods no serving_pods row holds: "
            + ", ".join(f"{p} ${a}" for p, a in sorted(billing.unknown.items()))
        )
    added = ctx.start.deposits_after(need.money_checked_at)
    if added:
        causes.append(f"deposits recorded since the money step: ${added}")
    balance = None if billing is None else billing.balance
    return LateRead(
        started_at=started,
        read_at=ctx.clock.now(),
        balance=balance,
        volumes=volumes,
        billing=billing,
        answer=answer,
        errors=errors,
        causes=causes,
        rows_read=rows is not None,
        not_gone=sorted(not_gone),
        last_gone=last_gone,
    )


def judge_late(need: LateNeed, read: LateRead) -> tuple[str, list[str]]:
    """The late re-read's outcome (§4 C18), with the reasons, in this order:

    - "fail": the balance differs from the money step's settled balance by more than
      `LATE_BALANCE_USD`, or a volume was seen; whenever it is read, and also when another
      call failed;
    - "not read": the balance, a volume list or the pod rows were not read;
    - "too early": a clean read begun while a pod is not gone, or less than 25 h after the
      last one was (`not_before`, or later when a pod was made after the money step);
    - "pass".

    Only "pass" and "fail" decide. RunPod's bill and a deposit never do: they are named as
    causes."""
    why: list[str] = []
    if read.balance is not None and abs(read.balance - need.balance) > LATE_BALANCE_USD:
        why.append(
            f"the balance is ${read.balance}, not the money step's settled ${need.balance}"
            f" (within ${LATE_BALANCE_USD})"
        )
    why += read.volumes.found
    if why:
        return "fail", why + read.causes
    if read.balance is None or not read.volumes.complete:
        return "not read", list(read.errors) or ["the balance or a volume list was not read"]
    if not read.rows_read:
        return "not read", list(read.errors) or ["the pod rows were not read"]
    if read.not_gone:
        return "too early", [
            f"pods not gone yet: {read.not_gone}: the late re-read is made at least 25 h after"
            " the last one"
        ]
    not_before = need.not_before
    if read.last_gone is not None:  # a pod made after the money step moves it later
        not_before = max(not_before, read.last_gone + LATE_AFTER)
    if read.started_at < not_before:
        return "too early", [
            f"read at {read.started_at.isoformat()}, before {not_before.isoformat()} (25 h"
            " after the work's last pod): a late charge may not be taken yet"
        ]
    return "pass", []


def apply_late(doc: dict[str, Any], read: LateRead, *, release: str | None) -> str:
    """Write the late re-read into the teardown's report `doc` (in place): every read is kept
    under C18's `late_reads`. "fail" sets C18 FAIL, "pass" sets it PASS; any other outcome
    leaves it PENDING. Recomputes the report's `passed`, `complete`, `not_run`, `pending` and
    `missing` from its items. Returns the outcome."""
    item, need = late_need(doc)
    outcome, why = judge_late(need, read)
    balance, billing = read.balance, read.billing
    # No bill in the answer: no figure, never $0.
    no_bill = not isinstance(read.answer, dict) or read.answer.get("billing_pods") is None
    billed = None if billing is None or no_bill else billing.billed
    item["numbers"].setdefault("late_reads", []).append(
        {
            "started_at": read.started_at.isoformat(),
            "read_at": read.read_at.isoformat(),
            "release": release,
            "outcome": outcome,
            "why": why,
            "causes": read.causes,
            "errors": read.errors,
            "balance_usd": None if balance is None else str(balance),
            "settled_balance_usd": str(need.balance),
            "balance_change_usd": None if balance is None else f"{balance - need.balance:f}",
            "network_volumes": read.volumes.network,
            "global_volumes": read.volumes.global_,
            "billed_usd": None if billed is None else str(billed),
            "billed_change_usd": None if billed is None else f"{billed - need.billed:f}",
            "bill_problems": [] if billing is None else billing.problems,
            "unknown_pods_usd": {}
            if billing is None
            else {p: str(a) for p, a in sorted(billing.unknown.items())},
            "answer": read.answer,
        }
    )
    note = f"late re-read at {read.read_at.isoformat()}: {outcome}"
    item.setdefault("notes", []).append(redact(note + (f": {'; '.join(why)}" if why else "")))
    if outcome in ("pass", "fail"):
        item["status"] = outcome.upper()
    judged = M4Report.judged(doc)
    doc.update(
        passed=judged.passed,
        complete=judged.complete,
        not_run=judged.not_run,
        pending=judged.pending,
        missing=judged.missing,
    )
    return outcome
