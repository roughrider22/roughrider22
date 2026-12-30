# Operational Runbook: Remote Access VPN Gateway Manual Failover

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| RB-NET-204 | 3.3 | Reference Template (Sample) | 2026-02-24 | Semi-Annual | Portfolio Template (Example: Enterprise Network Engineering) | Confidential - Internal |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

### What Is VPN Gateway Failover?
Think of a VPN gateway failover like an airplane with two engines, or a bridge with two lanes. If road crews need to repave the primary lane on a toll bridge, they put up cones and smoothly guide cars into the open second lane. Traffic never stops, and drivers still reach their destination safely.

In an enterprise, remote workers use a Virtual Private Network (VPN) to access internal servers and files from home. The **VPN Gateway** is the front door. We maintain two gateways: Primary (Gateway A) and Standby (Gateway B). If Gateway A needs maintenance or experiences hardware trouble, this runbook steers all remote employees over to Gateway B without disconnecting their active work.

### Why Does This Matter?
In modern companies, thousands of employees work remotely (CompTIA Network+, CompTIA Security+, Cisco CCNA). If the VPN drops unexpectedly, payroll stops, customer support goes offline, and business halts. A planned, controlled failover keeps connections stable, predictable, and secure.

### Scope & Triggers
Execute this failover when:
- Primary gateway hardware or software shows degraded performance (packet loss > 2%).
- An emergency firmware update or security patch is required on Primary Gateway A.
- Upstream internet circuit maintenance is scheduled at the primary datacenter.

---

## Roles & Responsibilities

| Role | RACI | Specific Operational Responsibility |
| :--- | :---: | :--- |
| **Network Operations Lead** | **A** | Approves the failover window and oversees DNS/BGP routing adjustments. |
| **Network Security Engineer** | **R** | Drains sessions on Primary, verifies routes on Secondary, and monitors tunnels. |
| **Identity & Access Administrator** | **C** | Confirms SAML / Multi-Factor Authentication (MFA) works on the Standby gateway. |
| **Helpdesk Supervisor** | **I** | Monitors incoming tickets for unexpected user login issues during cutover. |

*(R = Responsible, A = Accountable, C = Consulted, I = Informed)*

---

## Failover Workflow

```mermaid
flowchart TD
    A[Trigger: Maintenance or Degraded Gateway] --> B[Pre-Check: Verify Secondary Gateway Health & MFA]
    B --> C[Set Primary Gateway to Drain Mode: No New Logins]
    C --> D[Update BGP Routing / DNS to Point to Secondary Gateway]
    D --> E[Wait 5 Minutes for Existing Users to Migrate Automatically]
    E --> F[Disconnect Lingering Sessions on Primary Gateway]
    F --> G[Run Synthetic Client Tests: DNS, TLS Handshake, Internal Ping]
    G --> H{All Tests Pass?}
    H -- Yes --> I[Cutover Complete: Begin Primary Gateway Maintenance]
    H -- No --> J[Rollback: Revert DNS & Re-open Primary Gateway]
```

---

## Failover Execution Procedure

### Step 1: Pre-Flight Health Check on Secondary Gateway (T-10 Minutes)

Before sending traffic to Gateway B, verify it is healthy, synchronized, and ready (CompTIA Network+):

```bash
# Connect to Secondary Gateway via SSH and verify license and interface status
ssh admin@vpn-gw-sec.corp.internal

# 1. Verify interfaces are up and connected
show interface summary

# 2. Verify RADIUS / SAML authentication service is responding
test authentication authentication-profile SAML-Auth-Profile username testuser password YOUR_PASSWORD_HERE
# Expected output: Authentication succeeded
```

---

### Step 2: Place Primary Gateway in "Drain Mode" (T+0 Minutes)

Drain mode allows currently connected users to finish their work, but tells all new user logins to go to Gateway B:

