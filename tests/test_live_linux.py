"""Runs against the real host. Skipped off Linux; runs in CI on ubuntu-latest."""

import sys

import pytest

from linux_ops_mcp import server

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="needs a real Linux host")


def test_system_health_reads_the_real_host():
    report = server.system_health()
    assert report["memory"]["total_mib"] > 0
    assert 0 <= report["disk"]["used_percent"] <= 100


def test_list_failed_services_talks_to_real_systemd():
    result = server.list_failed_services()
    assert result["failed_count"] == len(result["units"])


def test_every_read_only_tool_answers_through_mcp_on_the_real_host():
    """Through the protocol, as an agent sees them: each tool must send exactly one content block."""
    import asyncio
    import json

    from mcp import Client

    calls = {
        "system_health": {},
        "list_failed_services": {},
        "service_status": {"unit": "systemd-journald"},
        "read_logs": {"unit": "systemd-journald", "lines": 5},
    }

    async def go():
        async with Client(server.mcp) as client:
            return {name: await client.call_tool(name, args) for name, args in calls.items()}

    results = asyncio.run(go())
    for name, result in results.items():
        assert not result.is_error, (name, result.content)
        assert len(result.content) == 1, name
    failed = json.loads(results["list_failed_services"].content[0].text)
    assert failed["failed_count"] == len(failed["units"])
