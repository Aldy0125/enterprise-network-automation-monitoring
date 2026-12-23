import unittest

from scripts import atlas
from scripts import resilience as lab


class AtlasTests(unittest.TestCase):
    def test_reject_reversed_duplicate(self):
        with self.assertRaises(ValueError):
            atlas.plan(3, "12 23 21")

    def test_connected_catalog(self):
        for key, plan in atlas.catalog().items():
            with self.subTest(key=key):
                self.assertEqual(len(lab.components(lab.graph(plan))), 1)
