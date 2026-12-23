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

    def test_catalog_population(self):
        from collections import Counter
        sizes = Counter(len(p["routers"]) for p in atlas.catalog().values())
        self.assertEqual(sizes, {2: 1, 3: 2, 4: 6, 5: 21, 6: 112})

    def test_unique_up_to_relabeling(self):
        signatures = set()
        for key, plan in atlas.catalog().items():
            signature = atlas.signature(lab.graph(plan))
            self.assertNotIn(signature, signatures, key)
            signatures.add(signature)
