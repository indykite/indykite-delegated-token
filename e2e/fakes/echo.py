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

"""Echo targets of the e2e rig: an MCP server or an A2A agent. Each records the calls it receives in an inbox.

MCP server (`python echo.py mcp`):
  POST /mcp   Streamable HTTP, stateless, JSON responses. The `echo` tool returns its `text` argument.

A2A agent (`python echo.py a2a`):
  GET  /.well-known/agent-card.json   A2A 1.0 card, with one JSON-RPC interface at /
  POST /                              JSON-RPC `SendMessage`: replies with a message holding the text it received

Both:
  GET  /inbox         {"requests": [...]}, newest first. Each request has method, path, headers and body.
                      Header names are lower case.
  POST /inbox/reset   empties the inbox
  GET  /healthz

Environment:
  PORT   where the target listens (default 8080)
"""

from __future__ import annotations

import json
import os
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MCP_VERSIONS = ("2026-07-28", "2025-11-25", "2025-06-18")
INBOX_SIZE = 100

ECHO_TOOL = {
    "name": "echo",
    "description": "Returns its text argument",
    "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}},
}

# A JSON-RPC reply: status, then the body or None for no body
Reply = tuple[int, dict[str, Any] | None]


class Inbox:
    """The requests a target received, newest first."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.requests: list[dict[str, Any]] = []

    def add(
        self, method: str, path: str, headers: dict[str, str], body: object
    ) -> None:
        """Records a request and drops the oldest past INBOX_SIZE."""
        entry = {"method": method, "path": path, "headers": headers, "body": body}
        with self.lock:
            self.requests = [entry, *self.requests][:INBOX_SIZE]

    def list(self) -> dict[str, Any]:
        """The recorded requests, newest first."""
        with self.lock:
            return {"requests": list(self.requests)}

    def reset(self) -> None:
        """Empties the inbox."""
        with self.lock:
            self.requests = []


def result(message: dict[str, Any], value: dict[str, Any]) -> Reply:
    """A JSON-RPC success reply to `message`."""
    return 200, {"jsonrpc": "2.0", "id": message.get("id"), "result": value}


def error(message: dict[str, Any], code: int, text: str) -> Reply:
    """A JSON-RPC error reply to `message`."""
    return 200, {
        "jsonrpc": "2.0",
        "id": message.get("id"),
        "error": {"code": code, "message": text},
    }


def mcp_reply(message: dict[str, Any]) -> Reply:
    """The reply of the MCP server to one JSON-RPC message. A notification gets 202 and no body."""
    if "id" not in message:
        return 202, None
    method = message.get("method")
    params = message.get("params") or {}
    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in MCP_VERSIONS else MCP_VERSIONS[1]
        return result(
            message,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "echo-mcp", "version": "1.0.0"},
            },
        )
    if method == "ping":
        return result(message, {})
    if method == "tools/list":
        return result(message, {"tools": [ECHO_TOOL]})
    if method == "tools/call":
        if params.get("name") != "echo":
            return error(message, -32602, "unknown tool")
        text = str((params.get("arguments") or {}).get("text", ""))
        return result(
            message, {"content": [{"type": "text", "text": text}], "isError": False}
        )
    return error(message, -32601, "method not found")


def a2a_reply(message: dict[str, Any]) -> Reply:
    """The reply of the A2A agent to one JSON-RPC message: a message with the text it received."""
    if message.get("method") != "SendMessage":
        return error(message, -32601, "method not found")
    parts = ((message.get("params") or {}).get("message") or {}).get("parts") or []
    text = "\n".join(
        part["text"] for part in parts if isinstance(part.get("text"), str)
    )
    reply = {
        "messageId": str(uuid.uuid4()),
        "role": "ROLE_AGENT",
        "parts": [{"text": text}],
    }
    return result(message, {"message": reply})


def agent_card(host: str) -> dict[str, Any]:
    """The A2A card, for a request sent to `host`."""
    return {
        "name": "echo-a2a",
        "description": "Replies with the text it receives",
        "version": "1.0.0",
        "supportedInterfaces": [
            {
                "url": f"http://{host}/",
                "protocolBinding": "JSONRPC",
                "protocolVersion": "1.0",
            }
        ],
        "capabilities": {"streaming": False},
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
        "skills": [
            {
                "id": "echo",
                "name": "echo",
                "description": "Replies with the text it receives",
                "tags": [],
            }
        ],
    }


def handler(mode: str, inbox: Inbox) -> type[BaseHTTPRequestHandler]:
    """A request handler for the target `mode`, "mcp" or "a2a"."""
    rpc_path, reply = ("/mcp", mcp_reply) if mode == "mcp" else ("/", a2a_reply)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            """Serves the health check, the inbox and the agent card."""
            path = self.path.split("?", 1)[0]
            if path == "/healthz":
                self.send_json(200, {"status": "ok"})
            elif path == "/inbox":
                self.send_json(200, inbox.list())
            elif mode == "a2a" and path == "/.well-known/agent-card.json":
                self.send_json(200, agent_card(self.headers.get("Host", "")))
            else:
                # no server-sent event stream for MCP clients
                self.send_json(
                    405 if path == rpc_path else 404, {"error": "not supported"}
                )

        def do_POST(self) -> None:
            """Serves the inbox reset and the JSON-RPC endpoint, and records each JSON-RPC call."""
            path = self.path.split("?", 1)[0]
            if path == "/inbox/reset":
                inbox.reset()
                self.send_json(204, None)
                return
            if path != rpc_path:
                self.send_json(404, {"error": "not found"})
                return
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                message = json.loads(raw)
            except ValueError:
                self.send_json(400, {"error": "invalid JSON"})
                return
            headers = {name.lower(): value for name, value in self.headers.items()}
            inbox.add("POST", path, headers, message)
            if not isinstance(message, dict):
                self.send_json(400, {"error": "not a JSON-RPC message"})
                return
            self.send_json(*reply(message))

        def send_json(self, status: int, body: dict[str, Any] | None) -> None:
            """Sends `body` as JSON, or no body if it is None."""
            data = b"" if body is None else json.dumps(body).encode()
            self.send_response(status)
            if body is not None:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return Handler


def main(argv: list[str]) -> None:
    """Starts the target named in `argv`."""
    if len(argv) != 2 or argv[1] not in ("mcp", "a2a"):
        raise SystemExit("usage: echo.py <mcp|a2a>")
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), handler(argv[1], Inbox()))  # nosec B104 - in the compose network
    print(f"echo {argv[1]} listening on :{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main(sys.argv)
