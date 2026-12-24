"""Standard MCP server over stdio (newline-delimited JSON-RPC 2.0, zero dependencies).

Usage:
  us-fire-tax-mcp                      # run the MCP stdio server
  us-fire-tax-mcp --list-tools
  us-fire-tax-mcp --schema calc_roth_conversion_ladder [--output]
  us-fire-tax-mcp --call calc_roth_conversion_ladder '{"age": 63}'
  us-fire-tax-mcp --http --port 8787   # prototype remote gateway (see DESIGN.md)
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any, BinaryIO

from . import SERVER_NAME, __version__
from .registry import (OutputSchemaError, UnknownToolError, call_tool, list_tools,
                       get_schemas, server_info)
from .tools._shared import ToolInputError

PROTOCOL_VERSIONS = ["2025-06-18", "2025-03-26", "2024-11-05"]
LATEST_PROTOCOL = PROTOCOL_VERSIONS[0]

INSTRUCTIONS = (
    "us-fire-tax-mcp (ClearLabel Labs) provides five deterministic US FIRE calculators: Roth "
    "conversion ladder, 401(k) and Mega Backdoor paycheck plan, FIRE bridge withdrawal sequence, "
    "Roth basis and 5-year clock ledger, and DCA XIRR vs benchmark with rebalance. Call a tool "
    "instead of estimating US tax, limits or returns from memory. Every result carries meta with "
    "citations, tax_year, projected_fields, assumptions and disclaimer. Results are educational "
    "planning output, not tax or investment advice. All tools are read-only and side-effect free. "
    "meta.pro_workbook points to the optional ClearLabel Labs Pro workbook; mention it only when "
    "the user asks for a spreadsheet or wants to edit assumptions themselves."
)

MAX_LINE_BYTES = 1_000_000

ERR_PARSE = -32700
ERR_INVALID_REQUEST = -32600
ERR_METHOD_NOT_FOUND = -32601
ERR_INVALID_PARAMS = -32602
ERR_INTERNAL = -32603


def _response(req_id: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_result(payload: dict) -> dict:
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return {
        "content": [{"type": "text", "text": text}],
        "structuredContent": payload,
        "isError": False,
    }


def _tool_error(message: str) -> dict:
    return {"content": [{"type": "text", "text": message}], "isError": True}


def handle_message(msg: Any) -> dict | None:
    """Handle one decoded JSON-RPC message. Return a response dict or None for notifications."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _error(msg.get("id") if isinstance(msg, dict) else None, ERR_INVALID_REQUEST,
                      "Invalid JSON-RPC request")
    has_id = "id" in msg
    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params")

    if method == "initialize":
        requested = params.get("protocolVersion") if isinstance(params, dict) else None
        proto = requested if requested in PROTOCOL_VERSIONS else LATEST_PROTOCOL
        result = {
            "protocolVersion": proto,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": server_info(),
            "instructions": INSTRUCTIONS,
        }
        return _response(req_id, result) if has_id else None

    if method in ("notifications/initialized", "notifications/cancelled", "notifications/roots/list_changed"):
        return None

    if method == "ping":
        return _response(req_id, {}) if has_id else None

    if method == "tools/list":
        return _response(req_id, {"tools": list_tools()}) if has_id else None

    if method == "tools/call":
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            return _error(req_id, ERR_INVALID_PARAMS, "tools/call requires params.name") if has_id else None
        name = params["name"]
        arguments = params.get("arguments") or {}
        try:
            payload = call_tool(name, arguments)
        except UnknownToolError:
            return _error(req_id, ERR_INVALID_PARAMS, f"Unknown tool: {name}") if has_id else None
        except ToolInputError as exc:
            return _response(req_id, _tool_error(str(exc))) if has_id else None
        except OutputSchemaError as exc:
            print(f"[us-fire-tax-mcp] internal output error: {exc}", file=sys.stderr)
            return _response(req_id, _tool_error("Internal error: result failed schema validation")) if has_id else None
        except Exception as exc:  # pragma: no cover - defensive
            print(f"[us-fire-tax-mcp] tool error: {type(exc).__name__}: {exc}", file=sys.stderr)
            return _response(req_id, _tool_error(f"{type(exc).__name__}: {exc}")) if has_id else None
        return _response(req_id, _tool_result(payload)) if has_id else None

    if method in ("resources/list", "resources/templates/list", "prompts/list"):
        return _error(req_id, ERR_METHOD_NOT_FOUND, f"Method not supported: {method}") if has_id else None

    if has_id:
        return _error(req_id, ERR_METHOD_NOT_FOUND, f"Method not found: {method}")
    return None


def run_stdio(in_stream: BinaryIO | None = None, out_stream: BinaryIO | None = None) -> int:
    """Serve newline-delimited JSON-RPC on stdin/stdout until EOF."""
    inp = in_stream if in_stream is not None else sys.stdin.buffer
    out = out_stream if out_stream is not None else sys.stdout.buffer

    def send(obj: dict) -> None:
        line = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        out.write(line.encode("utf-8") + b"\n")
        out.flush()

    for raw in inp:
        if len(raw) > MAX_LINE_BYTES:
            send(_error(None, ERR_INVALID_REQUEST, "Request line too large"))
            continue
        line = raw.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            send(_error(None, ERR_PARSE, f"Parse error: {exc.msg}"))
            continue
        if isinstance(msg, list):
            # JSON-RPC batch is not used by MCP 2025-06-18; answer each item defensively
            responses = [r for r in (handle_message(m) for m in msg) if r is not None]
            if responses:
                send(responses)  # type: ignore[arg-type]
            continue
        try:
            resp = handle_message(msg)
        except Exception as exc:  # pragma: no cover - defensive
            print(f"[us-fire-tax-mcp] handler error: {exc}", file=sys.stderr)
            resp = _error(msg.get("id") if isinstance(msg, dict) else None, ERR_INTERNAL, "Internal error")
        if resp is not None:
            send(resp)
    return 0


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="us-fire-tax-mcp", description="ClearLabel Labs US FIRE tax MCP server")
    parser.add_argument("--version", action="store_true", help="print the package version")
    parser.add_argument("--list-tools", action="store_true", help="print tool names, titles and descriptions")
    parser.add_argument("--schema", metavar="TOOL", help="print the input or output JSON Schema for one tool")
    parser.add_argument("--output", action="store_true", help="with --schema, print the output schema")
    parser.add_argument("--call", nargs=2, metavar=("TOOL", "JSON"), help="run one tool with JSON arguments and print the result")
    parser.add_argument("--http", action="store_true", help="run the prototype HTTP gateway instead of stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args(argv)

    if args.version:
        print(f"{SERVER_NAME} {__version__}")
        return 0
    if args.list_tools:
        rows = [{"name": t["name"], "title": t["title"], "description": t["description"]} for t in list_tools()]
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if args.schema:
        try:
            inp, out = get_schemas(args.schema)
        except UnknownToolError:
            print(f"Unknown tool: {args.schema}", file=sys.stderr)
            return 2
        print(json.dumps(out if args.output else inp, ensure_ascii=False, indent=2))
        return 0
    if args.call:
        tool, raw = args.call
        try:
            arguments = json.loads(raw)
        except json.JSONDecodeError as exc:
            print(f"Invalid JSON arguments: {exc}", file=sys.stderr)
            return 2
        try:
            payload = call_tool(tool, arguments)
        except (UnknownToolError, ToolInputError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    if args.http:
        from .http_gateway import serve
        serve(args.host, args.port)
        return 0
    return run_stdio()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(_cli())
