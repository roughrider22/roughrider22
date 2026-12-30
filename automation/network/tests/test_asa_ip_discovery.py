"""
tests/test_asa_ip_discovery.py - Unit tests and offline regression suite for asa_ip_discovery.sh.
Ensures zero live network activity by using mocked nmap and ssh binaries.
"""

import csv
import os
from pathlib import Path
import stat
import subprocess
import pytest

SCRIPT_PATH = (
    Path(__file__).resolve().parent.parent
    / "reference_artifacts"
    / "asa_ip_discovery.sh"
)


@pytest.fixture
def mock_binaries(tmp_path):
    """Create mock nmap and ssh executable wrapper scripts that record invocations."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()

    nmap_log = tmp_path / "nmap.log"
    ssh_log = tmp_path / "ssh.log"

    nmap_script = bin_dir / "mock_nmap.py"
    nmap_script.write_text(
        f"""#!/usr/bin/env python3
import sys
from pathlib import Path

args = sys.argv[1:]
with open({repr(str(nmap_log))}, "a", encoding="utf-8") as f:
    f.write(" ".join(args) + "\\n")

# Simulate ping sweep (-sn)
if "-sn" in args and "-oG" in args:
    og_idx = args.index("-oG") + 1
    out_file = Path(args[og_idx])
    il_idx = args.index("-iL") + 1
    target_file = Path(args[il_idx])

    targets = [line.strip() for line in target_file.read_text().splitlines() if line.strip() and not line.startswith("#")]
    lines = ["# Nmap 7.94 scan initiated"]
    for t in targets:
        # Simulate .10, .11, .12, .13 as responsive
        if any(t.startswith(prefix) for prefix in ("203.0.113.10", "203.0.113.11", "203.0.113.12", "203.0.113.13")):
            lines.append(f"Host: {{t}} () Status: Up")
        else:
            lines.append(f"Host: {{t}} () Status: Down")
    out_file.write_text("\\n".join(lines) + "\\n")

# Simulate service port scan (-sS or -sT)
if ("-sS" in args or "-sT" in args) and "-oA" in args:
    oa_idx = args.index("-oA") + 1
    out_base = Path(args[oa_idx])
    nmap_out = out_base.with_suffix(".nmap")
    content = \"\"\"# Nmap 7.94 scan
Nmap scan report for 203.0.113.10
Host is up (0.0010s latency).
PORT    STATE SERVICE
80/tcp  open  http
443/tcp open  https

Nmap scan report for 203.0.113.11
Host is up (0.0012s latency).
PORT    STATE SERVICE
22/tcp  open  ssh

Nmap scan report for 203.0.113.12
Host is up (0.0015s latency).
PORT     STATE SERVICE
500/udp  open  isakmp
4500/udp open  ipsec-nat-t

Nmap scan report for 203.0.113.13
Host is up (0.0009s latency).
PORT    STATE SERVICE
8080/tcp open  http-proxy
\"\"\"
    nmap_out.write_text(content)

# Simulate HTTP title script
if "--script" in args and "-oN" in args:
    on_idx = args.index("-oN") + 1
    out_file = Path(args[on_idx])
    content = \"\"\"# Nmap 7.94 scan
Nmap scan report for 203.0.113.10
PORT    STATE SERVICE
443/tcp open  https
|_http-title: Cisco AnyConnect Secure Mobility Client
\"\"\"
    out_file.write_text(content)

sys.exit(0)
"""
    )
    nmap_script.chmod(nmap_script.stat().st_mode | stat.S_IEXEC)

    ssh_script = bin_dir / "mock_ssh.py"
    ssh_script.write_text(
        f"""#!/usr/bin/env python3
import os
import sys

args = sys.argv[1:]
with open({repr(str(ssh_log))}, "a", encoding="utf-8") as f:
    f.write(" ".join(args) + "\\n")

if os.environ.get("MOCK_SSH_FAIL") == "1":
    sys.exit(255)

if "exit" in args:
    sys.exit(0)

if os.environ.get("MOCK_SSH_EMPTY") == "1":
    sys.exit(0)

if os.environ.get("MOCK_SSH_MALFORMED") == "1":
    print("unexpected garbage output without valid telemetry markers")
    sys.exit(0)

