# What happens when we pull an uplink?

When the airport parking network went down, staff had to process payments manually. Drivers waited longer to get out.

I worked with the network architect and engineers to find the single points of failure. We removed daisy-chained switches, added redundant fiber links and upgraded uplinks from 1 Gbps to 10 Gbps. We also corrected mismatched fiber connectors at both ends.

The speed upgrade gave us more capacity. The part I wanted to prove was whether traffic could still get through if we lost a link. I included that test in the implementation plan I submitted with the change.

## Why the second link mattered

During troubleshooting, we traced a spanning-tree issue to an unintended path through another switch. We isolated that path and the network stabilized. That raised a practical question. How could we add redundancy without introducing another uncontrolled path?

The diagrams below use a fictional network to explain the design. They omit site details and show only the links needed for each example.

### Before — one switch depends on another

```mermaid
flowchart TD
    D[Distribution] --- A[Access switch A]
    A --- B[Access switch B]
    B --- T[Payment terminal]
```

If switch A loses power, switch B can stay up and still lose its path to the payment service. A faster uplink on A leaves that dependency in place.

### After — each switch has its own uplinks

```mermaid
flowchart TD
    D["Distribution pair operating as one logical switch"]
    D ---|Member 1| A[Access switch A]
    D ---|Member 2| A
    D ---|Member 1| B[Access switch B]
    D ---|Member 2| B
    B --- T[Payment terminal]
```

We gave each access switch its own uplinks to the distribution layer. We chose LACP so the switches could negotiate which links belonged in the same EtherChannel. That helped keep a link connected to the wrong switch out of the bundle. In this example, A and B each have a separate port channel. Traffic from B no longer depends on A.

Spanning Tree sees each correctly formed Layer 2 EtherChannel as one logical link. If a member fails, the bundle can keep forwarding over the remaining member as long as it meets the minimum link requirement.

## How we checked the change

We ran `show cdp neighbors detail` on the distribution switch to identify the access switch and remote port connected to each local interface. We checked the port-channel members, VLAN trunks and spanning-tree topology. Then we deliberately interrupted an uplink to test failover. The point was to check connectivity while the link was down.

Here is how I would reproduce that check in a Cisco IOS lab. The commands are examples. The table describes what to look for, not captured production output.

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

## What I check beyond the switch

I always check connectivity from the endpoint. A port channel can be up and carrying traffic for other VLANs while the one I need is missing from the trunk.

Pulling one uplink tests how the network handles the loss of that link. I’d test the loss of a distribution switch separately. I’d also verify that a payment can go through before calling the service fully operational.

## What changed for parking staff

After the upgrade, we saw fewer network outages affecting parking payments. Staff had to process payments manually less often, which helped reduce delays for drivers at the exits.
