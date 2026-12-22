"""
tests/test_collect_facts.py - Unit tests for Cisco IOS fact collection utility.
"""

import csv
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from collect_facts import (
    parse_show_version,
    collect_device_facts,
    write_facts_csv,
)

SAMPLE_2911 = """
rtr01.lab uptime is 42 weeks, 3 days, 14 hours, 22 minutes
Cisco IOS Software, C2900 Software (C2900-UNIVERSALK9-M), Version 15.7(3)M4a, RELEASE SOFTWARE (fc1)
Cisco CISCO2911/K9 (revision 1.0) with 991232K/57344K bytes of memory.
Processor board ID FJC0000A000
"""

SAMPLE_3750 = """
sw01.lab uptime is 12 weeks, 1 day, 2 hours
Cisco IOS Software, C3750E Software (C3750E-UNIVERSALK9-M), Version 15.2(4)E7
Model Number                    : WS-C3750X-48P
System Serial Number            : FDO1834A1BC
"""


def test_parse_show_version_standard():
    facts = parse_show_version(SAMPLE_2911)
    assert facts["hostname"] == "rtr01.lab"
    assert facts["os_version"] == "15.7(3)M4a"
    assert facts["uptime"] == "42 weeks, 3 days, 14 hours, 22 minutes"
    assert facts["serial"] == "FJC0000A000"
    assert facts["model"] == "CISCO2911/K9"


def test_parse_show_version_alt_syntax():
    facts = parse_show_version(SAMPLE_3750)
    assert facts["hostname"] == "sw01.lab"
    assert facts["model"] == "WS-C3750X-48P"
    assert facts["serial"] == "FDO1834A1BC"


def test_parse_show_version_empty():
    facts = parse_show_version("")
    assert facts == {
        "hostname": "unknown",
        "model": "unknown",
        "os_version": "unknown",
        "uptime": "unknown",
        "serial": "unknown",
    }


def test_write_facts_csv(tmp_path):
    output_file = tmp_path / "test_inventory.csv"
    data = [{
        "hostname": "rtr01.lab",
        "ip": "192.0.2.1",
        "model": "CISCO2911/K9",
        "os_version": "15.7(3)M4a",
        "uptime": "42 weeks",
        "serial": "FJC0000A000",
    }]
    write_facts_csv(data, str(output_file))
    assert output_file.exists()

    with open(output_file, mode="r", encoding="utf-8") as f:
        reader = list(csv.DictReader(f))
        assert len(reader) == 1
        assert reader[0]["hostname"] == "rtr01.lab"
        assert reader[0]["serial"] == "FJC0000A000"


def test_collect_device_facts_mocked():
    fake_conn = MagicMock()
    fake_conn.find_prompt.return_value = "rtr01.lab#"
    fake_conn.send_command.return_value = SAMPLE_2911

    with patch("collect_facts.NETMIKO_AVAILABLE", True), \
         patch("collect_facts.ConnectHandler") as mock_connect:
        mock_connect.return_value.__enter__.return_value = fake_conn

        device_params = {"host": "192.0.2.1", "device_type": "cisco_ios"}
        facts = collect_device_facts(device_params)

        assert facts["ip"] == "192.0.2.1"
        assert facts["hostname"] == "rtr01.lab"
        fake_conn.enable.assert_not_called()
        fake_conn.send_command.assert_called_once_with("show version")


def test_live_cli_uses_verified_ssh(monkeypatch, tmp_path):
    import collect_facts as cli
    out = tmp_path / "inventory.csv"
    monkeypatch.setattr(sys, "argv", ["collect_facts", "--host", "192.0.2.1",
                                    "--username", "lab", "--output", str(out)])
    monkeypatch.setenv("IOS_PASSWORD", "fixture")
    monkeypatch.setattr(cli, "NETMIKO_AVAILABLE", True)
    with patch.object(cli, "collect_device_facts", return_value={"hostname": "lab"}) as collect:
        cli.main()
    args = collect.call_args.args[0]
    assert args["host"] == "192.0.2.1" and args["username"] == "lab"
    assert args["ssh_strict"] and args["system_host_keys"]
    assert "lab" in out.read_text()


def test_live_cli_never_substitutes_demo(monkeypatch, tmp_path):
    import pytest
    import collect_facts as cli
    out = tmp_path / "inventory.csv"
    monkeypatch.setattr(sys, "argv", ["collect_facts", "--host", "192.0.2.1",
                                    "--username", "lab", "--output", str(out)])
    monkeypatch.delenv("IOS_PASSWORD", raising=False)
    for available in (True, False):
        monkeypatch.setattr(cli, "NETMIKO_AVAILABLE", available)
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == 2
        assert not out.exists()
