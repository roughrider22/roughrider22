# ITIL Request for Change (RFC): Emergency Change Procedure

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| RFC-EMERG-402 | 3.3 | Reference Template (Sample) | 2026-02-20 | Annual | Portfolio Template (Example: Emergency Change Advisory Board (ECAB)) | Internal Operational |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

### What Is an Emergency Change?
An emergency change is an immediate fix applied to production systems to restore a broken critical service or block an active cyberattack (Reference: ITIL 4 Specialist: Create, Deliver and Support).

Think of an emergency change like a burst water pipe in your house:
- Water is flooding the kitchen right now.
- You do not schedule a family committee meeting for next Tuesday to discuss fixing it.
- You turn off the main water valve immediately.
- Once the flood stops, you inspect the cause, fix the pipe permanently, and document what happened.

### Why Does This Matter?
When an enterprise service goes down, every minute costs money, disrupts customer business, or leaves data exposed (Reference: CompTIA Security+ SY0-701: Incident Response). Normal change management processes take days to review and approve tickets. Emergency change bypasses normal waiting periods so engineers can fix the fire immediately—while still maintaining accountability.

---

## Emergency Change Qualification Criteria

Emergency changes skip normal scheduling, so people might try to misuse them. To prevent misuse, strict rules decide what qualifies as an emergency change (Reference: ITIL 4 / CompTIA CySA+ CS0-003).

### What Qualifies as an Emergency Change?
A change qualifies as an emergency **only** if it meets one of these conditions:
1. **Critical Outage (SEV-1)**: Core business service or customer website is completely down.
2. **Active Cyberattack**: Attackers are actively exploiting a critical security vulnerability (such as a zero-day flaw listed in the CISA Known Exploited Vulnerabilities catalog).
3. **Severe Safety or Infrastructure Risk**: Imminent danger of hardware destruction, datacenter fire, or data loss.

### What Does NOT Qualify?
- "I forgot to submit my change ticket on time for tomorrow's release."
- "My manager wants this new feature deployed before Friday."
Poor planning or missed deadlines do **not** qualify as an emergency change.

---

## Roles & ECAB Authority (Who Approves?)

You cannot push an emergency change alone without telling anyone. To keep systems safe, three specific leaders form the Emergency Change Advisory Board (ECAB) and must approve the action (Reference: ITIL 4 - Change Enablement Practice):

| Role | Who Holds This Role | What They Do |
| :--- | :--- | :--- |
| **Incident Commander** | Operations Duty Manager (Reference: ITIL 4 Incident Management) | Confirms the severe incident (SEV-1) is real and approves fast action. |
| **Technical Approver** | Senior Engineer / Lead Architect | Checks the fix to ensure it will not cause bigger system outages. |
| **Change Authority** | Change Manager or CISO Delegate (Reference: CompTIA Security+) | Grants formal permission to bypass normal CAB scheduling. |

*Quorum Rule: You must have approval from all three roles before running commands in production.*

---

## Emergency Change Workflow

```mermaid
flowchart TD
    A[Critical Outage or Active Attack Detected] --> B[Open Emergency RFC Ticket]
    B --> C[Join Emergency Bridge with 3 ECAB Approvers]
    C --> D{Did All 3 ECAB Leaders Approve?}
    D -- No --> E[Halt Execution & Choose Alternative Fix]
    D -- Yes --> F[Record Verbal Approval in Ticket]
    F --> G[Execute Emergency Fix Commands]
    G --> H{Did Fix Restore the Service?}
    H -- No --> I[Trigger Emergency Rollback Immediately]
    H -- Yes --> J[Confirm System Stable & Close Active Outage]
    I --> K[Hold Post-Implementation Review within 48 Hours]
    J --> K
```

---

## Emergency Approval Procedure

When an outage happens, speed is critical:

1. **Join the Emergency Call**: Jump onto the active incident bridge (Slack, Microsoft Teams, or bridge phone call).
2. **Explain the Fix in Plain Words**: State what broke, what command or rule you will run, and how you will roll back if it fails.
3. **Record Verbal Approval**: When all 3 ECAB approvers say "Approved", write their names and timestamps directly in the ticket:
   > *"Emergency approval given by [Incident Commander], [Lead Engineer], and [Change Manager] at 14:15 UTC under incident INC-88901."*
4. **Retroactive Sign-Off**: Approvers click digital approval buttons in the ticketing system within 4 hours after the emergency is resolved.

