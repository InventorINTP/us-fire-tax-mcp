#!/usr/bin/env python3
"""Export the five input and output JSON Schemas plus a manifest to schemas/.

Run from the package root:  python3 tools/export_schemas.py
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from us_fire_tax_mcp import __version__  # noqa: E402
from us_fire_tax_mcp.registry import list_tools  # noqa: E402
from us_fire_tax_mcp.schemas import INPUT_SCHEMAS, OUTPUT_SCHEMAS  # noqa: E402


def main() -> int:
    out_dir = ROOT / "schemas"
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"engine": "us-fire-tax-mcp", "version": __version__, "tools": []}
    for t in list_tools():
        name = t["name"]
        (out_dir / f"{name}.input.schema.json").write_text(
            json.dumps(INPUT_SCHEMAS[name], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (out_dir / f"{name}.output.schema.json").write_text(
            json.dumps(OUTPUT_SCHEMAS[name], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        manifest["tools"].append({
            "name": name,
            "title": t["title"],
            "input_schema": f"schemas/{name}.input.schema.json",
            "output_schema": f"schemas/{name}.output.schema.json",
            "input_properties": len(INPUT_SCHEMAS[name]["properties"]),
            "required_inputs": INPUT_SCHEMAS[name].get("required", []),
        })
        print(f"exported {name}: {len(INPUT_SCHEMAS[name]['properties'])} input properties")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out_dir / "manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
