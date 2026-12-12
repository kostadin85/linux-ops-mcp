"""Host health read straight from /proc and /sys, without starting any process.

Every function takes the root directory as a parameter so tests can point it at fake files.
"""

from __future__ import annotations

import shutil
from pathlib import Path


def load_average(proc: str = "/proc") -> dict:
    one, five, fifteen = Path(proc, "loadavg").read_text().split()[:3]
    return {"1m": float(one), "5m": float(five), "15m": float(fifteen)}


def memory(proc: str = "/proc") -> dict:
    values: dict[str, int] = {}
    for line in Path(proc, "meminfo").read_text().splitlines():
        key, _, rest = line.partition(":")
        if key in ("MemTotal", "MemAvailable"):
            values[key] = int(rest.split()[0])  # kB
    total, available = values["MemTotal"], values["MemAvailable"]
    return {
        "total_mib": round(total / 1024),
        "available_mib": round(available / 1024),
        "used_percent": round(100 * (total - available) / total, 1),
    }


def uptime_hours(proc: str = "/proc") -> float:
    seconds = float(Path(proc, "uptime").read_text().split()[0])
    return round(seconds / 3600, 1)


def temperatures(sys_root: str = "/sys") -> list[dict]:
    """Thermal zones the kernel exposes, in degrees Celsius; empty on hosts without any (e.g. most VMs)."""
    zones = []
    for zone in sorted(Path(sys_root, "class", "thermal").glob("thermal_zone*")):
        try:
            millidegrees = int(Path(zone, "temp").read_text().strip())
            kind = Path(zone, "type").read_text().strip()
        except (OSError, ValueError):
            continue
        zones.append({"zone": kind, "celsius": round(millidegrees / 1000, 1)})
    return zones


def disk(path: str = "/") -> dict:
    usage = shutil.disk_usage(path)
    return {
        "path": path,
        "total_gib": round(usage.total / 2**30, 1),
        "free_gib": round(usage.free / 2**30, 1),
        "used_percent": round(100 * usage.used / usage.total, 1),
    }
