from pathlib import Path

from linux_ops_mcp import health


def make_proc(root: Path) -> str:
    proc = root / "proc"
    proc.mkdir()
    (proc / "loadavg").write_text("0.52 0.58 0.61 1/456 12345\n")
    (proc / "meminfo").write_text(
        "MemTotal:        3884512 kB\nMemFree:          912340 kB\nMemAvailable:    2942384 kB\n"
    )
    (proc / "uptime").write_text("90000.00 350000.00\n")
    return str(proc)


def make_thermal(root: Path) -> str:
    zone = root / "sys" / "class" / "thermal" / "thermal_zone0"
    zone.mkdir(parents=True)
    (zone / "temp").write_text("48250\n")
    (zone / "type").write_text("cpu-thermal\n")
    return str(root / "sys")


def test_load_average(tmp_path):
    assert health.load_average(make_proc(tmp_path)) == {"1m": 0.52, "5m": 0.58, "15m": 0.61}


def test_memory(tmp_path):
    mem = health.memory(make_proc(tmp_path))
    assert mem == {"total_mib": 3793, "available_mib": 2873, "used_percent": 24.3}


def test_uptime(tmp_path):
    assert health.uptime_hours(make_proc(tmp_path)) == 25.0


def test_temperatures(tmp_path):
    assert health.temperatures(make_thermal(tmp_path)) == [{"zone": "cpu-thermal", "celsius": 48.2}]


def test_no_thermal_zones_is_an_empty_list(tmp_path):
    assert health.temperatures(str(tmp_path)) == []
