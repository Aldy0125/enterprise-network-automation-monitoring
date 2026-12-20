import json
import unittest

from scripts import segmentation as policy


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.data = policy.load()
        self.vlans = self.data["vlans"]
        self.grants = self.data["grants"]

    def test_repeated_keys(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            json.loads('{"USERS": {}, "USERS": {}}', object_pairs_hook=policy.unique_keys)

    def test_plan(self):
        self.assertEqual(policy.validate(self.data), self.data)

    def test_parking_svi(self):
        self.vlans["UNUSED"]["gateway"] = "10.10.99.1"
        with self.assertRaisesRegex(ValueError, "fields"):
            policy.validate(self.data)

    def test_missing_zone(self):
        del self.vlans["IOT"]
        with self.assertRaisesRegex(ValueError, "incomplete"):
            policy.validate(self.data)

    def test_reserved_tag(self):
        self.vlans["MGMT"]["id"] = 1003
        with self.assertRaisesRegex(ValueError, "invalid VLAN"):
            policy.validate(self.data)

    def test_duplicate(self):
        self.vlans["GUEST"]["id"] = 10
        with self.assertRaisesRegex(ValueError, "duplicate VLAN"):
            policy.validate(self.data)

    def test_management_overlap(self):
        self.vlans["IOT"]["subnet"] = "172.31.240.0/24"
        with self.assertRaisesRegex(ValueError, "outside campus"):
            policy.validate(self.data)

    def test_nested(self):
        self.vlans["SERVERS"]["subnet"] = "10.10.10.128/25"
        with self.assertRaisesRegex(ValueError, "overlapping"):
            policy.validate(self.data)

    def test_broadcast(self):
        self.vlans["MGMT"]["gateway"] = "10.10.10.255"
        with self.assertRaisesRegex(ValueError, "unusable"):
            policy.validate(self.data)

    def test_overflow(self):
        self.data["services"]["ntp"][1] = 65536
        with self.assertRaisesRegex(ValueError, "invalid port"):
            policy.validate(self.data)

    def test_alias(self):
        self.data["services"]["web"] = ["tcp", 443]
        with self.assertRaisesRegex(ValueError, "duplicate service"):
            policy.validate(self.data)

    def test_parking_grant(self):
        self.grants["USERS"]["UNUSED"] = ["https"]
        with self.assertRaisesRegex(ValueError, "destination"):
            policy.validate(self.data)

    def test_wildcard(self):
        self.grants["USERS"]["SERVERS"].append("any")
        with self.assertRaisesRegex(ValueError, "redundant"):
            policy.validate(self.data)

    def test_guest(self):
        self.grants["GUEST"] = {"SERVERS": ["https"]}
        with self.assertRaisesRegex(ValueError, "protected"):
            policy.validate(self.data)

    def test_renamed_ssh(self):
        self.data["services"]["https"] = ["tcp", 22]
        with self.assertRaisesRegex(ValueError, "baseline"):
            policy.validate(self.data)

    def test_capacity(self):
        rows = policy.capacity(self.data)
        self.assertEqual(sum(r["clients"] for r in rows), 1265)
        self.assertEqual(rows[-1]["broadcast"], "10.10.50.255")

    def test_lookup(self):
        self.assertEqual(policy.locate(self.data, "10.10.40.254"), "IOT")
        with self.assertRaises(ValueError):
            policy.locate(self.data, "10.10.50.0")

    def test_direction(self):
        self.assertEqual(policy.decide(self.data, "IOT", "SERVERS", "tcp", 8883), "permit mqtt-tls")
        self.assertEqual(policy.decide(self.data, "SERVERS", "IOT", "tcp", 8883), "deny")

    def test_matrix(self):
        rows = policy.matrix(self.data)
        self.assertEqual(sum(map(len, rows.values())), 20)
        self.assertFalse(any(rows["GUEST"].values()))

    def test_catalog(self):
        out = policy.vlan_config(self.data)
        self.assertIn("vlan 99\n name UNUSED", out)
        self.assertEqual(out.count("vlan "), 6)

    def test_interfaces(self):
        out = policy.svi_config(self.data)
        self.assertNotIn("Vlan99", out)
        self.assertEqual(out.count(" shutdown"), 5)

    def test_wildcard_mask(self):
        self.assertEqual(policy.wildcard("10.10.20.128/26"), "10.10.20.128 0.0.0.63")

    def test_acl(self):
        out = policy.acl_config(self.data)
        self.assertIn("permit tcp 10.10.40.0 0.0.0.255 10.10.20.0 0.0.0.255 eq 8883", out)
        self.assertEqual(out.count("deny ip any any"), 5)

    def test_trace(self):
        self.assertEqual(policy.trace(self.data, "10.10.30.9", "10.10.20.3", "tcp", "443")["result"], "permit https")

    def test_change(self):
        del self.grants["IOT"]
        diff = policy.changes(policy.load(), self.data)
        self.assertIn("IOT -> SERVERS tcp/8883", diff["removed"])
        self.assertEqual(diff["added"], [])

    def test_renumbering(self):
        self.vlans["USERS"]["id"] = 200
        self.assertEqual(policy.changes(policy.load(), self.data)["changed_zones"], ["USERS"])

    def test_review(self):
        self.assertIn("| GUEST | deny | deny | deny | deny | local |", policy.review(self.data))

    def test_parking(self):
        ports = policy.ports(self.data, {"2": "USERS"})
        self.assertEqual(ports["3"], "UNUSED")
        with self.assertRaises(ValueError):
            policy.ports(self.data, {"0": "IOT"})

    def test_access(self):
        out = policy.access_config(self.data, {"1": "MGMT", "2": "TRUNK"})
        self.assertEqual(out.count(" shutdown"), 22)
        self.assertNotIn("0/2\n", out)

    def test_trunk(self):
        out = policy.trunk_config(self.data, {"24": "TRUNK"})
        self.assertIn("allowed vlan 10,20,30,40,50\n", out)
        self.assertNotIn("99", out)

    def test_port_audit(self):
        with self.assertRaisesRegex(ValueError, "TRUNK"):
            policy.audit_ports(self.data, {})
        self.assertEqual(policy.audit_ports(self.data, policy.load(policy.DEFAULT.with_name("ports.json")))["UNUSED"], 17)

    def test_iot_contract(self):
        for port, transports in [(53, ("tcp", "udp")), (123, ("udp",)), (8883, ("tcp",)), (1883, ())]:
            for proto in ("tcp", "udp"):
                with self.subTest(port=port, proto=proto):
                    allowed = policy.decide(self.data, "IOT", "SERVERS", proto, port) != "deny"
                    self.assertEqual(allowed, proto in transports)

    def test_boundaries(self):
        for zone in ("SERVERS", "USERS", "IOT", "GUEST"):
            self.assertEqual(policy.decide(self.data, zone, "MGMT", "tcp", 22), "deny")
            self.assertEqual(policy.decide(self.data, "MGMT", zone, "tcp", 22), "permit any")
            if zone != "GUEST":
                self.assertEqual(policy.decide(self.data, "GUEST", zone, "udp", 53), "deny")

    def test_addresses(self):
        for cidr in ("10.10.10.1/24", "10.10.10.0/31", "::1/128", None, 123):
            with self.subTest(cidr=cidr), self.assertRaises(ValueError):
                self.vlans["MGMT"]["subnet"] = cidr
                policy.validate(self.data)

    def test_services(self):
        for value in (True, [], ["udp", False], ["ip", 0], ["tcp", "22"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.data["services"]["dns-udp"] = value
                policy.validate(self.data)

    def test_ordering(self):
        baseline = [fn(self.data) for fn in (policy.acl_config, policy.review, policy.svi_config)]
        self.data["vlans"] = dict(reversed(list(self.vlans.items())))
        self.assertEqual(baseline, [fn(self.data) for fn in (policy.acl_config, policy.review, policy.svi_config)])

    def test_port_coverage(self):
        mapping = policy.load(policy.DEFAULT.with_name("ports.json"))
        config = policy.access_config(self.data, mapping) + "\n" + policy.trunk_config(self.data, mapping)
        slots = [int(line.split("/")[-1]) for line in config.splitlines() if line.startswith("interface")]
        self.assertEqual(sorted(slots), list(range(1, 25)))

    def test_exit_codes(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO

        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(policy.main([]), 0)
            self.assertEqual(policy.main(["--trace", "10.10.50.2", "10.10.20.2", "tcp", "443"]), 1)
            self.assertEqual(policy.main(["--plan", "missing.json"]), 2)
        self.assertIn("deny", out.getvalue())
        self.assertIn("Invalid plan", err.getvalue())

    def test_documentation(self):
        readme = policy.DEFAULT.with_name("README.md").read_text(encoding="utf-8")
        self.assertIn(policy.review(self.data), readme)

    def test_service_name_swap(self):
        services = self.data["services"]
        services["ntp"], services["mqtt-tls"] = services["mqtt-tls"], services["ntp"]
        with self.assertRaisesRegex(ValueError, "named service"):
            policy.validate(self.data)

    def test_ignored_port_input(self):
        from contextlib import redirect_stderr
        from io import StringIO

        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            policy.main(["--ports", "bad-ports.json"])
        self.assertEqual(error.exception.code, 2)
