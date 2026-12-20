import unittest

from scripts.network_health import core

R1, R2 = core.ROUTERS


class HealthTests(unittest.TestCase):
    def test_packet_loss(self):
        self.assertEqual(core.Sample(R1, 5, 4, 1.2).loss, 20)
        with self.assertRaises(ValueError):
            core.Sample(R1, 3, 4)
        with self.assertRaises(ValueError):
            core.Sample(R2, 2, 0, 0)
