# ITIL Request for Change (RFC): Standard Change Template

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| RFC-STD-401 | 3.1 | Reference Template (Sample) | 2026-02-15 | Annual | Portfolio Template (Example: IT Service Management Office) | Internal Standard |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

A standard change is a pre-approved, low-risk, repeatable update with tested implementation and rollback steps. Use this template to schedule and execute qualifying changes without separate CAB approval.

---

## Change Classification & Qualification Checklist

A standard change must pass all four checks. If any check fails, submit a **Normal Change** for formal review.

| Qualification Check | Standard Change Requirement | Real-World Example |
| :--- | :--- | :--- |
| **1. Proven History** | Executed at least 5 times in staging or production with zero failures. | Routine monthly Linux package updates that succeed every cycle. |
| **2. Low Risk & Scope** | Impact is isolated to a single server or off-hours maintenance window. | Rebooting a backup worker node at 02:00 UTC with zero customer impact. |
| **3. Fast Rollback** | Can revert to the previous working state in under 5 minutes. | Switching back to the previous boot kernel or restoring a config file. |
| **4. Documented Steps** | Uses an exact, peer-reviewed script or step-by-step checklist. | A bash script stored in Git with clear commands and error checks. |

---

## Roles & Responsibilities

Clear roles prevent mistakes. Here is who does what (Reference: ITIL 4 / CompTIA Project+):

| Role | Person / Team | What They Do |
| :--- | :--- | :--- |
| **Implementer** | Systems Administrator / Junior Analyst (Reference: CompTIA Linux+) | Submits the ticket, runs the change script, and tests the results. |
| **Change Manager** | ITSM Process Lead (Reference: ITIL 4) | Pre-approves this template into the service catalog and audits logs. |
| **Peer Reviewer** | Senior Engineer / Teammate | Reviews script code and confirms pre-checks pass before work starts. |
| **Service Desk** | Tier 1 Helpdesk (Reference: CompTIA A+ / HDI-SCA) | Notified of the work window so they can answer user calls accurately. |

---

## Standard Change Workflow

This workflow shows the exact path from ticket creation to ticket closure:

```mermaid
flowchart TD
    A[Open Standard Change Ticket] --> B{Does Task Match Pre-Approved Template?}
    B -- No --> C[Submit as Normal Change with CAB Review]
    B -- Yes --> D[Notify Service Desk of Maintenance Window]
    D --> E[Take Backup and Run Pre-Checks]
    E --> F[Execute Change Commands]
    F --> G{Did Post-Change Tests Pass?}
    G -- Yes --> H[Attach Test Evidence & Close Ticket as Successful]
    G -- No --> I[Run Immediate Rollback Plan]
    I --> J[Restore Previous State & Escalate to Change Manager]
```

---

## Pre-Implementation Checklist

Complete every item before running any command (Reference: NIST SP 800-128: Security-Focused Configuration Management):

- [ ] Change ticket registered in ITSM tool (ServiceNow or Jira) with scheduled maintenance window.
- [ ] Maintenance window scheduled during approved low-traffic hours (e.g., Tuesday at 21:00 UTC).
- [ ] Configuration backup or snapshot completed within the last 2 hours.
- [ ] Script peer-reviewed and tested in staging environment.
- [ ] Rollback steps verified and ready to run if needed.

---

## Step-by-Step Implementation Plan

### Real-World Example: Routine Security Patching on an API Node
In this scenario, you patch a worker node (`prod-api-worker-04`) with tested security updates during an off-hours window (Reference: CompTIA Linux+ XK0-005).

#### Step 1: Remove Server from Active Traffic
Stop traffic from hitting this server before you update it.

**Action:**
```bash
sudo consul maint -enable -reason "RFC-STD-401 routine patching"
```

**Expected Output:**
```text
Node prod-api-worker-04 maintenance mode is now active.
```

**Verification:**
```bash
consul catalog nodes -service=api-gateway
```
*Verify that `prod-api-worker-04` is no longer receiving customer traffic.*

---

#### Step 2: Apply Tested Security Updates
Install the pre-approved security update packages.

**Action:**
```bash
sudo apt-get update -y && sudo apt-get --only-upgrade install -y libssl3 linux-image-generic
```

**Expected Output:**
```text
0 upgraded, 2 newly installed, 0 to remove.
Processing triggers for man-db...
```

**Verification:**
```bash
dpkg -l libssl3 | grep ii
```
*Verify status is `ii` (installed successfully).*

---

#### Step 3: Reboot Server
Restart the system so the new kernel and libraries take effect.

**Action:**
```bash
sudo shutdown -r +1 "Rebooting for standard patching"
```

**Expected Output:**
```text
Shutdown scheduled for Tue 2026-02-15 21:15:00 UTC, use 'shutdown -c' to cancel.
```

---

## Backout Plan & Rollback Criteria

### When Do You Roll Back?
Start rollback immediately if:
1. The server does not come back online within 180 seconds after reboot.
2. The local health endpoint returns an error (HTTP 500 or timeout).
3. CPU or memory stays above 90% for more than 3 minutes.

### Rollback Action: Boot to Previous Known-Good Kernel
If the new kernel fails, tell the bootloader to load the old working kernel (Reference: CompTIA Linux+).

**Action:**
```bash
sudo grub-reboot "Advanced options for Ubuntu>Ubuntu, with Linux 6.8.0-31-generic"
sudo reboot
```

**Verification:**
```bash
uname -r
```
*Expected Output: `6.8.0-31-generic` (previous stable version).*

---

## Testing Evidence & Verification Checklist

Verify service operation and attach command outputs before closing the change ticket.

### Verification Commands
```bash
# 1. Test application health endpoint
curl -f -s -o /dev/null -w "%{http_code}\n" https://localhost:8443/healthz
# Expected output: 200

# 2. Check kernel version and system uptime
uname -r
uptime
```

### Verification Checklist Table
| Test Check | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :---: |
| Application Health | HTTP 200 OK | HTTP 200 OK | PASS |
| Service Daemon | `active (running)` | `active (running)` | PASS |
| Traffic Pool | Node re-joined cluster pool | Node re-joined cluster pool | PASS |

---

## Post-Implementation Review (PIR)

Close the change ticket as follows:
- **If Successful**: Add verification command outputs to the ticket, update status to `Closed - Successful`, and notify the team.
- **If Rollback Was Required**: Change ticket status to `Closed - Backout Executed`. Notify the Change Manager within 24 hours to review why the patch failed in production.

---

## References & Related Documentation

- [Emergency Change RFC Template](emergency-change-rfc.md)
- [VPN Gateway Failover Runbook](../runbooks/vpn-gateway-failover.md)
- [Quarterly Privileged Access Review SOP](../sops/privileged-access-review.md)
- ITIL 4 Foundation: Change Enablement Practice Guide
- CompTIA Security+ SY0-701: Security Operations & Change Management
- CompTIA Linux+ XK0-005: System Maintenance & Kernel Operations
- ISO/IEC 20000-1:2018: Service Management Systems - Configuration & Change Controls
