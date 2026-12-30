# Cisco Catalyst Switch TDR Cable Diagnostics & Physical Layer Troubleshooting

> Note: Sanitized / illustrative reference artifact for portfolio demonstration.

## Overview & Sample Scenario
> All logs, counters, addresses, and TDR readings in this document are invented sample data.

In this sample scenario, SolarWinds generates intermittent "Node Down" alerts for an access switch stack. Examination of syslog records and interface counters show that the switch itself is operational, but several switchports—predominantly **FiveGigabitEthernet1/0/10 / Gi1/0/10**—have link flaps (`%LINK-3-UPDOWN`).

Time Domain Reflectometry (TDR) diagnostics performed directly on the switch hardware isolate the root cause to physical copper pair faults (impedance mismatch, opens, and shorts) causing auto-negotiation failure and protocol carrier loss.

---

## 1. Syslog Chronology & Link-Flap Patterns

Syslog extraction from the Catalyst stack demonstrates recurring link state flaps over several sample days:

```text
000100: Jan 10 10:00:00.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to up
000101: Jan 10 10:00:20.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to down
000102: Jan 10 10:00:22.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to up
...
000200: Jan 14 11:00:00.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to down
000201: Jan 14 11:00:06.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to up
000202: Jan 14 11:04:00.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to down
000203: Jan 14 11:04:12.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to up
000204: Jan 14 11:04:15.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to down
...
000300: Jan 16 12:00:00.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to down
000301: Jan 16 12:00:12.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to up
000302: Jan 16 12:00:42.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to down
000303: Jan 16 12:00:50.000 UTC: %LINK-3-UPDOWN: Interface FiveGigabitEthernet1/0/10, changed state to up
```

*Forensic Analysis:* Rapid-fire bursts (e.g., Jan 14 11:04 and Jan 16 12:00) where the carrier toggles every 3 to 30 seconds indicate physical-layer contact instability, patch-cable damage, or bad punchdown termination rather than an administrative shutdown or software crash.

---

## 2. Interface Health & Multi-Gig PHY Downgrade

Examining interface operating parameters reveals abnormal speed downshifting:

```text
switch# show interface FiveGigabitEthernet1/0/10
FiveGigabitEthernet1/0/10 is up, line protocol is up (connected)
  Hardware is MultigigabitEthernet, address is ABC.DEFG.HIJK
  Full-duplex, 100Mb/s, media type is 100/1000/2.5G/5G/10GBaseTX
  input flow-control is off, output flow-control is unsupported
  Input queue: 0/2000/0/0 (size/max/drops/flushes); Total output drops: 1500
  5 minute input rate 100000 bits/sec, 50 packets/sec
  5 minute output rate 80000 bits/sec, 40 packets/sec
     1000000 packets input, 500000000 bytes, 0 no buffer
     Received 1000 broadcasts (0 multicasts)
     0 runts, 0 giants, 0 throttles
     5000 input errors, 0 CRC, 0 frame, 0 overrun, 0 ignored
     0 watchdog, 0 multicast, 0 pause input
     3 interface resets
```

### Key Technical Observations
1. **Speed Downshift to 100 Mb/s:** The interface hardware supports up to 10G Multi-Gigabit (`100/1000/2.5G/5G/10GBaseTX`), but negotiated down to **100 Mb/s Full-duplex**.
2. **Buffer Congestion:** `Total output drops: 1500` occurred because high-bandwidth traffic pushed against a link restricted to 100 Mbps.
3. **Receive Pair Degradation:** `5000 input errors` with `0 CRC` indicates physical framing/clocking dropouts on the receive pair without bit-level packet corruption.
4. **Interface Resets:** `3 interface resets` confirm the PHY restarted its auto-negotiation state machine due to carrier loss.

---

## 3. Cisco Time Domain Reflectometry (TDR) Test Execution & Output

Cisco Catalyst switches feature on-board hardware Time Domain Reflectometry (TDR) to send electrical pulses down twisted-pair copper cables and measure impedance reflections.

