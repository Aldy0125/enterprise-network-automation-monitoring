import copy
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.validate_topology import TOPOLOGY_PATH, validate_topology


class TopologyValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = yaml.safe_load(TOPOLOGY_PATH.read_text(encoding="utf-8"))

    def setUp(self):
        self.document = copy.deepcopy(self.source)

    def test_repository_topology_passes_static_validation(self):
        self.assertTrue(validate_topology(self.document, ROOT))

    def test_duplicate_management_address_is_rejected(self):
        nodes = self.document["topology"]["nodes"]
        nodes["router-core-02"]["mgmt-ipv4"] = nodes["router-core-01"]["mgmt-ipv4"]
        with self.assertRaisesRegex(ValueError, "duplicate management address"):
            validate_topology(self.document, ROOT)

    def test_management_address_outside_subnet_is_rejected(self):
        self.document["topology"]["nodes"]["router-core-01"]["mgmt-ipv4"] = "10.254.0.1"
        with self.assertRaisesRegex(ValueError, "must belong to enam-mgmt"):
            validate_topology(self.document, ROOT)

    def test_data_plane_must_not_overlap_management_network(self):
        self.document["mgmt"]["ipv4-subnet"] = "10.254.0.0/24"
        with self.assertRaisesRegex(ValueError, "overlaps management network"):
            validate_topology(self.document, ROOT)

    def test_switch_must_not_run_privileged(self):
        self.document["topology"]["nodes"]["switch-access-01"]["privileged"] = True
        with self.assertRaisesRegex(ValueError, "must not run privileged"):
            validate_topology(self.document, ROOT)

    def test_bridge_must_stay_inside_switch_namespace(self):
        self.document["topology"]["nodes"]["br0|switch-access-01"]["network-mode"] = "host"
        with self.assertRaisesRegex(ValueError, "must stay inside the switch container namespace"):
            validate_topology(self.document, ROOT)

    def test_router_image_must_be_pinned(self):
        self.document["topology"]["nodes"]["router-core-01"]["image"] = "quay.io/frrouting/frr:latest"
        with self.assertRaisesRegex(ValueError, "pinned FRR"):
            validate_topology(self.document, ROOT)

    def test_unexpected_link_is_rejected(self):
        self.document["topology"]["links"][0]["endpoints"][1] = "router-core-02:eth1"
        with self.assertRaisesRegex(ValueError, "links must connect"):
            validate_topology(self.document, ROOT)

    def test_host_ports_and_mounts_are_rejected(self):
        self.document["topology"]["nodes"]["router-core-01"]["ports"] = ["2222:22"]
        with self.assertRaisesRegex(ValueError, "must not publish host ports"):
            validate_topology(self.document, ROOT)


if __name__ == "__main__":
    unittest.main()
