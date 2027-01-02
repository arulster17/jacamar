"""`m4_billing_ops`, the script `loom-m4-acceptance` pipes into the poolmgr container for
C0's and C18's reads of RunPod (docs/phase1-m4-spec.md §4, §9 Q16), run here as the
container runs it (`python -` with `M4_DATA` in the program text) through the real
`RunpodApi` behind `httpx.MockTransport`. No network, no RunPod; the key never reaches
stdout, RunPod's numbers keep their exact text, and a read that failed never looks like a
balance or an empty list.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from loom_bench.providers import runpod_api
from loom_devstack import m4_billing_ops, m4_c18
from loom_devstack.m4_session import with_data

SOURCE = (Path(__file__).parents[1] / "src/loom_devstack/m4_billing_ops.py").read_text(
    encoding="utf-8"
)
KEY = "rpa_TESTKEY0123456789abcdefghijklmnopqrstuvwxyzABCD"
FILE_KEY = "rpa_FILEKEY0123456789abcdefghijklmnopqrstuvwxyzABCD"
START = "2026-12-05T13:00:00Z"
DATA = {"start_time": START}
BALANCE_TEXT = '{"balanceAmount":123.0334858118,"billingMode":"PREPAID"}'
# A bill in RunPod's shape, with a made-up pod id.
RECORD_TEXT = (
    '{"cpuAmount":0,"diskAmount":0.007407407276332378,"diskSpaceBilledGb":80,'
    '"endTime":"2026-12-05T14:00:00Z","gpuAmount":0.8145588114857674,"podId":"madeuppod00001",'
    '"startTime":"2026-12-05T13:00:00Z","timeBilledMs":2690286,"totalAmount":0.8219662187620997}'
)
BALANCE = "/v2/billing/balance"
PODS = "/v2/billing/pods"
NETWORK = "/v2/network-volumes"
GLOBAL = "/v2/global-volumes"

Answer = Callable[[httpx.Request], httpx.Response]


def bill(request: httpx.Request) -> httpx.Response:
    """The bill, with the request's own window echoed, as RunPod does."""
    query = {k: request.url.params.get(k) for k in ("bucketSize", "startTime", "endTime")}
    meta = json.dumps({"query": query, "recordCount": 1})
    return httpx.Response(200, text=f'{{"metadata":{meta},"records":[{RECORD_TEXT}]}}')


def text(body: str, status: int = 200) -> Answer:
    return lambda request: httpx.Response(status, text=body)


def page(
    key: str, ids: list[str], *, cursor: str | None = None, more: bool | None = None
) -> dict[str, Any]:
    has_next = cursor is not None if more is None else more
    return {
        key: [{"id": i, "name": f"name-{i}", "userId": "user_madeup"} for i in ids],
        "pagination": {"nextCursor": cursor, "hasNextPage": has_next},
    }


def doc(body: Any) -> Answer:
    return text(json.dumps(body))


def wire(
    monkeypatch: pytest.MonkeyPatch, answers: dict[str, Answer] | None = None
) -> list[httpx.Request]:
    """RunPod's answers by path, good ones unless `answers` says otherwise. Any other path
    (GraphQL's too) fails the test."""
    seen: list[httpx.Request] = []
    table: dict[str, Answer] = {
        BALANCE: text(BALANCE_TEXT),
        PODS: bill,
        NETWORK: doc(page("networkVolumes", [])),
        GLOBAL: doc(page("globalVolumes", [])),
        **(answers or {}),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method != "GET" or request.url.path not in table:
            pytest.fail(f"unexpected call: {request.method} {request.url.path}")
        return table[request.url.path](request)

    real = runpod_api.RunpodApi

    def build(*a: Any, **kw: Any) -> Any:
        return real(*a, transport=httpx.MockTransport(handler), sleep=lambda s: None, **kw)

    monkeypatch.setattr(runpod_api, "RunpodApi", build)
    monkeypatch.setenv("RUNPOD_API_KEY", KEY)
    return seen


@pytest.fixture
def run_ops(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> Callable[..., str]:
    """Runs the piped program and returns its stdout. The key file's path is moved to
    `tmp_path/late-key`, so a test never looks at the real one."""

    def run(argv: list[str], data: Any = None) -> str:
        monkeypatch.setattr(sys, "argv", ["-", *argv])
        source = SOURCE.replace(
            repr(m4_billing_ops.LATE_KEY_PATH).replace("'", '"'),
            json.dumps((tmp_path / "late-key").as_posix()),
        )
        assert source != SOURCE
        capsys.readouterr()
        program = compile(with_data(source, data), "<m4_billing_ops>", "exec")
        exec(program, {"__name__": "__main__"})
        return capsys.readouterr().out

    return run


def test_billing_read_prints_the_balance_and_the_bill_exactly(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str]
) -> None:
    seen = wire(monkeypatch)
    before = m4_billing_ops.next_hour(dt.datetime.now(dt.UTC))
    out = run_ops(["billing-read"], DATA)
    after = m4_billing_ops.next_hour(dt.datetime.now(dt.UTC))
    assert KEY not in out
    assert len(out.splitlines()) == 1
    got = json.loads(out)
    assert set(got) == {"balance", "billing_mode", "billing_pods"}
    assert got["balance"] == "123.0334858118"  # the digits RunPod sent, never a float
    assert got["billing_mode"] == "PREPAID"
    rec = got["billing_pods"]["records"][0]
    assert rec["gpuAmount"] == "0.8145588114857674" and rec["cpuAmount"] == 0
    assert got["billing_pods"]["metadata"]["recordCount"] == 1
    assert [r.url.path for r in seen] == [BALANCE, PODS]
    params = seen[1].url.params
    assert params["bucketSize"] == "hour" and params["startTime"] == START
    assert before <= params["endTime"] <= after  # same-width UTC texts sort as times
    assert all(r.headers["authorization"] == f"Bearer {KEY}" for r in seen)


def test_a_whole_dollar_balance_stays_an_int(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str]
) -> None:
    wire(monkeypatch, {BALANCE: text('{"balanceAmount":0,"billingMode":"PREPAID"}')})
    assert json.loads(run_ops(["billing-read"], DATA))["balance"] == 0


