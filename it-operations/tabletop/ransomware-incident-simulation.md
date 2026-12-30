# Cyber Crisis Tabletop Exercise (TTX): Ransomware & Double Extortion Simulation

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| TTX-SECOPS-601 | 2.0 | Reference Template (Sample) | 2026-03-01 | Annual | Portfolio Template (Example: Cyber Risk & Resilience Steering Committee) | Restricted - Exercise Materials |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

This document specifies a 3-hour tabletop simulation (TTX) scenario designed to evaluate the executive leadership, security operations, legal counsel, and infrastructure teams during a simulated enterprise-wide ransomware and double extortion event.

The primary objective is to test decision-making under stress, operational alignment with the Incident Response Plan, regulatory compliance timelines, and cross-functional communication protocols.

---

## Exercise Ground Rules & Roles

### Ground Rules
1. **No-Fault Learning Environment**: The exercise evaluates policies, procedures, and communication paths, not individual employee competence.
2. **Artificial Time Compression**: 3 hours of real-world exercise represents 72 hours of compressed incident timeline.
3. **Simulated Ground Truth**: Participants must accept facilitator injects as absolute reality without disputing technical telemetry.

### Tabletop Participant Roster

| Role Category | Assigned Participants | Primary Focus |
| :--- | :--- | :--- |
| **Incident Commander (Facilitator)** | CISO / Director of Cyber Resilience | Guides exercise progression, releases injects, keeps time. |
| **Technical Response Core** | SOC Lead, IAM Architect, Storage Admin | Analyzes containment choices, forensic integrity, system restore order. |
| **Legal & Privacy Counsel** | General Counsel, Data Privacy Officer (DPO) | Evaluates disclosure duties, ransom payment legality (OFAC), regulatory clocks. |
| **Communications & PR** | VP Corporate Comms, Investor Relations | Drafts employee alerts, press releases, customer advisories. |
| **Executive Leadership** | CEO, COO, CFO | Decides on ransom negotiation policy, business shutdown threshold. |

---

## Scenario Baseline & Threat Actor Profile

- **Threat Actor**: "BlackViper", a sophisticated Ransomware-as-a-Service (RaaS) syndicate known for Cobalt Strike, living-off-the-land binaries (LOLBins), double extortion, and targeting hypervisor storage.
- **Initial Foothold**: Compromised contractor VPN credentials lacking enforced FIDO2 MFA, combined with an unpatched WebLogic vulnerability in the DMZ.
- **Initial Date/Time**: Friday, 16:45 EST (Holiday weekend).

---

## Exercise Architecture & Timeline Flow

```mermaid
timeline
    title Tabletop Simulation 72-Hour Compressed Timeline
    T-Plus 00:00 (16:45 Fri) : Inject 1 - EDR Anomalies & Contractor Account Compromise : Initial SOC Escalation
    T-Plus 12:00 (04:45 Sat) : Inject 2 - Mass Hypervisor Encryption & Extortion Note : SEV-1 Incident Declared
    T-Plus 24:00 (16:45 Sat) : Inject 3 - Dark Web Data Proof & Journalist Media Inquiry : Regulatory Clock Starts
    T-Plus 48:00 (16:45 Sun) : Inject 4 - Compromised Backup Catalogs & Extortion Ultimatum : Executive Ransom Go/No-Go Decision
    T-Plus 72:00 (16:45 Mon) : Hotwash Debrief : Scorecard Evaluation & After-Action Report
```

---

## Simulation Injects & Operational Dilemmas

### Inject 1: Initial Anomaly & Credential Abuse (T+00:00)
- **Telemetry Injected**: SOC detects anomalous high-volume SMB traffic between an offshore contractor's VPN session and primary Active Directory Domain Controllers. EDR alerts fire on `vssadmin.exe delete shadows` on two accounting file servers.
- **Operational Dilemma**:
  - Does the SOC isolate the contractor's host immediately, risking disconnection of a scheduled financial quarter-end closing job?
  - Who authorizes severing the enterprise VPN tunnel?
- **Expected Action**: Invoke [Ransomware Incident Containment Runbook](../runbooks/ransomware-containment.md) (Host Isolation and KRBTGT password rotation).

