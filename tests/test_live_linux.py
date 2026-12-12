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
    assert isinstance(server.list_failed_services(), list)
