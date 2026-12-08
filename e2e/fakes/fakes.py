# Copyright (c) 2026 IndyKite
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Mock identity provider and platform stub of the e2e rig.

Identity provider:
  GET  /.well-known/openid-configuration  discovery
  GET  /jwks.json                         public key of the tokens
  POST /token                             client_credentials (Basic auth) or password (user token, no client auth)
  POST /introspect                        RFC 7662, Basic auth of a known client

Platform stub:
  GET  /contx-iq/v1/whoami                {"type": "Person", "id": <sub of the bearer token>}
  POST /access/v1/evaluation              {"decision": true}

Every token has TOKEN_SERVICE_AUDIENCE in `aud`, so the token service accepts it as a subject or actor token.

Environment:
  ISSUER                  base URL of this service, the `iss` of its tokens
  CLIENTS                 the clients, as whitespace-separated `id:secret` pairs
  TOKEN_SERVICE_AUDIENCE  audience of the token service (default agent-gateway)
  PORT                    where this service listens (default 8080)
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from jwt.algorithms import ECAlgorithm

ALG = "ES256"
KID = "fakes"
TOKEN_TTL = 300

Reply = tuple[int, dict[str, Any]]


def parse_clients(value: str) -> dict[str, str]:
    """The clients of `CLIENTS`: whitespace-separated `id:secret` pairs."""
    clients = {}
    for pair in value.split():
        client_id, sep, secret = pair.partition(":")
        if not sep or not client_id or not secret:
            raise ValueError(f"not an id:secret pair: {pair!r}")
        clients[client_id] = secret
    return clients


class Fakes:
    """The identity provider and the platform stub. A new signing key is generated for each instance."""

    def __init__(self, issuer: str, clients: dict[str, str], audience: str) -> None:
        self.issuer = issuer.rstrip("/")
        self.clients = clients
        self.audience = audience
        self.key = ec.generate_private_key(ec.SECP256R1())

    def discovery(self) -> Reply:
        """The OpenID discovery document."""
        return 200, {
            "issuer": self.issuer,
            "jwks_uri": f"{self.issuer}/jwks.json",
            "token_endpoint": f"{self.issuer}/token",
            "introspection_endpoint": f"{self.issuer}/introspect",
            "grant_types_supported": ["client_credentials", "password"],
            "id_token_signing_alg_values_supported": [ALG],
        }

    def jwks(self) -> Reply:
        """The JWKS with the public signing key."""
        key = json.loads(ECAlgorithm.to_jwk(self.key.public_key()))
        key.update({"kid": KID, "alg": ALG, "use": "sig"})
        return 200, {"keys": [key]}

    def sign(self, sub: str, audiences: list[str], client_id: str) -> str:
        """A signed token for `sub`, with the audiences and the audience of the token service."""
        now = int(time.time())
        claims = {
            "iss": self.issuer,
            "sub": sub,
            "aud": [*audiences, self.audience],
            "client_id": client_id,
            "iat": now,
            "exp": now + TOKEN_TTL,
            "jti": str(uuid.uuid4()),
        }
        return jwt.encode(claims, self.key, algorithm=ALG, headers={"kid": KID})

    def verify(self, token: str) -> dict[str, Any] | None:
        """The claims of a token this service issued, or None."""
        try:
            return jwt.decode(
                token, self.key.public_key(), algorithms=[ALG], audience=self.audience
            )
        except jwt.PyJWTError:
            return None

    def client(self, authorization: str) -> str | None:
        """The id of the client that the Basic `authorization` authenticates, or None."""
        scheme, _, credentials = authorization.partition(" ")
        if scheme.lower() != "basic":
            return None
        try:
            decoded = base64.b64decode(credentials, validate=True).decode()
        except (binascii.Error, UnicodeDecodeError):
            return None
        client_id, _, secret = decoded.partition(":")
        if self.clients.get(client_id) != secret:
            return None
        return client_id

    def token(self, authorization: str, form: dict[str, str]) -> Reply:
        """The token endpoint: client_credentials with Basic auth, or password for a user token."""
        grant = form.get("grant_type")
        if grant == "client_credentials":
            client_id = self.client(authorization)
            if client_id is None:
                return 401, {"error": "invalid_client"}
            return 200, self.token_reply(self.sign(client_id, [], client_id))
        if grant == "password":
            username, audience = form.get("username"), form.get("audience")
            if not username or not audience:
                return 400, {
                    "error": "invalid_request",
                    "error_description": "username and audience are required",
                }
            return 200, self.token_reply(self.sign(username, [audience], "e2e"))
        return 400, {"error": "unsupported_grant_type"}

    @staticmethod
    def token_reply(token: str) -> dict[str, Any]:
        """The OAuth token response for `token`."""
        return {"access_token": token, "token_type": "Bearer", "expires_in": TOKEN_TTL}  # nosec B105 - a token type

    def introspect(self, authorization: str, form: dict[str, str]) -> Reply:
        """The introspection endpoint, for an authenticated client."""
        if self.client(authorization) is None:
            return 401, {"error": "invalid_client"}
        claims = self.verify(form.get("token", ""))
        if claims is None:
            return 200, {"active": False}
        return 200, {"active": True, **claims}

    @staticmethod
    def whoami(authorization: str) -> Reply:
        """The person of the bearer token. The token is not verified: the gateway sends a user or a delegated token."""
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer":  # nosec B105 - an auth scheme, not a password
            return 401, {"message": "missing bearer token"}
        try:
            claims = jwt.decode(token, options={"verify_signature": False})
        except jwt.PyJWTError:
            return 401, {"message": "invalid bearer token"}
        return 200, {"type": "Person", "id": claims.get("sub", "")}

    @staticmethod
    def evaluation() -> Reply:
        """The AuthZEN evaluation: every action is allowed."""
        return 200, {"decision": True}


def handler(fakes: Fakes) -> type[BaseHTTPRequestHandler]:
    """A request handler that serves `fakes`."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            """Serves the GET routes."""
            authorization = self.headers.get("Authorization", "")
            routes = {
                "/healthz": lambda: (200, {"status": "ok"}),
                "/.well-known/openid-configuration": fakes.discovery,
                "/jwks.json": fakes.jwks,
                "/contx-iq/v1/whoami": lambda: fakes.whoami(authorization),
            }
            self.serve(routes)

        def do_POST(self) -> None:
            """Serves the POST routes, whose bodies are forms."""
            authorization = self.headers.get("Authorization", "")
            body = self.rfile.read(
                int(self.headers.get("Content-Length") or 0)
            ).decode()
            form = {key: values[0] for key, values in parse_qs(body).items()}
            routes = {
                "/token": lambda: fakes.token(authorization, form),
                "/introspect": lambda: fakes.introspect(authorization, form),
                "/access/v1/evaluation": fakes.evaluation,
            }
            self.serve(routes)

        def serve(self, routes: dict[str, Any]) -> None:
            """Sends the JSON reply of the route of the request, or 404."""
            route = routes.get(self.path.split("?", 1)[0])
            status, reply = route() if route else (404, {"error": "not_found"})
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return Handler


def main() -> None:
    """Starts the fakes, configured by the environment."""
    port = int(os.environ.get("PORT", "8080"))
    fakes = Fakes(
        issuer=os.environ["ISSUER"],
        clients=parse_clients(os.environ.get("CLIENTS", "")),
        audience=os.environ.get("TOKEN_SERVICE_AUDIENCE", "agent-gateway"),
    )
    server = ThreadingHTTPServer(("0.0.0.0", port), handler(fakes))  # nosec B104 - listens in the compose network
    print(f"fakes listening on :{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
