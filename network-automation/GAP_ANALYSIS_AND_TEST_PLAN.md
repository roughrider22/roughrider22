# Engineering Gap Analysis and Test Plan: Network Automation Repository

**Target Repository:** `network-automation`  
**Date of Audit:** November 29, 2026  
**Auditor:** Hermes Platform Engineering Agent  
**Baseline Test Status:** 10/10 Unit Tests Passing (`tests/test_ip_scan.py`) in 0.05s  

---

## 1. Executive Summary & Baseline Verification

A thorough technical audit was conducted on `network-automation` following the initial P3 audit. The repository provides an automated network discovery toolchain, Cisco IOS baseline configuration playbooks, and a telemetry collection prototype (Prometheus + SNMP Exporter).

### Current Verification Baseline
Execution of `pytest` against the existing test suite:
```
platform linux -- Python 3.14.9, pytest-9.2.0, pluggy-1.7.0
rootdir: network-automation
configfile: pyproject.toml
testpaths: tests
collected 10 items

tests/test_ip_scan.py::test_get_usable_hosts_slash_30 PASSED             [ 10%]
tests/test_ip_scan.py::test_get_usable_hosts_slash_31 PASSED             [ 20%]
tests/test_ip_scan.py::test_get_usable_hosts_slash_32 PASSED             [ 30%]
tests/test_ip_scan.py::test_get_usable_hosts_invalid_cidr PASSED         [ 40%]
tests/test_ip_scan.py::test_get_ping_command_linux PASSED                [ 50%]
tests/test_ip_scan.py::test_get_ping_command_windows PASSED              [ 60%]
tests/test_ip_scan.py::test_ping_host_success PASSED                     [ 70%]
tests/test_ip_scan.py::test_ping_host_failure PASSED                     [ 80%]
tests/test_ip_scan.py::test_ping_host_timeout_exception PASSED           [ 90%]
tests/test_ip_scan.py::test_scan_network_mocked PASSED                   [100%]

============================== 10 passed in 0.05s ==============================
```

### High-Level Verdict
- **Stated `ip_scan.py` suite:** PASS (10/10 passed).
- **Full-stack declared dependencies:** RESOLVED via new `pyproject.toml` and `requirements.txt`.
- **Codebase Integrity & Coverage:** Identified 2 critical bugs (regex failure in `collect_facts.py` and duplicate YAML keys in `baseline.yml`), significant test omissions, and telemetry inventory drift.

---

## 2. Engineering Gap Analysis

### Gap 2.1: Missing Dependency Management & Build Specifications (Remediated)
* **Pre-Audit State:** The repository lacked both `requirements.txt` and `pyproject.toml`. Users and automated CI systems were unable to deterministically install runtime and test dependencies.
* **Remediation Delivered:** 
  * Created `pyproject.toml` following PEP 517/518/621 with build metadata, optional dev dependencies, and pytest configuration.
  * Created `requirements.txt` containing fully pinned, locked production and development dependencies resolved against the active Python environment using `uv pip compile`.

### Gap 2.2: Discrepancy Between `README.md` and Repository Contents
* **File Tree Mismatch:** `README.md` (lines 33–46) explicitly documents:
  ```
  network-automation/
  ├── scripts/
  │   ├── ip_scan.py
  │   └── collect_facts.py
  ├── ansible/
  │   ├── inventory.ini
  │   └── baseline.yml
  ├── tests/
  │   ├── test_ip_scan.py
  │   └── test_collect_facts.py   <-- MISSING ON DISK
  ├── requirements.txt            <-- PREVIOUSLY MISSING ON DISK
  └── README.md
  ```
  `tests/test_collect_facts.py` was listed in the architecture documentation but was absent from the repository.
* **Undocumented Components:** The entire `docker/` directory (`docker/docker-compose.yml` and `docker/prometheus.yml`) is unmentioned in `README.md`, leaving operators without deployment instructions for SNMP monitoring.

### Gap 2.3: Defect in `scripts/collect_facts.py` Model Parsing Regex
* **Location:** `scripts/collect_facts.py`, line 47:
  ```python
  model_match = re.search(r"[Cc]isco\s+([A-Za-z0-9\-]+)\s+\(revision", raw_output)
  ```
* **Bug Manifestation:**
  The character class `[A-Za-z0-9\-]` fails to match forward slashes (`/`). Most enterprise Cisco models include `/` in their SKU (e.g., `CISCO2911/K9`, `WS-C3750X-48P-S`, `C9300-48P`).
  When executing the script's own built-in demonstration mode:
  ```bash
  python3 scripts/collect_facts.py --sample --output sample.csv
  ```
  The extracted model for `Cisco CISCO2911/K9 (revision 1.0)` resolves to `"unknown"`:
  ```csv
  hostname,ip,model,os_version,uptime,serial
  rtr01.lab,192.0.2.1,unknown,15.7(3)M4a,"42 weeks, 3 days, 14 hours, 22 minutes",FJC0000A000
  ```