---

## Step-by-Step Implementation Plan

### Real-World Example: Blocking Malicious Traffic at the Network Firewall
In this scenario, attackers are hitting port 7001 on your public edge router to exploit a zero-day web vulnerability. You must block port 7001 immediately (Reference: CompTIA Network+ N10-008 / CompTIA Security+ SY0-701).

#### Step 1: Backup Current Working Configuration
Always save the current router configuration before modifying rules so you can undo changes quickly.

**Action:**
```bash
ssh netadmin@edge-rt01.corp.internal "copy running-config flash:pre-emergency-INC-88901.cfg"
```

**Expected Output:**
```text
[OK] Configuration copied to flash:pre-emergency-INC-88901.cfg
```

---

#### Step 2: Apply Emergency Firewall Access Rule
Block port 7001 inbound traffic to stop the attacker.

**Action:**
```bash
ssh netadmin@edge-rt01.corp.internal << 'EOF'
configure terminal
ip access-list extended EDGE-INBOUND-FILTER
 10 deny tcp any any eq 7001
 20 permit ip any any
 exit
commit
exit
EOF
```

**Expected Output:**
```text
Configuration committed successfully. Exiting configuration mode.
```

---

## Backout Plan & Fallback Steps

### When Do You Roll Back?
If the emergency change causes unexpected errors (e.g., blocking legitimate customer traffic or dropping network connections), roll back immediately (Reference: ITIL 4 Service Operations).

### Rollback Action: Restore Saved Configuration
Revert the network router to the saved backup taken in Step 1.

**Action:**
```bash
ssh netadmin@edge-rt01.corp.internal << 'EOF'
configure terminal
copy flash:pre-emergency-INC-88901.cfg running-config
commit
exit
EOF
```

**Verification:**
```bash
ssh netadmin@edge-rt01.corp.internal "show ip access-list EDGE-INBOUND-FILTER"
```
*Verify port 7001 deny rule is removed and normal traffic flows.*

---

## Testing Evidence & Verification Checklist

Confirm system health before releasing the incident bridge (Reference: NIST SP 800-61 Rev. 3: Incident Response Recommendations and Considerations for Cybersecurity Risk Management).

### Verification Commands
```bash
# Verify attacker port 7001 is now filtered/blocked
nc -zvw3 edge-rt01.corp.internal 7001
# Expected output: Connection timed out or connection refused

# Verify normal web traffic on port 443 is working
curl -I https://api.corp.internal/healthz
# Expected output: HTTP/2 200 OK
```

### Verification Checklist Table
| Audit Check | Verification Requirement | Status |
| :--- | :--- | :---: |
| ECAB Quorum | 3 verbal approvals recorded in ticket with timestamps | PASS |
| Configuration Backup | Backup file saved prior to rule change | PASS |
| Exploit Blocked | Inbound packets to port 7001 dropped | PASS |
| Production Restored | Core customer services responding normally | PASS |

---

## Post-Implementation Review (PIR)

Emergency changes fix problems under stress. Therefore, an enterprise requires a mandatory review within **48 hours** to learn from the event and prevent repeats (Reference: ITIL 4 / CompTIA CySA+):

1. **Hold a 30-Minute Team Review**: The implementer, ECAB approvers, and Incident Commander meet.
2. **Answer Three Simple Questions**:
   - What root cause forced us into an emergency?
   - Did the emergency fix work cleanly without creating new issues?
   - What permanent fix will prevent this emergency from ever happening again?
3. **Record Findings**: Attach execution logs, root cause analysis, and permanent action items to the ticket before final sign-off.

---

## References & Related Documentation

- [Standard Change Template](standard-change-template.md)
- [Ransomware Incident Containment Runbook](../runbooks/ransomware-containment.md)
- [Datacenter Power Loss Runbook](../disaster-recovery/datacenter-power-loss.md)
- [Cyber Crisis Tabletop Simulation](../tabletop/ransomware-incident-simulation.md)
- ITIL 4 Specialist: Create, Deliver and Support (CDS) - Emergency Change Practice
- CompTIA Security+ SY0-701: Security Incident Management & Emergency Operations
- CompTIA Network+ N10-008: Network Security & Firewall Access Control Lists
- NIST SP 800-61 Rev. 3: Incident Response Recommendations and Considerations for Cybersecurity Risk Management
- NIST SP 800-128: Guide for Security-Focused Configuration Management
