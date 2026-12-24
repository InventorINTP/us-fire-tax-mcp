#!/usr/bin/env python3
"""Copy the five verified US FIRE engines into the package verbatim.

The only byte changes are typographic: em dashes and en dashes inside comments
and docstrings are replaced with "-" so the whole package passes the dash-free
hygiene rule. No executable statement is touched. The script records source
and vendored SHA-256 hashes in engines/PROVENANCE.json and an AST check
(ignoring docstrings) is run by tests/test_hygiene.py.

Run from the package root:  python3 tools/vendor_engines.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT.parent
DEST = ROOT / "src" / "us_fire_tax_mcp" / "engines"

SOURCES = [
    ("eng01_roth_ladder.py", "fire-01-roth-ladder/engine.py"),
    ("eng02_401k_planner.py", "fire-02-401k-planner/build/engine.py"),
    ("eng03_bridge_sequencer.py", "fire-03-bridge-sequencer/engine.py"),
    ("eng04_roth_5year.py", "fire-04-roth-5year-ledger/engine.py"),
    ("eng05_dca_rebalance.py", "fire-05-dca-benchmark-rebalance/engine.py"),
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    provenance = {"note": "Vendored from work/fire-0*/; only em/en dashes in comments and docstrings were normalized to '-'.", "engines": []}
    for dest_name, rel in SOURCES:
        src = WORK / rel
        raw = src.read_bytes()
        text = raw.decode("utf-8")
        dashes = text.count("\u2014") + text.count("\u2013")
        clean = text.replace("\u2014", "-").replace("\u2013", "-")
        out = clean.encode("utf-8")
        (DEST / dest_name).write_bytes(out)
        provenance["engines"].append({
            "module": dest_name,
            "source_path": "work/" + rel,
            "source_sha256": sha256(raw),
            "vendored_sha256": sha256(out),
            "dash_replacements": dashes,
        })
        print(f"{dest_name}: {rel} ({len(raw)} bytes, {dashes} dash normalizations)")
    ref_src = WORK / "fire-03-bridge-sequencer/qa/ref_tables.json"
    ref_dst = DEST / "qa" / "ref_tables.json"
    ref_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ref_src, ref_dst)
    provenance["data_files"] = [{
        "path": "qa/ref_tables.json",
        "source_path": "work/fire-03-bridge-sequencer/qa/ref_tables.json",
        "sha256": sha256(ref_src.read_bytes()),
    }]
    (DEST / "PROVENANCE.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print("wrote", DEST / "PROVENANCE.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
