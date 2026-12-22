"""
tests/test_ansible_baseline.py - Unit and schema verification for Ansible assets.
"""

import ipaddress
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
INVENTORY_PATH = REPO_ROOT / "ansible" / "inventory.ini"
PLAYBOOK_PATH = REPO_ROOT / "ansible" / "baseline.yml"
BACKUP_PLAYBOOK_PATH = REPO_ROOT / "ansible" / "cisco_9300_backup.yml"


class DuplicateKeyEnforcingLoader(yaml.SafeLoader):
    """YAML Loader that raises ValueError on duplicate dictionary keys."""
    pass


def _check_duplicates(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise ValueError(f"Duplicate key detected in YAML mapping: {key}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


DuplicateKeyEnforcingLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _check_duplicates,
)


def test_inventory_structure_and_groups():
    """Verify inventory groups and RFC 5737 IP allocations."""
    assert INVENTORY_PATH.exists()
    content = INVENTORY_PATH.read_text()

    for expected_group in ["[cisco_routers]", "[cisco_switches]", "[cisco:children]", "[cisco:vars]"]:
        assert expected_group in content

    rfc5737_net = ipaddress.ip_network("192.0.2.0/24")
    for line in content.splitlines():
        if "ansible_host=" in line:
            ip_str = line.split("ansible_host=")[1].strip().split()[0]
            ip_obj = ipaddress.ip_address(ip_str)
            assert ip_obj in rfc5737_net


def test_playbook_yaml_validity_and_no_duplicate_keys():
    """Ensure baseline.yml parses cleanly without duplicate keys."""
    assert PLAYBOOK_PATH.exists()
    with open(PLAYBOOK_PATH, "r", encoding="utf-8") as f:
        playbook = yaml.load(f, Loader=DuplicateKeyEnforcingLoader)

    assert isinstance(playbook, list)
    assert len(playbook) >= 1
    play = playbook[0]
    assert play["hosts"] == "cisco"
    assert play["gather_facts"] is False


def test_playbook_task_coverage():
    """Verify presence of essential security and compliance tasks."""
    with open(PLAYBOOK_PATH, "r", encoding="utf-8") as f:
        playbook = yaml.safe_load(f)

    tasks = playbook[0].get("tasks", [])
    task_names = [t.get("name", "") for t in tasks]

    assert any("domain" in n.lower() for n in task_names), "Missing domain configuration"
    assert any("ntp" in n.lower() for n in task_names), "Missing NTP synchronization"
    assert any("banner" in n.lower() for n in task_names), "Missing banner MOTD"
    assert any("syslog" in n.lower() for n in task_names), "Missing syslog logging"
    assert any("ssh" in n.lower() for n in task_names), "Missing SSH hardening"
    assert any("vty" in n.lower() for n in task_names), "Missing VTY line hardening"
    assert any("save" in n.lower() for n in task_names), "Missing configuration save"


def test_cisco_9300_backup_playbook_wired_and_valid():
    """Ensure reference backup playbook is wired under ansible/ without duplicate keys."""
    assert BACKUP_PLAYBOOK_PATH.exists()
    with open(BACKUP_PLAYBOOK_PATH, "r", encoding="utf-8") as f:
        playbook = yaml.load(f, Loader=DuplicateKeyEnforcingLoader)

    assert isinstance(playbook, list)
    assert len(playbook) >= 1
    assert playbook[0]["hosts"] == "c9300"
    task_names = [t.get("name", "") for t in playbook[0].get("tasks", [])]
    assert any("running-config" in n.lower() for n in task_names)
    assert any("backup" in n.lower() or "md5" in n.lower() for n in task_names)

    assert "timestamp" in playbook[0]["tasks"][0]["ansible.builtin.set_fact"]
    assert "timestamp" not in playbook[0]["vars"]
    assert "lookup(" not in BACKUP_PLAYBOOK_PATH.read_text()


def test_inventory_requires_credentials():
    assert "vault_cisco_password | mandatory" in INVENTORY_PATH.read_text()
    assert "host_key_checking = True" in (REPO_ROOT / "ansible.cfg").read_text()
