import json
from contextlib import redirect_stdout
from io import StringIO
import unittest

from scripts import resilience as r


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.data = r.load()

    def test_example(self):
        self.assertEqual(len(r.validate(self.data)["routers"]), 5)
        self.assertEqual(len(self.data["links"]), 5)

    def test_lan(self):
        self.data["routers"]["R1"] = "192.0.2.0/24"
        with self.assertRaises(ValueError):
            r.validate(self.data)

    def test_overlap(self):
        self.data["routers"]["R2"] = "10.10.1.0/25"
        with self.assertRaises(ValueError):
            r.validate(self.data)

    def test_node(self):
        self.data["links"].append(["R1", "R6", 2])
        with self.assertRaises(ValueError):
            r.validate(self.data)

    def test_cost(self):
        self.data["links"][0][2] = True
        with self.assertRaises(ValueError):
            r.validate(self.data)

    def test_reverse(self):
        self.data["links"].append(["R2","R1",8])
        with self.assertRaises(ValueError):
            r.validate(self.data)

    def test_graph(self):
        self.assertEqual(r.graph(self.data)["R5"], {'R4': 8, 'R1': 1})

    def test_outage(self):
        g = r.graph(self.data)
        changed = r.remove(g, [("R1", "R2"), ("R2", "R3")])
        self.assertFalse(changed["R2"])
        self.assertIn("R2", g["R1"])

    def test_router_loss(self):
        g = r.remove(r.graph(self.data), routers=["R4"])
        self.assertNotIn("R4", g)
        self.assertNotIn("R4", g["R3"])

    def test_owner(self):
        self.assertEqual(r.owner(self.data, "10.10.4.10"), 'R4')

    def test_paths(self):
        self.assertEqual(r.paths(r.graph(self.data), "R4")["R5"], (4, ('R4', 'R3', 'R2', 'R1', 'R5')))

    def test_hops(self):
        g = r.graph(self.data)
        self.assertEqual(r.paths(g, "R4", "hops")["R5"], (1, ("R4", "R5")))
        with self.assertRaises(ValueError):
            r.paths(g, "R4", "unsupported")

    def test_route(self):
        self.assertEqual(r.route(r.remove(r.graph(self.data), routers=["R3","R5"]), "R4","R1"), {'reachable': False, 'path': [], 'distance': None})

    def test_table(self):
        self.assertEqual(r.table(r.graph(self.data), "R4")[0], {'target': 'R1', 'distance': 3, 'next_hop': 'R3', 'state': 'active'})

    def test_alternatives(self):
        self.assertEqual(r.alternatives({"A":{"B":2,"C":1},"B":{"A":2,"C":1},"C":{"A":1,"B":1}}, "A","B"), ['B', 'C'])

    def test_pairs(self):
        self.assertEqual(len(r.pairs(r.graph(self.data))), 10)

    def test_components(self):
        self.assertEqual(r.components(r.remove(r.graph(self.data), routers=["R3","R5"])), [['R1', 'R2'], ['R4']])

    def test_overview(self):
        self.assertEqual(r.overview(r.graph(self.data), "hops")["diameter"], 2)

    def test_impact(self):
        self.assertEqual(sum(c["kind"]=="lost" for c in r.impact(r.graph(self.data),r.remove(r.graph(self.data),routers=["R4"]))), 4)

    def test_failures(self):
        self.assertEqual(sum(row["lost"] for row in r.failures(r.graph(self.data))), 0)

    def test_node_failures(self):
        self.assertEqual(r.node_failures(r.remove(r.graph(self.data), [("R4","R5")]))[2]["transit_loss"], 3)

    def test_bridges(self):
        self.assertEqual(len(r.bridges(r.remove(r.graph(self.data),[("R4","R5")]))), 4)

    def test_articulation(self):
        self.assertEqual(r.articulation(r.remove(r.graph(self.data), [("R4","R5")])), ['R1', 'R2', 'R3'])

    def test_load_counts(self):
        self.assertEqual(sum(row["pairs"] for row in r.load_counts(r.graph(self.data),"hops")), 15)

    def test_contrast(self):
        self.assertEqual(r.contrast(r.graph(self.data))[-1]["hop_path_cost"], 8)

    def test_rip_rounds(self):
        self.assertEqual([v["R4"]["R1"] for v in r.rip_rounds(r.graph(self.data))], [16, 16, 2])

    def test_rip_limit(self):
        nodes = [f"R{i}" for i in range(17)]
        g = {node: {} for node in nodes}
        for a, b in zip(nodes, nodes[1:]):
            g[a][b] = g[b][a] = 1
        final = r.rip_rounds(g)[-1]
        self.assertEqual((final["R0"]["R15"], final["R0"]["R16"]), (15, 16))

    def test_convergence(self):
        self.assertEqual(r.convergence(r.remove(r.graph(self.data),routers=["R3","R5"]))["partitioned"], 2)

    def test_reweight(self):
        self.assertEqual(r.route(r.reweight(r.graph(self.data),"R4","R5",1),"R4","R5")["distance"], 1)

    def test_backup(self):
        self.assertEqual(r.backup(r.graph(self.data),"R4","R5")["backup"]["distance"], 8)

    def test_uncovered(self):
        self.assertEqual(r.uncovered(r.graph(self.data)), [])

    def test_maintenance(self):
        self.assertEqual(len(r.maintenance(r.graph(self.data), [("R1","R2"),("R2","R3")])["lost"]), 4)

    def test_double_failures(self):
        self.assertEqual(r.double_failures(r.graph(self.data))[0]["lost"], 6)

    def test_markdown(self):
        self.assertEqual(r.markdown(self.data,r.graph(self.data),"R4").splitlines()[-1], '| 10.10.5.0/24 | R3 | 4 | active |')

    def test_dot(self):
        self.assertEqual(r.dot(r.graph(self.data)).count(" -- "), 5)

    def cli(self, *args):
        with redirect_stdout(StringIO()) as out:
            r.main(list(args))
        return out.getvalue()

    def test_summary_cli(self):
        self.assertEqual(json.loads(self.cli("overview"))["reachable"], 10)

    def test_cut(self):
        self.assertEqual(json.loads(self.cli("--down","R2","--down","R4"))["disconnected"], 2)

    def test_weight_cli(self):
        self.assertEqual(json.loads(self.cli("--weight","R4","R5","1"))["diameter"], 2)

    def test_withdrawals(self):
        with redirect_stdout(StringIO()):
            self.assertEqual(r.main(["changes","--down","R4"]), 1)
            self.assertEqual(r.main(["changes","--cut","R4","R5"]), 0)

    def test_rip_cli(self):
        self.assertEqual(json.loads(self.cli("rip","--cut","R1","R2"))["rounds"], 4)

    def test_compare_cli(self):
        self.assertEqual(json.loads(self.cli("compare"))[-1]["pair"], ["R4","R5"])

    def test_dot_cli(self):
        self.assertNotIn("R5", self.cli("dot","--down","R5"))

    def test_tables_cli(self):
        self.assertEqual(self.cli("tables").count("### "), 5)

    def test_route_cli(self):
        self.assertEqual(json.loads(self.cli("route","--pair","10.10.4.10","R5"))["primary"]["distance"], 4)

    def test_exhaustive(self):
        def costs(g, node, target, seen):
            if node == target:
                yield 0
                return
            for peer, weight in g[node].items():
                if peer not in seen:
                    for distance in costs(g, peer, target, seen | {peer}):
                        yield weight + distance

        base = r.graph(self.data)
        for row in r.failures(base):
            g = r.remove(base, [row["link"]])
            for (a, b), best in r.pairs(g).items():
                self.assertEqual(best[0], min(costs(g, a, b, {a})))

    def test_permutations(self):
        original = r.graph(self.data)
        self.data["links"].reverse()
        self.data["routers"] = dict(reversed(list(self.data["routers"].items())))
        self.assertEqual(r.pairs(original), r.pairs(r.graph(self.data)))
        self.assertEqual(r.dot(original), r.dot(r.graph(self.data)))

    def test_duplicate_input(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path

        with TemporaryDirectory() as directory:
            file = Path(directory) / "topology.json"
            for text in ('{"routers":{},"routers":{}}', " " * 65537):
                file.write_text(text)
                with self.assertRaises(ValueError):
                    r.load(file)
