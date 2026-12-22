import unittest

from scripts import resilience as r


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.data = r.load()

    def test_example(self):
        self.assertEqual(len(r.validate(self.data)["routers"]), 5)
        self.assertEqual(len(self.data["links"]), 5)