@pytest.mark.parametrize(
    ("now", "want"),
    [
        ("2027-01-02T02:02:10+00:00", "2027-01-02T03:00:00Z"),
        ("2027-01-02T03:00:00+00:00", "2027-01-02T04:00:00Z"),
        ("2026-12-31T23:30:00+00:00", "2027-01-01T00:00:00Z"),
        ("2027-01-01T18:02:10-08:00", "2027-01-02T03:00:00Z"),
    ],
)
def test_next_hour(now: str, want: str) -> None:
    assert m4_billing_ops.next_hour(dt.datetime.fromisoformat(now)) == want


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        {"start_time": None},
        {"start_time": "2026-12-05T01:30:00Z"},
        {"start_time": "2026-12-05T01:00:00Z\n"},
        {"start_time": "2026-12-05T01:00:00+00:00"},
    ],
)
def test_billing_read_needs_a_start_cut_to_the_hour(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str], data: Any
) -> None:
    seen = wire(monkeypatch)
    with pytest.raises(SystemExit, match="start_time"):
        run_ops(["billing-read"], data)
    assert seen == []


@pytest.mark.parametrize(
    ("body", "match"),
    [
        ('{"balanceAmount":1.5,"billingMode":"POSTPAID"}', "billingMode 'POSTPAID', not PREPAID"),
        ('{"balanceAmount":1.5}', "billingMode None, not PREPAID"),
        ('{"billingMode":"PREPAID"}', "no balanceAmount"),
        ('{"balanceAmount":null,"billingMode":"PREPAID"}', "no balanceAmount"),
        ('{"balanceAmount":true,"billingMode":"PREPAID"}', "no balanceAmount"),
        ('{"balanceAmount":NaN,"billingMode":"PREPAID"}', "no balanceAmount"),
        ("[]", "not a JSON object"),
    ],
)
def test_a_balance_that_is_not_prepaid_or_has_no_amount_is_refused(
    monkeypatch: pytest.MonkeyPatch,
    run_ops: Callable[..., str],
    capsys: pytest.CaptureFixture[str],
    body: str,
    match: str,
) -> None:
    wire(monkeypatch, {BALANCE: text(body)})
    with pytest.raises(SystemExit, match=match):
        run_ops(["billing-read"], DATA)
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "body",
    [
        {"metadata": {"query": {"endTime": "2026-12-06T00:00:00Z"}}, "records": []},
        {"metadata": {"query": {}}, "records": []},
        {"metadata": None, "records": []},
        {"records": []},
        [],
    ],
)
def test_a_bill_cut_at_its_end_is_no_bill_and_keeps_the_balance(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str], body: Any
) -> None:
    wire(monkeypatch, {PODS: doc(body)})
    got = json.loads(run_ops(["billing-read"], DATA))
    assert got["balance"] == "123.0334858118" and got["billing_pods"] is None
    assert "billing/pods: asked for a bill to" in got["billing_error"]


