# Incident Response Runbook: Ransomware Containment & Triage

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| RB-SEC-402 | 3.3 | Reference Template (Sample) | 2026-02-22 | Semi-Annual | Portfolio Template (Example: Security Operations Center (SOC)) | Restricted - Security Critical |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

### What Is Ransomware Containment?
Think of ransomware containment like pulling the fire alarm and closing fire doors in a large office building. If a fire starts in a breakroom, you immediately close the fireproof doors to stop smoke and flames from spreading to the rest of the floor.

In IT, ransomware is malicious software that encrypts files and demands payment for the decryption key. Containment means instantly cutting off the infected computers from the rest of the network so the malware cannot spread to file servers, databases, or coworkers' laptops.

### Why Does Immediate Containment Matter?
Ransomware spreads automatically in minutes using network shares and stolen credentials (CompTIA Security+, CompTIA CySA+, NIST SP 800-61 Rev. 3). Every minute spent hesitating allows hundreds of gigabytes of business data to be encrypted. Fast containment saves company operations and protects patient or customer data.

### Critical Rule: Do NOT Power Off Infected Computers
**Do not pull the power plug or turn off the computer immediately!**
When you power off a computer, its RAM (short-term memory) is completely erased. RAM holds critical evidence: active encryption keys, running attacker commands, and IP addresses. Instead, **disconnect the network cable or isolate via software**, keep the computer running on AC power, and call the security team.

---

## Roles & RACI Matrix

| Role | RACI | Specific Operational Responsibility |
| :--- | :---: | :--- |
| **Incident Commander (IC)** | **A** | Directs the crisis response, authorizes network isolations, and coordinates leadership comms. |
| **SOC Triage Analyst** | **R** | Identifies infected hostnames, applies EDR software isolation, and blocks C2 IPs at firewall. |
| **Network Security Engineer** | **R** | Disables switch ports, isolates VLANs, and shuts down external VPN tunnels. |
| **Forensic Investigator** | **R** | Collects volatile memory (RAM) and hard drive disk images for legal evidence. |
| **Legal & Communications Officer** | **C** | Manages regulatory reporting (SEC / GDPR) and customer notifications. |

*(R = Responsible, A = Accountable, C = Consulted, I = Informed)*

---

## Containment Workflow

```mermaid
flowchart TD
    A[Alert: Ransomware Activity Detected] --> B[Declare Severity 1 Incident & Stand Up Bridge]
    B --> C[Isolate Patient Zero: Software EDR or Pull Ethernet Cable]
    C --> D[Preserve Evidence: Capture RAM Dump Before Rebooting]
    D --> E[Network Quarantine: Sever Lateral Movement & File Shares]
    E --> F[Firewall: Block Attacker Command & Control C2 IP Addresses]
    F --> G[Identity Containment: Disable Compromised User Accounts]
    G --> H[Verify Backups Are Safe, Air-Gapped, and Unencrypted]
    H --> I[Eradication & Clean Re-Image from Golden Baselines]
```

---

## Step-by-Step Execution Procedure

### Before You Start: Move to Out-of-Band Communication

Assume that the attacker can read company email, Teams, Slack and phone calls. Move the response team to the pre-arranged external channel (for example, a Signal group). Do not discuss the incident on company systems. Do not delay Step 1.

---

### Step 1: Immediate Network Isolation (T+0 to T+5 Minutes)

Cut off the machine from the network immediately so malware cannot spread (CompTIA Security+, CompTIA Network+).

#### Method A: Remote Isolation via EDR Console (Recommended)
If you use CrowdStrike, Microsoft Defender for Endpoint, or SentinelOne:
1. Open the EDR console.
2. Select the infected endpoint.
3. Click **Network Containment / Isolate Device**. This cuts off all internet and internal traffic but leaves the EDR connection open for analysts.

#### Method B: Physical Port Shutdown (Switch Level)
If the EDR software is disabled or unreachable, disable the network switch port:

```bash
# Log into the access switch and shut down the user's network port
ssh admin@switch01.corp.internal

switch01# configure terminal
switch01(config)# interface GigabitEthernet1/0/24
switch01(config-if)# shutdown
switch01(config-if)# description "QUARANTINED - RANSOMWARE INCIDENT INC-402"
switch01(config-if)# end
switch01# write memory
```

*For desktop users: Instruct the employee to immediately unplug the blue Ethernet cable and toggle Wi-Fi OFF.*

---

