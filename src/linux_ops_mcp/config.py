"""Settings come from environment variables, so the same build runs on any host."""

from __future__ import annotations

import os
from pathlib import Path

from . import validate

RESTARTABLE_ENV = "LINUX_OPS_RESTARTABLE"
AUDIT_LOG_ENV = "LINUX_OPS_AUDIT_LOG"


def restartable_units() -> frozenset[str]:
    """Units the agent may restart, e.g. LINUX_OPS_RESTARTABLE="demo-app,nginx.service".

    Empty by default: restarting nothing is the safe starting point.
    """
    raw = os.environ.get(RESTARTABLE_ENV, "")
    return frozenset(validate.unit_name(item) for item in raw.split(",") if item.strip())


def audit_log_path() -> Path:
    default = Path.home() / ".local" / "state" / "linux-ops-mcp" / "audit.log"
    return Path(os.environ.get(AUDIT_LOG_ENV, default))
