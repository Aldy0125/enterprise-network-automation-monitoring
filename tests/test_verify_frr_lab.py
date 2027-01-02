import sys
import unittest
from pathlib import Path
from subprocess import CompletedProcess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.verify_frr_lab import verify_lab


class VerifyFrrLabTests(unittest.TestCase):
    @staticmethod
    def successful_runner(command, **kwargs):
        node = "router-core-01" if "router-core-01" in command[2] else "router-core-02"
        peer = "10.255.0.2" if node.endswith("01") else "10.255.0.1"
        if command[-1] == "show ip ospf neighbor":
            output = f"Neighbor ID Pri State Dead Time Address Interface\n{peer} 1 Full/DR 00:00:30 10.254.0.2 eth1"
        elif command[-1].startswith("show ip route"):
            output = f"O>* {peer}/32 [110/2] via 10.254.0.2, eth1"
        else:
            output = "3 packets transmitted, 3 received, 0% packet loss"
        return CompletedProcess(command, 0, stdout=output, stderr="")

    def test_all_runtime_checks_pass_for_both_routers(self):
        results = verify_lab(runner=self.successful_runner)
        self.assertEqual(len(results), 6)
        self.assertTrue(all(item.passed for item in results))

    def test_non_full_neighbor_is_reported_as_failure(self):
        def runner(command, **kwargs):
            result = self.successful_runner(command, **kwargs)
            if command[-1] == "show ip ospf neighbor" and "router-core-01" in command[2]:
                return CompletedProcess(command, 0, stdout="10.255.0.2 1 Init/DR 00:00:30 10.254.0.2 eth1", stderr="")
            return result

        results = verify_lab(runner=runner)
        adjacency = next(item for item in results if item.node == "router-core-01" and item.check == "OSPF adjacency")
        self.assertFalse(adjacency.passed)

    def test_missing_ospf_route_is_reported_as_failure(self):
        def runner(command, **kwargs):
            if command[-1] == "show ip route 10.255.0.2/32":
                return CompletedProcess(command, 0, stdout="Network not in table", stderr="")
            return self.successful_runner(command, **kwargs)

        results = verify_lab(runner=runner)
        route = next(item for item in results if item.node == "router-core-01" and item.check == "OSPF route")
        self.assertFalse(route.passed)

    def test_packet_loss_is_reported_as_failure(self):
        def runner(command, **kwargs):
            if command[-1] == "10.255.0.2":
                return CompletedProcess(command, 0, stdout="3 packets transmitted, 2 received, 33% packet loss", stderr="")
            return self.successful_runner(command, **kwargs)

        results = verify_lab(runner=runner)
        ping = next(item for item in results if item.node == "router-core-01" and item.check == "Loopback ping")
        self.assertFalse(ping.passed)

    def test_ping_requires_one_complete_consistent_summary(self):
        successful = "3 packets transmitted, 3 received, 0% packet loss"
        for output in (
            "0% packet loss",
            "3 packets transmitted, 2 received, 0% packet loss",
            "1 packet transmitted, 1 received, 0% packet loss",
            "3 packets transmitted, 3 received, 10% packet loss",
            successful + "\n3 packets transmitted, 0 received, 100% packet loss",
            successful + "\n" + successful,
        ):
            with self.subTest(output=output):
                def runner(command, **kwargs):
                    if "ping" in command and command[-1] == "10.255.0.2":
                        return CompletedProcess(command, 0, stdout=output, stderr="")
                    return self.successful_runner(command, **kwargs)

                results = verify_lab(runner=runner)
                ping = next(item for item in results if item.node == "router-core-01"
                            and item.check == "Loopback ping")
                self.assertFalse(ping.passed)
                self.assertEqual(sum(item.passed for item in results), 5)

    def test_ping_accepts_standard_summary_variants(self):
        for output in (
            "3 packets transmitted, 3 received, 0% packet loss, time 2002ms",
            "3 packets transmitted, 3 packets received, 0.0% packet loss",
        ):
            with self.subTest(output=output):
                def runner(command, **kwargs):
                    if "ping" in command:
                        return CompletedProcess(command, 0, stdout=output, stderr="")
                    return self.successful_runner(command, **kwargs)

                self.assertTrue(all(item.passed for item in verify_lab(runner=runner)))

    def test_docker_exec_failure_is_reported_without_aborting_other_checks(self):
        def runner(command, **kwargs):
            if command[-1] == "show ip ospf neighbor" and "router-core-01" in command[2]:
                return CompletedProcess(command, 1, stdout="", stderr="container is not running")
            return self.successful_runner(command, **kwargs)

        results = verify_lab(runner=runner)
        adjacency = next(item for item in results if item.node == "router-core-01" and item.check == "OSPF adjacency")
        self.assertFalse(adjacency.passed)
        self.assertIn("container is not running", adjacency.detail)
        self.assertTrue(all(item.passed for item in results if item.node == "router-core-02"))


if __name__ == "__main__":
    unittest.main()