@pytest.mark.parametrize(("status", "calls"), [(400, 2), (500, 1 + runpod_api.RETRIES)])
def test_a_failed_bill_keeps_the_balance_and_never_looks_like_a_bill(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str], status: int, calls: int
) -> None:
    seen = wire(monkeypatch, {PODS: text(json.dumps({"detail": f"no {KEY}"}), status)})
    out = run_ops(["billing-read"], DATA)
    got = json.loads(out)
    assert KEY not in out and len(seen) == calls
    assert set(got) == {"balance", "billing_mode", "billing_pods", "billing_error"}
    assert got["balance"] == "123.0334858118" and got["billing_pods"] is None
    assert got["billing_error"].startswith("RunpodApiError: ")
    now = dt.datetime(2026, 12, 5, 15, tzinfo=dt.UTC)
    read = m4_c18.parse_read(got, at=now, pods=set(), known=set(), since=now)
    assert read.balance == Decimal("123.0334858118")
    assert not m4_c18.settled(read.balance, read)
    assert got["billing_error"] in read.problems[0]


@pytest.mark.parametrize(
    ("path", "status", "calls"),
    # a 401 is final; a 500 is tried RETRIES times, then fails
    [(BALANCE, 401, 1), (BALANCE, 500, runpod_api.RETRIES)],
)
def test_a_failed_balance_fails_the_read(
    monkeypatch: pytest.MonkeyPatch,
    run_ops: Callable[..., str],
    capsys: pytest.CaptureFixture[str],
    path: str,
    status: int,
    calls: int,
) -> None:
    seen = wire(monkeypatch, {path: text(json.dumps({"detail": f"no {KEY}"}), status)})
    with pytest.raises(runpod_api.RunpodApiError) as e:
        run_ops(["billing-read"], DATA)
    assert e.value.status == status and KEY not in str(e.value)
    assert len(seen) == calls
    assert capsys.readouterr().out == ""


def test_volumes_read_lists_every_page(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str]
) -> None:
    def pages(key: str, first: str, second: str) -> Answer:
        def answer(request: httpx.Request) -> httpx.Response:
            if "cursor" not in request.url.params:
                return httpx.Response(200, json=page(key, [first], cursor="next-1"))
            return httpx.Response(200, json=page(key, [second]))

        return answer

    seen = wire(
        monkeypatch,
        {
            NETWORK: pages("networkVolumes", "vol-n1", "vol-n2"),
            GLOBAL: pages("globalVolumes", "vol-g1", "vol-g2"),
        },
    )
    out = run_ops(["volumes-read"])
    assert KEY not in out and "user_madeup" not in out
    assert json.loads(out) == {
        "network_volumes": [
            {"id": "vol-n1", "name": "name-vol-n1"},
            {"id": "vol-n2", "name": "name-vol-n2"},
        ],
        "global_volumes": [
            {"id": "vol-g1", "name": "name-vol-g1"},
            {"id": "vol-g2", "name": "name-vol-g2"},
        ],
        "errors": {},
    }
    limit = str(runpod_api.LIST_LIMIT)
    assert [(r.url.path, dict(r.url.params)) for r in seen] == [
        (NETWORK, {"limit": limit}),
        (NETWORK, {"limit": limit, "cursor": "next-1"}),
        (GLOBAL, {"limit": limit}),
        (GLOBAL, {"limit": limit, "cursor": "next-1"}),
    ]


def test_empty_volume_lists_and_a_volume_without_a_name(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str]
) -> None:
    unnamed = {**page("globalVolumes", []), "globalVolumes": [{"id": "vol-g1", "name": 7}]}
    wire(monkeypatch, {GLOBAL: doc(unnamed)})
    assert json.loads(run_ops(["volumes-read"])) == {
        "network_volumes": [],
        "global_volumes": [{"id": "vol-g1", "name": None}],
        "errors": {},
    }


@pytest.mark.parametrize(
    "body",
    [
        {"networkVolumes": []},
        {"networkVolumes": [], "pagination": {"next": None, "more": False}},
        page("networkVolumes", [], more=True),
        {"networkVolumes": ["vol-n1", {"name": "no id"}], "pagination": {}},
        {"volumes": [], "pagination": {"nextCursor": None, "hasNextPage": False}},
        [],
    ],
)
def test_an_unknown_page_shape_is_a_failed_list(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str], body: Any
) -> None:
    wire(monkeypatch, {NETWORK: doc(body), GLOBAL: doc(page("globalVolumes", ["vol-g1"]))})
    got = json.loads(run_ops(["volumes-read"]))
    assert got["network_volumes"] is None
    assert got["errors"].keys() == {"network_volumes"}
    assert got["errors"]["network_volumes"].startswith("ListingError: ")
    assert got["global_volumes"] == [{"id": "vol-g1", "name": "name-vol-g1"}]


