# Standard Operating Procedure (SOP): Enterprise User Offboarding & Deprovisioning

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| SOP-IAM-102 | 3.3 | Reference Template (Sample) | 2026-02-18 | Semi-Annual | Portfolio Template (Example: Identity & Access Management (IAM)) | Confidential - Internal |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

### What Is User Offboarding?
Think of user offboarding like checking out of a hotel or moving out of a rented apartment. When you check out, you turn in your room keys, settle your bill, and the front desk deactivates your keycard so it cannot open the door anymore.

In an enterprise, when an employee leaves the company (resignation, retirement, or termination), IT must revoke all their digital and physical keys. This means disabling their computer accounts, canceling email access, revoking VPN permissions, and collecting their company-owned laptop and security badge.

### Why Does This Matter?
Prompt offboarding prevents **unauthorized access and data theft** (CompTIA Security+, CompTIA A+, ISO/IEC 27001, NIST SP 800-53 AC-2). If an ex-employee still has an active password weeks after leaving, they could log in from home, download confidential customer files, or accidentally trigger service disruptions. Timely offboarding protects company data and keeps software licensing costs accurate by reclaiming unused subscriptions.

### Scope & SLAs
This SOP covers all departing full-time employees, contractors, and temporary interns.

| Offboarding Type | Trigger Condition | Execution SLA | Authorizing Party |
| :--- | :--- | :--- | :--- |
| **Standard Departure** | Planned resignation or retirement | Within 4 hours of final shift | HR Notification Ticket |
| **Urgent Departure** | Involuntary termination or security risk | **Immediate (< 15 minutes)** | HR Lead & Security Officer |

---

## Roles & Responsibilities

| Role | RACI | Specific Operational Responsibility |
| :--- | :---: | :--- |
| **IT Service Desk Analyst** | **R** | Disables accounts, kills active sessions, converts mailboxes, and reclaims licenses. |
| **HR Operations Representative** | **A** | Submits offboarding ticket with exact termination date and time. |
| **Asset Management Specialist** | **R** | Tracks, receives, inspects, and wipes returned company laptops and mobile devices. |
| **Direct Department Manager** | **C** | Identifies critical emails/files that require delegation or forwarding. |
| **Security Operations Center (SOC)** | **I** | Monitors SIEM logs for any unauthorized login attempts from the departed account. |

*(R = Responsible, A = Accountable, C = Consulted, I = Informed)*

---

## Offboarding Lifecycle Workflow

```mermaid
flowchart TD
    A[HR Submits Offboarding Request] --> B{Urgent or Standard?}
    B -- Urgent / Immediate --> C[Immediate Account Lock & Session Revocation]
    B -- Standard Schedule --> D[Queue Execution for End of Shift]
    D --> C
    C --> E[Active Directory: Disable Account & Reset Password]
    E --> F[Cloud IAM: Revoke Entra ID / Google / Okta Tokens]
    F --> G[Convert Mailbox to Shared & Setup Auto-Reply]
    G --> H[Reclaim SaaS Licenses: M365, Slack, Salesforce]
    H --> I[Collect Physical Laptop & Perform Remote Wipe]
    I --> J[Close Offboarding Ticket & File Audit Evidence]
```

---

## Offboarding Execution Procedure

### Before You Start: Check for a Legal Hold

Ask Legal if the user's mailbox or files are part of a court case, an investigation or a retention order. Do not delay the account lock in Step 1. Get the answer before you change the mailbox (Step 3), remove licenses (Step 4) or wipe a device (Step 5).

If there is a legal hold, put the mailbox on hold. Stop all scheduled deletion jobs for this user. Keep the license and do not wipe devices until Legal approves:

```powershell
Set-Mailbox -Identity "$Username@company.com" -LitigationHoldEnabled $true
```

---

### Step 1: Lock Account and Kill Active Sessions (T+0 Minutes)

The first priority is cutting off active access so no new connections can be made (CompTIA Security+, CompTIA Network+).

Open administrative PowerShell:

```powershell
Import-Module ActiveDirectory
Import-Module Microsoft.Graph.Users

$Username = "jdoe"

# 1. Reset user password to a random 32-character string to break saved logins
$RandomPassword = [System.Web.Security.Membership]::GeneratePassword(32, 8) | ConvertTo-SecureString -AsPlainText -Force
Set-ADAccountPassword -Identity $Username -NewPassword $RandomPassword -Reset

# 2. Disable the Active Directory user account
Disable-ADAccount -Identity $Username

# 3. Move user object to the Disabled Accounts organizational unit
Move-ADObject -Identity (Get-ADUser $Username).DistinguishedName -TargetPath "OU=Disabled Users,DC=corp,DC=internal"

Write-Host "Active Directory account locked and disabled: $Username" -ForegroundColor Green
```

