"""MCP tools for diagnosing a systemd-based Linux host."""

from __future__ import annotations

import functools
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import config, health, runner, textutil, validate

MAX_LOG_LINES = 200
GREP_SCAN_LINES = 2000

STATUS_PROPERTIES = (
    "Id",
    "Description",
    "LoadState",
    "ActiveState",
    "SubState",
    "Result",
    "ExecMainStatus",
    "NRestarts",
    "ActiveEnterTimestamp",
    "InactiveEnterTimestamp",
    "FragmentPath",
)

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
CHANGES_STATE = ToolAnnotations(
    read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
)

mcp = MCPServer(
    "linux-ops",
    instructions=(
        "Tools for diagnosing a Linux host that runs systemd. Start with system_health and "
        "list_failed_services, then use service_status and read_logs on the unit in question. "
        "Find the cause in the logs before proposing a fix. Use restart_service only after the "
        "cause is understood, and only for units the operator has allowlisted."
    ),
)


def _systemctl(*args: str) -> runner.Result:
    result = runner.run(["systemctl", *args, "--no-pager"])
    if result.code == 127:
        raise RuntimeError("systemctl not found: this server needs a systemd-based Linux host")
    return result


def system_health() -> dict:
    """CPU load, memory, root disk usage, temperatures and uptime of the host."""
    return {
        "load_average": health.load_average(),
        "memory": health.memory(),
        "disk": health.disk("/"),
        "temperatures": health.temperatures(),
        "uptime_hours": health.uptime_hours(),
    }


def list_failed_services() -> dict:
    """Units that systemd currently reports as failed, with their count (0 when none have failed)."""
    result = _systemctl("list-units", "--failed", "--no-legend", "--plain")
    if not result.ok:
        raise RuntimeError(result.stderr.strip() or "systemctl list-units failed")
    units = []
    for line in result.stdout.splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 4:
            units.append(
                {
                    "unit": parts[0],
                    "load": parts[1],
                    "active": parts[2],
                    "sub": parts[3],
                    "description": parts[4] if len(parts) > 4 else "",
                }
            )
    # Always a single object: the SDK sends a returned list as one content block per item,
    # so an empty list would reach the client as an empty reply instead of "nothing failed".
    return {"failed_count": len(units), "units": units}


def service_status(unit: str) -> dict:
    """State of one systemd unit: active/sub state, last result, exit status and restart count."""
    name = validate.unit_name(unit)
    result = _systemctl("show", name, "--property=" + ",".join(STATUS_PROPERTIES))
    if not result.ok:
        raise RuntimeError(result.stderr.strip() or f"systemctl show {name} failed")
    status = {}
    for line in result.stdout.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            status[key] = value
    if status.get("LoadState") == "not-found":
        raise ValueError(f"unit {name} does not exist on this host")
    return status


def read_logs(unit: str, since: str = "1 hour ago", grep: str | None = None, lines: int = 50) -> str:
    """Recent journal entries for one unit, newest last.

    Args:
        unit: systemd unit, e.g. "nginx" or "nginx.service".
        since: how far back to look, e.g. "30 min ago", "2 hours ago", "today".
        grep: optional case-insensitive text that each returned line must contain.
        lines: how many lines to return (1-200); output is trimmed to protect the context window.
    """
    name = validate.unit_name(unit)
    start = validate.since(since)
    wanted = max(1, min(lines, MAX_LOG_LINES))
    fetch = GREP_SCAN_LINES if grep else wanted

    result = runner.run(
        [
            "journalctl",
            "--unit", name,
            "--since", start,
            "--lines", str(fetch),
            "--output", "short-iso",
            "--no-pager",
            "--quiet",
        ]
    )
    if result.code == 127:
        raise RuntimeError("journalctl not found: this server needs a systemd-based Linux host")
    if not result.ok:
        raise RuntimeError(result.stderr.strip() or f"journalctl failed for {name}")

    text = result.stdout
    if grep:
        needle = grep.lower()
        text = "\n".join(line for line in text.splitlines() if needle in line.lower())
    if not text.strip():
        suffix = f" containing {grep!r}" if grep else ""
        return f"No log entries for {name} since {start}{suffix}."
    return textutil.tail(text, wanted)


def restart_service(unit: str, reason: str) -> dict:
    """Restart an allowlisted systemd unit and return its new status.

    Args:
        unit: the unit to restart; it must be listed in LINUX_OPS_RESTARTABLE.
        reason: why the restart is needed; it is written to the audit log.
    """
    name = validate.unit_name(unit)
    allowed = config.restartable_units()
    if name not in allowed:
        listed = ", ".join(sorted(allowed)) or "none"
        raise PermissionError(f"{name} is not allowlisted for restart (allowlisted: {listed})")
    if not reason.strip():
        raise ValueError("a reason is required for every restart")

    # sudo -n never prompts: without a matching sudoers rule it fails instead of hanging.
    result = runner.run(["sudo", "-n", "systemctl", "restart", name], timeout=60)
    _audit(name, reason, result)
    if not result.ok:
        raise RuntimeError(result.stderr.strip() or f"restart of {name} failed")
    return service_status(name)


def _audit(unit: str, reason: str, result: runner.Result) -> None:
    path = config.audit_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    line = f"{stamp}\trestart\t{unit}\texit={result.code}\t{' '.join(reason.split())}\n"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)


def _explained(func: Callable[..., Any]) -> Callable[..., Any]:
    """Report the failures we expect as ToolError.

    The SDK hides the text of any other exception from the client, so without this the
    agent would only see "Error executing tool" and could not act on the reason.
    """

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except (ValueError, RuntimeError, OSError) as exc:  # OSError covers PermissionError
            raise ToolError(str(exc)) from exc

    return wrapper


for _func, _annotations in (
    (system_health, READ_ONLY),
    (list_failed_services, READ_ONLY),
    (service_status, READ_ONLY),
    (read_logs, READ_ONLY),
    (restart_service, CHANGES_STATE),
):
    mcp.tool(annotations=_annotations)(_explained(_func))


def main() -> None:
    mcp.run()  # stdio


if __name__ == "__main__":
    main()