### Step 2: Evidence Preservation & Memory Capture (T+5 to T+15 Minutes)

Before restarting or wiping the system, dump RAM memory to an external write-blocked USB drive:

```powershell
# Run memory capture using WinPmem or FTK Imager CLI
.\winpmem.exe -o E:\Forensics\Host01_Memory_$(Get-Date -Format 'yyyyMMdd_HHmm').raw

Write-Host "Volatile memory saved to secure evidence drive." -ForegroundColor Green
```

---

### Step 3: Block Attacker IP Addresses at the Perimeter Firewall (T+15 Minutes)

Block outbound connections so the malware cannot talk to the attacker's Command & Control (C2) server:

```bash
# Example: Add emergency egress block on perimeter firewall (CompTIA Security+)
iptables -I OUTPUT -d 198.51.100.45 -j DROP
iptables -I FORWARD -d 198.51.100.45 -j DROP

# Block suspicious attacker port ranges
iptables -I FORWARD -p tcp --dport 4444 -j DROP
iptables -I FORWARD -p tcp --dport 8888 -j DROP
```

---

### Step 4: Lock Down Active Directory & Compromised Accounts (T+20 Minutes)

Prevent attackers from using stolen admin credentials to move to other servers (CompTIA Security+, Microsoft SC-300):

```powershell
Import-Module ActiveDirectory
Import-Module Microsoft.Graph.Users

# List known compromised accounts
$CompromisedUsers = @("service.backup", "admin.finance")

foreach ($User in $CompromisedUsers) {
    # 1. Disable the Active Directory account
    Disable-ADAccount -Identity $User
    
    # 2. Invalidate active cloud sessions immediately
    Revoke-MgUserSignInSession -UserId "$User@company.com"
    
    Write-Host "Disabled account and revoked cloud tokens for: $User" -ForegroundColor Yellow
}
```

---

#### Reset the KRBTGT Account Twice
Attackers can use the KRBTGT password to forge login tickets. Two resets make the forged tickets invalid.

1. Reset the KRBTGT password one time.
2. Wait for replication to all Domain Controllers. Wait at least 10 hours (the default maximum ticket lifetime).
3. Reset it a second time.

Get approval from the Incident Commander first. A second reset that is too early breaks logins across the domain.

---

### Step 5: Verify Safe Backups & Rebuild (T+30 Minutes and Onward)

1. **Check Backup Integrity**: Verify that your backup storage (Veeam / Rubrik / AWS S3 Object Lock) has not been touched.
2. **Never Clean Infected Disks**: Always format disks completely and reinstall from trusted golden images.
3. **Patch Vulnerability**: Fix the entry root-cause (such as an unpatched VPN appliance or phishing email) before connecting rebuilt machines back to the network.

---

## Verification & Containment Testing

Run this checklist to ensure containment is 100% effective before declaring the fire out:

- [ ] **Network Check**: Ping the infected computer from the core network. It must return `Destination Host Unreachable` or `Request Timed Out`.
- [ ] **EDR Status**: EDR management portal shows device status as `Contained / Isolated`.
- [ ] **Firewall Logs**: Perimeter firewall logs show zero outbound traffic from the infected IP.
- [ ] **Credentials**: All compromised passwords reset; active cloud tokens revoked.
- [ ] **Backup Air-Gap**: Backup repositories verified isolated, immutable, and clean.

```bash
# Verify host is completely unreachable across the internal subnet
ping -c 3 10.10.40.15
# Expected output: 100% packet loss (host successfully isolated)
```

---

## References & Related Documentation

- **CompTIA Security+**: Domain 4.0 (Security Operations - Incident Response & Containment).
- **CompTIA CySA+**: Domain 3.0 (Incident Response and Recovery Procedures).
- **CompTIA Network+**: Network Segmentation and Switch Port Isolation.
- **NIST SP 800-61 Rev. 3**: Incident Response Recommendations and Considerations for Cybersecurity Risk Management (Containment, Eradication, & Recovery).
- **CISA**: StopRansomware Blueprint and Incident Response Guide.
- [Active Directory Domain Controller Recovery Runbook](active-directory-restore.md)
- [Emergency Change RFC Template](../change-management/emergency-change-rfc.md)
- [Cyber Crisis Tabletop Simulation](../tabletop/ransomware-incident-simulation.md)
- [Datacenter Total Power Loss Runbook](../disaster-recovery/datacenter-power-loss.md)
- [User Offboarding SOP](../sops/user-offboarding.md)
