"""The playground's mock-reply marker (docs/phase1-contracts.md §5, "Playground keys"):
metadata {loom_mock_reply: "demo"} passes the chat allowlist and reaches the engine
unchanged; the completions endpoint still refuses `metadata`. No servers needed."""

from __future__ import annotations

import json

import pytest

from loom_gateway.request_body import check_params, prepare
from loom_platform.errors import ApiError
from loom_platform.pricing import Price

MARKER = {"loom_mock_reply": "demo"}


def _prepare(data: dict):
    body = json.dumps(data).encode()
    return prepare(
        "chat",
        json.loads(body),
        body_bytes=len(body),
        model_id="m",
        price=Price(77_000, 77_000, 368_000),
        max_context=32768,
        max_tokens_cap=16384,
    )


def test_marker_reaches_the_engine_unchanged():
    data = {"model": "m", "messages": [{"role": "user", "content": "hi"}], "metadata": MARKER}
    check_params("chat", data)
    p = _prepare(data)
    assert json.loads(p.upstream_body)["metadata"] == MARKER
    # The context-fit resend rebuilds the body; the marker stays.
    assert json.loads(p.with_max_tokens(8).upstream_body)["metadata"] == MARKER


def test_completions_still_refuse_metadata():
    with pytest.raises(ApiError) as e:
        check_params("completions", {"model": "m", "prompt": "hi", "metadata": MARKER})
    assert e.value.code == "unsupported_parameter"
