# Standard Operating Procedure: Windows Systems Administration Automation

---

## Index
1. Executive Summary (BLUF)
2. Operational Context & Problem Statement
3. Module Architecture & Repository Contents
4. Step-by-Step Execution Procedures
5. Automated Validation & Pester Test Suite
6. Field Engineering Notes & Troubleshooting Matrix
7. Authoritative References & Standards

---

## 1. Executive Summary (BLUF)
Bottom Line Up Front: This toolkit automates core Windows Server and Active Directory administrative workflows, eliminating manual GUI operations (RSAT, Hyper-V Manager) that introduce identity drift and server misconfigurations. It provides four lab-tested PowerShell automation scripts for batch user provisioning, stale account lifecycle remediation, server role baseline enforcement, and Generation 2 Hyper-V virtual machine deployment. All scripts support `-WhatIf` / `-Confirm` safety switches and execute without third-party dependencies. Test coverage includes 13 static Pester unit test blocks across all four test files.

---

## 2. Operational Context & Problem Statement
Manual enterprise Windows administration creates three critical security and operational hazards:
1. **Human Error in Identity Lifecycle:** Manual data entry during onboarding causes syntax mismatches in user principal names (UPN), omitted security group memberships, and orphaned accounts.
2. **Privilege Creep & Inactive Account Exposure:** Decommissioned contractor or employee accounts that remain active and unmonitored become primary footholds for lateral movement and credential abuse.
3. **Configuration Drift Across Member Servers:** Manually provisioned servers frequently lack organizational auditing agents, remote administration tooling (RSAT), or encryption baselines (BitLocker).

This toolkit provides reproducible, idempotent PowerShell scripting supporting repeatable lab practices aligned with **NIST SP 800-53 Rev. 5 (IA-4 Identifier Management, CM-2 Baseline Configuration)**.

---

## 3. Module Architecture & Repository Contents

```
automation/windows/
├── scripts/
│   ├── New-ADUserBatch.ps1            # Idempotent batch AD user provisioning
│   ├── Get-ADStaleAccounts.ps1        # Inactive account audit and automated disabling
│   ├── Install-ServerRoleBaseline.ps1 # Idempotent server feature/role deployment
│   └── New-HyperVVirtualMachine.ps1   # Gen 2 VM provisioning with storage & networking
├── tests/
│   ├── New-ADUserBatch.Tests.ps1
│   ├── Get-ADStaleAccounts.Tests.ps1
│   ├── Install-ServerRoleBaseline.Tests.ps1
│   └── New-HyperVVirtualMachine.Tests.ps1
└── README.md                          # This Standard Operating Procedure
```

---

## 4. Step-by-Step Execution Procedures

### Step 4.1: Batch User Provisioning (`New-ADUserBatch.ps1`)
Ingest a collection of user objects and create accounts with baseline security group mapping:
```powershell
# Define onboarding payload
$newHires = @(
    [PSCustomObject]@{
        SamAccountName = "jdoe"
        GivenName      = "John"
        Surname        = "Doe"
        Department     = "Cyber Operations"
        Path           = "OU=Users,OU=Operations,DC=contoso,DC=local"
    }
)

# Execute dry-run preview first
.\scripts\New-ADUserBatch.ps1 -Users $newHires -GroupName "Domain Users" -WhatIf

# Supply the initial password as a secure string, or omit -DefaultPassword to be prompted securely
$initialPassword = Read-Host -Prompt "Initial password for new accounts" -AsSecureString

# Execute production provisioning
.\scripts\New-ADUserBatch.ps1 -Users $newHires -GroupName "Domain Users" -DefaultPassword $initialPassword
```
There is no default password. If -DefaultPassword is omitted or empty, the script prompts for the password securely. If no password is entered, it stops before creating any account.