### Execution Commands
```text
switch# test cable-diagnostics tdr interface FiveGigabitEthernet1/0/10
TDR test started on interface Fi1/0/10.
Wait approximately 5 to 10 seconds for completion.

switch# show cable-diagnostics tdr interface FiveGigabitEthernet1/0/10
```

### Sample Diagnostic Reading
```text
Interface  Pair  Status             Length
---------  ----  -----------------  -----------------
Fi1/0/10   A     Impedance mismatch 12 +/- 1 m
           B     Open               10 +/- 1 m
           C     Short              11 +/- 1 m
           D     Short              10 +/- 1 m
```

### Pair Fault Breakdown
| Pair | Status | Distance | Root Cause Analysis |
|---|---|---|---|
| **Pair A** | Impedance mismatch | 12 m | Kinked or crushed cable, or sharp bend radius, near the 12 m point. |
| **Pair B** | Open | 10 m | Broken conductor in the horizontal cable or fractured punchdown at panel. |
| **Pair C** | Short | 11 m | Stripped insulation with conductor-to-conductor contact near the 11 m point. |
| **Pair D** | Short | 10 m | Crossed or pinched conductors near the 10 m point. |

---

## 4. Physical Layer Mechanics (IEEE 802.3ab vs. IEEE 802.3u)

The diagnostic output explains why the link flapped and downgraded:
1. **Gigabit/Multi-Gig Requirement (IEEE 802.3ab):** 1000BASE-T and higher requires **all four copper pairs** (Pairs A, B, C, D) for bidirectional PAM-5 encoded transmission.
2. **Auto-Negotiation Fallback (IEEE 802.3u):** When Pairs B, C, and D report open/short conditions, the PHY fails 4-pair auto-negotiation and downgrades to **100BASE-TX**, which requires only two pairs (Pairs 2 & 3 / 1-2 & 3-6).
3. **Impedance Reflection & Flap Mechanism:** Pair A's impedance mismatch causes pulse reflection. When ambient electrical noise or physical vibration shakes the patch cord, even the 100BASE-TX carrier signal drops below SNR threshold, forcing the PHY into carrier loss (`%LINK-3-UPDOWN`).

---

## 5. Seven-Phase Layered Forensic Investigation Framework

When presenting findings to senior engineering leadership, follow this structured courtroom-grade protocol:

### Phase 1: Event Correlation
- Correlate SolarWinds alert logs with switch syslog (`show logging | inc LINK-3-UPDOWN`).
- Establish that outage intervals directly match physical flap timestamps on specific ports.

### Phase 2: Interface Health Verification
- Run `show interface <int>` and `show controllers ethernet-controller <int> phy`.
- Document speed renegotiation downshift, input errors, and output drops.

### Phase 3: Physical Layer Validation (TDR)
- Run `test cable-diagnostics tdr interface <int>`.
- Capture 4-pair reflection status (Normal vs Open/Short/Mismatch).

### Phase 4: Noise & Error Metrics
- Run `show interfaces counters errors`. Confirm whether errors are isolated to copper RX or optical interfaces.

### Phase 5: Management Plane Verification
- Confirm switch ICMP/SNMP reachability from SolarWinds poller outside flap windows (`ping <mgmt-ip>`, `snmpwalk sysName`).

### Phase 6: Control Plane & Spanning-Tree Stability
- Run `show spanning-tree detail | inc ieee|occur|from|change`.
- Document whether flapping ports lacked `spanning-tree portfast`, causing Topology Change Notifications (TCNs) that flushed upstream MAC address tables and dropped poller frames.

### Phase 7: Remediation & Verification
1. Replace patch cord from switch to patch panel.
2. Re-punch patch panel jack and test horizontal cabling with calibrated certifier (Fluke DSX).
3. Re-run `test cable-diagnostics tdr interface <int>`; confirm all pairs report **Normal**.
4. Configure `spanning-tree portfast` and `spanning-tree bpduguard enable` on access port.
5. Monitor syslog for 72 hours to verify complete link stability.
