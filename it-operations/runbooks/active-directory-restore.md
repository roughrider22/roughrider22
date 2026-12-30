# Operational Runbook: Active Directory Domain Controller Recovery

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| RB-DIR-305 | 3.2 | Reference Template (Sample) | 2026-02-20 | Annual | Portfolio Template (Example: Directory Services & Enterprise IAM) | Restricted - Infrastructure Critical |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

### What Is Active Directory and Why Does It Need Recovery?
Active Directory (AD) is the central phonebook and passport office for an entire company. Every time an employee logs into a laptop, checks their email, or opens a shared file folder, Active Directory confirms who they are.

If a Domain Controller (DC)—the server running Active Directory—crashes or catches a virus, users cannot log in. This runbook explains how to safely restore a Domain Controller from a backup.

### The Big Concept: Non-Authoritative vs. Authoritative Restore
Understanding this difference is critical (CompTIA Server+, CompTIA Security+, Microsoft AZ-800):

1. **Non-Authoritative Restore (The Normal Way)**:
   - *Analogy*: Think of restoring your personal smartphone from last night's cloud backup. Once the phone turns on and connects to the internet, it automatically receives all new messages and emails sent during the outage from other servers.
   - *When to use*: A single Domain Controller has a hardware failure, disk crash, or bad software update. You restore it, and the other healthy Domain Controllers bring it up to date.
2. **Authoritative Restore (The Override Way)**:
   - *Analogy*: Imagine you accidentally deleted a shared family photo album, and the deletion synchronized across everyone's phone. If you restore your phone normally, the network will tell your phone, *"That album was deleted,"* and wipe it out again! With an authoritative restore, you yell to the network: *"My copy is the master copy! Overwrite everyone else!"*
   - *When to use*: Someone accidentally deletes an entire Department or Organizational Unit (OU) of 500 users from Active Directory, and that mistake replicated across the company.

---

## Roles & RACI Matrix

| Role | RACI | Specific Operational Mandate |
| :--- | :---: | :--- |
| **Directory Services Lead** | **A** | Decides whether the situation requires Non-Authoritative or Authoritative restore. |
| **Windows Systems Administrator** | **R** | Boots the server into DSRM mode, runs `wbadmin` restore, and tests replication. |
| **Backup Storage Administrator** | **R** | Locates the clean backup image from immutable storage repository. |
| **Security Operations Analyst** | **C** | Confirms the chosen backup was taken *before* any malware or ransomware event. |
| **Helpdesk / Service Desk Lead** | **I** | Informs end users of scheduled maintenance or temporary login slowness. |

*(R = Responsible, A = Accountable, C = Consulted, I = Informed)*

---

## Recovery Workflow

```mermaid
flowchart TD
    A[Disaster Event: DC Crash or Accidental Deletion] --> B{Determine Scenario Type}
    B -- Single DC Failure --> C[Select Latest Good System State Backup]
    B -- Accidental Deletion of Users/OUs --> D[Select Backup from Just Before Deletion]
    C --> E[Reboot DC into Directory Services Restore Mode - DSRM]
    D --> E
    E --> F[Run wbadmin System State Recovery]
    F --> G{Need Authoritative Override?}
    G -- No: Standard Non-Authoritative --> H[Reboot Server to Normal Windows Mode]
    G -- Yes: Authoritative OU Restore --> I[Run ntdsutil to Mark Object as Authoritative]
    I --> H
    H --> J[Sync with Partner DCs via repadmin]
    J --> K[Run dcdiag Health Tests & Confirm Pass]
```

---

## Step-by-Step Execution Procedure

### Before You Start: Check the Backup Age

The backup must be newer than the Active Directory **tombstone lifetime** (default: 180 days). Do not restore an older backup. It can bring back deleted objects that the other servers no longer track (lingering objects).

```cmd
wbadmin get versions -backupTarget:\\backup-repo\ad_backups\DC01
```

---

### Step 1: Boot into Directory Services Restore Mode (DSRM)
To restore Active Directory files, the Active Directory database (`ntds.dit`) must be unlocked. This requires booting into a special repair mode called DSRM (CompTIA Server+, Microsoft AZ-800).

