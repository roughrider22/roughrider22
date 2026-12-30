# Standard Operating Procedure: Network Discovery and Baseline Automation

---

## Index
1. Executive Summary (BLUF)
2. Operational Context & Problem Statement
3. Repository Contents & Architecture
4. Step-by-Step Execution Procedures
5. Automated Validation & Test Suite
6. Field Notes & Troubleshooting Matrix
7. Authoritative References & Standards

---

## 1. Executive Summary (BLUF)
Bottom Line Up Front: This repository delivers an automated network discovery and device baselining capability for enterprise campus and lab networks. It reduces manual CLI inventory tracking and configuration drift by providing two Python-based discovery utilities and an Ansible-driven Cisco IOS baseline playbook. The ip_scan.py utility avoids third-party scanners such as nmap/fping and uses the standard system ping binary; runtime scales with prefix size, `--workers`, and `--timeout`. Operational validation is confirmed when all 24 unit tests in the offline mocked test suite pass with zero errors.

---

## 2. Operational Context & Problem Statement
Enterprise and tactical network enclaves face operational risk from three primary failure modes:
1. **Unregistered and Rogue Endpoints:** Unmanaged hosts attaching to access VLANs remain invisible without active subnet auditing.
2. **Configuration Drift:** Manual device configuration leads to inconsistent NTP sources, missing syslog destinations, missing SSH/VTY timeout safeguards, and lingering default credentials across switch stacks.
3. **Stale Asset Inventories:** Static spreadsheets drift within 48 hours of maintenance cycles, blinding network engineers to hardware serials and vulnerable firmware versions.

This toolkit provides deterministic, repeatable discovery and hardening to support repeatable lab practices aligned with NIST SP 800-53 Rev. 5 controls (CM-2 Baseline Configuration, CM-8 Information System Component Inventory, and AU-12 Audit Record Generation).

---

## 3. Repository Contents & Architecture

```
automation/network/  # Core files (excerpt)
├── scripts/
│   ├── ip_scan.py              # Multithreaded ICMP ping sweeper (uses system ping binary)
│   └── collect_facts.py        # Cisco IOS show-version parser and CSV generator
├── ansible/
│   ├── inventory.ini           # Staging inventory using RFC 5737 documentation IPs
│   └── baseline.yml            # Core hardening playbook (Domain, NTP, Banner, Syslog, SSH, VTY)
├── tests/
│   ├── test_ip_scan.py         # Subnet expansion and mock ping unit tests
│   └── test_collect_facts.py   # Regex parsing and CSV schema unit tests
├── requirements.txt            # Python dependencies (ansible-core, netmiko, pytest)
└── README.md                   # This Standard Operating Procedure
```

---

## 4. Step-by-Step Execution Procedures

### Step 4.1: Environment Initialization
Activate the isolated Python virtual environment:
```bash
source ~/venvs/portfolio/bin/activate
cd ~/portfolio/automation/network
pip install -r requirements.txt
ansible-galaxy collection install -r requirements.yml
```

### Step 4.2: Execute Subnet Discovery Sweep
Run an active ICMP sweep to identify responsive hosts across a target management prefix:
```bash
python3 scripts/ip_scan.py 192.0.2.0/28 --workers 10 --timeout 1.0
```
*Expected Output:*
```
[*] Starting subnet sweep: 192.0.2.0/28 (Workers: 10, Timeout: 1.0s)...
[+] Scan complete: 2 responsive host(s) discovered in 192.0.2.0/28
    -> 192.0.2.1 is UP
    -> 192.0.2.2 is UP
```

### Step 4.3: Extract Hardware Facts to Inventory CSV
Parse operational telemetry (model, serial, software version, uptime) and export to CSV.

Offline sample demonstration mode (no device connection required):
```bash
python3 scripts/collect_facts.py --sample --output device_inventory.csv
```

Live Netmiko collection against a target device (credentials read strictly from environment variables; `collect_facts.py` requires `CISCO_PASSWORD` and uses `CISCO_ENABLE_PASSWORD` only if set):
```bash
read -rsp 'CISCO_PASSWORD: ' CISCO_PASSWORD && export CISCO_PASSWORD
# Optional: set CISCO_ENABLE_PASSWORD only if enable mode is needed
read -rsp 'CISCO_ENABLE_PASSWORD (optional): ' CISCO_ENABLE_PASSWORD && export CISCO_ENABLE_PASSWORD
python3 scripts/collect_facts.py --host 192.0.2.1 --username admin --device-type cisco_ios --output device_inventory.csv
```
*Verification:*
```bash
head -n 5 device_inventory.csv
```

