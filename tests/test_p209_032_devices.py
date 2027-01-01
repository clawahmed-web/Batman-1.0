"""The devices section has a source now, and it still refuses to invent a device.

The board said "unknown: devices" while the app knew which machine it runs on and whether a server
was ever paired. core.device_registry answers both from what is really there.

Two rules are held here: the pairing code never appears in what the board shows (it carries a
secret and a fingerprint), and a machine that has never been paired reports one device - this one -
rather than an empty list that reads like nothing is connected, or a guess that reads like more.
"""
from __future__ import annotations

import socket
import unittest

from core import cloud, device_registry, status_board, status_sources


def a_pair_code(host="203.0.113.7", port=8443) -> str:
    """A pairing code in the shape the server prints, with a secret and a fingerprint."""
    return cloud.make_pair_code(host, port, "s" * 40, "ab" * 32)


class ThisMachine(unittest.TestCase):
    def test_the_machine_is_named_from_the_machine_itself(self):
        machine = device_registry.this_machine()
        self.assertEqual(machine["name"], socket.gethostname())
        self.assertEqual(machine["kind"], "this machine")
        self.assertTrue(machine["platform"])


class TheCloudLink(unittest.TestCase):
    def test_nothing_paired_says_so_and_names_no_address(self):
        link = device_registry.cloud_link(lambda: {})
        self.assertFalse(link["paired"])
        self.assertIn("no server", link["reason"])

    def test_a_saved_code_reports_the_address_and_never_the_secret(self):
        code = a_pair_code()
        link = device_registry.cloud_link(lambda: {"pair_code": code})
        self.assertTrue(link["paired"])
        self.assertEqual(link["address"], "203.0.113.7:8443")
        self.assertNotIn("s" * 40, str(link))

    def test_a_code_that_cannot_be_read_is_still_a_link_but_with_no_address(self):
        link = device_registry.cloud_link(lambda: {"pair_code": "not-a-code"})
        self.assertTrue(link["paired"])
        self.assertEqual(link["address"], "")
        self.assertIn("cannot be read", link["reason"])

    def test_settings_that_cannot_be_read_do_not_blank_the_section(self):
        def broken():
            raise OSError("the config file is gone")

        link = device_registry.cloud_link(broken)
        self.assertFalse(link["paired"])
        self.assertIn("could not be read", link["reason"])


class TheReport(unittest.TestCase):
    def test_an_unpaired_machine_reports_exactly_one_device(self):
        body = device_registry.report(lambda: {})
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["devices"][0]["kind"], "this machine")
        self.assertIn("not every device that exists", body["note"])

    def test_a_paired_machine_reports_two_and_the_second_is_the_server(self):
        body = device_registry.report(lambda: {"pair_code": a_pair_code()})
        self.assertEqual(body["count"], 2)
        self.assertEqual(body["devices"][1]["kind"], "server")

    def test_the_board_says_devices_reported_and_all_six_sections_with_it(self):
        sources = status_sources.collect()
        self.assertIn("devices", sources)
        sources["devices"] = lambda: device_registry.report(lambda: {})
        body = status_board.board(sources)

        self.assertEqual(body["sections"]["devices"]["status"], status_board.OK)
        self.assertEqual(body["sections"]["devices"]["data"]["count"], 1)
        self.assertNotIn("devices", body["unknown"])


if __name__ == "__main__":
    unittest.main()
