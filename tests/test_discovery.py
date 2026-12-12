from __future__ import annotations

import unittest

from tests.module_loader import load_component_module

discovery = load_component_module("briturn_test_discovery", "discovery.py")


class DiscoveryCandidateTests(unittest.TestCase):
    def test_private_subnet_excludes_home_assistant_address(self) -> None:
        hosts = discovery.get_scan_candidates(
            [
                {
                    "enabled": True,
                    "ipv4": [{"address": "192.168.1.10", "network_prefix": 24}],
                }
            ]
        )
        self.assertEqual(len(hosts), 253)
        self.assertEqual(hosts[0], "192.168.1.1")
        self.assertEqual(hosts[-1], "192.168.1.254")
        self.assertNotIn("192.168.1.10", hosts)

    def test_disabled_public_loopback_and_link_local_adapters_are_ignored(self) -> None:
        hosts = discovery.get_scan_candidates(
            [
                {
                    "enabled": False,
                    "ipv4": [{"address": "192.168.1.10", "network_prefix": 24}],
                },
                {
                    "enabled": True,
                    "ipv4": [
                        {"address": "8.8.8.8", "network_prefix": 24},
                        {"address": "127.0.0.1", "network_prefix": 24},
                        {"address": "169.254.1.2", "network_prefix": 24},
                    ],
                },
            ]
        )
        self.assertEqual(hosts, [])

    def test_scan_range_limit_is_inclusive_at_1024_addresses(self) -> None:
        hosts = discovery.get_scan_candidates(
            [
                {
                    "enabled": True,
                    "ipv4": [
                        {"address": "10.0.0.1", "network_prefix": 22},
                        {"address": "10.0.8.1", "network_prefix": 21},
                    ],
                }
            ]
        )
        self.assertEqual(len(hosts), 1021)
        self.assertNotIn("10.0.8.2", hosts)

    def test_duplicate_networks_and_malformed_adapter_data_are_safe(self) -> None:
        hosts = discovery.get_scan_candidates(
            [
                {
                    "enabled": True,
                    "ipv4": [{"address": "192.168.1.2", "network_prefix": 30}],
                },
                {
                    "enabled": True,
                    "ipv4": [
                        {"address": "192.168.1.2", "network_prefix": 30},
                        {"address": "bad-ip", "network_prefix": 24},
                        {"address": "192.168.1.3"},
                        None,
                    ],
                },
                None,
                {"enabled": True, "ipv4": None},
            ]
        )
        self.assertEqual(hosts, ["192.168.1.1"])


if __name__ == "__main__":
    unittest.main()
