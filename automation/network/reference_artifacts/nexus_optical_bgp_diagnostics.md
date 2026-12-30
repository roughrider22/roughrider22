# Cisco Nexus 9K Edge Optical DOM & BGP Session Diagnostics

> Note: Sanitized / illustrative reference artifact for portfolio demonstration.

> All interface names, counters, and events in this document are invented sample data.

## Edge Architecture & Demarcation Topology
- **Edge Switch:** Cisco Nexus 9000 Series (NX-OS)
- **Carrier Demarcation:** ISP-managed carrier Ethernet demarcation device
- **Peering Hand-off Interface:** `Ethernet1/10` (10G/1G Optical Uplink)
- **Routing Protocol:** External BGP (eBGP) over carrier transport

```
+--------------------------+                     +---------------------------+
|    Cisco Nexus 9000      |   10G/1G Optical    |    ISP-managed demarc     |
|   Edge Switch (NX-OS)    |=====================|   Carrier Ethernet NID    |
|   Interface: Eth1/10     |     Demarc Handoff  |   (Circuit Confirmed UP)  |
+--------------------------+                     +---------------------------+
           |                                                   |
      eBGP Peer                                            ISP IP/MPLS
     (TCP Port 179)                                           Cloud
```

---

## 1. Interface `Eth1/10` Counter Skew & Traffic Forensic Analysis

In this sample scenario, `Eth1/10` shows significant traffic asymmetry across the carrier demarcation boundary.

### Baseline Snapshot Output
```text
switch# show interface ethernet1/10 counters

Port            InOctets    InUcastPkts   InMcastPkts   InBcastPkts
Eth1/10       40000000         250000          2000             0

Port           OutOctets   OutUcastPkts  OutMcastPkts  OutBcastPkts
Eth1/10        10000000         100000          6000             0
```

### Forensic Observations
1. **Traffic Volume & Asymmetry Ratio:**
   - Inbound: **40,000,000 octets (~40.0 MB)** / 250,000 unicast frames.
   - Outbound: **10,000,000 octets (~10.0 MB)** / 100,000 unicast frames.
   - **Asymmetry:** 4:1 inbound-to-outbound ratio.
2. **Layer 2 Sanitation:**
   - Broadcast packets are **0** in both directions (zero broadcast storming or loop leaks).
   - Minimal multicast chatter (2,000 in vs 6,000 out).
3. **Operational Implication on Edge Demarcation:**
   - Cumulative counters may conceal transient drops or reflect control-plane unidirectional traffic if the BGP control plane is wedged while the carrier continues streaming incoming packets.

### Real-Time Validation Commands
To isolate real-time rate from historical cumulative counters:

```bash
# Clear cumulative counters to establish clean baseline
clear counters interface ethernet1/10

# Wait 60 seconds, then pull active throughput rate
show interface ethernet1/10 rate
show interface ethernet1/10 counters

# Inspect granular drops, discards, and buffer overflows
show interface ethernet1/10
show interface ethernet1/10 counters detailed
```

---

## 2. Optical Digital Optical Monitoring (DOM) Diagnostics

To ensure the physical fiber patch between the Nexus and ISP demarc is within acceptable optical power budgets:

```bash
show interface ethernet1/10 transceiver
show interface ethernet1/10 transceiver details
```

### Critical DOM Metric Reference Table
| Metric | Healthy Operational Range | Failure Indicator / Root Cause |
|---|---|---|
| **Rx Optical Power** | -3.0 dBm to -12.0 dBm | `< -15.0 dBm`: Dirty patch, dirty demarc bulkhead, macrobend on fiber jumper. |
| **Tx Optical Power** | -1.0 dBm to -8.2 dBm | `< -10.0 dBm`: Failing SFP+ laser diode, transmitter degradation. |
| **Laser Bias Current** | 20 mA to 75 mA | `> 85 mA`: Laser diode compensation failure, imminent optic burnout. |
| **Transceiver Temp** | -5°C to 70°C | `> 75°C`: Switch airflow restriction or defective optic assembly. |
| **Supply Voltage** | 3.13 V to 3.47 V | Deviation indicates switch backplane / cage electrical fault. |

