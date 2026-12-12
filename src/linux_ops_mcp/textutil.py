"""Keep tool output small: every character returned ends up in the model's context."""

from __future__ import annotations

MAX_CHARS = 8000


def tail(text: str, max_lines: int, max_chars: int = MAX_CHARS) -> str:
    """Keep the last lines of text (the most recent log entries) within both limits."""
    lines = text.splitlines()
    omitted = max(0, len(lines) - max_lines)
    kept = lines[omitted:]

    while kept and sum(len(line) + 1 for line in kept) > max_chars:
        kept.pop(0)
        omitted += 1

    body = "\n".join(kept)
    if omitted:
        return f"[{omitted} earlier line(s) omitted]\n{body}"
    return body
