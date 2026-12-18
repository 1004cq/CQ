# CQ managed SOCKS5 credential broker (integration prototype)

This private reference service implements short-lived, per-installation,
per-node SOCKS5 credentials. It is not a public-facing proxy, entitlement
service, or a working deployment. The existing SOCKS5 software and server
configuration are not yet known. Do **not** deploy an open credential issuer.

## Node contract

| ID | Host | Port |
|---|---|---|
| q1 | q1.cq.je | 999 |
| q2 | q2.cq.je | 999 |
| q3 | q3.cq.je | 999 |

The eventual adapters must authenticate each CQ connection with a generated
temporary SOCKS5 username and password. User-facing usernames start with
`cqje-` and contain a random per-lease suffix. The original shared `cqje`
account and its password, if needed to reach an existing local upstream
proxy, remain on the server only. They are never issued to an iOS client,
compiled into an IPA, recorded in a Git repository, or returned by this API.

## Required topology

1. CQ's user explicitly enables managed stability. A separate public HTTPS
   gateway authenticates the genuine installation (e.g. Apple App Attest
   with server-side challenge, assertion verification and replay prevention),
   checks entitlement and applies per-client/IP/global limits. The gateway must
   not accept a client-supplied installation ID as proof of authenticity.
   This gateway must be reachable **before Telegram sign-in**, including when
   the primary Telegram transport cannot connect; it must not require a
   Telegram phone number, session, authentication code or account. The app
   sends an attested installation request only after the user enables CQ
   Stable Connection. The eventual endpoint hostname must be configured by
   CQ's operator, not guessed or hard-coded before deployment.
2. The gateway calls the private issuer with its **server-only** bearer token
   and an opaque verified installation ID; the gateway relays a short-lived
   lease over TLS with caching disabled. Never put the issuer token in the app.
3. The broker binds to 127.0.0.1 only. Each node-side adapter uses a distinct
   authenticated private network/tunnel and its own server-only token to
   verify its username/password. No public bearer-issuer endpoint is provided.
4. Nodes need admission controls, destination restrictions and connection,
   traffic/abuse limits. Close existing tunnels at credential expiry or
   revocation; the broker only validates a new authentication handshake.
   Fail closed if verification is unavailable. Keep infrastructure logs free of
   credentials, connection payloads and unrelated user data.
5. The iOS controller keeps managed credentials outside the shareable saved
   proxy list. Enable only on consent, observe true MTProto connectivity,
   switch to a verified healthy managed candidate during sustained failure,
   and restore manual routing on disable. A non-deletable service-row is not
   an always-on proxy, or proof that a proxy is connected.

Possible node integration paths (select only after identifying the actual
software): a supported external authentication adapter, a narrowly scoped
dynamic-account adapter with expiry/revocation, or a separately deployed
SOCKS5 authentication gateway with the original service bound to a private
interface. A gateway must implement and test the protocol and restrictions
before exposing a port. A generic adapter cannot dynamically replace static
passwords on a server that has no supported auth integration.

## Internal HTTP API

All requests use `Content-Type: application/json` and an internal
`Authorization: Bearer ...` token. Never expose the private interfaces to the
internet or return the bearer token to mobile clients.

- `POST /internal/v1/leases`: issuer role, body
  `{"installationId":"<verified opaque ID>"}`. Response version 1 includes
  `expiresAt`, `refreshAfter` (Unix seconds), and exactly three nodes with
  `id,host,port,protocol,username,password` fields. Passwords are random,
  node-specific, and last 15 minutes. A refreshed credential overlaps the
  previous one for at most 2 minutes. Limit: one issue request per installation
  per minute and a global bound on live credentials.
- `POST /internal/v1/verify`: node-specific role, body
  `{"username":"<temporary>","password":"<temporary>"}`. Response
  `{"allowed":true,"expiresAt":...}` or `{"allowed":false}`.
  Role fixes the node; caller cannot request verification for another node.
- `POST /internal/v1/revoke`: issuer role, body containing
  `installationId`. Deletes that installation's credentials, without
  resetting the issuance cooldown.
- The broker stores keyed digests, not plaintext passwords, and hashes
  installation IDs. Expired records are purged during issuance or
  `purge_expired()`; production must also schedule cleanup.
- The reference API serializes requests on loopback. Before a production
  roll-out, put the service behind verified gateway/node transport and add
  appropriate process supervision, monitoring, load test, rotation/revocation
  procedures, and independently reviewed adapter code.

## Local verification

```sh
cd services/cq-proxy-broker
python3 -m unittest -v
```

Local test tokens are generated in memory. No real server or fixed upstream
credential is contacted. To start the private service on a dedicated host,
provision a private database directory (0700), inject the following secrets
from the deployment secret manager (not source files or command arguments):

- `CQ_BROKER_DB` (database path)
- `CQ_BROKER_HASH_KEY_HEX` (32 or more random bytes, hex-encoded)
- `CQ_BROKER_ISSUER_TOKEN` and `CQ_BROKER_Q1_TOKEN`,
  `CQ_BROKER_Q2_TOKEN`, `CQ_BROKER_Q3_TOKEN` (distinct random base64url tokens)
- optional `CQ_BROKER_PORT` (default 8743)

Run `python3 broker.py` under the dedicated unprivileged user. This does not
create a public HTTPS endpoint or a SOCKS5 listener. The node authentication
adapter and verified public client gateway are intentionally not configured
until the host software, domain, and deployment permissions are known.

## Security and privacy

Standard SOCKS5 username/password authentication does not encrypt the password
at the proxy handshake. Short lifetimes reduce the period of possible replay,
not the risk of interception on an unprotected network. A production transport
should be protected where supported, and proxy operators may see connection
metadata. MTProto payload encryption must not be changed. See RFC 1929:
https://www.rfc-editor.org/rfc/rfc1929 and Apple's App Attest validation
documentation:
https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server

Never use a globally shared app key as a genuine-installation proof. No public
issuance is enabled by this prototype. App Attest and rate limits must be tested
on TestFlight devices; the user provided static passwords should be rotated
before any public release.
