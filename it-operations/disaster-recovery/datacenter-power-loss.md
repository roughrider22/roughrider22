# Disaster Recovery Runbook: Datacenter Total Power Loss & Ordered Shutdown

| Document ID | Version | Status | Effective Date | Review Frequency | Owner | Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| DR-OPS-501 | 2.5 | Reference Template (Sample) | 2026-02-22 | Annual | Portfolio Template (Example: Facilities & Datacenter Infrastructure) | Restricted - Operational Critical |

> Note: Portfolio reference template. Document IDs, effective dates, and ticket numbers (`INC-*`, `CAP-2026-*`, `11/28/2026`) are illustrative examples.

---

## Overview & Scope

This Disaster Recovery (DR) runbook prescribes the mandatory operational procedures executed when utility power is lost across the primary enterprise datacenter facility (DC-1). It governs automatic transfer switch (ATS) verification, emergency diesel generator (EDG) synchronization, battery uninterruptible power supply (UPS) telemetry monitoring, and the controlled graceful shutdown sequence for all IT workloads to eliminate database corruption and hardware damage during sustained power exhaustion.

Scope covers all physical computing racks, blade chassis, SAN/NAS storage arrays, virtualization hypervisors, and core networking equipment residing at DC-1.

---

## System Tier Classification & Load Shedding

Workloads are segregated into four operational tiers to manage UPS battery drain rates:

| Tier | Infrastructure Category | Target Battery Depletion Cutoff | Graceful Shutdown Window |
| :---: | :--- | :---: | :---: |
| **Tier 3** | Dev / Test / Staging Environments | UPS at **80% Capacity** (T+10 min) | 5 Minutes |
| **Tier 2** | Customer Apps & Non-Critical Production | UPS at **50% Capacity** (T+25 min) | 10 Minutes |
| **Tier 1** | Enterprise Databases & Core Hypervisors | UPS at **30% Capacity** (T+35 min) | 15 Minutes |
| **Tier 0** | Storage Fabrics (SAN/NAS), Core Network, PDU | UPS at **15% Capacity** (T+45 min) | 5 Minutes |

---

## Roles & RACI Matrix

| Role | RACI | Specific Execution Responsibility |
| :--- | :---: | :--- |
| **Datacenter Facilities Lead** | **A** | Directs generator start, ATS engagement, and electrical bus safety. |
| **Infrastructure On-Call Engineer** | **R** | Executes automated load-shedding and tiered shutdown scripts. |
| **Storage / SAN Administrator** | **R** | Flushes write caches, unmounts LUNs, and powers down storage controllers. |
| **Database Administrator (DBA)** | **R** | Quiesces databases, executes checkpoints, and halts database engines. |
| **Network Core Engineer** | **R** | Preserves out-of-band management switches and console terminal servers. |
| **Incident Commander** | **I** | Maintains communications with executive leadership and DR alternate sites. |

*(R = Responsible, A = Accountable, C = Consulted, I = Informed)*

---

## Power Loss Cascade Timeline & Sequence

```mermaid
sequenceDiagram
    autonumber
    participant Grid as Utility Grid
    participant ATS as Auto Transfer Switch
    participant EDG as Diesel Generator
    participant UPS as UPS Battery Bank
    participant Infra as IT Systems (Tier 3-0)

    Grid->>ATS: Utility Grid Loss Detected
    ATS->>UPS: Instant Load Cutover to Battery (<4ms)
    ATS->>EDG: Signal Auto-Start to Generator Engine
    alt Generator Starts Successfully (<60s)
        EDG->>ATS: Stabilized 480V 3-Phase Power Delivered
        ATS->>Infra: Switch Facility Bus to Generator Power
        UPS->>UPS: Resume Battery Floating Charge
    else Generator Failure to Crank / ATS Trip
        EDG-->>ATS: Generator Engine Failure / Lockout
        UPS->>Infra: Settle on Battery Discharge Mode
        Note over Infra: T+10m: Shed Tier-3 Dev/Test Workloads
        Note over Infra: T+25m: Shed Tier-2 Applications
        Note over Infra: T+35m: Clean Flush & Stop Tier-1 Databases & VMs
        Note over Infra: T+45m: Flush SAN Caches & Power Down Storage
        Note over Infra: T+50m: Final Shutdown of Compute & Core Network
    end
```

---

## Emergency Power Loss Triage & Monitoring

Within the first 60 seconds of grid failure, execute the following triage commands:

```bash
#!/usr/bin/env bash
# UPS Telemetry and Battery Runtime Query via SNMP
set -euo pipefail

UPS_HOSTS=("ups-a01.dc1.corp.internal" "ups-b01.dc1.corp.internal")

for ups in "${UPS_HOSTS[@]}"; do
    echo "=== Querying ${ups} ==="
    # OID for Battery Status (2 = onBattery)
    snmpget -v2c -c public "${ups}" 1.3.6.1.4.1.318.1.1.1.2.1.1.0
    # OID for Estimated Runtime Remaining in Minutes
    RUNTIME=$(snmpget -v2c -c public "${ups}" 1.3.6.1.4.1.318.1.1.1.2.2.3.0 | awk '{print $NF}')
    echo "Estimated Battery Runtime: ${RUNTIME} minutes"
done
```

If generator fails to assume load within **3 minutes**, immediately issue the Tiered Graceful Shutdown Order.

---

## Ordered Graceful Shutdown Procedure

### Stage 1: Tier-3 & Tier-2 Applications (UPS <= 80%)

Drain customer traffic and halt non-critical workloads:

```bash
# Evacuate Kubernetes worker nodes in dev/stage clusters
kubectl drain --ignore-daemonsets --delete-emptydir-data node-dev-01 node-dev-02
kubectl scale deployment --all --replicas=0 -n staging
```

### Stage 2: Tier-1 Databases and Hypervisors (UPS <= 50% - 30%)

Flush dirty cache pages to disk, perform clean database checkpoints, and halt instances:

```bash
# 1. Quiesce PostgreSQL instances cleanly
sudo -u postgres psql -c "CHECKPOINT;"
sudo systemctl stop postgresql@16-main

# 2. Quiesce Oracle Database instances
sqlplus / as sysdba << 'EOF'
ALTER SYSTEM CHECKPOINT;
SHUTDOWN IMMEDIATE;
EXIT;
EOF

# 3. Gracefully suspend or halt VMware ESXi Virtual Machines via PowerCLI
Connect-VIServer -Server vcenter.dc1.corp.internal
Get-VM | Where-Object {$_.PowerState -eq "PoweredOn"} | Stop-VMGuest -Confirm:$false
```

### Stage 3: Tier-0 Storage Fabrics & Sanity Shutdown (UPS <= 15%)

Ensure write caches on NetApp / Pure Storage SANs are completely flushed before physical controllers drop power:

```bash
# Pure Storage FlashArray CLI: Flush write buffers and halt controller
ssh admin@pure-san01.dc1.corp.internal "purearray stop"

# NetApp ONTAP CLI: Halt storage nodes
ssh admin@netapp-cluster.dc1.corp.internal "system node halt -node * -skip-lif-migration-before-halt true"
```

---

## Power Restoration & Cold Boot Sequence

When utility or generator power is stably restored for $\ge 30$ minutes:

```mermaid
flowchart LR
    A[Core Power Stabilized] --> B[Phase 1: Out-of-Band & Network Core]
    B --> C[Phase 2: SAN / NAS Storage Fabrics]
    C --> D[Phase 3: Hypervisors & Active Directory DCs]
    D --> E[Phase 4: Database Clusters]
    E --> F[Phase 5: App Tiers & Load Balancers]
    F --> G[Phase 6: End-to-End Validation]
```

1. **Step 1 (Network & Power Distribution)**: Power on core switches, border routers, and console servers. Allow 10 minutes for routing convergence.
2. **Step 2 (Storage Subsystems)**: Power on storage arrays. Verify all disk shelves, aggregates, and LUNs are online and healthy before starting compute hosts.
3. **Step 3 (Identity & Compute)**: Power on hypervisor clusters and Domain Controllers (`DC01`, `DC02`). Validate DNS and Kerberos resolution.
4. **Step 4 (Database Tier)**: Start database engines; verify tablespace mount status and replication lag.
5. **Step 5 (Application Services)**: Start container clusters, web gateways, and API services.

---

## Verification & System Health Checklist

- [ ] All UPS units report online AC utility line power and active battery recharging.
- [ ] SAN/NAS storage volumes confirmed mounted with read/write access.
- [ ] Active Directory Domain Controllers healthy (`dcdiag` reports zero critical failures).
- [ ] Database instances operational with zero corrupt transaction log files.
- [ ] Kubernetes cluster nodes reporting `Ready` status.
- [ ] Synthetic customer login transaction test passes 100%.

---

## References & Related Documentation

- [Active Directory Disaster Recovery Runbook](../runbooks/active-directory-restore.md)
- [VPN Gateway Failover Runbook](../runbooks/vpn-gateway-failover.md)
- [Emergency Change RFC Template](../change-management/emergency-change-rfc.md)
- [Standard Change Template](../change-management/standard-change-template.md)
- NFPA 110: Standard for Emergency and Standby Power Systems
- Schneider Electric White Paper: Calculating Datacenter UPS Battery Runtime Under Load