* **Impact:** High. Inventory reports generated for standard hardware will have missing/unknown model classifications.
* **Fix Required:** Update regex to include forward slash and dots:
  ```python
  model_match = re.search(r"[Cc]isco\s+([A-Za-z0-9\-/\.]+)\s+\(revision", raw_output)
  ```

### Gap 2.4: Syntax & Architecture Defects in `ansible/baseline.yml`
* **Location:** `ansible/baseline.yml`, lines 35–46:
  ```yaml
  - name: Harden SSH and VTY management lines
    cisco.ios.ios_config:
      lines:
        - ip ssh version 2
        - ip ssh time-out 60
        - ip ssh authentication-retries 3
      parents: line vty 0 4
      lines:
        - transport input ssh
        - exec-timeout 15 0
        - logging synchronous
  ```
* **Defect 1: Duplicate YAML Keys (`key-duplicates`):**
  The mapping specifies `lines:` twice. Validated via `yamllint`:
  ```
  ansible/baseline.yml: 42:9 error duplication of key "lines" in mapping (key-duplicates)
  ```
  Under standard YAML parsing, the second `lines:` declaration silently overwrites the first. The global SSH hardening directives (`ip ssh version 2`, etc.) are completely dropped and never executed!
* **Defect 2: Configuration Context Violation:**
  `ip ssh ...` commands are global configuration directives, whereas `parents: line vty 0 4` enters line configuration mode (`(config-line)#`). Mixing them in a single task causes Cisco IOS syntax errors.
* **Remediation Required:** Split into two distinct tasks:
  ```yaml
  - name: Harden SSH global parameters
    cisco.ios.ios_config:
      lines:
        - ip ssh version 2
        - ip ssh time-out 60
        - ip ssh authentication-retries 3

  - name: Harden VTY line access
    cisco.ios.ios_config:
      parents: line vty 0 4
      lines:
        - transport input ssh
        - exec-timeout 15 0
        - logging synchronous
  ```

### Gap 2.5: Telemetry Configuration Drift & Docker Gaps
* **Inventory Drift:** `docker/prometheus.yml` lists targets:
  ```yaml
  static_configs:
    - targets:
        - 192.0.2.1   # rtr01.lab
        - 192.0.2.2   # rtr02.lab
        - 192.0.2.10  # sw01.lab
  ```
  Host `sw02.lab` (`192.0.2.11`), defined in `ansible/inventory.ini`, is missing from Prometheus monitoring.
* **Docker Compose Schema:** `docker/docker-compose.yml` uses deprecated `version: '3.8'` root attribute.
* **SNMP Exporter Configuration:** `snmp-exporter` container does not mount a custom `snmp.yml` configuration to specify authentication credentials (SNMPv2c community strings or SNMPv3 USM user/auth/priv) or vendor OID mappings.

---

## 3. Dependency Specifications (Locked)

The following locked specifications are established for this repository.

### 3.1 `pyproject.toml` (PEP 517/518/621 Compliant)
Location: `network-automation/pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=68.0.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "network-automation"
version = "0.1.0"
description = "Automated network discovery, Cisco IOS baseline configuration, and telemetry collection."
readme = "README.md"
requires-python = ">=3.10"
license = { text = "MIT" }
authors = [
    { name = "Platform Engineering Team" }
]
keywords = ["network", "automation", "cisco", "ios", "ansible", "netmiko", "discovery"]
classifiers = [
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Programming Language :: Python :: 3.14",
    "Topic :: System :: Networking",
    "Topic :: System :: Systems Administration",
]
dependencies = [
    "netmiko==4.8.0",
    "ansible-core==2.22.0",
    "pyyaml==6.0.4",
]

[project.optional-dependencies]
dev = [
    "pytest==9.2.0",
    "pytest-mock==3.17.0",
    "pytest-cov==7.1.0",
    "yamllint==1.38.0",
]

[tool.pytest.ini_options]
minversion = "8.0"
testpaths = ["tests"]
python_files = ["test_*.py"]
python_functions = ["test_*"]
addopts = "-v --strict-markers"
```

### 3.2 `requirements.txt` (Locked Production & Validation Environment)
Location: `network-automation/requirements.txt`