### Step 4.4: Execute Ansible Configuration Hardening
Run the baseline hardening playbook against staging switches in check mode (dry-run):
```bash
read -rsp 'CISCO_PASSWORD: ' CISCO_PASSWORD && export CISCO_PASSWORD   # hidden input
read -rsp 'CISCO_ENABLE_PASSWORD: ' CISCO_ENABLE_PASSWORD && export CISCO_ENABLE_PASSWORD   # hidden input
ansible-playbook -i ansible/inventory.ini ansible/baseline.yml --check
```
The Ansible inventory requires both `CISCO_PASSWORD` and `CISCO_ENABLE_PASSWORD`. The inventory reads the device login password from the CISCO_PASSWORD environment variable and the enable password from the CISCO_ENABLE_PASSWORD environment variable. Neither has a fallback password. If either variable is not set or is empty, the playbook stops with an error.
The enable become plugin needs the ansible.netcommon collection version 8.8.1 or later, which requirements.yml requires. Install collections with requirements.yml before running the playbook.
*Expected Output:* When the lab devices are reachable, summary lines with `failed=0` across all targeted hosts.

To check offline that both passwords resolve, without contacting any device, run the local-connection check playbook with the same inventory:

```bash
read -rsp 'CISCO_PASSWORD: ' CISCO_PASSWORD && export CISCO_PASSWORD   # hidden input
read -rsp 'CISCO_ENABLE_PASSWORD: ' CISCO_ENABLE_PASSWORD && export CISCO_ENABLE_PASSWORD   # hidden input
ansible-playbook -i ansible/inventory.ini ansible/offline_become_check.yml
```
It reports only whether each password resolved and its length. It never prints the password values.
*Expected Output:* `cisco_password_resolved: true` and `cisco_enable_password_resolved: true` for each host, with `failed=0`.

---

## 5. Automated Validation & Test Suite
Execute the offline test suite to verify subnet calculations, RFC 3021 /31 point-to-point support, regex parsers, and CSV serialization:
```bash
pytest tests/ -v
```
**Pass Criteria:** 24 passed with zero errors (offline mocked suite, including 5 offline mock tests for `reference_artifacts/asa_ip_discovery.sh`).

> Note: `reference_artifacts/asa_ip_discovery.sh` is a reference artifact requiring explicit `AUTHORIZED_SCAN=1` (or `--confirm-authorized`) and strict SSH host-key verification (`StrictHostKeyChecking=yes`).

---

## 6. Field Notes & Troubleshooting Matrix

### Practitioner Field Notes
- **Control Plane Policing (CoPP):** When sweeping subnets through Cisco Catalyst or Nexus cores, keep `--workers` below 15. Aggressive parallel ICMP bursts can trip switch rate-limiters and yield false-negative offline states.
- **Satellite & VPN Latency:** For remote outposts or IPsec tunnels over commercial broadband, increase `--timeout` to `2.0` or `3.0` seconds to account for jitter.
- **Point-to-Point Links (/31):** Standard subnet logic discards `.0` and `.1` as network/broadcast. `scripts/ip_scan.py` implements RFC 3021, ensuring router-to-router `/31` interfaces are correctly scanned.

### Troubleshooting Matrix

| Issue / Error | Probable Root Cause | Field Remediation |
| :--- | :--- | :--- |
| `ValueError: Invalid CIDR notation` | Subnet mask syntax incorrect (e.g., missing prefix length). | Specify valid CIDR such as `10.0.0.0/24` or `192.168.1.1/32`. |
| `ansible-playbook: command not found` | Python virtual environment inactive. | Run `source ~/venvs/portfolio/bin/activate` and verify `which ansible-playbook`. |
| `Netmiko timeout error during live collect` | SSH port 22 blocked by ACL or management interface down. | Verify route with `ping <ip>` and test TCP 22 reachability via `nc -zv <ip> 22`. |

---

## 7. Authoritative References & Standards
1. **NIST SP 800-53 Rev. 5:** [Security and Privacy Controls for Information Systems (CM-2, CM-8)](https://csrc.nist.gov/publications/detail/sp/800-53/rev-5/final)
2. **RFC 3021:** [Using 31-Bit Prefixes on IPv4 Point-to-Point Links](https://www.rfc-editor.org/rfc/rfc3021)
3. **RFC 5737:** [IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737)
4. **Cisco IOS Hardening Guide:** [Cisco Guide to Hardening Cisco IOS Devices](https://www.cisco.com/c/en/us/support/docs/ip/access-lists/13608-21.html)
5. **Ansible Cisco IOS Collection:** [cisco.ios Ansible Documentation](https://docs.ansible.com/ansible/latest/collections/cisco/ios/index.html)
