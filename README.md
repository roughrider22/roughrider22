![Yahya Ozer — Infrastructure Engineer](assets/profile/banner.png)

# Infrastructure Engineer | IT Operations | Automation

I have spent the past nine years working across network engineering, systems administration, cybersecurity, and IT operations.

My experience ranges from maintaining enterprise infrastructure at a major international airport to serving as a technical subject matter expert in the U.S. Army Reserve. I advise leadership, mentor IT professionals, and lead technical teams.

I enjoy figuring out why systems fail, finding ways to prevent recurring problems, and automating the mundane tasks that consume more time than they should.

Lately, I have been experimenting with AI agents, infrastructure automation, and virtualization in my homelab.

## When a network outage slows down the parking payment processing

When the airport parking network had an outage, staff had to process payments manually. Drivers waited longer to get out.

I worked with the network architect and engineers to identify single points of failure that could interrupt payment processing. We added redundant fiber links, corrected mismatched fiber connectors at both ends, eliminated daisy-chained switches, and upgraded uplinks from 1 Gbps to 10 Gbps to improve network resiliency and reduce congestion.

## Featured projects

### [Network automation](network-automation/)

Which hosts respond? What hardware is in the rack? These Python tools check a subnet and turn Cisco IOS output into a CSV inventory. Ansible playbooks back up Catalyst 9300 configurations and apply baseline settings.

### [Windows administration](windows-sysadmin-toolkit/)

Creating accounts one at a time gets old pretty quickly. These PowerShell scripts create Active Directory accounts in batches, flag stale accounts, and provision Hyper-V virtual machines.

### [IT operations playbooks](itsm-playbooks/)

What should the team do if the VPN goes down during a change? These nine playbooks cover incidents, changes, and recovery. Teams can also use them to rehearse a response.

## Home Lab

I maintain an isolated virtual lab where I experiment with network segmentation, infrastructure automation, cybersecurity, and AI agents.

![Home network connects through an OPNsense VM on Proxmox to the lab network](assets/profile/lab.svg)

- **[AI agent operations](ai-agent-operations/)** — I’m working on reducing the messages agents send each other while keeping an independent review. The prototypes cover policy checks, token limits, and process monitoring.
- **[Identity migration](identity-cloud/)** — This lab uses 500 fictional VPN users to simulate a move to Entra ID without using employee records.

## Run the projects

The [setup guide](SETUP_GUIDE.md) covers the Ubuntu and WSL2 test environment. The [GitHub Actions workflow](.github/workflows/network-automation.yml) checks network automation only.