```txt
# Core runtime dependencies
ansible-core==2.22.0
netmiko==4.8.0
pyyaml==6.0.4

# Transitive runtime dependencies
bcrypt==5.0.0
cffi==2.1.1
cryptography==50.0.2
invoke==3.0.3
jinja2==3.1.6
markupsafe==3.0.4
ntc-templates==9.4.0
packaging==26.4
paramiko==5.1.0
pycparser==3.12
pynacl==1.6.2
pyserial==3.5
resolvelib==1.2.1
rich==15.0.0
scp==0.16.2
textfsm==2.1.1

# Test and validation dependencies
pytest==9.2.0
pytest-mock==3.17.0
pytest-cov==7.1.0
yamllint==1.38.0
iniconfig==2.3.1
pluggy==1.7.0
coverage==7.18.0
pathspec==1.1.1
pygments==2.21.0
markdown-it-py==4.3.0
mdurl==0.1.2
```

---

## 4. Test Plan: `collect_facts.py`

### 4.1 Objectives
1. Provide comprehensive unit testing for all parsing logic in `scripts/collect_facts.py`.
2. Verify Netmiko session handling and command dispatch via unit mocks without network dependencies.
3. Validate CSV generation schema and formatting.
4. Verify CLI argument parsing and `--sample` execution mode.

### 4.2 Test Matrix for `tests/test_collect_facts.py`

| Test ID | Function / Area Under Test | Scenario & Input | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **CF-01** | `parse_show_version` | Cisco 2911 sample string with `Cisco CISCO2911/K9` | Parses `hostname='rtr01.lab'`, `os_version='15.7(3)M4a'`, `model='CISCO2911/K9'`, `serial='FJC0000A000'`. (Exposes regex bug if unpatched). |
| **CF-02** | `parse_show_version` | Alternative syntax (`Model Number: WS-C3750X-48P`, `System Serial Number: FDO123456`) | Correctly extracts model, serial, and version. |
| **CF-03** | `parse_show_version` | Cisco Catalyst 9300 IOS-XE output (`C9300-48U (revision A0)`) | Extracts `model='C9300-48U'` and uptime formatted in weeks/days/hours. |
| **CF-04** | `parse_show_version` | Corrupt, empty, or unparseable input string | Returns dictionary with all default values set to `'unknown'`. |
| **CF-05** | `collect_device_facts` | Mocked Netmiko `ConnectHandler` context manager | Invokes `enable()`, `find_prompt()`, and `send_command("show version")`; merges IP and extracted facts. |
| **CF-06** | `collect_device_facts` | Netmiko uninstalled (`NETMIKO_AVAILABLE = False`) | Raises `RuntimeError` with message `"netmiko package is required..."`. |
| **CF-07** | `write_facts_csv` | Single device dictionary | Writes valid CSV with standard header `hostname,ip,model,os_version,uptime,serial` and matching row. |
| **CF-08** | `write_facts_csv` | Missing dictionary keys | Missing keys default to `'unknown'` in CSV output. |
| **CF-09** | CLI Integration | Invoking script with `--sample --output <path>` | Creates output file, writes demonstration record, returns exit code 0. |

### 4.3 Proposed Implementation: `tests/test_collect_facts.py`
```python
"""
tests/test_collect_facts.py - Unit tests for Cisco IOS fact collection utility.
"""

import csv
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from collect_facts import (
    parse_show_version,
    collect_device_facts,
    write_facts_csv,
    NETMIKO_AVAILABLE,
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
    # Note: Requires regex patch r"[Cc]isco\s+([A-Za-z0-9\-/\.]+)\s+\(revision"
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
        fake_conn.enable.assert_called_once()
        fake_conn.send_command.assert_called_once_with("show version")
```

---

## 5. Test Plan: Ansible Mock Verification via Pytest

### 5.1 Objectives
1. Verify Ansible inventory structure, host-to-group membership, and variable assignments without executing live SSH connections.
2. Validate YAML syntax and detect duplicate mapping keys in playbooks.
3. Validate task ordering and structure against Cisco IOS hardening standards.
4. Simulate check-mode dry-runs against the inventory model.

### 5.2 Test Matrix for `tests/test_ansible_baseline.py`

| Test ID | Test Target | Scenario & Input | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **ANS-01** | `ansible/inventory.ini` | INI parsing of host groups | Contains `cisco_routers`, `cisco_switches`, and `cisco:children`. |
| **ANS-02** | `ansible/inventory.ini` | IP address compliance | All `ansible_host` values belong to RFC 5737 (`192.0.2.0/24`). |
| **ANS-03** | `ansible/inventory.ini` | Group variables verification | `cisco:vars` defines `ansible_network_os=cisco.ios.ios` and `ansible_connection=network_cli`. |
| **ANS-04** | `ansible/baseline.yml` | Strict YAML validation | Playbook loads with zero duplicate keys (asserts fix for lines 37-43). |
| **ANS-05** | `ansible/baseline.yml` | Playbook structure | Play targets `cisco`, disables `gather_facts`, and defines non-empty task list. |
| **ANS-06** | `ansible/baseline.yml` | Hardening controls presence | Contains tasks for: domain name, NTP server, MOTD banner, syslog server, SSH hardening, VTY line hardening, and `save_when: modified`. |

