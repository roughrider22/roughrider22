# Network automation

I use these tools to check reachability, turn Cisco IOS output into an inventory and review switch configurations. A reply to a ping only tells me a host responded. I still need device data to identify it.

## Start offline

Run these commands from this directory with Python 3.13 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
python scripts/collect_facts.py --sample --output sample.csv
python -m pytest tests
```

The sample comes from a built-in IOS example. Check the hostname, model and serial number in the CSV. The suite includes 22 tests. The SSH tests use mocks.

## Read one authorized lab device

Verify the SSH host key independently and enroll it in your known hosts file. Supply `IOS_PASSWORD` through your secret manager. Set `IOS_ENABLE_SECRET` only if your account needs enable mode for `show version`.

```bash
python scripts/collect_facts.py --host router.example.com --username lab --output inventory.csv
```

The command reads one device. It stops if authentication or host verification fails. Keep the sample and device files separate so an old CSV cannot pass for a new result.

## Review the Ansible examples

Install the collections with `ansible-galaxy collection install -r requirements.yml -p collections`. Use your own lab inventory and provide `vault_cisco_password` through Ansible Vault. Verify the SSH host keys first. Review the baseline in check mode before changing a lab switch.

The [Catalyst backup playbook](ansible/cisco_9300_backup.yml) expects a separate `c9300` inventory group. It records a timestamp once per device so the configuration, checksum and audit entry refer to the same backup. The second play installs a scheduled job on the controller. Review its paths, permissions and schedule first. Test restoration separately.
