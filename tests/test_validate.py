import pytest

from linux_ops_mcp import validate


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("nginx", "nginx.service"),
        ("nginx.service", "nginx.service"),
        (" demo-app ", "demo-app.service"),
        ("getty@tty1.service", "getty@tty1.service"),
        ("backup.timer", "backup.timer"),
    ],
)
def test_accepts_unit_names(given, expected):
    assert validate.unit_name(given) == expected


@pytest.mark.parametrize(
    "bad",
    ["", "nginx; rm -rf /", "-H", "--all", "a b", "../etc/passwd", "x..service", "$(reboot)", "nginx|cat"],
)
def test_rejects_unsafe_unit_names(bad):
    with pytest.raises(ValueError):
        validate.unit_name(bad)


@pytest.mark.parametrize(
    "ok", ["1 hour ago", "30 min ago", "2 hours ago", "today", "yesterday", "-15min", "2026-12-12", "2026-12-12 10:00"]
)
def test_accepts_since_values(ok):
    assert validate.since(ok) == ok


@pytest.mark.parametrize("bad", ["", "1 hour ago; reboot", "$(id)", "--until now", "last week"])
def test_rejects_since_values(bad):
    with pytest.raises(ValueError):
        validate.since(bad)
