"""Tests for the prototype HTTP gateway (future paid remote tier)."""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

from us_fire_tax_mcp import __version__
from us_fire_tax_mcp.http_gateway import GatewayHandler, make_server


@pytest.fixture
def server():
    GatewayHandler.api_key = None
    httpd = make_server("127.0.0.1", 0)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{port}"
    httpd.shutdown()
    httpd.server_close()
    GatewayHandler.api_key = None


def _req(url: str, method: str = "GET", body: dict | None = None, headers: dict | None = None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def test_health_and_tools(server):
    code, body = _req(server + "/health")
    assert code == 200 and body["status"] == "ok" and body["version"] == __version__
    code, body = _req(server + "/v1/tools")
    assert code == 200 and [t["name"] for t in body["tools"]][0] == "calc_roth_conversion_ladder"
    assert len(body["tools"]) == 5


def test_schema_endpoint(server):
    code, body = _req(server + "/v1/tools/calc_roth_5year_basis/schema")
    assert code == 200
    assert body["inputSchema"]["properties"]["withdrawal"]["type"] == "object"
    assert body["outputSchema"]["properties"]["meta"]["type"] == "object"
    code, _ = _req(server + "/v1/tools/nope/schema")
    assert code == 404


def test_tool_post(server):
    code, body = _req(server + "/v1/tools/calc_dca_xirr_rebalance", "POST", {})
    assert code == 200
    assert body["result"]["total_value"] == 58700.0
    assert body["meta"]["tool"] == "calc_dca_xirr_rebalance"


def test_tool_post_errors(server):
    code, body = _req(server + "/v1/tools/calc_roth_conversion_ladder", "POST", {"age": -3})
    assert code == 422 and body["error"] == "invalid_arguments"
    code, body = _req(server + "/v1/tools/nope", "POST", {})
    assert code == 404 and body["error"] == "unknown_tool"
    code, body = _req(server + "/elsewhere", "POST", {})
    assert code == 404
    # invalid JSON body
    req = urllib.request.Request(server + "/v1/tools/calc_dca_xirr_rebalance", data=b"{bad", method="POST")
    try:
        urllib.request.urlopen(req, timeout=5)
        assert False
    except urllib.error.HTTPError as e:
        assert e.code == 400


def test_api_key_gate(server):
    GatewayHandler.api_key = "test-secret"
    code, _ = _req(server + "/v1/tools")
    assert code == 401
    code, body = _req(server + "/v1/tools", headers={"X-API-Key": "test-secret"})
    assert code == 200 and len(body["tools"]) == 5
    # health stays open
    code, _ = _req(server + "/health")
    assert code == 200
