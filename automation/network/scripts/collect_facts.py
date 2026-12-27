#!/usr/bin/env python3
"""
scripts/collect_facts.py - Collect 'show version' facts from Cisco IOS devices using Netmiko.
Writes device hostname, model, software version, uptime, and serial number to CSV.
"""

import argparse
import csv
import os
import re
import sys
from typing import Any, Dict, List

try:
    from netmiko import ConnectHandler
    NETMIKO_AVAILABLE = True
except ImportError:
    ConnectHandler = None
    NETMIKO_AVAILABLE = False


def parse_show_version(raw_output: str) -> Dict[str, str]:
    """Parse key operational facts from Cisco IOS 'show version' output."""
    facts = {
        "hostname": "unknown",
        "model": "unknown",
        "os_version": "unknown",
        "uptime": "unknown",
        "serial": "unknown",
    }

    # Hostname and uptime
    uptime_match = re.search(r"(\S+)\s+uptime is\s+(.+)", raw_output)
    if uptime_match:
        facts["hostname"] = uptime_match.group(1)
        facts["uptime"] = uptime_match.group(2).strip()

    # Cisco IOS version
    version_match = re.search(r"Cisco IOS Software,.*Version\s+([^,\s]+)", raw_output)
    if version_match:
        facts["os_version"] = version_match.group(1)
    else:
        alt_version = re.search(r"Version\s+([0-9A-Za-z\.\(\)]+)", raw_output)
        if alt_version:
            facts["os_version"] = alt_version.group(1)

    # Hardware Model
    model_match = re.search(r"[Cc]isco\s+([A-Za-z0-9\-/\.]+)\s+\(revision", raw_output)
    if model_match:
        facts["model"] = model_match.group(1)
    else:
        alt_model = re.search(r"Model Number\s*:\s*([A-Za-z0-9\-/\.]+)", raw_output)
        if alt_model:
            facts["model"] = alt_model.group(1)

    # Processor / System Serial Number
    serial_match = re.search(r"Processor board ID\s+([A-Za-z0-9]+)", raw_output)
    if serial_match:
        facts["serial"] = serial_match.group(1)
    else:
        alt_serial = re.search(r"System Serial Number\s*:\s*([A-Za-z0-9]+)", raw_output)
        if alt_serial:
            facts["serial"] = alt_serial.group(1)

    return facts


def collect_device_facts(device_params: Dict[str, Any]) -> Dict[str, str]:
    """Connect to a device using Netmiko and collect 'show version' facts."""
    if not NETMIKO_AVAILABLE or ConnectHandler is None:
        raise RuntimeError("netmiko package is required to connect to live network devices.")

    with ConnectHandler(**device_params) as connection:
        connection.enable()
        prompt = connection.find_prompt()
        hostname = prompt.strip("#>")
        raw_output = connection.send_command("show version")
        facts = parse_show_version(raw_output)
        if facts["hostname"] == "unknown" and hostname:
            facts["hostname"] = hostname
        facts["ip"] = device_params.get("host", "unknown")
        return facts


def write_facts_csv(facts_list: List[Dict[str, str]], output_file: str) -> None:
    """Write inventory facts list to a CSV file."""
    fieldnames = ["hostname", "ip", "model", "os_version", "uptime", "serial"]
    with open(output_file, mode="w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for facts in facts_list:
            writer.writerow({k: facts.get(k, "unknown") for k in fieldnames})


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Collect Cisco IOS 'show version' facts to CSV via Netmiko."
    )
    parser.add_argument(
        "--output",
        default="device_inventory.csv",
        help="Path for output CSV file (default: device_inventory.csv)",
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Generate sample CSV from lab demonstration data without live hardware.",
    )
    parser.add_argument(
        "--host",
        help="Target device IP address or hostname for live collection",
    )
    parser.add_argument(
        "--username",
        help="SSH username for live collection",
    )
    parser.add_argument(
        "--device-type",
        default="cisco_ios",
        help="Netmiko device type (default: cisco_ios)",
    )
    args = parser.parse_args()

    if args.sample:
        print("[*] Running in demonstration mode (RFC 5737 documentation prefix 192.0.2.0/24)...")
        sample_output = """
rtr01.lab uptime is 42 weeks, 3 days, 14 hours, 22 minutes
Cisco IOS Software, C2900 Software (C2900-UNIVERSALK9-M), Version 15.7(3)M4a, RELEASE SOFTWARE (fc1)
Cisco CISCO2911/K9 (revision 1.0) with 991232K/57344K bytes of memory.
Processor board ID FJC0000A000
"""
        facts = parse_show_version(sample_output)
        facts["ip"] = "192.0.2.1"
        write_facts_csv([facts], args.output)
        print(f"[+] Fact collection exported to {args.output}")
        return

    if args.host:
        if not args.username:
            print("[-] Error: --username is required when --host is specified.", file=sys.stderr)
            sys.exit(1)
        password = os.environ.get("CISCO_PASSWORD")
        enable_password = os.environ.get("CISCO_ENABLE_PASSWORD")
        if not password:
            print("[-] Error: CISCO_PASSWORD environment variable is not set.", file=sys.stderr)
            sys.exit(1)
        device_params: Dict[str, Any] = {
            "device_type": args.device_type,
            "host": args.host,
            "username": args.username,
            "password": password,
        }
        if enable_password:
            device_params["secret"] = enable_password

        facts = collect_device_facts(device_params)
        write_facts_csv([facts], args.output)
        print(f"[+] Fact collection exported to {args.output}")
        return

    print("[-] Please specify either --sample or live connection parameters (--host, --username).", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
