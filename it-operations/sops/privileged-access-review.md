# Standard Operating Procedure (SOP): Quarterly Privileged Access Review

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| SOP-IAM-201 | 3.3 | Reference Template (Sample) | 2026-02-15 | Quarterly | Portfolio Template (Example: Enterprise IAM & Compliance) | Confidential - Internal |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

### What Is a Privileged Access Review?
Think of privileged access like the master key to an apartment complex. A master key opens the front door, maintenance closets, electrical rooms, and individual apartments. You would never hand a master key to every tenant. You also would not let a contractor keep the key after their job finishes.

In IT systems, administrative accounts (like Domain Admins, Cloud Admins, or root) are master keys. A **Privileged Access Review** is a routine check to see who holds these keys. Every quarter, we ask managers: *"Does this person still need master key access to do their daily job?"* If the answer is no, we remove the key immediately.

### Why Does This Matter?
This review enforces the **Principle of Least Privilege** (CompTIA Security+, CISSP, NIST SP 800-53 AC-6). Standard user accounts have limited permissions. If an attacker steals a normal user's password, the damage stays small. If an attacker steals a Domain Admin account, they own the entire network. Regular reviews prevent "privilege creep" (when people change jobs inside a company but keep all their old permissions) and revoke orphaned accounts from former staff.

### Scope
This procedure applies to all high-privilege groups and roles across:
- **Active Directory**: Domain Admins, Enterprise Admins, Schema Admins, Backup Operators.
- **Cloud IAM**: Microsoft Entra ID (Global Admins, Privileged Role Admins), AWS IAM (AdministratorAccess), and GCP (Organization Admin).
- **Critical Infrastructure**: Hypervisors (VMware vCenter), core firewalls, database root/sysadmin accounts, and PAM vaults.

---

## Roles & Responsibilities

| Role | RACI | Specific Operational Responsibility |
| :--- | :---: | :--- |
| **IAM Compliance Analyst** | **R** | Extracts user lists, formats review worksheets, and tracks sign-offs. |
| **Department Resource Owner** | **A** | Reviews direct reports and explicitly approves or rejects continued access. |
| **Identity Administration Team** | **R** | Removes revoked access in Active Directory, Cloud consoles, or PAM vaults within 48 hours. |
| **Internal / External Audit Lead** | **C** | Inspects completed review logs and verifies evidence samples for compliance. |
| **Impacted Employees** | **I** | Receives automated ticket notification when unapproved access is removed. |

*(R = Responsible, A = Accountable, C = Consulted, I = Informed)*

---

## Privileged Access Review Workflow

```mermaid
flowchart TD
    A[Trigger: Start of Fiscal Quarter] --> B[IAM Analyst Extracts Active Admin Roster]
    B --> C[Generate Review Tickets for Department Managers]
    C --> D[Managers Review Roster: Approve or Revoke?]
    D -- Retain Access --> E[Manager Submits Written Business Justification]
    D -- Remove Access --> F[Manager Marks Access for Immediate Revocation]
    E --> G[IAM Analyst Validates Justification]
    F --> H[IAM Engineers Remove User from Admin Groups]
    G --> I[Compile Final Quarterly Audit Evidence Package]
    H --> I
    I --> J[Manager & Compliance Sign-Off Completed]
```

---

## Step-by-Step Procedure

### Phase 1: Extract Privileged Account Lists (T+0 to T+5 Days)

Run these simple extraction commands to pull all active administrative accounts.

#### 1. Export Active Directory Domain Admins (CompTIA Linux+, CompTIA Security+)
Open PowerShell as an administrator:

