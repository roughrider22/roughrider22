![Yahya Ozer — Infrastructure Engineer](assets/profile/banner.png)

# Infrastructure Engineer | IT Operations | Automation

I have spent the past nine years working across network engineering, systems administration, cybersecurity, and IT operations.

My experience ranges from maintaining enterprise infrastructure at a major international airport to serving as a technical subject matter expert in the U.S. Army Reserve. I advise leadership, mentor IT professionals, and lead technical teams.

I enjoy figuring out why systems fail, finding ways to prevent recurring problems, and automating the mundane tasks that consume more time than they should.

Lately, I have been experimenting with AI agents, infrastructure automation, and virtualization in my homelab.

## When a network outage slows down the parking lot

When the airport parking network went down, staff had to process payments by hand. Drivers waited longer to get out.

I worked with the network architect and engineers to identify where a single failure could interrupt payments. We added fiber uplinks so payment traffic had another path if a link failed.

## Featured projects

### [Network automation](network-automation/)

Which hosts respond? What hardware is in the rack? These Python tools check a subnet and turn Cisco IOS output into a CSV inventory. Ansible playbooks back up Catalyst 9300 configurations and apply baseline settings.

### [Windows administration](windows-sysadmin-toolkit/)

Creating accounts one at a time gets old pretty quickly. These PowerShell scripts create Active Directory accounts in batches, flag stale accounts, and provision Hyper-V virtual machines.

### [IT operations playbooks](itsm-playbooks/)

What should the team do if the VPN goes down during a change? These nine playbooks cover incidents, changes, and recovery. Teams can also use them to rehearse a response.

## In my lab

I run OPNsense in a Proxmox VM to separate my lab from my home network.

![Home network connects through an OPNsense VM on Proxmox to the lab network](assets/profile/lab.svg)

- **[AI agent operations](ai-agent-operations/)** — I’m working on reducing the messages agents send each other while keeping an independent review. The prototypes cover policy checks, token limits, and process monitoring.
- **[Identity migration](identity-cloud/)** — This lab uses 500 fictional VPN users to simulate a move to Entra ID without using employee records.

## Run the projects

The [setup guide](SETUP_GUIDE.md) covers the Ubuntu and WSL2 test environment. The [GitHub Actions workflow](.github/workflows/network-automation.yml) checks network automation only.
