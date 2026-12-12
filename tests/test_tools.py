import pytest

from linux_ops_mcp import server

FAILED_UNITS = (
    "demo-app.service loaded failed failed Demo app that fails until its config exists\n"
    "backup.timer     loaded failed failed Nightly backup\n"
)

SHOW_FAILED = (
    "Id=demo-app.service\nDescription=Demo app\nLoadState=loaded\nActiveState=failed\n"
    "SubState=failed\nResult=exit-code\nExecMainStatus=1\nNRestarts=3\n"
)

JOURNAL = "\n".join(
    [
        "2026-12-12T10:00:01+0200 host python3[811]: Traceback (most recent call last):",
        "2026-12-12T10:00:01+0200 host python3[811]: FileNotFoundError: [Errno 2] No such file or directory: '/etc/demo-app/config.json'",
        "2026-12-12T10:00:01+0200 host systemd[1]: demo-app.service: Main process exited, code=exited, status=1/FAILURE",
    ]
)


def test_list_failed_services(fake_run):
    fake_run.on("systemctl", "list-units", stdout=FAILED_UNITS)
    result = server.list_failed_services()
    assert result["failed_count"] == 2
    units = result["units"]
    assert [u["unit"] for u in units] == ["demo-app.service", "backup.timer"]
    assert units[0]["description"] == "Demo app that fails until its config exists"


def test_list_failed_services_when_nothing_failed(fake_run):
    fake_run.on("systemctl", "list-units", stdout="")
    assert server.list_failed_services() == {"failed_count": 0, "units": []}


def test_service_status_parses_properties(fake_run):
    fake_run.on("systemctl", "show", stdout=SHOW_FAILED)
    status = server.service_status("demo-app")
    assert status["ActiveState"] == "failed"
    assert status["NRestarts"] == "3"
    assert fake_run.calls[0][:3] == ["systemctl", "show", "demo-app.service"]


def test_service_status_of_a_missing_unit_is_an_error(fake_run):
    fake_run.on("systemctl", "show", stdout="Id=nope.service\nLoadState=not-found\n")
    with pytest.raises(ValueError, match="does not exist"):
        server.service_status("nope")


def test_unsafe_unit_never_reaches_a_command(fake_run):
    with pytest.raises(ValueError):
        server.service_status("x; reboot")
    assert fake_run.calls == []


def test_read_logs_passes_validated_arguments(fake_run):
    fake_run.on("journalctl", stdout=JOURNAL)
    text = server.read_logs("demo-app", since="30 min ago", lines=10)
    assert "FileNotFoundError" in text
    args = fake_run.calls[0]
    assert args[args.index("--unit") + 1] == "demo-app.service"
    assert args[args.index("--since") + 1] == "30 min ago"
    assert args[args.index("--lines") + 1] == "10"


def test_read_logs_grep_filters_and_scans_further_back(fake_run):
    fake_run.on("journalctl", stdout=JOURNAL)
    text = server.read_logs("demo-app", grep="filenotfound")
    assert text.count("\n") == 0 and "config.json" in text
    args = fake_run.calls[0]
    assert args[args.index("--lines") + 1] == str(server.GREP_SCAN_LINES)


def test_read_logs_caps_the_number_of_lines(fake_run):
    fake_run.on("journalctl", stdout=JOURNAL)
    server.read_logs("demo-app", lines=100_000)
    args = fake_run.calls[0]
    assert args[args.index("--lines") + 1] == str(server.MAX_LOG_LINES)


def test_read_logs_says_when_there_is_nothing(fake_run):
    fake_run.on("journalctl", stdout="")
    assert server.read_logs("demo-app") == "No log entries for demo-app.service since 1 hour ago."


def test_missing_systemd_is_explained(fake_run):
    fake_run.on("systemctl", code=127, stderr="command not found: systemctl")
    with pytest.raises(RuntimeError, match="systemd-based Linux host"):
        server.list_failed_services()


def test_restart_is_refused_unless_allowlisted(fake_run):
    with pytest.raises(PermissionError, match="not allowlisted"):
        server.restart_service("demo-app", reason="config fixed")
    assert fake_run.calls == []


def test_restart_requires_a_reason(fake_run, monkeypatch):
    monkeypatch.setenv("LINUX_OPS_RESTARTABLE", "demo-app")
    with pytest.raises(ValueError, match="reason"):
        server.restart_service("demo-app", reason="  ")
    assert fake_run.calls == []


def test_allowlisted_restart_uses_non_interactive_sudo_and_is_audited(fake_run, monkeypatch, tmp_path):
    monkeypatch.setenv("LINUX_OPS_RESTARTABLE", "demo-app, nginx.service")
    fake_run.on("sudo", "-n", "systemctl", "restart")
    fake_run.on("systemctl", "show", stdout=SHOW_FAILED.replace("ActiveState=failed", "ActiveState=active"))

    status = server.restart_service("demo-app", reason="config file\nrestored")

    assert fake_run.calls[0] == ["sudo", "-n", "systemctl", "restart", "demo-app.service"]
    assert status["ActiveState"] == "active"
    audit = (tmp_path / "audit.log").read_text().strip().split("\t")
    assert audit[1:] == ["restart", "demo-app.service", "exit=0", "config file restored"]


def test_failed_restart_is_still_audited(fake_run, monkeypatch, tmp_path):
    monkeypatch.setenv("LINUX_OPS_RESTARTABLE", "demo-app")
    fake_run.on("sudo", code=1, stderr="sudo: a password is required")
    with pytest.raises(RuntimeError, match="password is required"):
        server.restart_service("demo-app", reason="retry")
    assert "exit=1" in (tmp_path / "audit.log").read_text()
