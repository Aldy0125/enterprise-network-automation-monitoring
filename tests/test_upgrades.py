import unittest

from scripts import upgrades
from scripts import atlas
from scripts import resilience as lab


class UpgradeTests(unittest.TestCase):
    def test_chain(self):
        network = lab.graph(atlas.plan(4, "12 23 34"))
        choices = list(upgrades.options(network))
        self.assertEqual(choices[0][1], {"R1": 0, "R2": 2, "R3": 2, "R4": 0})
        self.assertEqual(min(choices, key=upgrades.rank)[0], "R1-R4")
        self.assertNotIn("R4", network["R1"])

    def test_no_link_when_already_resilient(self):
        network = lab.graph(atlas.plan(4, "12 23 34 14"))
        self.assertEqual(min(upgrades.options(network), key=upgrades.rank)[0], "none")

    def test_star_tie(self):
        rows = list(upgrades.analyze("star", atlas.plan(4, "12 13 14")))
        self.assertEqual(rows[0], dict(plan="star", link="R2-R3", failed="R1", before=3, after=2))
        self.assertEqual(len(rows), 4)