@pytest.mark.parametrize("second", ["500", "no pagination", "the first page again"])
def test_a_volume_seen_before_an_error_is_kept_with_the_error(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str], second: str
) -> None:
    first = page("networkVolumes", ["vol-n1"], cursor="next-1")

    def pages(request: httpx.Request) -> httpx.Response:
        if "cursor" not in request.url.params or second == "the first page again":
            return httpx.Response(200, json=first)
        return (
            httpx.Response(500, text=f"no {KEY}")
            if second == "500"
            else httpx.Response(200, json={"networkVolumes": [{"id": "vol-n2"}]})
        )

    wire(monkeypatch, {NETWORK: pages})
    out = run_ops(["volumes-read"])
    got = json.loads(out)
    assert KEY not in out and "user_madeup" not in out
    want = [{"id": "vol-n1", "name": "name-vol-n1"}]
    if second == "no pagination":
        want.append({"id": "vol-n2", "name": None})
    assert got["network_volumes"] == want
    assert got["errors"].keys() == {"network_volumes"} and got["global_volumes"] == []


@pytest.mark.parametrize(
    ("path", "failed", "other"),
    [
        (NETWORK, "network_volumes", "global_volumes"),
        (GLOBAL, "global_volumes", "network_volumes"),
    ],
)
@pytest.mark.parametrize("answer", [text(f'{{"detail":"no {KEY}"}}', 403), text("not json")])
def test_one_list_failing_does_not_hide_the_other(
    monkeypatch: pytest.MonkeyPatch,
    run_ops: Callable[..., str],
    path: str,
    failed: str,
    other: str,
    answer: Answer,
) -> None:
    answers = {
        NETWORK: doc(page("networkVolumes", ["vol-1"])),
        GLOBAL: doc(page("globalVolumes", ["vol-1"])),
        path: answer,
    }
    wire(monkeypatch, answers)
    out = run_ops(["volumes-read"])
    got = json.loads(out)
    assert KEY not in out
    assert got[failed] is None and got["errors"].keys() == {failed}
    assert got[other] == [{"id": "vol-1", "name": "name-vol-1"}]


@pytest.mark.parametrize("argv", [["billing-read"], ["volumes-read"]])
def test_the_key_comes_from_the_environment_then_the_file(
    monkeypatch: pytest.MonkeyPatch,
    run_ops: Callable[..., str],
    tmp_path: Path,
    argv: list[str],
) -> None:
    seen = wire(monkeypatch)

    def sent() -> set[str]:
        keys = {r.headers["authorization"] for r in seen}
        seen.clear()
        return keys

    key_file = tmp_path / "late-key"
    key_file.write_text(FILE_KEY + "\n", encoding="utf-8")
    run_ops(argv, DATA)
    assert sent() == {f"Bearer {KEY}"}
    monkeypatch.delenv("RUNPOD_API_KEY")
    assert FILE_KEY not in run_ops(argv, DATA)
    assert sent() == {f"Bearer {FILE_KEY}"}
    key_file.write_text("\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="RUNPOD_API_KEY is not set"):
        run_ops(argv, DATA)
    key_file.unlink()
    with pytest.raises(SystemExit, match=r"RUNPOD_API_KEY is not set .* there is no .*late-key"):
        run_ops(argv, DATA)
    assert seen == []


def test_an_unknown_command_is_refused(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str]
) -> None:
    seen = wire(monkeypatch)
    for argv in (["balance"], []):
        with pytest.raises(SystemExit, match="unknown command"):
            run_ops(argv, DATA)
    assert seen == []


def test_the_driver_reads_what_the_script_prints(
    monkeypatch: pytest.MonkeyPatch, run_ops: Callable[..., str]
) -> None:
    """`m4_c18` and this script together, with no fake of either: the start the driver sends
    is one the script takes, and the driver finds every field it needs in the output."""
    wire(monkeypatch, {GLOBAL: text("{}", 403), NETWORK: doc(page("networkVolumes", ["vol1"]))})

    def module(name: str, *args: str, data: Any = None, timeout: float = 0) -> str:
        assert name == "m4_billing_ops"
        return run_ops(list(args), data)

    now = dt.datetime(2026, 12, 5, 15, tzinfo=dt.UTC)
    ctx: Any = SimpleNamespace(
        poolmgr=SimpleNamespace(module=module), clock=SimpleNamespace(now=lambda: now)
    )
    pods = {"madeuppod00001"}
    since = dt.datetime(2026, 12, 5, 13, 20, tzinfo=dt.UTC)
    read, _ = m4_c18.read_once(ctx, pods=pods, known=pods, since=since)
    assert read.problems == [] and read.unknown == {}
    assert read.balance == Decimal("123.0334858118")
    assert read.billed == Decimal("0.8145588114857674") + Decimal("0.007407407276332378")
    volumes = m4_c18.volumes_once(ctx)
    assert volumes.network == [{"id": "vol1", "name": "name-vol1"}]
    assert volumes.global_ is None and not volumes.complete
    assert len(volumes.errors) == 1 and volumes.errors[0].startswith("global_volumes: ")
    assert volumes.found == ["network volumes: [{'id': 'vol1', 'name': 'name-vol1'}]"]
