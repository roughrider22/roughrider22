# Parking Network L2 Optimization

## Executive brief

Multiple parking network locations relied on single 1 Gbps fiber uplinks. Network interruptions required manual payments and caused delays at parking exits.

I worked with the network architect and engineers to identify single points of failure, add redundant fiber links, upgrade links from 1 Gbps to 10 Gbps and correct mismatched fiber connectors. I included uplink failover testing in the implementation plan.

## Solution architecture

Troubleshooting identified an unintended spanning-tree path through another switch. Isolating that path stabilized the network. The modernization provided independent redundant uplinks for each access switch.

The diagram below uses an illustrative network to explain the design. It omits site details and shows physical connections, not spanning-tree forwarding or blocking states.

![Before-and-after topology showing a single 1 Gbps uplink as a single point of failure, followed by redundant 10 Gbps LACP uplinks and retained inter-access links](diagrams/layer-2-resiliency-before-after.png)

### Before — one uplink serves three access switches

All three access switches depended on a single 1 Gbps uplink. If that link failed, the switches lost their upstream path. A faster link alone would not remove that dependency.

### After — each switch has its own uplinks

We gave each access switch two 10 Gbps uplinks, with one link connected to each distribution stack member. We chose LACP so the switches could negotiate which links belonged in the same EtherChannel. Each access switch had its own port channel. We retained the lateral connections between access switches and upgraded them to 10 Gbps. Traffic from the other access switches no longer depended on Access A as its only path to distribution.

Spanning Tree sees each correctly formed Layer 2 EtherChannel as one logical link. If a member fails, the bundle can keep forwarding over the remaining member as long as it meets the minimum link requirement.

## Implementation and validation

We verified physical connections with `show cdp neighbors detail`, checked port-channel membership, VLAN trunks and the spanning-tree topology, then interrupted an uplink to validate connectivity during failover.

The following Cisco IOS lab procedure reproduces the checks. Commands and expected results are illustrative, not production output.

| Check | Command or action | What to look for |
|---|---|---|
| Establish a baseline | Start a continuous connectivity check from a test endpoint to a remote test host. | Confirm the path works before changing anything. |
| Trace each uplink | Run `show cdp neighbors detail` on the distribution switch. | Check the local distribution interface, access switch device ID and remote access switch port ID against the plan. |
| Check the bundle | `show etherchannel summary` on both switches | The Layer 2 port channel is in use. Both members show `P` for bundled. |
| Check negotiation | `show lacp neighbor` | Each member sees the intended partner system. |
| Check VLANs | `show interfaces trunk` | The test VLAN is allowed, active and forwarding on the port channel. |
| Check the topology | `show spanning-tree vlan 100` | For fictional VLAN 100, the expected root and port-channel role match the design. |
| Lose one member | Disconnect one lab uplink. Repeat the checks above. | The other member stays bundled. Record any lost probes and recovery time. |
| Restore and repeat | Reconnect the link. Confirm both members rejoin before testing the other link. | Each member can carry traffic on its own. The original topology returns after restoration. |

If connectivity drops and stays down, restore the disconnected link and stop the test. Check the minimum link setting, member state and VLAN forwarding before trying again.

## Additional validation

Verify endpoint connectivity as well as port-channel status. A VLAN can be missing from a functioning trunk.

Test distribution-member failure separately. Verify an actual payment transaction before declaring the service fully operational.

## Business impact

The upgrade reduced network outages affecting parking payments, manual payment processing and delays at parking exits.
