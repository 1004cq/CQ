import http.client
import json
import os
import secrets
import tempfile
import threading
import unittest
from pathlib import Path

from broker import BrokerServer, validated_tokens
from lease_store import LeaseStore


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.tokens = {key: secrets.token_urlsafe(32) for key in ("issuer", "q1", "q2", "q3")}
        self.store = LeaseStore(Path(self.temp.name) / "broker.sqlite", os.urandom(32))
        self.server = BrokerServer(("127.0.0.1", 0), self.store, self.tokens)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.temp.cleanup()

    def post(self, path, body, role=None):
        headers = {"Content-Type": "application/json"}
        if role is not None:
            headers["Authorization"] = "Bearer " + self.tokens[role]
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            conn.request("POST", path, json.dumps(body), headers)
            r = conn.getresponse()
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return r.status, json.loads(r.read())
        finally:
            conn.close()

    def test_internal_roles(self):
        body = {"installationId": "test-installation-001"}
        self.assertEqual(self.post("/internal/v1/leases", body)[0], 401)
        self.assertEqual(self.post("/internal/v1/leases", body, "q1")[0], 403)
        status, data = self.post("/internal/v1/leases", body, "issuer")
        self.assertEqual(status, 200)
        first = data["nodes"][0]
        credential = {k: first[k] for k in ("username", "password")}
        self.assertEqual(self.post("/internal/v1/verify", credential, "issuer")[0], 403)
        self.assertFalse(self.post("/internal/v1/verify", credential, "q2")[1]["allowed"])
        self.assertTrue(self.post("/internal/v1/verify", credential, "q1")[1]["allowed"])
        self.assertEqual(self.post("/internal/v1/revoke", body, "issuer")[0], 200)
        self.assertFalse(self.post("/internal/v1/verify", credential, "q1")[1]["allowed"])

    def test_malformed_and_duplicate_tokens(self):
        self.assertEqual(self.post("/internal/v1/leases", {"installationId": []}, "issuer")[0], 400)
        self.assertEqual(self.post("/internal/v1/verify", {"username": [], "password": {}}, "q1")[1], {"allowed": False})
        with self.assertRaises(ValueError):
            validated_tokens({key: self.tokens["issuer"] for key in self.tokens})
        with self.assertRaises(ValueError):
            BrokerServer(("0.0.0.0", 0), self.store, self.tokens)


if __name__ == "__main__":
    unittest.main()
