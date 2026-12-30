# Enterprise ITSM & Security Operations Playbooks

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Standard: ITIL 4](https://img.shields.io/badge/Standard-ITIL%204-green.svg)](https://www.axelos.com/)
[![Security: NIST SP 800--53](https://img.shields.io/badge/Security-NIST%20800--53-red.svg)](https://csrc.nist.gov/)

Portfolio reference templates for IT Service Management (ITSM), Disaster Recovery (DR), and Security Operations (SecOps) playbooks, standard operating procedures (SOPs), and change templates for enterprise infrastructure.

---

## Repository Architecture

This repository organizes operational documentation into five specialized operational domains:

<pre><small>
it-operations/
├── .gitleaks.toml
# Secret scanning rules and
  allowlists
├── .gitignore
# Environment and build ignore rules
├── LICENSE
# MIT License
├── README.md
# Repository documentation and index
├── change-management/
# ITIL Change Enablement artifacts
│   ├── emergency-change-rfc.md
# ECAB fast-track approval and PIR
  workflow
│   └── standard-change-template.md
# Pre-authorized low-risk change
  model
├── disaster-recovery/
# Business continuity &amp; facility
  outage procedures
│   └── datacenter-power-loss.md
# Generator cutover and tiered
  shutdown runbook
├── runbooks/
# Technical incident response and
  disaster recovery
│   ├── active-directory-restore.md
# Non-authoritative and authoritative
  DC recovery
│   ├── ransomware-containment.md
# Rapid isolation, evidence capture,
  and eradication
│   └── vpn-gateway-failover.md
# Active-passive VPN gateway failover
  procedure
├── scripts/
# Quality assurance and automated
  validation
│   └── validate_playbooks.py
# Python test harness for syntax,
  links, and diagrams
├── sops/
# Standard operating procedures
│   ├── privileged-access-review.md
# Quarterly access certification and
  audit trails
│   └── user-offboarding.md
# Account deprovisioning and asset
  reclaim workflow
└── tabletop/
# Cyber crisis simulation scenarios
    └──
    ransomware-incident-simulation.md
# 72-hour cross-functional executive
  crisis exercise
</small></pre>

---

## Playbook Catalog

| Domain | Document | Summary | Key Standards |
| :--- | :--- | :--- | :--- |
| **SOP** | [User Offboarding](sops/user-offboarding.md) | Deprovision identities, delegate mailboxes, reclaim M365/SaaS licenses, and revoke device access. | NIST AC-2, SOC 2 CC6.2 |
| **SOP** | [Quarterly Privileged Access Review](sops/privileged-access-review.md) | Enumerate Tier 0-2 administrative accounts, certify active justifications, and auto-revoke orphaned rights. | SOX 404, PCI DSS v4.0.1 Req. 7.2 |
| **Runbook** | [Ransomware Incident Containment](runbooks/ransomware-containment.md) | Execute host/network isolation, volatile forensic triage, out-of-band communication, and KRBTGT reset. | NIST SP 800-61 Rev. 3, CISA |
| **Runbook** | [VPN Gateway Failover](runbooks/vpn-gateway-failover.md) | Shift BGP metrics, update GSLB DNS records, drain sessions, and test client MFA re-authentication. | High Availability, BGP |
| **Runbook** | [Active Directory Forest Restore](runbooks/active-directory-restore.md) | Execute DSRM boot, non-authoritative wbadmin restores, and authoritative ntdsutil object recoveries. | MS-ADTS, Kerberos |
| **Change** | [Standard Change Template](change-management/standard-change-template.md) | Pre-approved low-risk change template with quantitative risk matrix, backout scripts, and test logs. | ITIL 4 Change Enablement |
| **Change** | [Emergency Change RFC](change-management/emergency-change-rfc.md) | Rapid CAB bypass for SEV-1 outages with three-person ECAB quorum and 48-hour retrospective PIR. | ITIL 4 Service Management |
| **Disaster Recovery** | [Datacenter Total Power Loss](disaster-recovery/datacenter-power-loss.md) | Ordered UPS battery load-shedding, Tier 3-0 graceful shutdown sequence, and cold boot orchestration. | NFPA 110, Tier Standards |
| **Tabletop** | [Ransomware Incident Simulation](tabletop/ransomware-incident-simulation.md) | 3-hour tabletop exercise testing cross-functional incident command, legal disclosure clocks, and recovery. | NIST SP 800-84, CISA CTEP |

---

## Automated Validation Suite

This repository includes an automated validation suite (`scripts/validate_playbooks.py`) designed for local pre-commit checks (not wired into GitHub Actions CI).

### Validation Criteria
1. **Required Heading Sections**: Verifies that every playbook contains mandatory technical sections (`Overview & Scope`, `Roles`, `Procedure` or `Execution`, `Verification` or `Testing`, `References`).
2. **Mermaid Diagram Syntax**: Validates all ````mermaid ... ```` blocks for diagram declarations (`flowchart`, `sequenceDiagram`, `timeline`, `graph`), balanced delimiters, and valid node semantics.
3. **Internal Markdown Link Integrity**: Parses all relative hyperlinks and verifies that the referenced file and heading anchor exist.
4. **Metadata Blocks**: Confirms that operational documents include standard metadata headers (Document ID, Version, Owner, Classification).

### Running Validation Locally

Run the validation suite with Python 3:

```bash
python3 scripts/validate_playbooks.py
```

Expected exit code on success: `0`.

---

## Usage & Operational Governance

### 1. Document Lifecycle (Intended Operational Governance Model — Reference Template)
- **Authoring**: Changes and new playbooks are proposed via pull request against `main`.
- **Review**: In an enterprise deployment, pull requests require ITSM Governance Lead and Security Lead approval (no GitHub branch protection is enforced on this portfolio repo).
- **Verification**: Run `python3 scripts/validate_playbooks.py` locally before committing (not wired as a required GitHub Actions merge gate).

### 2. Incident Execution Protocol
- Engineers executing emergency runbooks must log ticket identifiers and timestamped terminal outputs in the active incident record.
- In the event of conflicting procedures during a SEV-1 incident, the Incident Commander's verbal order supersedes written steps.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
