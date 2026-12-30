# SolarWinds Orion Poller Desynchronization Recovery & Diagnostic Guide

> Note: Sanitized / illustrative reference artifact for portfolio demonstration.

## Overview & Incident Context
In multi-poller SolarWinds Orion environments, switches and routers can enter an inconsistent monitoring state following IOS/IOS-XE firmware upgrades or SNMP engine re-evaluations.

Common symptoms:
- Nodes report persistent "DOWN" states despite full ICMP and SNMP reachability.
- "Node Down" alerts trigger, but corresponding "Node Up" (RESET) notifications never fire.
- Split-brain poller behavior: Poller A detects down state, but Poller B evaluates recovery. Because SolarWinds alert reset logic can be poller-specific, Poller B's update fails to clear Poller A's alert instance.
- Message backlog in RabbitMQ message queues (`SwisPubSub`), causing severe event latency, delayed alerts, and hung alerting engines.

---

## 1. Orion Database Forensics & SQL Diagnostic Queries

Run these queries via **SolarWinds Database Manager** or **SQL Server Management Studio (SSMS)** against the Orion database.

### Query 1: Detect Poller Assignment Drift and Engine Mismatch
Identifies which polling engine owns each node, current status (`1 = Up`, `2 = Down`), and timestamp lag:

```sql
SELECT N.Caption AS NodeName,
       N.IP_Address,
       N.EngineID AS PollerID,
       E.ServerName AS PollerName,
       N.Status,
       N.LastSync
FROM Nodes AS N
JOIN Engines AS E ON N.EngineID = E.EngineID
WHERE N.Caption LIKE '%EDGE%' OR N.Caption IN ('EDGE-SW-01', 'CORE-SW-02')
ORDER BY N.Caption;
```

*Forensic Interpretation:* If nodes in identical network segments show different `EngineID` values, or if one poller's `LastSync` lags hours behind, poller drift has occurred.

### Query 2: Engine Heartbeat and Poller Health
Verifies all active polling engines, status (`1 = Active`, `0 = Down`), and replication sync timestamps:

```sql
SELECT EngineID, 
       ServerName, 
       Status, 
       LastSync, 
       EngineVersion, 
       KeepAlive
FROM Engines
ORDER BY LastSync DESC;
```

### Query 3: Node Status Flip History
Pulls the chronological timeline of status transitions recorded by a specific poller for an affected node:

```sql
SELECT TOP 30 
       NodeID, 
       ToLocal(TimeStamp) AS LocalTime, 
       Status
FROM NodeStatus
WHERE NodeID = (SELECT NodeID FROM Nodes WHERE Caption = 'EDGE-SW-01')
ORDER BY TimeStamp DESC;
```

### Query 4: Alert Notification Audit Log (Trigger vs. Reset Execution)
Determines whether SolarWinds executed the email action for both trigger and reset states:

```sql
SELECT TOP 30 
       ActionType, 
       ToLocal(ActionTime) AS LocalActionTime, 
       Title, 
       Message
FROM ActionsLog
WHERE NetworkNode = 'EDGE-SW-01'
ORDER BY ActionTime DESC;
```

*Forensic Interpretation:* If a "Trigger Action: Email sent" appears without a subsequent "Reset Action: Email sent," the Alert Engine skipped action execution despite state recovery.

---

## 2. Poller Host PowerShell Diagnostics & Service Recovery

Execute on the affected Orion poller host via administrative PowerShell.

### Service Pulse Check
```powershell
Get-Service "SolarWinds*" | Select-Object Name, Status, StartType
```

Inspect the core services:
- `SolarWinds Collector Data Processor`
- `SolarWinds Job Scheduler`
- `SolarWinds Alerting Service V2`
- `SolarWinds Information Service V3` (SWIS)

### Poller Performance & Rate Verification
```powershell
Get-OrionPoller | Select-Object PollerName, EngineID, LastSync, Status, TotalPollingRate
```

### Ordered Service Restart Sequence (Surgical Poller Recovery)
When a secondary or primary poller stops writing state changes to the central DB, restart services in strict dependency order:

```powershell
# Stop services
Stop-Service "SolarWinds Alerting Service V2" -Force
Stop-Service "SolarWinds Job Scheduler" -Force
Stop-Service "SolarWinds Collector Data Processor" -Force

Start-Sleep -Seconds 5

# Start in exact forward order
Start-Service "SolarWinds Collector Data Processor"
Start-Service "SolarWinds Job Scheduler"
Start-Service "SolarWinds Alerting Service V2"
```

