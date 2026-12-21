"""The self-explaining reply: a chat request with metadata {loom_mock_reply: "demo"} gets
DEMO_REPLY; every other request is answered exactly as before."""

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from loom_bench.mock.content import DEMO_REPLY, MOCK_REPLY_KEY, MOCK_REPLY_VALUE
from loom_bench.tokenize import SimpleTokenizer

TOK = SimpleTokenizer()
MODEL = "mock-model"
MARKER = {MOCK_REPLY_KEY: MOCK_REPLY_VALUE}
QUESTION = "Say something about the sea."


def body(**extra) -> dict:
    return {
        "model": MODEL,
        "messages": [{"role": "user", "content": QUESTION}],
        "max_tokens": 64,
        **extra,
    }


def counts(usage: dict) -> tuple[int, int, int]:
    # cached_tokens depends on what the prefix cache already holds, not on the request.
    return usage["prompt_tokens"], usage["completion_tokens"], usage["total_tokens"]


def reply(client: httpx.Client, b: dict) -> tuple[str, str, tuple[int, int, int]]:
    data = client.post("/v1/chat/completions", json=b).json()
    choice = data["choices"][0]
    return choice["message"]["content"], choice["finish_reason"], counts(data["usage"])


def stream(client: httpx.Client, b: dict) -> tuple[list[str], str | None, tuple[int, int, int]]:
    pieces: list[str] = []
    finish, usage = None, None
    b = {**b, "stream": True, "stream_options": {"include_usage": True}}
    with client.stream("POST", "/v1/chat/completions", json=b) as r:
        assert r.status_code == 200
        for line in r.iter_lines():
            if not line.startswith("data: {"):
                continue
            event = json.loads(line.removeprefix("data: "))
            for ch in event["choices"]:
                if ch["delta"].get("content"):
                    pieces.append(ch["delta"]["content"])
                finish = ch["finish_reason"] or finish
            usage = event.get("usage") or usage
    assert usage is not None
    return pieces, finish, counts(usage)


def test_contracts_doc_and_web_app_name_the_same_marker():
    root = Path(__file__).resolve().parents[3]
    doc = (root / "docs" / "phase1-contracts.md").read_text(encoding="utf-8")
    assert f'`{{"{MOCK_REPLY_KEY}": "{MOCK_REPLY_VALUE}"}}`' in " ".join(doc.split())
    web = (root / "apps" / "web" / "src" / "lib" / "playground.ts").read_text(encoding="utf-8")
    assert f'{{ {MOCK_REPLY_KEY}: "{MOCK_REPLY_VALUE}" }}' in web


def test_demo_reply_text():
    assert DEMO_REPLY == (
        "This reply comes from a mock engine, not from the model you picked. Everything "
        "around it is real: your playground key, the gateway, the token stream, and the usage "
        "and cost counted for these tokens."
    )
    assert len(TOK.pieces(DEMO_REPLY)) == 42


# Recorded from main at 342ed3b, before the marker existed: the default config's reply
# to body() (64 tokens, cut at max_tokens).
UNMARKED_SHA256 = "e0ebcbaa57ae55df069181ae6c13a9b8175578936097442bfb746437a79fca42"


@pytest.mark.parametrize(
    "metadata",
    [
        None,
        {MOCK_REPLY_KEY: "x"},
        {"other": MOCK_REPLY_VALUE},
        MOCK_REPLY_VALUE,
        {MOCK_REPLY_KEY: 1},
    ],
    ids=["none", "other-value", "other-key", "not-an-object", "not-a-string"],
)
def test_without_the_marker_the_reply_is_unchanged(client, metadata):
    b = body() if metadata is None else body(metadata=metadata)
    text, finish, usage = reply(client, b)
    assert hashlib.sha256(text.encode()).hexdigest() == UNMARKED_SHA256
    assert (finish, usage) == ("length", (17, 64, 81))
    pieces, s_finish, s_usage = stream(client, b)
    assert "".join(pieces) == text and (s_finish, s_usage) == (finish, usage)


def test_marker_streams_the_fixed_reply_and_bills_its_pieces(client):
    plain = reply(client, body())
    text, finish, usage = reply(client, body(metadata=MARKER))
    n = len(TOK.pieces(DEMO_REPLY))
    assert (text, finish) == (DEMO_REPLY, "stop")
    # The marker is not in the prompt: same prompt tokens as the same request without it.
    assert usage == (plain[2][0], n, plain[2][0] + n)
    pieces, s_finish, s_usage = stream(client, body(metadata=MARKER))
    assert "".join(pieces) == DEMO_REPLY and (s_finish, s_usage) == ("stop", usage)
    assert len(pieces) == n  # streamed piece by piece, as a normal reply


def test_marker_reply_is_cut_at_max_tokens(client):
    text, finish, usage = reply(client, body(metadata=MARKER, max_tokens=24))
    assert text == "".join(TOK.pieces(DEMO_REPLY)[:24]) and finish == "length"
    assert usage[1] == 24
    pieces, s_finish, s_usage = stream(client, body(metadata=MARKER, max_tokens=24))
    assert "".join(pieces) == text and (s_finish, s_usage) == ("length", usage)


def test_marker_keeps_tool_calls_and_completions(client):
    tools = [{"type": "function", "function": {"name": "f", "parameters": {"type": "object"}}}]
    data = client.post("/v1/chat/completions", json=body(metadata=MARKER, tools=tools)).json()
    call = data["choices"][0]["message"]["tool_calls"][0]
    assert isinstance(json.loads(call["function"]["arguments"]), dict)  # JSON, not DEMO_REPLY
    comp = {"model": MODEL, "prompt": QUESTION, "max_tokens": 16}
    plain = client.post("/v1/completions", json=comp).json()["choices"][0]["text"]
    marked = client.post("/v1/completions", json={**comp, "metadata": MARKER}).json()
    assert marked["choices"][0]["text"] == plain
