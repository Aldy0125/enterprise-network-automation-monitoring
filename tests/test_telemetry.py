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

    def test_duplicates(self):
        self.data["devices"]["lab-west"] = self.data["devices"]["lab-east"]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            model.validate(self.data)

    def test_placement(self):
        plan = model.segmentation.load()
        for bad in ("10.10.40.1", "10.10.50.7", "10.10.40.255"):
            self.data["devices"]["lab-east"] = bad
            with self.assertRaises(ValueError):
                model.placement(self.data, plan)
