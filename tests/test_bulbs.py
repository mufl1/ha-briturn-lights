from __future__ import annotations

import unittest

from tests.module_loader import load_component_module

bulbs = load_component_module("briturn_test_bulbs", "bulbs.py")

ARP_HEADER = "IP address       HW type     Flags       HW address            Mask     Device\n"


class BulbDataTests(unittest.TestCase):
    def test_both_entry_shapes_have_keys(self) -> None:
        self.assertEqual(bulbs.bulb_keys({"host": "10.0.0.2"}), ["10.0.0.2"])
        self.assertEqual(bulbs.bulb_keys({"hosts": ["a", "b"]}), ["a", "b"])

    def test_moving_a_bulb_keeps_its_key_and_original_data(self) -> None:
        data = {"hosts": ["10.0.0.2", "10.0.0.3"]}
        moved = bulbs.with_address(data, "10.0.0.2", "10.0.0.9")
        self.assertEqual(bulbs.bulb_keys(moved), data["hosts"])
        self.assertEqual(bulbs.bulb_address(moved, "10.0.0.2"), "10.0.0.9")
        self.assertEqual(bulbs.bulb_address(moved, "10.0.0.3"), "10.0.0.3")
        self.assertNotIn("addresses", data)

    def test_removing_a_bulb_drops_its_mac_and_address(self) -> None:
        data = bulbs.with_mac({"hosts": ["a", "b"]}, "a", "m")
        data = bulbs.with_address(data, "a", "x")
        self.assertEqual(
            bulbs.without_bulb(data, "a"), {"hosts": ["b"], "macs": {}, "addresses": {}}
        )

    def test_new_bulb_on_a_moved_bulbs_old_ip_gets_its_own_key(self) -> None:
        data = bulbs.new_bulb_data(["10.0.0.2", "10.0.0.3"], {"10.0.0.2"})
        self.assertEqual(data["hosts"], ["10.0.0.2-2", "10.0.0.3"])
        self.assertEqual(bulbs.bulb_address(data, "10.0.0.2-2"), "10.0.0.2")


class ArpTableTests(unittest.TestCase):
    def test_incomplete_and_ambiguous_entries_are_ignored(self) -> None:
        table = ARP_HEADER + "".join(
            f"{ip} 0x1 {flags} {mac} * eth0\n"
            for ip, flags, mac in (
                ("10.0.0.2", "0x2", "08:65:F0:00:00:02"),
                ("10.0.0.3", "0x0", "08:65:f0:00:00:03"),
                ("10.0.0.4", "0x2", "00:00:00:00:00:00"),
                ("10.0.0.5", "0x2", "08:65:f0:00:00:05"),
                ("10.0.0.6", "0x2", "08:65:f0:00:00:05"),
            )
        )
        self.assertEqual(
            bulbs.parse_arp_table(table + "garbage\n"),
            {"10.0.0.2": "08:65:f0:00:00:02"},
        )


if __name__ == "__main__":
    unittest.main()