After service restart, force an immediate poll via Orion Web Console:
`Settings → Manage Nodes → Select Node → More Actions → Poll Now`.

---

## 3. RabbitMQ & SwisPubSub Queue Remediation Plan

When the `SwisPubSub` queue backs up, SolarWinds Information Service (SWIS) pub/sub event delivery stalls, delaying alert resets across engines.

### Standard Change Request Specification

#### Justification
The `SwisPubSub` RabbitMQ queue on the primary poller is accumulating messages, delaying alerts and inter-service events. Purging this queue per SolarWinds official documentation restores normal SWIS pub/sub behavior and stabilizes Orion polling and alerting engines.

#### Pre-Change Coordination & Backups
- **DBA:** Confirm a fresh, restorable backup of the Orion SQL database prior to change initiation. Note timestamp and file path.
- **Server Team:** Execute an application-consistent VM snapshot of the primary poller (and Additional Polling Engines if applicable); record snapshot IDs.
- **NOC / Stakeholders:** Announce a planned degradation window (<30 minutes); designate a monitored test node for validation.

#### Implementation Procedure
1. **Quiesce Orion Services** on the primary poller:
   ```powershell
   Stop-Service "SolarWinds Information Service V3" -Force
   Stop-Service "SolarWinds Information Service V3 Log" -Force
   Stop-Service "SolarWinds Alerting Service V2" -Force
   Stop-Service "SolarWinds Collector Data Processor" -Force
   ```
2. **Access RabbitMQ Management Interface:**
   - URL: `http://localhost:15672` (or via RabbitMQ CLI `rabbitmqctl`).
   - Navigate to **Queues** tab.
   - Inspect queue depth for `SwisPubSub`.
3. **Purge Queue:**
   - Select `SwisPubSub` → expand **Purge** section → click **Purge Messages**.
4. **Restart Orion Services:**
   ```powershell
   Start-Service "SolarWinds Information Service V3"
   Start-Service "SolarWinds Information Service V3 Log"
   Start-Service "SolarWinds Collector Data Processor"
   Start-Service "SolarWinds Alerting Service V2"
   ```
5. **Post-Change Verification:**
   - Verify `SwisPubSub` message depth remains stable (<100 messages).
   - Check Windows Event Viewer for .NET Runtime (1026) or Application Error (1000).
   - Verify test node state transitions fire both Trigger and Reset notifications.

#### Backout Plan
1. Stop SolarWinds services.
2. If RabbitMQ service or broker state is corrupted, revert primary poller to pre-change VM snapshot.
3. Bring services online and contact SolarWinds Support.

---

## 4. Troubleshooting Missing "Node Up" (Reset) Notifications

If the Orion Web Console logs `RESET: Node is responding again` in the event history, but no email is sent, evaluate these root causes:

### 1. Alert Acknowledgment Suppression Flag
In Orion, acknowledging an active alert suppresses all subsequent actions by default—including recovery emails.
- **Location:** `Manage Alerts → Edit Alert → Reset Actions → Edit Email Action`.
- **Setting:** Ensure **"Do not execute this action if the alert was acknowledged"** is **UNCHECKED**.
- *Rationale:* NOC staff or automated ticketing integrations (ServiceNow) auto-acknowledge down alerts. If checked, the recovery email is permanently silenced.

### 2. Alert Re-Evaluation Timing vs. Polling Interval
If the alert evaluation frequency is shorter than the device polling interval:
- Example: Poll interval = 120s; Alert evaluation = 60s.
- Rapid flaps cause state resets to be evaluated between poll cycles, producing missing notification triggers.
- **Remediation:** Set Alert Evaluation Frequency $\ge$ Node Polling Interval (standard: 300s).

### 3. Log File Investigation Paths
On Orion Core (modern releases consolidating `AlertEngine.log` into `Alerting.Service.V2.log`):

```
C:\ProgramData\SolarWinds\Logs\Orion\Alerting.Service.V2.log
C:\ProgramData\SolarWinds\Logs\InformationService\
C:\ProgramData\SolarWinds\Logs\BusinessLayer\
```

Filter relevant lines with PowerShell:
```powershell
Select-String -Path "C:\ProgramData\SolarWinds\Logs\Orion\Alerting.Service.V2.log*" -Pattern "EDGE-SW-01" | Select-Object -Last 40
```

Look for:
- `[Alerting.Service] Reset condition met for alert <AlertID>`
- `[Alerting.Service] Executing action 'Send Email - Node Up'`

If "Reset condition met" appears without "Executing action", verify action enablement and suppression flags.
