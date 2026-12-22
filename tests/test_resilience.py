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