```powershell
# Export all members of the Domain Admins group to a clean CSV report
Import-Module ActiveDirectory

$GroupName = "Domain Admins"
$OutputFile = "C:\Audit\Domain_Admins_Quarterly_$(Get-Date -Format 'yyyy-MM-dd').csv"

Get-ADGroupMember -Identity $GroupName -Recursive | 
    Get-ADUser -Properties Enabled, Title, Department, Manager, LastLogonDate | 
    Select-Object Name, SamAccountName, Enabled, Title, Department, 
                  @{Name="Manager"; Expression={(Get-ADUser $_.Manager).Name}}, 
                  LastLogonDate | 
    Export-Csv -Path $OutputFile -NoTypeInformation

Write-Host "Active Directory privileged export complete: $OutputFile" -ForegroundColor Green
```

#### 2. Export Inactive Privileged Accounts (Accounts not logged in for 90 days)
```powershell
# Flag dormant admin accounts that should be disabled immediately
$90DaysAgo = (Get-Date).AddDays(-90)

Get-ADGroupMember -Identity "Domain Admins" -Recursive | 
    Get-ADUser -Properties LastLogonDate, Enabled | 
    Where-Object { $_.LastLogonDate -lt $90DaysAgo -and $_.Enabled -eq $true } | 
    Select-Object Name, SamAccountName, LastLogonDate | 
    Export-Csv -Path "C:\Audit\Stale_Admins_$(Get-Date -Format 'yyyy-MM-dd').csv" -NoTypeInformation
```

---

### Phase 2: Manager Review and Attestation (T+6 to T+20 Days)

1. **Distribute Worksheets**: The IAM team sends the CSV list to each manager via the ticketing system (ServiceNow / Jira).
2. **Review Criteria**:
   - **Keep Access**: The manager must write a one-sentence business reason why the user still needs admin rights today.
   - **Remove Access**: If the user transferred teams, changed projects, or no longer runs admin tasks, mark "REVOKE".
3. **Escalation**: If a manager does not reply within 10 business days, send a reminder. If no reply after 15 days, escalate to the department director.

---

### Phase 3: Revoke Access and Deprovision Rights (T+21 to T+25 Days)

When a manager marks an account for removal or fails to re-certify:

```powershell
# 1. Remove the user from the Domain Admins group safely
$TargetUser = "jdoe_admin"
Remove-ADGroupMember -Identity "Domain Admins" -Members $TargetUser -Confirm:$false

# 2. Disable stale dedicated admin account if no longer needed
Disable-ADAccount -Identity $TargetUser

# 3. Log action in the change ticket
Write-Host "Revoked Domain Admin rights for: $TargetUser" -ForegroundColor Yellow
```

For Cloud accounts (Microsoft Entra ID / Azure / AWS):
- Open Microsoft Entra Admin Center -> Privileged Identity Management (PIM) -> Remove assigned role.
- For AWS IAM, detach the `AdministratorAccess` managed policy from the user's role.

---

## Verification & Audit Evidence

### 1. Verify Removal in Active Directory
Check that the target user is no longer in the privileged group:

```powershell
# Verify user no longer appears in Domain Admins
Get-ADGroupMember -Identity "Domain Admins" | Where-Object { $_.SamAccountName -eq "jdoe_admin" }
# Expected output: (Empty / No results returned)
```

### 2. Verify Audit Trail Package
To pass SOC 2 and SOX audits (CompTIA Security+, ISO/IEC 27001), save the following items in the secure compliance vault:
- The raw CSV extract showing who had access on Day 1.
- Approved change tickets showing manager sign-offs with timestamps.
- PowerShell execution logs proving revoked users were removed.
- Final clean CSV extract confirming only authorized administrators remain.

---

## References & Industry Standards

- **CompTIA Security+**: Domain 3.0 (Identity and Access Management - Principle of Least Privilege & Account Reviews).
- **CompTIA Linux+ / Server+**: Administrative group management and user auditing.
- **ITIL 4 Foundation**: Service Management Practices - Information Security Management.
- **NIST SP 800-53 Rev. 5**: AC-2 (Account Management), AC-6 (Least Privilege).
- **SOC 2 Type II**: Common Criteria CC6.2 and CC6.3 (Access management reviews).
- [Standard Change Template](../change-management/standard-change-template.md)
- [User Offboarding SOP](user-offboarding.md)