### Step 4.2: Stale Account Remediation (`Get-ADStaleAccounts.ps1`)
Audit accounts inactive for greater than 90 days, followed by targeted remediation:
```powershell
# Step 1: Execute non-destructive audit (Default mode)
.\scripts\Get-ADStaleAccounts.ps1 -DaysInactive 90 -AccountType User -Action Audit

# Step 2: Remediate inactive accounts (Disables account, retains SID/mailbox)
.\scripts\Get-ADStaleAccounts.ps1 -DaysInactive 90 -AccountType User -Action Disable -WhatIf
```

### Step 4.3: Server Baseline Role Hardening (`Install-ServerRoleBaseline.ps1`)
Verify and install required baseline roles and RSAT tooling idempotently:
```powershell
.\scripts\Install-ServerRoleBaseline.ps1 -Features @("RSAT", "BitLocker")
```

### Step 4.4: Generation 2 Hyper-V Virtual Machine Provisioning (`New-HyperVVirtualMachine.ps1`)
Deploy a standardized Gen 2 VM with dynamic memory and VHDX disk:
```powershell
.\scripts\New-HyperVVirtualMachine.ps1 `
    -VMName "SRV-APP01" `
    -VHDXPath "C:\Hyper-V\Virtual Hard Disks\SRV-APP01.vhdx" `
    -VHDSizeBytes 64GB `
    -MemoryStartupBytes 4GB `
    -SwitchName "Lab-Internal-vSwitch" `
    -WhatIf
```

---

## 5. Automated Validation & Pester Test Suite
Execute the Pester test suite to validate command binding, error handling, parameter validation, and cmdlet execution paths:
```powershell
pwsh -NoProfile -Command "Invoke-Pester -Path tests/ -Output Detailed"
```
**Test Coverage:** 13 static Pester It blocks across all 4 test files (run locally with PowerShell 7; not executed in GitHub Actions CI).

---

## 6. Field Engineering Notes & Troubleshooting Matrix

### Practitioner Field Notes
- **Active Directory Inactivity Replication:** `Search-ADAccount` inspects the `LastLogonTimestamp` attribute. By default, Active Directory replicates this attribute every 14 days (minus a randomized variance). For precision auditing of critical privileged tiers, query all Domain Controllers directly for the un-replicated `LastLogon` attribute.
- **Account Disabling vs. Deletion:** In enterprise operations, never delete an inactive account immediately. Disabling the account preserves the Security Identifier (SID), access control lists (ACLs), and mailbox data in case of legal discovery or authorized rehiring.
- **Pipeline Hygiene:** All scripts terminate internal cmdlet streams using `| Out-Null` to prevent extraneous output objects from polluting the PowerShell pipeline stream.

### Troubleshooting Matrix

| Issue / Error | Probable Root Cause | Field Remediation |
| :--- | :--- | :--- |
| `ActiveDirectory module not found` | Running on client OS without RSAT or running on Linux. | On Windows: Install RSAT via `Add-WindowsCapability -Online -Name Rsat.ActiveDirectory.DS-LDS.Tools~~~~0.0.1.0`. On Linux: Pester tests automatically shim AD cmdlets. |
| `Access is denied (0x80070005)` | Running shell without elevated administrator privileges. | Open PowerShell console via right-click "Run as Administrator". |
| `Hyper-V switch not found` | Virtual Switch name does not match host configuration. | Run `Get-VMSwitch` to inspect available switch names prior to provisioning. |

---

## 7. Authoritative References & Standards
1. **NIST SP 800-53 Rev. 5:** [Security and Privacy Controls for Information Systems (IA-4, CM-2)](https://csrc.nist.gov/publications/detail/sp/800-53/rev-5/final)
2. **CIS Microsoft Windows Server Benchmarks (General Reading):** [Center for Internet Security](https://www.cisecurity.org/benchmark/microsoft_windows_server)
3. **Microsoft Active Directory Administration Guide:** [Microsoft Learn](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/introduction-to-active-directory-domain-services)
4. **Pester Automated Testing Framework:** [Pester Documentation](https://pester.dev/docs/quick-start)