### Step 2: Revoke Cloud Tokens and Sessions (T+5 Minutes)

Terminating active cloud sessions prevents the user from continuing to browse internal apps on already-open browser tabs (CompTIA Security+).

```powershell
# Connect to Microsoft Graph and revoke all active OAuth refresh tokens
$CloudUser = Get-MgUser -UserId "$Username@company.com"

# Invalidate all active browser and desktop sessions immediately
Revoke-MgUserSignInSession -UserId $CloudUser.Id

Write-Host "Active Microsoft 365 cloud sessions revoked for: $Username" -ForegroundColor Green
```

### Step 3: Handle Email and File Delegation (T+15 Minutes)

Ensure business continuity by converting the departed employee's mailbox into a free shared mailbox and granting read access to their direct supervisor:

```powershell
# Exchange Online PowerShell module
Connect-ExchangeOnline

$UserUPN = "$Username@company.com"
$ManagerUPN = "manager@company.com"

# 1. Convert mailbox to Shared Mailbox (frees up paid Microsoft 365 license)
Set-Mailbox -Identity $UserUPN -Type Shared

# 2. Grant manager read-only access to review customer emails
Add-MailboxPermission -Identity $UserUPN -User $ManagerUPN -AccessRights FullAccess -InheritanceType All

# 3. Configure automated out-of-office message for external senders
Set-MailboxAutoReplyConfiguration -Identity $UserUPN -AutoReplyState Enabled `
    -ExternalMessage "Thank you for your email. This individual is no longer with the organization. Please redirect inquiries to $ManagerUPN."

Write-Host "Mailbox converted to shared and delegated to manager." -ForegroundColor Green
```

### Step 4: Reclaim Software Licenses (T+30 Minutes)

Reclaim expensive licenses so they can be assigned to new hires without extra cost (ITIL 4 Foundation).

- Remove Microsoft 365 E5 / Business Premium license from the account.
- Deactivate third-party SaaS accounts: Salesforce, Zoom, Slack, Jira, GitHub, and Adobe Creative Cloud.

### Step 5: Hardware Asset Recovery and Remote Wipe (T+24 to T+72 Hours)

1. **Laptops & Smartphones**: Shipping return boxes are automatically dispatched to remote workers.
2. **MDM Remote Lock**: If a laptop is reported lost or unreturned, issue an immediate remote wipe via Microsoft Intune or Jamf:
   ```powershell
   # Wipe managed Intune device if hardware recovery fails
   $Device = Get-IntuneManagedDevice | Where-Object { $_.userPrincipalName -eq $UserUPN }
   Invoke-IntuneManagedDeviceWipeDevice -managedDeviceId $Device.id
   ```

---

## Verification & Sign-Off Checklist

Before closing the offboarding ticket, the IT analyst must verify each item on this checklist:

- [ ] **Active Directory**: Account shows as `Disabled` and resides in `OU=Disabled Users`.
- [ ] **Cloud Sessions**: Microsoft Graph confirms `Revoke-MgUserSignInSession` returned success.
- [ ] **VPN & 2FA**: User is removed from VPN access groups; Duo / Entra MFA tokens disabled.
- [ ] **Email Delegation**: Out-of-office autoreply active; manager confirmed receipt of shared mailbox access.
- [ ] **SaaS Reclaim**: Paid licenses removed from M365 admin portal and third-party SaaS consoles.
- [ ] **Physical Hardware**: Laptop and security badge logged as returned in IT Asset Inventory.

```powershell
# Fast verification command
$Status = Get-ADUser -Identity $Username -Properties Enabled
if ($Status.Enabled -eq $false) {
    Write-Host "VERIFICATION PASSED: Account $Username is confirmed disabled." -ForegroundColor Green
} else {
    Write-Host "VERIFICATION FAILED: Account $Username is still active!" -ForegroundColor Red
}
```

---

## References & Related Frameworks

- **CompTIA Security+**: Domain 3.0 (Identity and Access Management - Account Lifecycle & Deprovisioning).
- **CompTIA A+**: Core 2, Domain 2.0 (Security Procedures - Account Management and Physical Security).
- **ITIL 4 Foundation**: Service Management Practices - Service Request Management & Asset Management.
- **NIST SP 800-53 Rev. 5**: AC-2 (Account Management), PE-3 (Physical Access Control).
- **ISO/IEC 27001:2022**: Control A.5.10 (Acceptable use), Control A.9.2.6 (Removal of access rights).
- [Quarterly Privileged Access Review SOP](privileged-access-review.md)
- [Standard Change Template](../change-management/standard-change-template.md)