Open an administrative command prompt on the Domain Controller console:

```cmd
:: 1. Tell Windows to boot into Active Directory Safe Mode on next restart
bcdedit /set safeboot dsrepair

:: 2. Restart the server immediately
shutdown /r /t 0
```

Log in using the local administrator account: `.\Administrator` and the company's secure DSRM password.

---

### Step 2: Restore System State via `wbadmin` (Non-Authoritative)
Once booted into DSRM, run the built-in Windows Server Backup command line tool (`wbadmin`):

```cmd
:: 1. List available backup versions from the backup storage server
wbadmin get versions -backupTarget:\\backup-repo\ad_backups\DC01

:: 2. Start the system state restore (replace date/time with your target backup version)
wbadmin start systemstaterecovery -version:11/28/2026-04:00 -backupTarget:\\backup-repo\ad_backups\DC01 -quiet
```

*Note: This command restores the registry, system files, and the Active Directory database.*

---

### Step 3: Run Authoritative Restore (ONLY IF ACCIDENTAL DELETION OCCURRED)
*Skip this step if you are just fixing a crashed server! Only do this if users or organizational units were mistakenly deleted across the entire domain.*

Before rebooting the server, run `ntdsutil` to tell Windows that your restored objects take priority over all other servers:

```cmd
:: Launch ntdsutil command shell
ntdsutil
activate instance ntds
authoritative restore

:: Restore the deleted Marketing organizational unit and make it authoritative
restore subtree "OU=Marketing,DC=corp,DC=internal"
quit
quit
```

---

### Step 4: Return to Normal Windows Mode
Once the restore finishes, remove Safe Mode and restart normally:

```cmd
:: 1. Remove the safe boot setting
bcdedit /deletevalue safeboot

:: 2. Restart into normal production mode
shutdown /r /t 0
```

---

## Verification & Health Check

After the Domain Controller boots back up, run these three quick checks to ensure everything works properly (CompTIA Network+, Microsoft AZ-800):

### 1. Check Replication Health
Run `repadmin` to make sure this server is communicating and syncing with other Domain Controllers:

```cmd
:: Check replication summary across all domain controllers
repadmin /replsummary

:: Force an immediate synchronization with partners
repadmin /syncall /AdeP
```
*Look for: "0 fails" in the output.*

### 2. Run Comprehensive Diagnostics (`dcdiag`)
Run the built-in test suite to check DNS, connectivity, and database status:

```cmd
dcdiag /v /c /d /e
```
*Verify that critical tests (Connectivity, Advertising, Replications, Services) report "Passed".*

### 3. Verify Active Directory Services Status
Open PowerShell and verify the core service is running:

```powershell
Get-Service -Name NTDS, Netlogon, Kdc, DNS | Select-Object Name, Status, StartType
```
*All four services must show status `Running` and startup type `Automatic`.*

---

## If You See a USN Rollback (Event ID 2095)

A USN rollback means that the server went back in time and its changes no longer match its partners.

1. Disconnect the Domain Controller from the network immediately.
2. Do not let it replicate.
3. Escalate to the Directory Services Lead.
4. Remove the server with forced demotion and metadata cleanup, then rebuild it.

---

## References & Related Documentation

- **CompTIA Server+**: Domain 4.0 (Troubleshooting - Storage, Operating Systems, and Directory Disaster Recovery).
- **CompTIA Security+**: Domain 2.0 (Threats, Vulnerabilities, and Mitigations - Resilience and Redundancy).
- **Microsoft Certified**: Windows Server Hybrid Administrator Associate (Exam AZ-800) - Active Directory Domain Services Disaster Recovery.
- **ITIL 4 Foundation**: Service Management Practices - Incident Management and Service Continuity Management.
- [Ransomware Incident Containment Runbook](ransomware-containment.md)
- [Emergency Change RFC Template](../change-management/emergency-change-rfc.md)
- [Datacenter Total Power Loss Runbook](../disaster-recovery/datacenter-power-loss.md)
- [User Offboarding SOP](../sops/user-offboarding.md)
- [Quarterly Privileged Access Review SOP](../sops/privileged-access-review.md)
