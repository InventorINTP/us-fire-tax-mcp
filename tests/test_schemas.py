"""JSON Schema integrity, strictness and sync checks."""
from __future__ import annotations

import json

import pytest
from jsonschema import Draft202012Validator

from us_fire_tax_mcp import TOOL_NAMES, __version__
from us_fire_tax_mcp.registry import call_tool, list_tools
from us_fire_tax_mcp.schemas import INPUT_SCHEMAS, OUTPUT_SCHEMAS
from us_fire_tax_mcp.tools._shared import ToolInputError
from us_fire_tax_mcp.validation import validate


def _walk_schemas(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk_schemas(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_schemas(v)


def test_five_tools_registered():
    assert TOOL_NAMES == [
        "calc_roth_conversion_ladder",
        "calc_401k_paycheck_plan",
        "calc_fire_bridge_sequence",
        "calc_roth_5year_basis",
        "calc_dca_xirr_rebalance",
    ]
    assert [t["name"] for t in list_tools()] == TOOL_NAMES


@pytest.mark.parametrize("name", TOOL_NAMES)
def test_schemas_are_valid_draft_2020_12(name):
    Draft202012Validator.check_schema(INPUT_SCHEMAS[name])
    Draft202012Validator.check_schema(OUTPUT_SCHEMAS[name])


@pytest.mark.parametrize("name", TOOL_NAMES)
def test_objects_are_strict(name):
    for schema in (INPUT_SCHEMAS[name], OUTPUT_SCHEMAS[name]):
        for node in _walk_schemas(schema):
            if node.get("type") == "object":
                assert node.get("additionalProperties") is False


@pytest.mark.parametrize("name", TOOL_NAMES)
def test_all_inputs_optional_with_defaults(name):
    # Every tool is callable with an empty object and documents defaults.
    schema = INPUT_SCHEMAS[name]
    assert "required" not in schema
    for prop, spec in schema["properties"].items():
        if prop in ("persona", "ledger", "assets", "withdrawal", "profile", "custom", "sepp_annual"):
            continue
        assert "default" in spec, f"{name}.{prop} has no default"


@pytest.mark.parametrize("name", TOOL_NAMES)
def test_input_schema_rejects_bad_values(name):
    cases = [
        {"__unknown_field__": 1},
        {"year": 2025},
        {"age": -1},
        {"age": "fifty"},
        {"persona": "Z"},
    ]
    for args in cases:
        errs = validate(args, INPUT_SCHEMAS[name])
        if name == "calc_dca_xirr_rebalance" and args in ({"age": -1}, {"age": "fifty"}, {"persona": "Z"}):
            continue
        assert errs, f"{name} accepted invalid {args}"


def test_tool_specific_schema_rules():
    assert validate({"pay_freq": 13}, INPUT_SCHEMAS["calc_401k_paycheck_plan"])
    assert validate({"filing": "mfs"}, INPUT_SCHEMAS["calc_roth_conversion_ladder"])
    assert validate({"target": 30}, INPUT_SCHEMAS["calc_roth_conversion_ladder"])
    assert validate({"aca_on": 1}, INPUT_SCHEMAS["calc_roth_conversion_ladder"])  # must be boolean
    assert validate({"valuation_date": "12/31/2026"}, INPUT_SCHEMAS["calc_dca_xirr_rebalance"])
    assert validate({"assets": [{"ticker": "A", "value": 1, "target": 0.5}] * 5},
                    INPUT_SCHEMAS["calc_dca_xirr_rebalance"])
    assert validate({"ledger": [{"year": 1990}]}, INPUT_SCHEMAS["calc_roth_5year_basis"])
    assert validate({"sepp_on": 2}, INPUT_SCHEMAS["calc_fire_bridge_sequence"])


def test_call_tool_rejects_unknown_property_and_enum(call):
    with pytest.raises(ToolInputError) as e1:
        call("calc_roth_conversion_ladder", {"filing": "mfs"})
    assert "filing" in str(e1.value)
    with pytest.raises(ToolInputError) as e2:
        call("calc_fire_bridge_sequence", {"scenario": "bogus"})
    assert "scenario" in str(e2.value)
    with pytest.raises(ToolInputError) as e3:
        call("calc_401k_paycheck_plan", {"pay_freq": 7})
    assert "pay_freq" in str(e3.value)


def test_call_tool_rejects_non_object():
    with pytest.raises(ToolInputError):
        call_tool("calc_roth_conversion_ladder", [1, 2])  # type: ignore[arg-type]


def test_semantic_errors_surface_as_tool_input_error(call):
    with pytest.raises(ToolInputError):
        call("calc_roth_5year_basis", {"ledger": [{"year": 1990}]})
    with pytest.raises(ToolInputError):
        call("calc_roth_5year_basis", {"withdrawal": {"amount": 1000, "exception": "Nope"}})
    with pytest.raises(ToolInputError):
        call("calc_dca_xirr_rebalance", {"start_month": "2010-01"})
    with pytest.raises(ToolInputError):
        call("calc_fire_bridge_sequence", {"scenario": "bogus"})


@pytest.mark.parametrize("name", TOOL_NAMES)
def test_default_output_validates_with_jsonschema(name, call):
    payload = call(name, {})
    Draft202012Validator(OUTPUT_SCHEMAS[name]).validate(payload)


@pytest.mark.parametrize("name", TOOL_NAMES)
def test_meta_block_contract(name, call):
    payload = call(name, {})
    m = payload["meta"]
    assert m["brand"] == "ClearLabel Labs"
    assert m["contact"] == "medireply.team@gmail.com"
    assert m["engine"] == "us-fire-tax-mcp"
    assert m["version"] == __version__
    assert m["tool"] == name
    assert m["basis"] in ("official", "official_plus_projected")
    assert isinstance(m["tax_year"], int)
    assert len(m["citations"]) >= 3
    assert isinstance(m["projected_fields"], list)
    assert isinstance(m["assumptions"], list) and len(m["assumptions"]) >= 3
    assert "not tax" in m["disclaimer"].lower()
    pro = m["pro_workbook"]
    assert pro["price_usd"] in (19, 24)
    assert pro["bundle_price_usd"] == 49
    utm = "utm_source=github&utm_medium=mcp&utm_campaign=fire_launch"
    expected_url = {
        "calc_roth_conversion_ladder": "https://yooniverse418.gumroad.com/l/roth-conversion-ladder-optimizer-pro?" + utm,
        "calc_401k_paycheck_plan": "https://yooniverse418.gumroad.com/l/401k-mega-backdoor-paycheck-planner-pro?" + utm,
        "calc_fire_bridge_sequence": "https://yooniverse418.gumroad.com/l/fire-bridge-withdrawal-sequencer-pro?" + utm,
        "calc_roth_5year_basis": "https://yooniverse418.gumroad.com/l/roth-basis-5year-clock-ledger-pro?" + utm,
        "calc_dca_xirr_rebalance": "https://yooniverse418.gumroad.com/l/dca-benchmark-rebalance-pro?" + utm,
    }
    assert pro["url"] == expected_url[name]
    assert pro["bundle_url"] == "https://yooniverse418.gumroad.com/l/us-fire-tax-wealth-suite-bundle?" + utm
    for c in m["citations"]:
        assert set(c) == {"id", "authority", "reference", "url"}


def test_projected_metadata_consistency(call):
    # Tool 1 persona B has a projected IRMAA threshold for premium year 2029.
    p = call("calc_roth_conversion_ladder", {"persona": "B"})
    assert p["meta"]["basis"] == "official_plus_projected"
    assert p["meta"]["projected_fields"]
    # Tool 1 persona C has no active projected field.
    p = call("calc_roth_conversion_ladder", {"persona": "C"})
    assert p["meta"]["basis"] == "official"
    assert p["meta"]["projected_fields"] == []
    # Tool 2 is fully official; tool 4 and 5 as well.
    assert call("calc_401k_paycheck_plan", {})["meta"]["basis"] == "official"
    assert call("calc_401k_paycheck_plan", {})["meta"]["projected_fields"] == []
    assert call("calc_roth_5year_basis", {})["meta"]["projected_fields"] == []
    assert call("calc_dca_xirr_rebalance", {})["meta"]["projected_fields"] == []
    # Tool 3 always has projected later years.
    assert call("calc_fire_bridge_sequence", {})["meta"]["basis"] == "official_plus_projected"


def test_exported_schema_files_in_sync(root):
    manifest = json.loads((root / "schemas" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == __version__
    assert [t["name"] for t in manifest["tools"]] == TOOL_NAMES
    for name in TOOL_NAMES:
        inp = json.loads((root / "schemas" / f"{name}.input.schema.json").read_text(encoding="utf-8"))
        out = json.loads((root / "schemas" / f"{name}.output.schema.json").read_text(encoding="utf-8"))
        assert inp == INPUT_SCHEMAS[name], f"{name} input schema file is stale; run tools/export_schemas.py"
        assert out == OUTPUT_SCHEMAS[name], f"{name} output schema file is stale; run tools/export_schemas.py"


def test_tools_list_entries_have_annotations():
    for t in list_tools():
        assert t["inputSchema"] and t["outputSchema"]
        assert len(t["description"]) > 120
        ann = t["annotations"]
        assert ann["readOnlyHint"] is True and ann["destructiveHint"] is False
        assert ann["idempotentHint"] is True and ann["openWorldHint"] is False
