"""
tests/test_ip_scan.py - Unit tests for IP scan utility without network dependencies.
"""

import subprocess
import sys
from unittest.mock import MagicMock, patch
import pytest

# Ensure scripts directory is on Python path
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from ip_scan import get_ping_command, get_usable_hosts, ping_host, scan_network


def test_get_usable_hosts_slash_30():
    """Verify /30 subnet expansion excludes network and broadcast."""
    hosts = get_usable_hosts("192.0.2.0/30")
    assert hosts == ["192.0.2.1", "192.0.2.2"]


def test_get_usable_hosts_slash_31():
    """Verify RFC 3021 /31 point-to-point subnet retains both addresses."""
    hosts = get_usable_hosts("192.0.2.0/31")
    assert hosts == ["192.0.2.0", "192.0.2.1"]


def test_get_usable_hosts_slash_32():
    """Verify /32 host route produces single host."""
    hosts = get_usable_hosts("192.0.2.5/32")
    assert hosts == ["192.0.2.5"]


def test_get_usable_hosts_invalid_cidr():
    """Verify ValueError is raised on invalid CIDR string."""
    with pytest.raises(ValueError):
        get_usable_hosts("not-a-valid-cidr")


def test_get_ping_command_linux():
    """Verify Linux ping command flags."""
    with patch("platform.system", return_value="Linux"):
        cmd = get_ping_command("192.0.2.1", timeout=2.0)
        assert cmd == ["ping", "-c", "1", "-W", "2", "192.0.2.1"]


def test_get_ping_command_windows():
    """Verify Windows ping command flags."""
    with patch("platform.system", return_value="Windows"):
        cmd = get_ping_command("192.0.2.1", timeout=1.5)
        assert cmd == ["ping", "-n", "1", "-w", "1500", "192.0.2.1"]


def test_ping_host_success():
    """Verify ping_host returns True when subprocess returns 0."""
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        assert ping_host("192.0.2.1", timeout=1.0) is True
        mock_run.assert_called_once()


def test_ping_host_failure():
    """Verify ping_host returns False when subprocess returns non-zero."""
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=1)
        assert ping_host("192.0.2.1", timeout=1.0) is False


def test_ping_host_timeout_exception():
    """Verify ping_host returns False on subprocess timeout exception."""
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="ping", timeout=1.0)):
        assert ping_host("192.0.2.1", timeout=1.0) is False


def test_scan_network_mocked():
    """Verify scan_network identifies responsive hosts without network activity."""
    def fake_ping(ip, timeout=1.0):
        # Only simulate .1 as responsive
        return ip == "192.0.2.1"

    with patch("ip_scan.ping_host", side_effect=fake_ping):
        active = scan_network("192.0.2.0/30", max_workers=2)
        assert active == ["192.0.2.1"]
