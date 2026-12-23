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

    def test_rip(self):
        for key, plan in atlas.catalog().items():
            network = lab.graph(plan)
            history = lab.rip_rounds(network)
            for (a, b), (distance, _) in lab.pairs(network).items():
                self.assertEqual(history[-1][a][b], distance, key)
                self.assertEqual(history[distance - 1][a][b], 16, key)

    def test_outages(self):
        for key, plan in atlas.catalog().items():
            network = lab.graph(plan)
            for row in lab.failures(network):
                a, b = row["link"]
                seen = {a}
                stack = [a]
                while stack:
                    node = stack.pop()
                    for peer in network[node]:
                        if peer not in seen and {node, peer} != {a, b}:
                            seen.add(peer)
                            stack.append(peer)
                self.assertEqual(row["lost"], len(seen) * (len(network) - len(seen)), key)

    def test_chain(self):
        self.assertEqual(atlas.describe(atlas.plan(4, "12 23 34")),
                         dict(routers=4, links=3, diameter=3, bridges=3, worst_lost_pairs=4))

    def test_triangle_only(self):
        rows = list(atlas.select(3, resilient=True))
        self.assertEqual([row["links"] for row in rows], [3])

    def test_export(self):
        from contextlib import redirect_stdout
        import io
        import json

        out = io.StringIO()
        with redirect_stdout(out):
            atlas.main(["--plan", "G2-1"])
        self.assertEqual(json.loads(out.getvalue()), atlas.plan(2, "12"))
