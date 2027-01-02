"""`CLAUDE.md` must not grow back without anyone noticing.

Reads one file: no network, no services.
"""

from __future__ import annotations

from pathlib import Path

CLAUDE_MD = Path(__file__).resolve().parents[3] / "CLAUDE.md"

# Who needs it: every session loads the whole file, so its size is paid for each time.
# Why a limit at all: the file grew back after earlier cuts.
# Where the number comes from: twice the file's size when the short file was written,
# which was 22,261 bytes with LF line ends.
# It is a loose backstop against runaway growth, not a target: normal rule changes should
# never reach it. Changing it is the owner's decision.
LIMIT_BYTES = 44522


def lf_bytes(path: Path) -> bytes:
    """The file with LF line ends, so that a Windows checkout counts the same as CI."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def test_claude_md_is_within_its_size_limit() -> None:
    size = len(lf_bytes(CLAUDE_MD))
    assert size <= LIMIT_BYTES, (
        f"CLAUDE.md is {size} bytes (with LF line ends); the limit is {LIMIT_BYTES}. "
        "Cut text that is no longer a rule, or move a long procedure to docs/rules/, "
        "or ask the owner to raise the limit."
    )


def test_claude_md_is_the_file_measured() -> None:
    assert lf_bytes(CLAUDE_MD).startswith(b"# CLAUDE.md\n")
