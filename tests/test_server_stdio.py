"""Integration tests: spawn the real stdio MCP server and speak JSON-RPC 2.0."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class MCPClient:
    def __init__(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "us_fire_tax_mcp"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=str(ROOT), env=env, text=True, bufsize=1,
        )

    def send(self, obj) -> None:
        self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def send_raw(self, line: str) -> None:
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def read(self) -> dict:
        line = self.proc.stdout.readline()
        assert line, "server closed stdout"
        return json.loads(line)

    def close(self):
        if self.proc.stdin and not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        stderr = ""
        if not self.proc.stderr.closed:
            stderr = self.proc.stderr.read()
            self.proc.stderr.close()
        if not self.proc.stdout.closed:
            self.proc.stdout.close()
        return stderr


@pytest.fixture
def client():
    c = MCPClient()
    yield c
    err = c.close()
    assert err == "", f"server wrote to stderr: {err!r}"


def _init(c: MCPClient, proto: str = "2025-06-18") -> dict:
    c.send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": proto, "capabilities": {},
                       "clientInfo": {"name": "pytest", "version": "0.1"}}})
    resp = c.read()
    c.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    return resp


def test_initialize_and_tools_list(client):
    init = _init(client)
    assert init["id"] == 1
    res = init["result"]
    assert res["protocolVersion"] == "2025-06-18"
    assert res["serverInfo"]["name"] == "us-fire-tax-mcp"
    assert res["capabilities"] == {"tools": {"listChanged": False}}
    assert "deterministic" in res["instructions"].lower()

    client.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tl = client.read()
    names = [t["name"] for t in tl["result"]["tools"]]
    assert names == ["calc_roth_conversion_ladder", "calc_401k_paycheck_plan",
                     "calc_fire_bridge_sequence", "calc_roth_5year_basis",
                     "calc_dca_xirr_rebalance"]
    first = tl["result"]["tools"][0]
    assert first["inputSchema"]["type"] == "object"
    assert first["outputSchema"]["type"] == "object"
    assert first["annotations"]["readOnlyHint"] is True


def test_tools_call_returns_structured_and_text(client):
    _init(client)
    client.send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "calc_roth_conversion_ladder", "arguments": {}}})
    resp = client.read()
    assert resp["id"] == 3
    res = resp["result"]
    assert res["isError"] is False
    assert len(res["content"]) == 1 and res["content"][0]["type"] == "text"
    assert json.loads(res["content"][0]["text"]) == res["structuredContent"]
    payload = res["structuredContent"]
    assert payload["result"]["safe_conversion"] == 56560.0
    assert payload["meta"]["brand"] == "ClearLabel Labs"


def test_every_tool_callable_over_stdio(client):
    _init(client)
    for i, name in enumerate(["calc_roth_conversion_ladder", "calc_401k_paycheck_plan",
                              "calc_fire_bridge_sequence", "calc_roth_5year_basis",
                              "calc_dca_xirr_rebalance"], start=10):
        client.send({"jsonrpc": "2.0", "id": i, "method": "tools/call",
                     "params": {"name": name, "arguments": {}}})
        resp = client.read()
        assert resp["id"] == i
        assert resp["result"]["isError"] is False, resp
        assert resp["result"]["structuredContent"]["meta"]["tool"] == name


def test_unknown_tool_is_protocol_error(client):
    _init(client)
    client.send({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                 "params": {"name": "does_not_exist", "arguments": {}}})
    resp = client.read()
    assert resp["error"]["code"] == -32602
    assert "Unknown tool" in resp["error"]["message"]


def test_invalid_arguments_are_tool_error(client):
    _init(client)
    client.send({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                 "params": {"name": "calc_roth_conversion_ladder", "arguments": {"age": -1}}})
    resp = client.read()
    assert resp["id"] == 5
    res = resp["result"]
    assert res["isError"] is True
    assert "age" in res["content"][0]["text"]
    assert "structuredContent" not in res

    client.send({"jsonrpc": "2.0", "id": 6, "method": "tools/call",
                 "params": {"name": "calc_roth_5year_basis",
                            "arguments": {"ledger": [{"year": 1900}]}}})
    resp = client.read()
    assert resp["result"]["isError"] is True


def test_ping_parse_error_and_methods(client):
    _init(client)
    client.send({"jsonrpc": "2.0", "id": 7, "method": "ping"})
    assert client.read()["result"] == {}

    client.send_raw("{not json")
    err = client.read()
    assert err["error"]["code"] == -32700 and err["id"] is None

    client.send({"jsonrpc": "2.0", "id": 8, "method": "resources/list"})
    assert client.read()["error"]["code"] == -32601

    client.send({"jsonrpc": "2.0", "id": 9, "method": "nope/nope"})
    assert client.read()["error"]["code"] == -32601

    # a notification for an unknown method must not produce a response
    client.send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {}})
    client.send({"jsonrpc": "2.0", "id": 10, "method": "ping"})
    assert client.read()["id"] == 10


def test_protocol_version_negotiation(client):
    init = _init(client, proto="2024-11-05")
    assert init["result"]["protocolVersion"] == "2024-11-05"
    client.close()


def test_unknown_protocol_version_falls_back_to_latest():
    c = MCPClient()
    try:
        init = _init(c, proto="1999-01-01")
        assert init["result"]["protocolVersion"] == "2025-06-18"
    finally:
        err = c.close()
    assert err == ""


def test_batch_not_supported_but_answered():
    c = MCPClient()
    try:
        _init(c)
        c.send([{"jsonrpc": "2.0", "id": 20, "method": "ping"},
                {"jsonrpc": "2.0", "id": 21, "method": "ping"}])
        resp = c.read()
        assert isinstance(resp, list) and len(resp) == 2
    finally:
        c.close()


def test_cli_list_tools_schema_and_call():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    out = subprocess.run([sys.executable, "-m", "us_fire_tax_mcp", "--list-tools"],
                         capture_output=True, text=True, env=env, cwd=str(ROOT))
    assert out.returncode == 0
    rows = json.loads(out.stdout)
    assert len(rows) == 5

    sch = subprocess.run([sys.executable, "-m", "us_fire_tax_mcp", "--schema", "calc_dca_xirr_rebalance", "--output"],
                         capture_output=True, text=True, env=env, cwd=str(ROOT))
    assert sch.returncode == 0
    assert json.loads(sch.stdout)["properties"]["result"]["type"] == "object"

    call = subprocess.run([sys.executable, "-m", "us_fire_tax_mcp", "--call", "calc_401k_paycheck_plan", "{}"],
                          capture_output=True, text=True, env=env, cwd=str(ROOT))
    assert call.returncode == 0
    assert json.loads(call.stdout)["result"]["recommended_pct"] == 17.0

    bad = subprocess.run([sys.executable, "-m", "us_fire_tax_mcp", "--call", "calc_401k_paycheck_plan", "{}x"],
                         capture_output=True, text=True, env=env, cwd=str(ROOT))
    assert bad.returncode == 2
