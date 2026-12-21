import json
import unittest

from scripts.telemetry import model


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.data = model.inventory()

    def test_inventory(self):
        self.assertEqual(len(self.data["devices"]), 3)
        self.data["devices"]["lab/#"] = "10.10.40.11"
        with self.assertRaises(ValueError):
            model.validate(self.data)