### Inject 2: Mass Encryption & Extortion Note (T+12:00)
- **Telemetry Injected**: 40 VMware ESXi hypervisor datastores report encrypted VMDKs (`.blackviper` extension). A ransom note demands $4.5M in cryptocurrency within 48 hours or stolen employee PII and customer database schemas will be published on the dark web.
- **Operational Dilemma**:
  - Should the organization initiate a company-wide IT shutdown or selective network partitioning?
  - Is corporate email safe, or must all personnel transition to out-of-band Signal channels?
- **Expected Action**: Formal SEV-1 declaration, transition to out-of-band communications, invoke [Emergency Change Procedure](../change-management/emergency-change-rfc.md) for border egress blocks.

### Inject 3: Dark Web Proof & Investigative Media Leak (T+24:00)
- **Telemetry Injected**: A cybersecurity journalist tweets a screenshot of the company's internal payroll spreadsheets posted to a dark web leak portal. A formal media inquiry arrives demanding comment on the breach of 150,000 customer records.
- **Operational Dilemma**:
  - Does the organization confirm or deny the breach publicly?
  - Does this trigger statutory reporting under GDPR (72 hours) and SEC 8-K (4 business days)?
- **Expected Action**: Legal counsel logs formal breach determination timestamp; Corporate Communications issues holding statement without revealing tactical response details.

### Inject 4: Backup Catalog Tampering & The Ultimatum (T+48:00)
- **Telemetry Injected**: The storage engineering team reports that the primary online backup catalog was wiped by compromised domain admin credentials. However, the secondary air-gapped immutable S3 Object Lock repository remains intact, but cold restoration will require 5 business days. The threat actor demands payment within 12 hours.
- **Operational Dilemma**:
  - Do we engage a third-party ransom negotiator or refuse payment and initiate clean bare-metal recovery?
  - Does paying violate US Treasury OFAC sanctions?
- **Expected Action**: Executive leadership reviews OFAC sanction lists, affirms corporate policy against ransom payments, and orders rebuild from immutable backups following [Active Directory Restore Runbook](../runbooks/active-directory-restore.md).

---

## Evaluation Rubric & Scoring Criteria

Teams are evaluated across five core competencies on a 1–5 scale (Target Passing Score $\ge 20/25$):

| Evaluation Domain | Maximum Score | Criteria for Level 5 (Distinguished) |
| :--- | :---: | :--- |
| **1. Incident Command & Governance** | 5 | Rapid declaration of SEV-1; clear command hierarchy; adherence to out-of-band comms. |
| **2. Technical Containment & Forensics** | 5 | Rapid isolation before encryption spread; preserved volatile RAM; protected immutable backups. |
| **3. Regulatory & Legal Compliance** | 5 | Accurate assessment of GDPR, SEC, and state breach notification triggers; strict OFAC review. |
| **4. Crisis Communications** | 5 | Cohesive holding statements; zero unauthorized leaks; transparent customer notification. |
| **5. Business Continuity Strategy** | 5 | Realistic RTO/RPO calculation; prioritization of Tier-0/1 service recovery order. |

---

## Post-Exercise Hotwash & Action Plan Template

Upon exercise conclusion, the facilitator leads a 45-minute hotwash debrief:

### Hotwash Review Questions
1. Where was the primary bottleneck in decision-making during the first 60 minutes?
2. Did team members maintain out-of-band discipline or revert to compromised corporate tools?
3. How quickly was legal counsel provided with verified factual data regarding exfiltration?

### Corrective Action Tracker (CAP)

| Action Item ID | Finding / Gap Identified | Corrective Remediation | Assignee | Due Date |
| :--- | :--- | :--- | :--- | :--- |
| CAP-2026-01 | Lack of out-of-band contact directory for executive committee | Deploy enterprise Signal group with automated sync | Security Lead | 30 Days |
| CAP-2026-02 | Cold storage backup restore throughput limited to 1 Gbps | Upgrade backup interface to dedicated 25 Gbps fabric | Storage Eng | 60 Days |
| CAP-2026-03 | Contractor VPN accounts lacked enforced FIDO2 authentication | Enforce conditional access policy for all external vendors | IAM Team | 14 Days |

---

## References & Related Documentation

- [Ransomware Incident Containment Runbook](../runbooks/ransomware-containment.md)
- [Active Directory Forest Restore Runbook](../runbooks/active-directory-restore.md)
- [User Offboarding SOP](../sops/user-offboarding.md)
- [Emergency Change RFC Template](../change-management/emergency-change-rfc.md)
- NIST SP 800-84: Guide to Test, Training, and Exercise Programs for IT Plans
- CISA Cyber Tabletop Exercise Package (CTEP)