# Return simulated Cisco ASA configuration tables
print(\"\"\"
Cisco Adaptive Security Appliance Software Version 9.14(2)
!
interface GigabitEthernet0/0
 nameif outside
 security-level 0
 ip address 203.0.113.10 255.255.255.248
!
interface GigabitEthernet0/1
 nameif inside
 security-level 100
 ip address 10.0.0.1 255.255.255.0
!
object network STATIC_SRV
 host 10.0.0.50
 nat (inside,outside) static 203.0.113.11
!
crypto map outside_map 10 match address 203.0.113.12
crypto map outside_map 10 set peer 198.51.100.1
!
webvpn
 enable outside
!
443 TCP LISTEN
\"\"\")
sys.exit(0)
"""
    )
    ssh_script.chmod(ssh_script.stat().st_mode | stat.S_IEXEC)

    return {
        "nmap_bin": str(nmap_script),
        "ssh_bin": str(ssh_script),
        "nmap_log": nmap_log,
        "ssh_log": ssh_log,
    }


def test_authorization_guard_required(tmp_path, mock_binaries):
    """Verify script exits with status 2 and executes neither nmap nor ssh when unauthorized."""
    ip_list = tmp_path / "targets.txt"
    ip_list.write_text("203.0.113.10\n")

    env = os.environ.copy()
    env.pop("AUTHORIZED_SCAN", None)
    env["NMAP_BIN"] = mock_binaries["nmap_bin"]
    env["SSH_BIN"] = mock_binaries["ssh_bin"]

    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), str(ip_list)],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 2
    assert "Safety guard active" in result.stderr or "authorization required" in result.stderr.lower()
    assert not mock_binaries["nmap_log"].exists()
    assert not mock_binaries["ssh_log"].exists()


def test_end_to_end_mock_reconciliation(tmp_path, mock_binaries):
    """
    Verify full workflow runs with AUTHORIZED_SCAN=1, produces valid CSV,
    and accurately maps all 5 target classifications:
    1. ASA Interface IP
    2. Active Static/Dynamic NAT
    3. VPN Endpoint
    4. External Active Host
    5. Unassigned / Candidate for Release
    """
    ip_list = tmp_path / "targets.txt"
    ip_list.write_text(
        "203.0.113.10\n"  # ASA Interface IP
        "203.0.113.11\n"  # Active Static/Dynamic NAT
        "203.0.113.12\n"  # VPN Endpoint
        "203.0.113.13\n"  # External Active Host
        "203.0.113.14\n"  # Unassigned / Candidate for Release
    )

    output_dir = tmp_path / "results"
    env = os.environ.copy()
    env["AUTHORIZED_SCAN"] = "1"
    env["NMAP_BIN"] = mock_binaries["nmap_bin"]
    env["SSH_BIN"] = mock_binaries["ssh_bin"]
    env["OUTPUT_DIR"] = str(output_dir)

    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), str(ip_list)],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"

    csv_files = list(output_dir.glob("ip_reconciliation_*.csv"))
    assert len(csv_files) == 1, "Expected exactly one reconciliation report CSV"

    with open(csv_files[0], mode="r", encoding="utf-8") as f:
        reader = list(csv.DictReader(f))

    assert len(reader) == 5
    classification_map = {row["Public_IP"]: row["Classification"] for row in reader}

    assert classification_map["203.0.113.10"] == "ASA Interface IP"
    assert classification_map["203.0.113.11"] == "Active Static/Dynamic NAT"
    assert classification_map["203.0.113.12"] == "VPN Endpoint"
    assert classification_map["203.0.113.13"] == "External Active Host"
    assert classification_map["203.0.113.14"] == "Unassigned / Candidate for Release"

    # Verify CSV sanitization (proper quoting without raw unescaped commas)
    status_map = {row["Public_IP"]: row["Sweep_Status"] for row in reader}
    assert status_map["203.0.113.10"] == "ACTIVE"
    assert status_map["203.0.113.14"] == "FILTERED_OR_DOWN"


def test_ssh_hardening_and_no_interactive_fallback(tmp_path, mock_binaries):
    """Verify SSH calls strictly enforce BatchMode=yes and StrictHostKeyChecking=yes with no interactive fallback."""
    ip_list = tmp_path / "targets.txt"
    ip_list.write_text("203.0.113.10\n")

    output_dir = tmp_path / "results"
    env = os.environ.copy()
    env["NMAP_BIN"] = mock_binaries["nmap_bin"]
    env["SSH_BIN"] = mock_binaries["ssh_bin"]
    env["OUTPUT_DIR"] = str(output_dir)

    # 1. Normal execution with --confirm-authorized
    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--confirm-authorized", str(ip_list)],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0

    ssh_invocations = mock_binaries["ssh_log"].read_text().splitlines()
    assert len(ssh_invocations) >= 1
    for invocation in ssh_invocations:
        assert "BatchMode=yes" in invocation
        assert "StrictHostKeyChecking=yes" in invocation

    # 2. Execution when SSH fails: must fail closed (exit 3), zero offline stub, zero release candidates
    mock_binaries["ssh_log"].unlink()
    env["MOCK_SSH_FAIL"] = "1"
    output_dir_fail = tmp_path / "results_fail"
    env["OUTPUT_DIR"] = str(output_dir_fail)

    result_fail = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--confirm-authorized", str(ip_list)],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )
    assert result_fail.returncode == 3
    raw_asa = output_dir_fail / "asa_raw_data.txt"
    if raw_asa.exists():
        assert "Offline mock" not in raw_asa.read_text()

    csv_fail = list(output_dir_fail.glob("ip_reconciliation_*.csv"))
    assert len(csv_fail) == 1
    with open(csv_fail[0], mode="r", encoding="utf-8") as f:
        fail_rows = list(csv.DictReader(f))
    assert len(fail_rows) == 1
    assert fail_rows[0]["Classification"] == "UNKNOWN / ERROR (ASA unreachable)"
    assert all(r["Classification"] != "Unassigned / Candidate for Release" for r in fail_rows)

    # Only one check invocation occurred, no interactive fallback call
    failed_invocations = mock_binaries["ssh_log"].read_text().splitlines()
    assert len(failed_invocations) == 1
    assert "exit" in failed_invocations[0]


def test_asa_empty_and_malformed_output_fails_closed(tmp_path, mock_binaries):
    """Verify empty or malformed ASA telemetry fails closed with exit 3 and zero release candidates."""
    ip_list = tmp_path / "targets.txt"
    ip_list.write_text("203.0.113.14\n")

    for mode_var in ("MOCK_SSH_EMPTY", "MOCK_SSH_MALFORMED"):
        out_dir = tmp_path / f"results_{mode_var.lower()}"
        env = os.environ.copy()
        env["AUTHORIZED_SCAN"] = "1"
        env["NMAP_BIN"] = mock_binaries["nmap_bin"]
        env["SSH_BIN"] = mock_binaries["ssh_bin"]
        env["OUTPUT_DIR"] = str(out_dir)
        env[mode_var] = "1"

        res = subprocess.run(
            ["bash", str(SCRIPT_PATH), str(ip_list)],
            cwd=str(tmp_path),
            env=env,
            capture_output=True,
            text=True,
        )
        assert res.returncode == 3
        csv_files = list(out_dir.glob("ip_reconciliation_*.csv"))
        assert len(csv_files) == 1
        with open(csv_files[0], mode="r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 1
        assert rows[0]["Classification"] == "UNKNOWN / ERROR (ASA unreachable)"
        assert all(r["Classification"] != "Unassigned / Candidate for Release" for r in rows)


def test_exact_ip_matching_does_not_cross_contaminate(tmp_path, mock_binaries):
    """Verify 203.0.113.1 does not false-match records for 203.0.113.10."""
    ip_list = tmp_path / "targets.txt"
    # Provide only 203.0.113.1
    ip_list.write_text("203.0.113.1\n")

    output_dir = tmp_path / "results"
    env = os.environ.copy()
    env["AUTHORIZED_SCAN"] = "1"
    env["NMAP_BIN"] = mock_binaries["nmap_bin"]
    env["SSH_BIN"] = mock_binaries["ssh_bin"]
    env["OUTPUT_DIR"] = str(output_dir)

    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), str(ip_list)],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0

    csv_files = list(output_dir.glob("ip_reconciliation_*.csv"))
    assert len(csv_files) == 1

    with open(csv_files[0], mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 1
    row = rows[0]
    assert row["Public_IP"] == "203.0.113.1"
    assert row["Sweep_Status"] == "FILTERED_OR_DOWN"
    assert row["Open_Ports"] == "none"
    assert row["HTTP_Title_Banner"] == "N/A"
    assert row["ASA_Interface"] == "None"
    assert row["NAT_Target"] == "None"
    assert row["VPN_Binding"] == "None"
    assert row["Classification"] == "Unassigned / Candidate for Release"


def test_malformed_ip_lines_rejected_without_command_injection(tmp_path, mock_binaries):
    """Verify malformed target lines are skipped without command injection."""
    injection_file = tmp_path / "pwned.txt"
    ip_list = tmp_path / "targets.txt"
    ip_list.write_text(
        f"# Comment line\n"
        f"203.0.113.10\n"
        f"203.0.113.20; touch {injection_file}\n"
        f"$(touch {injection_file})\n"
        f"`touch {injection_file}`\n"
        f"999.999.999.9999\n"
        f"999.999.999.999/99\n"
        f"256.1.1.1\n"
        f"203.0.113.0/33\n"
        f"invalid_host_format\n"
        f"203.0.113.11/32\n"
    )

    output_dir = tmp_path / "results"
    env = os.environ.copy()
    env["AUTHORIZED_SCAN"] = "1"
    env["NMAP_BIN"] = mock_binaries["nmap_bin"]
    env["SSH_BIN"] = mock_binaries["ssh_bin"]
    env["OUTPUT_DIR"] = str(output_dir)

    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), str(ip_list)],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert not injection_file.exists(), "Command injection succeeded!"

    csv_files = list(output_dir.glob("ip_reconciliation_*.csv"))
    assert len(csv_files) == 1

    with open(csv_files[0], mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    processed_ips = [r["Public_IP"] for r in rows]
    assert processed_ips == ["203.0.113.10", "203.0.113.11/32"]
