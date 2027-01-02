"""A fake of `m4_billing_ops` (`billing-read` and `volumes-read`) for `loom-m4-acceptance`'s
tests (C0's and C18's settled balance, C18's volume lists, docs/phase1-m4-spec.md §4, §9
Q16): the serving balance, RunPod's per-pod bill and its volumes as the piped script prints
them (floats as their exact text).

Not a test module (no `test_` prefix).

    bill = FakeBilling(k, balance="23.5")          # answers every read the same
    bill.records.append(record("pod1", T0, gpu="1.09"))
    bill.at = lambda t: ("18.0", [...])             # or: a function of the fake clock's time
    bill.network = [{"id": "vol1", "name": None}]   # a volume; None: the list was not read
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Callable
from typing import Any

from devstack_m4_driver_kit import T0, Kit


def record(
    pod: str,
    hour: dt.datetime,
    *,
    gpu: str,
    disk: str = "0",
    cpu: str | int = 0,
) -> dict[str, Any]:
    """One `/billing/pods` record (its hour bucket starts at `hour`'s hour)."""
    start = hour.replace(minute=0, second=0, microsecond=0)
    total = str(sum(float(x) for x in (gpu, disk, cpu)))
    return {
        "podId": pod,
        "startTime": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "endTime": (start + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "gpuAmount": gpu,
        "diskAmount": disk,
        "cpuAmount": cpu,
        "totalAmount": total,
        "timeBilledMs": 0,
        "diskSpaceBilledGb": 80,
    }


def answer(
    balance: str | None,
    records: list[dict[str, Any]],
    *,
    starts: dt.datetime = T0 - dt.timedelta(days=30),
    count: int | None = None,
) -> dict[str, Any]:
    """The script's JSON object: the balance and the `/billing/pods` body."""
    return {
        "balance": balance,
        "billing_mode": "PREPAID",
        "billing_pods": {
            "metadata": {
                "query": {
                    "bucketSize": "hour",
                    "startTime": starts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "endTime": (T0 + dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
                "recordCount": len(records) if count is None else count,
                "totals": {},
            },
            "records": records,
        },
    }


def script_data(stdin: str) -> Any:
    """`M4_DATA` of a piped program (`m4_session.with_data`)."""
    line = next(ln for ln in stdin.splitlines() if ln.startswith("M4_DATA = "))
    return json.loads(json.loads(line.split(".loads(", 1)[1][:-1]))


class FakeBilling:
    """Answers `billing-read` and `volumes-read` in the poolmgr container. By default every
    billing read gives `balance` and `records`; `at` (a function of the fake clock's monotonic
    time, giving (balance, records)) replaces both; `raw` replaces the whole answer; `fail`
    makes the read print nothing (a failed read); `bill_error` is the script's answer when only
    the bill failed. The bill starts at the hour the driver asked for, each kept in `starts`.

    A volumes read gives `network` and `global_` (None: that list could not be read), or what
    `volumes_at` gives for the clock's time; `volumes_fail` makes it print nothing."""

    def __init__(self, k: Kit, balance: str = "23.5") -> None:
        self.k = k
        self.balance: str | None = balance
        self.records: list[dict[str, Any]] = []
        self.at: Callable[[float], tuple[str | None, list[dict[str, Any]]]] | None = None
        self.raw: Callable[[float], dict[str, Any]] | None = None
        self.fail = False  # the read prints nothing: the driver records a failed read
        self.bill_error: str | None = None  # the balance was read, the bill was not
        self.reads = 0
        self.starts: list[dt.datetime] = []
        self.network: list[dict[str, Any]] | None = []
        self.global_: list[dict[str, Any]] | None = []
        self.volumes_at: (
            Callable[[float], tuple[list[dict[str, Any]] | None, list[dict[str, Any]] | None]]
            | None
        ) = None
        self.volumes_fail = False
        self.volume_reads = 0
        k.runner.scripts["billing-read"] = self._run
        k.runner.scripts["volumes-read"] = self._volumes

    def _run(self, args: list[str], stdin: str) -> str:
        self.reads += 1
        asked = script_data(stdin)["start_time"]
        start = dt.datetime.strptime(asked, "%Y-%m-%dT%H:00:00Z").replace(tzinfo=dt.UTC)
        self.starts.append(start)
        if self.fail:
            return ""
        t = self.k.clock.t
        if self.raw is not None:
            return json.dumps(self.raw(t))
        balance, records = (self.balance, self.records) if self.at is None else self.at(t)
        if self.bill_error is not None:
            return json.dumps(
                {"balance": balance, "billing_mode": "PREPAID", "billing_pods": None,
                 "billing_error": self.bill_error}
            )  # fmt: skip
        return json.dumps(answer(balance, records, starts=start))

    def _volumes(self, args: list[str], stdin: str) -> str:
        self.volume_reads += 1
        if self.volumes_fail:
            return ""
        network, global_ = (
            (self.network, self.global_)
            if self.volumes_at is None
            else self.volumes_at(self.k.clock.t)
        )
        doc = {"network_volumes": network, "global_volumes": global_}
        errors = {key: "RunpodApiError: test" for key, v in doc.items() if v is None}
        return json.dumps({**doc, "errors": errors})
