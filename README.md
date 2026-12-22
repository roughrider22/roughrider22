# Yahya Ozer — Systems Administrator, Network & Infrastructure Automation Engineer

Welcome to my page! I build and test tools for systems administration, network automation, hybrid identity, and IT service management (ITSM).
(*** Hybrid identity means Active Directory and Entra ID **)

Each project solves one operations problem.
Each project has automated checks.
Each project refers to a named standard.

--------------------------------------

## Engineering Domain & Project Catalog

| Engineering Domain | Project | Core Operations & Problem Solved | Primary Toolchain | Automated Verification | Enterprise Mapping |
|---|---|---|---|---|---|
| **Systems Administration** | [windows-sysadmin-toolkit](windows-sysadmin-toolkit/) | Active Directory lifecycle, service health auditing, local admin enumeration, CIS baseline compliance | PowerShell 7 (pwsh), Pester | 8/8 Pester tests passed (mocked AD cmdlets, Linux/Windows) | CIS Benchmarks, NIST SP 800-53 (IA-4, CM-2) |
| **Network Engineering / NetDevOps** | [network-automation](network-automation/) | Subnet IP discovery, device classification, inventory generation, baseline config audits | Python, Ansible, Docker | 19/19 Pytest passed, structured JSON audit logs | NIST SP 800-53 (CM-8 Component Inventory) |
| **Cloud & Identity Engineering** | [identity-cloud](identity-cloud/) | Simulated migration of 500 synthetic VPN users to cloud IdP, SAML/MFA enforcement, RBAC | Python, Terraform, Entra ID / Azure AD | 24/24 Pytest passed, compliance audit report JSON | NIST SP 800-53 (AC-2, PS-4), SOC 2 (CC6.2, CC6.3) |
| **IT Service Management (ITSM)** | [itsm-playbooks](itsm-playbooks/) | Standard & emergency change models, ransomware containment, user offboarding, disaster recovery | Markdown, Mermaid | 10/10 playbooks validated, 10 diagrams syntax-checked, 47 links verified | ITIL 4, NIST SP 800-61, PCI DSS v4.0 (Req 7.2), GDPR (Art 33) |
| **Platform & AI Operations** | [ai-agent-operations](ai-agent-operations/) | Autonomous agent token governance, least-privilege tool execution, heartbeat monitoring sentinels | Python, Bash, Pytest | 55/55 Pytest passed (policy engine, token governor, watchdog) | NIST SP 800-53 (AC-6, AU-2), Cost Governance |

---

## Quality, Security & Compliance Baseline

These checks passed on 2026-11-30:
* **Tests:** All 106 automated tests pass (98 pytest, 8 Pester). The validator passes all 10 playbooks.
* **Secrets:** Gitleaks scans the git history. It found no real secrets. Two fake keys are test fixtures.
* **License:** Each project has an MIT license file.
* **Language:** The documents use short sentences and the active voice.
* **Sources:** The documents cite vendor documents and public standards.

---

## Homelab Environment

* **Lab Setup Guide:** [Step-by-Step Environment Setup Guide](SETUP_GUIDE.md)
