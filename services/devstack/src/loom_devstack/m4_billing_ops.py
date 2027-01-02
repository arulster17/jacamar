"""Piped into the poolmgr container by `loom-m4-acceptance` (`PoolmgrExec.module`), never
run on the driver's side (docs/phase1-m4-spec.md §4 C0 and C18, §7 "Secrets"). It uses the
manager's RunPod key there and prints only what is not secret: the serving account's
balance, RunPod's own per-pod bill and the account's volumes. Never the key, never the
account's e-mail or user id.

The key is `RUNPOD_API_KEY` in the modes m4-8b and m4-70b. In mode m3 no container has it;
for `c18-late` alone `loom-deploy` writes it to `LATE_KEY_PATH` and deletes it after.

    python - billing-read    # needs M4_DATA = {"start_time": "YYYY-MM-DDTHH:00:00Z"}
    python - volumes-read    # needs no data

Each prints one JSON line. All calls are RunPod REST v2 GETs.

`billing-read` makes two calls, one after the other:

- `GET /billing/balance`: `balanceAmount` and `billingMode`. An account that is not
  `PREPAID` is refused: its balance does not pay for its pods.
- `GET /billing/pods?bucketSize=hour&startTime=...&endTime=...`: RunPod's per-pod bill, one
  record per pod and UTC hour (`podId`, `startTime`, `endTime`, `gpuAmount`, `diskAmount`,
  `cpuAmount`, `totalAmount`, `timeBilledMs`, `diskSpaceBilledGb`), with `metadata`
  (`query.startTime` and `endTime`, `recordCount`, `totals`). RunPod wants both times or
  neither, and with neither it answers for 30 days only.

Numbers keep the exact text RunPod sent (`json.loads(..., parse_float=str)`): the driver
compares them in `Decimal` to $0.0001 (§4 C18), and a float would round them. Output:

    {"balance": "<balanceAmount text>", "billing_mode": "PREPAID",
     "billing_pods": <the /billing/pods body, floats as their text>}

A failed balance fails the command (exit != 0, `RunpodApi`'s error with the key redacted);
the driver records it as a failed read, never as a balance. A bill that could not be read
gives `"billing_pods": null` and a `billing_error`, with exit 0, so that the balance is not
lost: the late re-read decides on it alone. A null bill never settles a balance.

`volumes-read` reads the network and the global volumes, every page. Output:

    {"network_volumes": [{"id": ..., "name": ...}], "global_volumes": null,
     "errors": {"global_volumes": "<error>"}}

A list that could not be read in full has an error, and is null or holds the volumes seen
before the error. The command still exits 0, so that an error never hides a volume. Null is
never "no volumes".

Standard library only, except `loom_bench`'s RunPod client and `pydantic`, which the
poolmgr image has.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

M4_DATA: Any  # defined by the driver above this text (m4_session.with_data)

BALANCE = "/billing/balance"
BILLING_PODS = "/billing/pods"
BILLING_MODE = "PREPAID"
VOLUME_LISTS = (  # output field, path, RunPod's key
    ("network_volumes", "/network-volumes", "networkVolumes"),
    ("global_volumes", "/global-volumes", "globalVolumes"),
)
# Where `loom-deploy` puts the key for `c18-late` in mode m3 (deploy.LATE_KEY_FILE; a test
# holds the two equal).
LATE_KEY_PATH = "/run/loom/secrets/poolmgr/c18-late-runpod-key"
WHOLE_HOUR = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:00:00Z$")


def _api() -> Any:
    from pydantic import SecretStr

    from loom_bench.providers.runpod_api import RunpodApi

    key = os.environ.get("RUNPOD_API_KEY") or ""
    if not key and Path(LATE_KEY_PATH).is_file():
        key = Path(LATE_KEY_PATH).read_text(encoding="utf-8").strip()
    if not key:
        raise SystemExit(
            f"RUNPOD_API_KEY is not set in the poolmgr container and there is no {LATE_KEY_PATH}"
        )
    return RunpodApi(SecretStr(key), user_agent="loom-m4-acceptance")


def exact(text: str) -> Any:
    """JSON with every float kept as its text (ints stay ints)."""
    return json.loads(text, parse_float=str)


def next_hour(now: dt.datetime) -> str:
    """The next whole UTC hour after `now`: the bill's `endTime`, which RunPod excludes, so
    the running hour is in the bill. RunPod's own default end is this same hour."""
    hour = now.astimezone(dt.UTC).replace(minute=0, second=0, microsecond=0)
    return (hour + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _start_time(data: Any) -> str:
    start = data.get("start_time") if isinstance(data, dict) else None
    if not isinstance(start, str) or not WHOLE_HOUR.fullmatch(start):
        raise SystemExit(
            f"billing-read: start_time must be a whole UTC hour (YYYY-MM-DDTHH:00:00Z): {start!r}"
        )
    return start


def _get(api: Any, path: str, params: dict[str, str] | None = None) -> Any:
    return api._expect(api._rest("GET", path, params=params, retry=True), "GET", path, 200)


def _balance(api: Any) -> str | int:
    doc = exact(_get(api, BALANCE).text)
    if not isinstance(doc, dict):
        raise SystemExit("balance: the answer is not a JSON object")
    mode = doc.get("billingMode")
    if mode != BILLING_MODE:
        raise SystemExit(f"balance: billingMode {mode!r}, not {BILLING_MODE}")
    amount = doc.get("balanceAmount")
    if isinstance(amount, bool) or not isinstance(amount, str | int):
        raise SystemExit(f"balance: no balanceAmount that is a number ({amount!r})")
    return amount


def _bill(api: Any, start: str) -> dict[str, Any]:
    end = next_hour(dt.datetime.now(dt.UTC))
    params = {"bucketSize": "hour", "startTime": start, "endTime": end}
    body = exact(_get(api, BILLING_PODS, params).text)
    # RunPod echoes the window it answered for. A bill cut at its end would miss hours
    # with nothing else to show it, so it is a failed read.
    meta = body.get("metadata") if isinstance(body, dict) else None
    query = meta.get("query") if isinstance(meta, dict) else None
    answered = query.get("endTime") if isinstance(query, dict) else None
    if not isinstance(body, dict) or answered != end:
        raise SystemExit(
            f"billing/pods: asked for a bill to {end}, RunPod answered for {answered!r}"
        )
    return body


def billing_read(data: Any) -> dict[str, Any]:
    start = _start_time(data)
    out: dict[str, Any] = {"billing_mode": BILLING_MODE, "billing_pods": None}
    with _api() as api:
        out["balance"] = _balance(api)
        try:
            out["billing_pods"] = _bill(api, start)
        except (Exception, SystemExit) as e:  # the bill was not read; the balance was
            out["billing_error"] = _error(api, e)
    return out


def _error(api: Any, e: BaseException) -> str:
    return str(api._redact(f"{type(e).__name__}: {e}"))[:300]


def _volume(v: Any) -> dict[str, Any]:
    """Only id and name: RunPod's records also hold a user id."""
    return {"id": v["id"], "name": v.get("name") if isinstance(v.get("name"), str) else None}


def _volumes(api: Any, path: str, key: str, seen: dict[str, dict[str, Any]]) -> None:
    """Every volume of one list into `seen`, by id, or an error: `paginate` refuses any page
    shape it does not know. What a page held before the error stays in `seen`."""
    from loom_bench.providers.runpod_api import LIST_LIMIT
    from loom_bench.providers.runpod_reaper_lambda import paginate

    def fetch(cursor: str | None) -> Any:
        params = {"limit": str(LIST_LIMIT)}
        if cursor is not None:
            params["cursor"] = cursor
        page = _get(api, path, params).json()
        items = page.get(key) if isinstance(page, dict) else None
        for v in items if isinstance(items, list) else []:
            if isinstance(v, dict) and isinstance(v.get("id"), str):
                seen.setdefault(v["id"], _volume(v))
        return page

    paginate(fetch, key, what=key)


def volumes_read() -> dict[str, Any]:
    out: dict[str, Any] = {}
    errors: dict[str, str] = {}
    with _api() as api:
        for field, path, key in VOLUME_LISTS:
            seen: dict[str, dict[str, Any]] = {}
            try:
                _volumes(api, path, key, seen)
                out[field] = list(seen.values())
            except Exception as e:  # not read in full: what was seen, never an empty list
                out[field] = list(seen.values()) or None
                errors[field] = _error(api, e)
    return {**out, "errors": errors}


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else ""
    if cmd == "billing-read":
        print(json.dumps(billing_read(M4_DATA)))  # noqa: F821
    elif cmd == "volumes-read":
        print(json.dumps(volumes_read()))
    else:
        raise SystemExit(f"m4_billing_ops: unknown command {cmd!r}")


if __name__ == "__main__":
    main(sys.argv[1:])
