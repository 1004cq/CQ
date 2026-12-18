import os
import tempfile
import unittest
from pathlib import Path

from lease_store import (
    CapacityExceeded, LeaseStore, NODES, RateLimited, LEASE_SECONDS,
    REFRESH_BEFORE_SECONDS
)


class LeaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "leases.sqlite"
        self.now = 1800000000
        self.store = LeaseStore(self.path, os.urandom(32), clock=lambda: self.now)
        self.device = "test-installation-001"

    def tearDown(self):
        self.temp.cleanup()

    def check(self, node, credential):
        return self.store.verify(node, credential["username"], credential["password"])

    def test_nodes_and_unique_credentials(self):
        bundle = self.store.issue(self.device)
        self.assertEqual(bundle["version"], 1)
        self.assertEqual(bundle["expiresAt"], self.now + LEASE_SECONDS)
        self.assertEqual(bundle["refreshAfter"], bundle["expiresAt"] - REFRESH_BEFORE_SECONDS)
        self.assertEqual({n["host"] for n in bundle["nodes"]}, set(NODES.values()))
        self.assertEqual({n["port"] for n in bundle["nodes"]}, {999})
        self.assertEqual(len({n["password"] for n in bundle["nodes"]}), 3)
        for n in bundle["nodes"]:
            self.assertTrue(self.check(n["id"], n)["allowed"])

    def test_wrong_node_wrong_password_expired(self):
        first = self.store.issue(self.device)["nodes"][0]
        self.assertFalse(self.check("q2", first)["allowed"])
        wrong = dict(first, password="A" * 32)
        self.assertFalse(self.check("q1", wrong)["allowed"])
        self.now += LEASE_SECONDS
        self.assertFalse(self.check("q1", first)["allowed"])
        self.assertEqual(self.store.purge_expired(), 3)

    def test_refresh_overlap_rate_limit(self):
        old = self.store.issue(self.device)["nodes"][0]
        with self.assertRaises(RateLimited):
            self.store.issue(self.device)
        self.now += 60
        new = self.store.issue(self.device)["nodes"][0]
        self.assertNotEqual(old["username"], new["username"])
        self.assertTrue(self.check("q1", old)["allowed"])
        self.assertTrue(self.check("q1", new)["allowed"])
        self.now += REFRESH_BEFORE_SECONDS
        self.assertFalse(self.check("q1", old)["allowed"])
        self.assertTrue(self.check("q1", new)["allowed"])

    def test_revoke_only_installation(self):
        first = self.store.issue(self.device)["nodes"][0]
        other = self.store.issue("test-installation-002")["nodes"][0]
        self.assertEqual(self.store.revoke(self.device), 3)
        self.assertFalse(self.check("q1", first)["allowed"])
        self.assertTrue(self.check("q1", other)["allowed"])

    def test_capacity_transaction(self):
        store = LeaseStore(self.path, self.store.pepper, clock=lambda: self.now, max_active=3)
        first = store.issue(self.device)["nodes"][0]
        with self.assertRaises(CapacityExceeded):
            store.issue("test-installation-002")
        self.assertTrue(store.verify("q1", first["username"], first["password"])["allowed"])

    def test_no_plain_password_or_device_in_database(self):
        item = self.store.issue(self.device)["nodes"][0]
        for path in Path(self.temp.name).glob("leases.sqlite*"):
            data = path.read_bytes()
            self.assertNotIn(item["password"].encode(), data)
            self.assertNotIn(self.device.encode(), data)

    def test_invalid_input_and_short_key(self):
        with self.assertRaises(ValueError):
            self.store.issue("bad")
        with self.assertRaises(ValueError):
            LeaseStore(self.path, b"short")
        self.assertEqual(self.store.verify("q1", "", ""), {"allowed": False})


if __name__ == "__main__":
    unittest.main()
