"""Input validation for values that end up on a command line."""

from __future__ import annotations

import re

UNIT_SUFFIXES = (".service", ".socket", ".timer", ".mount", ".target", ".path")

# Must start with a letter or digit, so a value can never be read as an option (e.g. "-H").
_UNIT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9@._:\\-]{0,254}$")

# The subset of journalctl --since formats an agent actually needs.
_SINCE_RE = re.compile(
    r"^(?:"
    r"now|today|yesterday"
    r"|\d{1,5}\s?(?:s|sec|seconds?|m|min|minutes?|h|hours?|d|days?)\s+ago"
    r"|-\d{1,5}\s?(?:s|sec|m|min|h|d)"
    r"|\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?"
    r")$"
)


def unit_name(name: str) -> str:
    """Return a normalised systemd unit name, or raise ValueError."""
    value = name.strip()
    if not _UNIT_RE.fullmatch(value) or ".." in value:
        raise ValueError(f"not a valid systemd unit name: {name!r}")
    if not value.endswith(UNIT_SUFFIXES):
        value += ".service"
    return value


def since(value: str) -> str:
    """Return a journalctl --since value, or raise ValueError."""
    text = value.strip()
    if not _SINCE_RE.fullmatch(text):
        raise ValueError(
            f"unsupported time {value!r}: use e.g. '30 min ago', '2 hours ago', 'today' or '2026-12-12 10:00'"
        )
    return text