*Action Threshold:* If Rx power drops below -14.0 dBm, request the ISP perform an OTDR loopback test and inspect/clean the LC fiber connector ends with an optical clicker pen before addressing protocol states.

---

## 3. BGP "Zombie / Hung" Session Root Cause & Forensic Methodology

### Problem Statement
The ISP demarc circuit remained fully operational and link-up, yet edge BGP routing wedged. Traffic stopped routing, while `show bgp summary` continued to display the peer as "Established". The session only recovered after a system reload.

### Failure Mechanism (Control-Plane Starvation)
1. **L1/L2 Demarcation Intact:** Physical optics and Ethernet carrier remain UP.
2. **TCP/179 Session Alive:** TCP keepalives pass between endpoints, preventing the BGP hold-timer from immediately tearing down the session.
3. **Control-Plane Desynchronization:**
   - **CoPP (Control Plane Policing) Drops:** Heavy queue bursts cause NX-OS CoPP to drop inbound BGP UPDATE packets while allowing basic TCP ACKs.
   - **MTU / Fragmentation Black Hole:** If path MTU shifts or jumbo frames (9000 bytes) are attempted without matching carrier configurations, large BGP UPDATE packets are silently dropped while 64-byte keepalives pass.
   - **RIB/FIB Stall:** BGP Finite State Machine freezes on a corrupt path attribute, resulting in a zombie peer where route withdrawal and re-advertisement cease.

### Diagnostic Command Sequence
```bash
# Check CPU utilization for BGP daemon and CoPP drops
show system resources
show processes cpu | inc bgp
show copp statistics class copp-s-bgp

# Verify TCP socket status and receive/send queue backlog
show tcp brief | inc 179
show bgp sessions detail

# Check actual accepted routes vs baseline
show bgp ipv4 unicast summary
show bgp ipv4 unicast neighbors <ISP_PEER_IP> received-routes
show bgp ipv4 unicast neighbors <ISP_PEER_IP> routes
```

*Forensic Red Flag:* If `show tcp brief` shows high `Recv-Q` or `Send-Q` bytes not clearing, the BGP process is starved and cannot process buffered frames.

---

## 4. SolarWinds Alert Design: "Established but Zombie" BGP Session

Do **not** alert on BGP Administrative or Operational status alone. Alert on the disconnect between session state and prefix stability.

### Alert Definition 1: BGP Established with Collapsed Prefix Count
- **Alert Target:** SolarWinds Network Performance Monitor (NPM) - Routing Neighbor
- **Scope:** Neighbor IP = `<ISP_DEMARC_BGP_PEER_IP>` or Peer ASN = `<ISP_ASN>`

#### Trigger Conditions (ALL Must Be Met)
```text
Neighbor.Status = 'Established'
AND
Neighbor.AcceptedPrefixes <= 1
AND
Interface.Status = 'Up'
```

#### Reset Condition
```text
Neighbor.AcceptedPrefixes > 10 (or normal baseline)
```

### Alert Definition 2: Stalled Prefix Freeze Detection
Detects when the BGP session is frozen and no updates have processed:
```text
Neighbor.Status = 'Established'
AND
Neighbor.PrefixesChangedMinutes >= 15
AND
Interface.InPercentUtilization < 1%
```

### Automated Remediation / Escalation
If Alert 1 triggers:
1. SolarWinds fires High-Priority Slack/Teams webhook and PagerDuty incident: `"ALERT: ISP BGP Edge Peering Hung - Zero Prefixes Received on Eth1/10"`.
2. Execute automatic NCM job or CLI diagnostic script to pull `show bgp ipv4 unicast summary` and `show copp statistics` to capture state prior to clearing the session with `clear bgp ipv4 unicast <ISP_PEER_IP> soft`.
