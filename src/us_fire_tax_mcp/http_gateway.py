"""Prototype HTTP gateway for the future paid remote tier (stdlib only).

Endpoints (JSON):
  GET  /health
  GET  /v1/tools
  GET  /v1/tools/<name>/schema
  POST /v1/tools/<name>          body = tool arguments object

Auth: if the environment variable US_FIRE_TAX_MCP_API_KEY is set, every /v1 call
must send the matching X-API-Key header. Without the variable the gateway is
open and is meant for localhost testing only.

This is a skeleton for pricing and metering design (see DESIGN.md). It does not
implement billing, usage quotas or TLS termination; those sit in front of it.
"""
from __future__ import annotations

import hmac
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .registry import (UnknownToolError, call_tool, get_schemas, list_tools, tool_names)
from .tools._shared import ToolInputError

MAX_BODY_BYTES = 1_000_000


class GatewayHandler(BaseHTTPRequestHandler):
    server_version = f"us-fire-tax-mcp/{__version__}"
    api_key = os.environ.get("US_FIRE_TAX_MCP_API_KEY")

    def log_message(self, fmt, *args):  # log to stderr, never stdout
        sys.stderr.write("[us-fire-tax-mcp http] " + (fmt % args) + "\n")

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        if not self.api_key:
            return True
        given = self.headers.get("X-API-Key", "")
        return hmac.compare_digest(given.encode("utf-8"), self.api_key.encode("utf-8"))

    def do_GET(self):  # noqa: N802
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if path == "/health":
            return self._send(200, {"status": "ok", "engine": "us-fire-tax-mcp", "version": __version__})
        if not self._authorized():
            return self._send(401, {"error": "unauthorized", "message": "Send X-API-Key"})
        if path == "/v1/tools":
            return self._send(200, {"tools": [
                {"name": t["name"], "title": t["title"], "description": t["description"]} for t in list_tools()
            ]})
        parts = path.strip("/").split("/")
        if len(parts) == 4 and parts[0] == "v1" and parts[1] == "tools" and parts[3] == "schema":
            try:
                inp, out = get_schemas(parts[2])
            except UnknownToolError:
                return self._send(404, {"error": "unknown_tool"})
            return self._send(200, {"name": parts[2], "inputSchema": inp, "outputSchema": out})
        return self._send(404, {"error": "not_found"})

    def do_POST(self):  # noqa: N802
        path = self.path.split("?", 1)[0].rstrip("/")
        if not self._authorized():
            return self._send(401, {"error": "unauthorized", "message": "Send X-API-Key"})
        parts = path.strip("/").split("/")
        if not (len(parts) == 3 and parts[0] == "v1" and parts[1] == "tools"):
            return self._send(404, {"error": "not_found"})
        name = parts[2]
        if name not in tool_names():
            return self._send(404, {"error": "unknown_tool", "tools": tool_names()})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length > MAX_BODY_BYTES:
            return self._send(413, {"error": "payload_too_large", "max_bytes": MAX_BODY_BYTES})
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            arguments = json.loads(raw.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._send(400, {"error": "invalid_json"})
        if not isinstance(arguments, dict):
            return self._send(400, {"error": "invalid_arguments", "message": "body must be a JSON object"})
        try:
            payload = call_tool(name, arguments)
        except ToolInputError as exc:
            return self._send(422, {"error": "invalid_arguments", "message": str(exc)})
        except Exception as exc:  # pragma: no cover - defensive
            return self._send(500, {"error": "internal_error", "message": str(exc)})
        return self._send(200, payload)


def make_server(host: str = "127.0.0.1", port: int = 8787) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), GatewayHandler)


def serve(host: str = "127.0.0.1", port: int = 8787) -> None:
    httpd = make_server(host, port)
    sys.stderr.write(f"[us-fire-tax-mcp http] listening on http://{host}:{port}\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
