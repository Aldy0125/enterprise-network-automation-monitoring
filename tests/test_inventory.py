import unittest

from lab import devices, validate


class InventoryTests(unittest.TestCase):
    def test_lab_inventory(self):
        validate(devices())

    def test_conflicting_addresses(self):
        records = list(devices())
        group, host, _, data = records[-1]
        records[-1] = group, host, records[0][2], data
        with self.assertRaisesRegex(ValueError, "shared by"):
            validate(records)

    def test_reserved_vlan(self):
        group, host, target, data = next(d for d in devices() if d[0] == "switches")
        for vlan in (0, 4095, True, "10"):
            with self.subTest(vlan=vlan), self.assertRaisesRegex(ValueError, "VLAN"):
                validate([(group, host, target, dict(data, mgmt_vlan=vlan))])

    def test_reserved_interface_addresses(self):
        group, host, target, data = next(d for d in devices() if d[0] == "routers")
        for ip in ("192.168.1.0", "192.168.1.255"):
            with self.subTest(ip=ip), self.assertRaisesRegex(ValueError, "unusable"):
                validate([(group, host, target, dict(data, int_g0_1_ip=ip))])
