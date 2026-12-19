import unittest
from pathlib import Path

import yaml
from jinja2 import Environment, StrictUndefined

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "frr_router_base.j2"
INVENTORY = ROOT / "inventory" / "lab_hosts.yml"
PLAYBOOK = ROOT / "playbooks" / "render_frr_configs.yml"
HOST_VARS = ROOT / "inventory" / "host_vars"
OUTPUT = ROOT / "netauto" / "lab" / "configs"

JINJA = Environment(undefined=StrictUndefined, keep_trailing_newline=True)


class FrrRenderTests(unittest.TestCase):
    def setUp(self):
        self.inventory = yaml.safe_load(INVENTORY.read_text(encoding="utf-8"))
        self.playbook, = yaml.safe_load(PLAYBOOK.read_text(encoding="utf-8"))
        self.template = JINJA.from_string(TEMPLATE.read_text(encoding="utf-8"))

    def test_inventory_contains_only_the_two_frr_routers(self):
        hosts = self.inventory["all"]["children"]["frr_routers"]["hosts"]
        self.assertEqual(set(hosts), {"router-core-01", "router-core-02"})
        self.assertEqual(
            {item["ansible_host"] for item in hosts.values()},
            {"172.31.240.11", "172.31.240.12"},
        )

    def test_rendered_configs_match_committed_snapshots(self):
        hosts = self.inventory["all"]["children"]["frr_routers"]["hosts"]
        for hostname in sorted(hosts):
            with self.subTest(host=hostname):
                variables = yaml.safe_load(
                    (HOST_VARS / f"{hostname}.yml").read_text(encoding="utf-8")
                )
                rendered = self.template.render(**variables)
                snapshot = (OUTPUT / hostname / "frr.conf").read_text(encoding="utf-8")
                self.assertMultiLineEqual(rendered, snapshot)

    def test_router_ids_and_data_addresses_are_distinct(self):
        addresses = []
        router_ids = []
        for hostname in ("router-core-01", "router-core-02"):
            variables = yaml.safe_load(
                (HOST_VARS / f"{hostname}.yml").read_text(encoding="utf-8")
            )
            addresses.append(variables["frr_uplink_cidr"].split("/")[0])
            router_ids.append(variables["frr_router_id"])
        self.assertEqual(len(set(addresses)), 2)
        self.assertEqual(len(set(router_ids)), 2)

    def test_render_playbook_is_local_and_does_not_apply_to_devices(self):
        self.assertEqual(self.playbook["hosts"], "frr_routers")
        self.assertEqual(self.playbook["connection"], "local")
        self.assertFalse(self.playbook["gather_facts"])
        serialized = str(self.playbook)
        self.assertNotIn("network_cli", serialized)
        self.assertNotIn("ios_config", serialized)
        self.assertNotIn("ansible.netcommon", serialized)
        self.assertTrue(any("ansible.builtin.template" in task for task in self.playbook["tasks"]))

    def test_ospf_configuration_advertises_uplink_and_loopback(self):
        for hostname in ("router-core-01", "router-core-02"):
            with self.subTest(host=hostname):
                config = (OUTPUT / hostname / "frr.conf").read_text(encoding="utf-8")
                self.assertIn("router ospf", config)
                self.assertIn("network 10.254.0.0/29 area 0", config)
                self.assertIn(f"network 10.255.0.{1 if hostname.endswith('01') else 2}/32 area 0", config)


if __name__ == "__main__":
    unittest.main()