### 5.3 Proposed Implementation: `tests/test_ansible_baseline.py`
```python
"""
tests/test_ansible_baseline.py - Unit and schema verification for Ansible assets.
"""

import configparser
import ipaddress
from pathlib import Path
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
INVENTORY_PATH = REPO_ROOT / "ansible" / "inventory.ini"
PLAYBOOK_PATH = REPO_ROOT / "ansible" / "baseline.yml"


class DuplicateKeyEnforcingLoader(yaml.SafeLoader):
    """YAML Loader that raises ValueError on duplicate dictionary keys."""
    pass

def _check_duplicates(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise ValueError(f"Duplicate key detected in YAML mapping: {key}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping

DuplicateKeyEnforcingLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _check_duplicates
)


def test_inventory_structure_and_groups():
    """Verify inventory groups and RFC 5737 IP allocations."""
    assert INVENTORY_PATH.exists()
    content = INVENTORY_PATH.read_text()
    
    # Verify required groups are declared
    for expected_group in ["[cisco_routers]", "[cisco_switches]", "[cisco:children]", "[cisco:vars]"]:
        assert expected_group in content

    # Verify all declared host IPs are valid RFC 5737 TEST-NET-1 addresses
    rfc5737_net = ipaddress.ip_network("192.0.2.0/24")
    for line in content.splitlines():
        if "ansible_host=" in line:
            ip_str = line.split("ansible_host=")[1].strip().split()[0]
            ip_obj = ipaddress.ip_address(ip_str)
            assert ip_obj in rfc5737_net


def test_playbook_yaml_validity_and_no_duplicate_keys():
    """Ensure baseline.yml parses cleanly without duplicate keys."""
    assert PLAYBOOK_PATH.exists()
    with open(PLAYBOOK_PATH, "r", encoding="utf-8") as f:
        playbook = yaml.load(f, Loader=DuplicateKeyEnforcingLoader)
    
    assert isinstance(playbook, list)
    assert len(playbook) >= 1
    play = playbook[0]
    assert play["hosts"] == "cisco"
    assert play["gather_facts"] is False


def test_playbook_task_coverage():
    """Verify presence of essential security and compliance tasks."""
    with open(PLAYBOOK_PATH, "r", encoding="utf-8") as f:
        playbook = yaml.safe_load(f)

    tasks = playbook[0].get("tasks", [])
    task_names = [t.get("name", "") for t in tasks]

    assert any("domain" in n.lower() for n in task_names), "Missing domain configuration"
    assert any("ntp" in n.lower() for n in task_names), "Missing NTP synchronization"
    assert any("banner" in n.lower() for n in task_names), "Missing banner MOTD"
    assert any("syslog" in n.lower() for n in task_names), "Missing syslog logging"
    assert any("ssh" in n.lower() for n in task_names), "Missing SSH hardening"
    assert any("vty" in n.lower() for n in task_names), "Missing VTY line hardening"
    assert any("save" in n.lower() for n in task_names), "Missing configuration save"
```

---

## 6. Actionable Remediation Roadmap

1. **Remediation 1 (Immediate - High Priority):**
   Patch regex in `scripts/collect_facts.py`:
   * Change line 47 from `r"[Cc]isco\s+([A-Za-z0-9\-]+)\s+\(revision"` to `r"[Cc]isco\s+([A-Za-z0-9\-/\.]+)\s+\(revision"`.
   * Change line 51 from `r"Model Number\s*:\s*([A-Za-z0-9\-]+)"` to `r"Model Number\s*:\s*([A-Za-z0-9\-/\.]+)"`.

2. **Remediation 2 (Immediate - High Priority):**
   Split task in `ansible/baseline.yml` lines 35–46 into two separate tasks:
   * Task A: Global SSH hardening (`ip ssh version 2`, `ip ssh time-out 60`, `ip ssh authentication-retries 3`).
   * Task B: Line VTY hardening with `parents: line vty 0 4` (`transport input ssh`, `exec-timeout 15 0`, `logging synchronous`).

3. **Remediation 3 (Testing - High Priority):**
   * Commit `tests/test_collect_facts.py` and `tests/test_ansible_baseline.py` into the test suite.
   * Verify test count expands from 10 to 20+ tests covering unit, mock, and schema validation.

4. **Remediation 4 (Documentation & Docker - Medium Priority):**
   * Update `README.md` to document `docker/docker-compose.yml` telemetry stack.
   * Add `sw02.lab` (`192.0.2.11`) to `docker/prometheus.yml` scrape targets.
   * Remove obsolete `version: '3.8'` from `docker/docker-compose.yml`.
