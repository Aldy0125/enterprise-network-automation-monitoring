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
