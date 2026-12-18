"""Loopback-only reference API for the CQ proxy credential broker.

Do not expose these internal endpoints directly to any client. A verified
installation gateway and authenticated node-side adapters are required.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import stat
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from lease_store import CapacityExceeded, LeaseStore, NODES, RateLimited

MAX_BODY = 4096
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43,128}\Z")


def validated_tokens(tokens: dict[str, str]) -> dict[str, bytes]:
    if set(tokens) != {"issuer", *NODES}:
        raise ValueError("issuer and three node tokens are required")
    if len(set(tokens.values())) != len(tokens):
        raise ValueError("each role requires a distinct token")
    out = {}
    for role, token in tokens.items():
        if not isinstance(token, str) or not TOKEN_PATTERN.fullmatch(token):
            raise ValueError("invalid internal token")
        out[role] = token.encode("ascii")
    return out


class BrokerServer(HTTPServer):
    def __init__(self, address, store: LeaseStore, tokens: dict[str, str]):
        if address[0] != "127.0.0.1":
            raise ValueError("the reference broker may only bind to loopback")
        self.store = store
        self.tokens = validated_tokens(tokens)
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "CQ-CredentialBroker"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(4.0)

    def log_message(self, format, *args):
        # Do not log request lines, auth headers, installation ids or credentials.
        pass

    def _reply(self, status: int, data: dict):
        payload = json.dumps(data, separators=(",", ":")).encode("utf-8")
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Pragma", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _role(self):
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or len(auth) > 160:
            return None
        candidate = auth[7:].encode("utf-8")
        match = None
        for role, token in self.server.tokens.items():
            if hmac.compare_digest(token, candidate):
                match = role
        return match

    def _body(self):
        if self.headers.get("Transfer-Encoding") is not None:
            raise ValueError("unsupported transfer encoding")
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            raise ValueError("invalid content type")
        sizes = self.headers.get_all("Content-Length", [])
        if len(sizes) != 1 or not sizes[0].isdigit():
            raise ValueError("invalid length")
        size = int(sizes[0])
        if size < 2 or size > MAX_BODY:
            raise ValueError("invalid length")
        value = json.loads(self.rfile.read(size))
        if not isinstance(value, dict):
            raise ValueError("invalid body")
        return value

    def do_POST(self):
        role = self._role()
        if role is None:
            self._reply(401, {"error": "unauthorized"})
            return
        if self.path not in ("/internal/v1/leases", "/internal/v1/revoke", "/internal/v1/verify"):
            self._reply(404, {"error": "not_found"})
            return
        if ((self.path in ("/internal/v1/leases", "/internal/v1/revoke") and role != "issuer")
                or (self.path == "/internal/v1/verify" and role not in NODES)):
            self._reply(403, {"error": "forbidden"})
            return
        try:
            body = self._body()
            if self.path == "/internal/v1/verify":
                if set(body) != {"username", "password"}:
                    raise ValueError("invalid body")
                result = self.server.store.verify(role, body["username"], body["password"])
                self._reply(200, result)
            else:
                if set(body) != {"installationId"}:
                    raise ValueError("invalid body")
                installation = body["installationId"]
                if self.path == "/internal/v1/leases":
                    self._reply(200, self.server.store.issue(installation))
                else:
                    self._reply(200, {"revoked": self.server.store.revoke(installation)})
        except (ValueError, UnicodeError, TimeoutError):
            self._reply(400, {"error": "invalid_request"})
        except RateLimited:
            self._reply(429, {"error": "rate_limited"})
        except CapacityExceeded:
            self._reply(503, {"error": "capacity"})
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:
            # Never include exception content or credential values in a reply.
            self._reply(503, {"error": "unavailable"})

    def do_GET(self):
        self._reply(405, {"error": "method_not_allowed"})


def main():
    os.umask(0o077)
    tokens = {"issuer": os.environ["CQ_BROKER_ISSUER_TOKEN"]}
    for node in NODES:
        tokens[node] = os.environ[f"CQ_BROKER_{node.upper()}_TOKEN"]
    pepper = bytes.fromhex(os.environ["CQ_BROKER_HASH_KEY_HEX"])
    path = Path(os.environ["CQ_BROKER_DB"]).resolve()
    # Dedicated service user and an isolated, private data directory.
    if not path.parent.is_dir() or stat.S_IMODE(path.parent.stat().st_mode) & 0o077:
        raise ValueError("database directory must be private")
    if path.exists() and stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise ValueError("database file must be private")
    store = LeaseStore(path, pepper)
    port = int(os.environ.get("CQ_BROKER_PORT", "8743"))
    if not 1024 <= port <= 65535:
        raise ValueError("invalid private listener port")
    with BrokerServer(("127.0.0.1", port), store, tokens) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
