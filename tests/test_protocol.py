"""The tools as an MCP client sees them, through the SDK's in-process transport."""

import asyncio
import json

from mcp import Client

from linux_ops_mcp import server


def run(coro):
    return asyncio.run(coro)


async def list_tools():
    async with Client(server.mcp) as client:
        return (await client.list_tools()).tools


async def call(name, arguments):
    async with Client(server.mcp) as client:
        return await client.call_tool(name, arguments)


def test_exposes_the_five_tools():
    names = {tool.name for tool in run(list_tools())}
    assert names == {"system_health", "list_failed_services", "service_status", "read_logs", "restart_service"}


def test_only_restart_is_marked_as_changing_state():
    tools = {tool.name: tool for tool in run(list_tools())}
    for name, tool in tools.items():
        expected_read_only = name != "restart_service"
        assert tool.annotations.read_only_hint is expected_read_only, name
    assert tools["restart_service"].annotations.destructive_hint is True


def test_a_refused_restart_reaches_the_client_as_a_tool_error(fake_run):
    result = run(call("restart_service", {"unit": "sshd", "reason": "test"}))
    assert result.is_error
    assert "not allowlisted" in result.content[0].text
    assert fake_run.calls == []


def test_no_failed_services_still_reaches_the_client_as_an_answer(fake_run):
    """A healthy host must say "0 failed", not send an empty reply."""
    fake_run.on("systemctl", "list-units", stdout="")
    result = run(call("list_failed_services", {}))
    assert not result.is_error
    assert len(result.content) == 1
    assert json.loads(result.content[0].text) == {"failed_count": 0, "units": []}


def test_the_installed_entry_point_speaks_mcp_over_stdio():
    """Start the server as a separate process, the way Claude Code launches it."""
    import sys

    from mcp import StdioServerParameters

    params = StdioServerParameters(command=sys.executable, args=["-m", "linux_ops_mcp.server"])

    async def go():
        async with Client(params) as client:
            return (await client.list_tools()).tools

    assert len(run(go())) == 5
