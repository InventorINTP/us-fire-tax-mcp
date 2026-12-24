"""Tool registry: schema-validated dispatch shared by the stdio MCP server and the HTTP gateway."""
from __future__ import annotations

from . import __version__
from .schemas import INPUT_SCHEMAS, OUTPUT_SCHEMAS
from .tools import MODULES
from .tools._shared import ToolInputError
from .validation import validate


class UnknownToolError(KeyError):
    pass


class OutputSchemaError(RuntimeError):
    pass


_MODULES = {m.TOOL_NAME: m for m in MODULES}


def tool_names() -> list[str]:
    return [m.TOOL_NAME for m in MODULES]


def get_schemas(name: str) -> tuple[dict, dict]:
    if name not in _MODULES:
        raise UnknownToolError(name)
    return INPUT_SCHEMAS[name], OUTPUT_SCHEMAS[name]


def list_tools() -> list[dict]:
    out = []
    for m in MODULES:
        out.append({
            "name": m.TOOL_NAME,
            "title": m.TITLE,
            "description": m.DESCRIPTION,
            "inputSchema": INPUT_SCHEMAS[m.TOOL_NAME],
            "outputSchema": OUTPUT_SCHEMAS[m.TOOL_NAME],
            "annotations": {
                "title": m.TITLE,
                "readOnlyHint": True,
                "destructiveHint": False,
                "idempotentHint": True,
                "openWorldHint": False,
            },
        })
    return out


def call_tool(name: str, arguments: dict | None) -> dict:
    if name not in _MODULES:
        raise UnknownToolError(name)
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise ToolInputError("arguments must be a JSON object")
    errs = validate(arguments, INPUT_SCHEMAS[name])
    if errs:
        raise ToolInputError("invalid arguments: " + "; ".join(errs[:12]))
    module = _MODULES[name]
    try:
        payload = module.run(arguments)
    except ToolInputError:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        raise ToolInputError(f"{type(exc).__name__}: {exc}") from exc
    out_errs = validate(payload, OUTPUT_SCHEMAS[name])
    if out_errs:
        raise OutputSchemaError("output schema violation: " + "; ".join(out_errs[:8]))
    return payload


def server_info() -> dict:
    return {"name": "us-fire-tax-mcp", "title": "US FIRE Tax Calculators (ClearLabel Labs)", "version": __version__}
