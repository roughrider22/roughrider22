#!/usr/bin/env python3
"""
scripts/ip_scan.py - Multithreaded Subnet Discovery Utility

Operational Purpose:
Performs rapid ICMP discovery scans across target CIDR subnets without
requiring external binary installations (nmap/fping) or third-party libraries.
Standard library only for maximum portability across jump boxes and bastion hosts.

Field Engineer Notes:
- Concurrency: Defaults to 20 threads. On switches with strict Control Plane
  Policing (CoPP) or stateful firewalls, reduce --workers to 5-10 to avoid
  triggering ICMP rate-limiting false negatives.
- Subnet Sizes: Designed for /24 to /28 management subnets. For /16 enterprise
  ranges, scan specific VLAN slices rather than blasting the whole prefix.
- Point-to-Point Links: Fully supports RFC 3021 /31 subnets without stripping
  the first/last IP as network/broadcast.
"""

import argparse
import ipaddress
import platform
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed


def get_ping_command(ip: str, timeout: float = 1.0) -> list[str]:
    """Build platform-specific ping command arguments.
    
    Field Note: Windows uses milliseconds (-w), Darwin uses milliseconds (-W),
    and Linux iputils uses whole or fractional seconds (-W).
    """
    system = platform.system().lower()
    if system == "windows":
        timeout_ms = int(timeout * 1000)
        return ["ping", "-n", "1", "-w", str(timeout_ms), ip]
    elif system == "darwin":
        timeout_ms = int(timeout * 1000)
        return ["ping", "-c", "1", "-W", str(timeout_ms), ip]
    else:
        # Linux iputils-ping
        timeout_sec = max(1, int(timeout))
        return ["ping", "-c", "1", "-W", str(timeout_sec), ip]


def ping_host(ip: str, timeout: float = 1.0) -> bool:
    """Send a single ICMP echo request to target IP address.
    
    Returns True if target responds with returncode 0, False otherwise.
    """
    cmd = get_ping_command(ip, timeout=timeout)
    try:
        res = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout + 1.0,
        )
        return res.returncode == 0
    except (subprocess.TimeoutExpired, OSError):
        # Host unreachable, dropped packet, or execution timed out
        return False


def get_usable_hosts(cidr: str) -> list[str]:
    """Parse CIDR string and return list of scan targets.
    
    Handles standard subnets, single host /32s, and RFC 3021 /31 point-to-point links.
    """
    network = ipaddress.ip_network(cidr, strict=False)
    # Single host target (/32)
    if network.num_addresses == 1:
        return [str(network.network_address)]
    # Point-to-point router link (/31, RFC 3021 - both IPs usable)
    if network.num_addresses == 2:
        return [str(ip) for ip in network]
    # Standard subnet: strip network and broadcast addresses
    return [str(ip) for ip in network.hosts()]


def scan_network(cidr: str, max_workers: int = 20, timeout: float = 1.0) -> list[str]:
    """Execute concurrent ping sweep across target subnet.
    
    Uses thread pool to prevent sequential ICMP blocking on non-responsive IPs.
    """
    targets = get_usable_hosts(cidr)
    responsive_hosts: list[str] = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_ip = {
            executor.submit(ping_host, ip, timeout): ip for ip in targets
        }
        for future in as_completed(future_to_ip):
            ip = future_to_ip[future]
            try:
                if future.result():
                    responsive_hosts.append(ip)
            except Exception:
                # Catch unexpected thread failures gracefully
                pass

    # Sort numerically by IP integer value for clean reporting
    return sorted(responsive_hosts, key=lambda x: ipaddress.ip_address(x))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Subnet discovery ping sweep (Standard library only)."
    )
    parser.add_argument(
        "cidr",
        help="Target CIDR subnet to scan (e.g., 192.168.1.0/24 or 10.10.0.0/28)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=20,
        help="Worker thread concurrency (default: 20; use 5-10 on rate-limited firewalls)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=1.0,
        help="Ping timeout in seconds (default: 1.0; use 2.0+ on high-latency links)",
    )
    args = parser.parse_args()

    try:
        print(f"[*] Starting subnet sweep: {args.cidr} (Workers: {args.workers}, Timeout: {args.timeout}s)...")
        results = scan_network(args.cidr, max_workers=args.workers, timeout=args.timeout)
    except ValueError as err:
        print(f"[!] Error: Invalid CIDR notation: {err}", file=sys.stderr)
        sys.exit(1)

    print(f"[+] Scan complete: {len(results)} responsive host(s) discovered in {args.cidr}")
    for ip in results:
        print(f"    -> {ip} is UP")


if __name__ == "__main__":
    main()