```bash
# Connect to Primary Gateway
ssh admin@vpn-gw-pri.corp.internal

# Place GlobalProtect / Cisco Secure Client (formerly AnyConnect) gateway into maintenance drain mode
configure
set network global-protect gateway GP-Gateway-Pri drain-state enable
commit
```

---

### Step 3: Shift DNS and Traffic to Secondary Gateway (T+2 Minutes)

Update your DNS or Global Server Load Balancer (GSLB) so the public address (`vpn.company.com`) points to Gateway B (`203.0.113.20`):

```bash
# Update Cloudflare / External DNS pool to point to Secondary Gateway IP
curl -s -X PATCH "https://api.cloudflare.com/client/v4/zones/${ZONE_ID}/load_balancers/${LB_ID}" \
     -H "Authorization: Bearer ${CF_API_TOKEN}" \
     -H "Content-Type: application/json" \
     --data '{"default_pools": ["pool-secondary-gw"]}' | jq .success
# Expected output: true
```

---

### Step 4: Disconnect Lingering Sessions on Primary Gateway (T+10 Minutes)

After giving users an 8-minute grace period to transition, disconnect any remaining sessions on Gateway A so they reconnect through Gateway B:

```bash
# Log off any lingering Cisco Secure Client (formerly AnyConnect) sessions on Primary Gateway
ssh admin@vpn-gw-pri.corp.internal "vpn-sessiondb logoff anyconnect"
```

---

## Verification & Post-Failover Testing

Run this simple verification script from a test machine outside the network (CompTIA Network+, CompTIA Security+):

```bash
#!/usr/bin/env bash
# Synthetic verification script for Standby VPN Gateway
set -euo pipefail

TARGET_GATEWAY="vpn.company.com"
EXPECTED_IP="203.0.113.20"

echo "[1/4] Checking DNS Resolution..."
RESOLVED_IP=$(dig +short "${TARGET_GATEWAY}" | tail -n1)
if [[ "${RESOLVED_IP}" != "${EXPECTED_IP}" ]]; then
    echo "ERROR: DNS resolved to ${RESOLVED_IP}, expected ${EXPECTED_IP}"
    exit 1
fi
echo "DNS resolution verified: ${RESOLVED_IP}"

echo "[2/4] Verifying SSL/TLS Handshake on Port 443..."
openssl s_client -connect "${RESOLVED_IP}:443" -servername "${TARGET_GATEWAY}" </dev/null 2>/dev/null | grep -E "Verify return code: 0"
echo "TLS handshake verified."

echo "[3/4] Checking Active Session Growth on Secondary Node..."
ssh admin@vpn-gw-sec.corp.internal "show vpn-sessiondb summary"

echo "[4/4] Testing Internal Network Connectivity through Tunnel..."
ping -c 3 10.100.0.1
echo "All failover checks passed successfully."
```

### Rollback / Fallback Procedure
If users cannot connect or authentication fails:
1. Re-open Primary Gateway: `set network global-protect gateway GP-Gateway-Pri drain-state disable` and `commit`.
2. Revert DNS pool back to Primary Gateway IP (`203.0.113.10`).
3. Notify the incident bridge and document the failure reason in the change ticket.

---

## References & Related Documentation

- **CompTIA Network+**: Domain 4.0 (Network Operations - High Availability and Disaster Recovery).
- **CompTIA Security+**: Domain 3.0 (Architecture and Infrastructure - Secure Remote Access).
- **Cisco Certified Network Associate (CCNA)**: IP Services, Redundancy Protocols, and Virtual Private Networks.
- **ITIL 4 Foundation**: Service Continuity Management and Availability Management.
- [Standard Change Template](../change-management/standard-change-template.md)
- [Emergency Change RFC Template](../change-management/emergency-change-rfc.md)
- [Datacenter Total Power Loss Runbook](../disaster-recovery/datacenter-power-loss.md)
- [User Offboarding SOP](../sops/user-offboarding.md)
- [Active Directory Domain Controller Recovery Runbook](active-directory-restore.md)
