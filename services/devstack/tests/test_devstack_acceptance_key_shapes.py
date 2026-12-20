"""The M1 driver's key shapes follow `loom_platform.apikeys` (the owner's decision 1 of
2026-12-20: `jac_sk_` keys only): the key read off the dashboard (`create_key`, M1 items
0, b, d, e, h and M3's), item h's needle (the stored prefix) and item j's unknown key
(well-formed, so it is refused at the lookup, not at the format check)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

from loom_devstack import acceptance as m1
from loom_platform import apikeys


class FakeBrowser:
    def __init__(self, text: str) -> None:
        self.text = text

    def submit(self, path: str, match: Any, values: dict[str, str]) -> Any:
        return SimpleNamespace(status_code=200, text=self.text)


def page(key: str) -> str:
    return f'<p>Copy it now</p><code data-testid="new-key" class="k">{key}</code>'


def test_create_key_reads_a_new_key_of_the_current_format() -> None:
    key = apikeys.generate_api_key().plaintext
    assert m1.create_key(cast(m1.Browser, FakeBrowser(page(key))), "acceptance") == key


def test_create_key_takes_no_old_loom_key() -> None:
    old = "loom_sk_" + "A" * 12 + "_" + "B" * 40
    with pytest.raises(m1.AcceptanceError, match="no key shown"):
        m1.create_key(cast(m1.Browser, FakeBrowser(page(old))), "acceptance")


def test_item_h_needle_is_the_stored_prefix() -> None:
    """Item h slices `a_key[: apikeys.PREFIX_LEN]`: exactly `api_keys.prefix`, the text
    the dashboard shows, without the `_` after it."""
    k = apikeys.generate_api_key()
    assert k.plaintext[: apikeys.PREFIX_LEN] == k.prefix == apikeys.key_prefix(k.plaintext)
    assert not k.prefix.endswith("_")


def test_item_j_unknown_key_is_well_formed() -> None:
    unknown = m1.unknown_well_formed_key()
    assert apikeys.is_well_formed(unknown) and len(unknown) == apikeys.KEY_LEN
    assert unknown.startswith(apikeys.KEY_TAG)
    apikeys.hash_api_key(unknown)  # passes the format check: refused at the lookup
