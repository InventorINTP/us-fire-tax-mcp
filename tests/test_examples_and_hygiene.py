"""Example call regression tests plus copy hygiene and provenance checks."""
from __future__ import annotations

import ast
import base64
import hashlib
import json
import pathlib
import re

import pytest

from us_fire_tax_mcp import BRAND, CONTACT, TOOL_NAMES
from us_fire_tax_mcp.engines import eng01_roth_ladder, eng02_401k_planner, eng03_bridge_sequencer
from us_fire_tax_mcp.engines import eng04_roth_5year, eng05_dca_rebalance
from us_fire_tax_mcp.registry import call_tool
from us_fire_tax_mcp.schemas import OUTPUT_SCHEMAS
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT.parent

EXCLUDED_DIRS = {"__pycache__", ".pytest_cache", ".git", ".venv", "dist", "build", ".egg-info"}


def _all_text_files(include_self: bool = True):
    me = pathlib.Path(__file__).resolve()
    for p in ROOT.rglob("*"):
        if p.is_file() and not any(part in EXCLUDED_DIRS or part.endswith(".egg-info") for part in p.parts):
            if p.suffix.lower() in {".md", ".py", ".toml", ".json", ".txt", ".jsonl", ".cfg", ".yaml", ".yml"}:
                if not include_self and p.resolve() == me:
                    continue
                yield p


# ---------------------------------------------------------------- examples
def test_example_calls_files():
    files = sorted((ROOT / "examples" / "calls").glob("*.json"))
    assert len(files) >= 10
    seen = set()
    for f in files:
        spec = json.loads(f.read_text(encoding="utf-8"))
        assert set(spec) == {"tool", "arguments", "note"}
        assert spec["tool"] in TOOL_NAMES
        seen.add(spec["tool"])
        payload = call_tool(spec["tool"], spec["arguments"])
        Draft202012Validator(OUTPUT_SCHEMAS[spec["tool"]]).validate(payload)
    assert seen == set(TOOL_NAMES)


def test_example_client_config():
    cfg = json.loads((ROOT / "examples" / "mcp_client_config.json").read_text(encoding="utf-8"))
    assert "us-fire-tax-mcp" in cfg["mcpServers"]
    src = cfg["mcpServers"]["us-fire-tax-mcp-from-source"]
    assert src["args"] == ["-m", "us_fire_tax_mcp"]
    assert "work/us-fire-tax-mcp/src" in src["env"]["PYTHONPATH"]


# ---------------------------------------------------------------- dash and copy hygiene
def test_zero_em_and_en_dashes():
    bad = []
    for p in _all_text_files():
        text = p.read_text(encoding="utf-8", errors="replace")
        if "\u2014" in text or "\u2013" in text:
            bad.append(str(p.relative_to(ROOT)))
    assert bad == [], f"em/en dash found in: {bad}"


def test_contact_email_only_brand_address():
    emails = set()
    pat = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    for p in _all_text_files():
        emails.update(pat.findall(p.read_text(encoding="utf-8", errors="replace")))
    assert emails == {CONTACT}, f"unexpected email addresses: {emails}"


# Blocked substrings are stored base64-encoded so the test file itself never contains them.
_BLOCKED_B64 = [
    "7J207KeA7Jyk", "7KeA7Jyk", "7J207KeA7Jik", "bXl5b29u", "aml5dW5p", "aml5dW4=",
    "NzI1Nw==", "64uk7IKw", "64Ko7JaR7KO8", "7Iqk64W47Jqw7J2Y7JuQ", "eXVuaTI0MDIyNg==",
    "aW5uZXJwZWFjZQ==", "67Cp67CU64ul", "64yV64yV", "S0FJU1Q=", "7Lm07J207Iqk7Yq4",
    "MDEwLTcyNTc=",
]


def _blocked_patterns() -> list[str]:
    return [base64.b64decode(b).decode("utf-8") for b in _BLOCKED_B64]


def test_zero_personal_information():
    hits = []
    for p in _all_text_files(include_self=True):
        rel = str(p.relative_to(ROOT))
        text = p.read_text(encoding="utf-8", errors="replace").lower()
        for pat in _blocked_patterns():
            if pat.lower() in text:
                hits.append((rel, pat))
    assert hits == [], f"blocked pattern found in {[(h[0], h[1][:2] + '...') for h in hits[:20]]}"


def test_brand_contact_and_versions_present():
    init_src = (ROOT / "src" / "us_fire_tax_mcp" / "__init__.py").read_text(encoding="utf-8")
    meta_src = (ROOT / "src" / "us_fire_tax_mcp" / "metadata.py").read_text(encoding="utf-8")
    assert BRAND in init_src and CONTACT in init_src
    assert "from . import BRAND, CONTACT" in meta_src
    for name in TOOL_NAMES:
        assert (ROOT / "schemas" / f"{name}.input.schema.json").exists()
        assert (ROOT / "schemas" / f"{name}.output.schema.json").exists()


def test_no_placeholder_tokens_in_code():
    for p in (ROOT / "src").rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert "TODO" not in text and "FIXME" not in text
        assert "YOUR_API_KEY" not in text


# ---------------------------------------------------------------- vendored engines
def test_engine_provenance_hashes(root):
    prov = json.loads((root / "src" / "us_fire_tax_mcp" / "engines" / "PROVENANCE.json").read_text(encoding="utf-8"))
    assert len(prov["engines"]) == 5
    for item in prov["engines"]:
        vendored = root / "src" / "us_fire_tax_mcp" / "engines" / item["module"]
        digest = hashlib.sha256(vendored.read_bytes()).hexdigest()
        assert digest == item["vendored_sha256"]
        # if the source work folder is present, verify it was not edited upstream
        src = WORK / item["source_path"].replace("work/", "", 1)
        if src.exists():
            assert hashlib.sha256(src.read_bytes()).hexdigest() == item["source_sha256"]
    assert (root / "src" / "us_fire_tax_mcp" / "engines" / "qa" / "ref_tables.json").exists()


def _strip_docstrings(node):
    for n in ast.walk(node):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) \
                    and isinstance(n.body[0].value.value, str):
                n.body = n.body[1:] or [ast.Pass()]
    return node


def test_vendored_engines_ast_identical_ignoring_docstrings(root):
    """The vendored copies must be AST-identical to the source engines (dashes in docstrings only)."""
    prov = json.loads((root / "src" / "us_fire_tax_mcp" / "engines" / "PROVENANCE.json").read_text(encoding="utf-8"))
    checked = 0
    for item in prov["engines"]:
        src = WORK / item["source_path"].replace("work/", "", 1)
        if not src.exists():
            continue
        vend = root / "src" / "us_fire_tax_mcp" / "engines" / item["module"]
        a = _strip_docstrings(ast.parse(src.read_text(encoding="utf-8")))
        b = _strip_docstrings(ast.parse(vend.read_text(encoding="utf-8")))
        assert ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False), item["module"]
        checked += 1
    assert checked in (0, 5)


def test_engine_modules_importable():
    for m in (eng01_roth_ladder, eng02_401k_planner, eng03_bridge_sequencer, eng04_roth_5year, eng05_dca_rebalance):
        assert m is not None
    assert hasattr(eng03_bridge_sequencer, "run_sequence")
    assert len(eng03_bridge_sequencer.PERSONAS) == 3
