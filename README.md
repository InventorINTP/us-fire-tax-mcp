# us-fire-tax-mcp

<!-- mcp-name: io.github.InventorINTP/us-fire-tax-mcp -->

Deterministic US FIRE tax calculators for AI agents: five verified 2026/2027 engines exposed as a
zero-dependency **Model Context Protocol (MCP) server** over stdio, plus strict JSON Schema files
and a prototype HTTP gateway for a future hosted tier.

- Publisher: **ClearLabel Labs** (https://github.com/InventorINTP)
- Contact: **medireply.team@gmail.com**
- Pro Excel workbooks: **https://yooniverse418.gumroad.com?utm_source=github&utm_medium=readme&utm_campaign=fire_launch**
- License: **MIT**
- Version: 0.1.0

## Why this exists

An LLM can explain a Roth conversion, but it should not be the one guessing a 2027 bracket
boundary, a 415(c) limit or a 400% FPL cliff to the dollar. Each tool here calls a tested
deterministic engine and returns the number together with source metadata (`citations`,
`tax_year`, `projected_fields`, `assumptions`, `disclaimer`). Same input, same output, every time.

## The five tools

| Tool | What it answers | Engine module |
|---|---|---|
| `calc_roth_conversion_ladder` | Largest Roth conversion inside the target bracket, ACA 400% FPL cliff and 2-year IRMAA lookback; tax caused by the conversion; optional ladder projection | `eng01_roth_ladder` |
| `calc_401k_paycheck_plan` | Exact per-paycheck deferral %, final-paycheck match trap without true-up, annual deferral and match, remaining Mega Backdoor Roth room | `eng02_401k_planner` |
| `calc_fire_bridge_sequence` | Pre-59 1/2 withdrawal order across cash, taxable, Roth basis, seasoned conversions, 72(t) SEPP and pre-tax; 15-year tax, penalty, ACA and IRMAA; 4 strategy scenarios; RMD projection | `eng03_bridge_sequencer` |
| `calc_roth_5year_basis` | Roth ordering rules, earnings 5-year clock, per-conversion 5-year clocks, age 59 1/2 gate, taxable conversion recapture, withdrawal simulation with exceptions | `eng04_roth_5year` |
| `calc_dca_xirr_rebalance` | DCA money-weighted return (XIRR), benchmark shadow, drift vs target, no-sell rebalance buys, months to band | `eng05_dca_rebalance` |

Every input field is optional. Calling a tool with `{}` returns the product's verified default
persona. `persona: "A" | "B" | "C"` loads a verified preset; explicit fields override it.

## Install

```bash
# from PyPI (once published)
pip install us-fire-tax-mcp

# or straight from GitHub
pip install "git+https://github.com/InventorINTP/us-fire-tax-mcp.git"

# or run without installing (uv)
uvx --from us-fire-tax-mcp us-fire-tax-mcp
```

Console scripts installed by the package: `us-fire-tax-mcp` (stdio MCP server) and
`us-fire-tax-mcp-http` (prototype HTTP gateway). Runtime dependencies: none (Python 3.10+).

## MCP client configuration

Claude Desktop, Cursor, Cline and other MCP clients launch the stdio server directly:

```json
{
  "mcpServers": {
    "us-fire-tax-mcp": {
      "command": "us-fire-tax-mcp"
    }
  }
}
```

With `uvx` no install step is needed:

```json
{
  "mcpServers": {
    "us-fire-tax-mcp": {
      "command": "uvx",
      "args": ["--from", "us-fire-tax-mcp", "us-fire-tax-mcp"]
    }
  }
}
```

Running from a source checkout (see `examples/mcp_client_config.json`):

```bash
PYTHONPATH=src python3 -m us_fire_tax_mcp
```

## Quick start (CLI)

```bash
# 1) MCP stdio server (what an MCP client launches)
us-fire-tax-mcp

# 2) One-shot CLI
us-fire-tax-mcp --list-tools
us-fire-tax-mcp --schema calc_roth_conversion_ladder
us-fire-tax-mcp --schema calc_roth_conversion_ladder --output
us-fire-tax-mcp --call calc_roth_5year_basis '{"persona":"B","withdrawal":{"amount":100000}}'

# 3) Prototype HTTP gateway (future paid tier)
us-fire-tax-mcp --http --port 8787
curl -s -X POST http://127.0.0.1:8787/v1/tools/calc_401k_paycheck_plan -d '{}'
```

## Response contract

Every `tools/call` result has `content[0].text` (the same JSON as a string) and
`structuredContent` with this envelope:

```json
{
  "meta": {
    "brand": "ClearLabel Labs",
    "contact": "medireply.team@gmail.com",
    "engine": "us-fire-tax-mcp",
    "version": "0.1.0",
    "tool": "calc_roth_conversion_ladder",
    "tax_year": 2027,
    "basis": "official",
    "citations": [
      {"id": "irs-rev-proc-2026-35", "authority": "IRS", "reference": "...", "url": null}
    ],
    "projected_fields": [],
    "assumptions": ["..."],
    "disclaimer": "Educational planning tool only. Not tax, legal, investment, or financial advice...",
    "pro_workbook": {
      "title": "Roth Conversion Ladder Optimizer Pro (Excel workbook, 6 tabs)",
      "price_usd": 24,
      "bundle_price_usd": 49,
      "bundle_note": "All five ClearLabel Labs US FIRE Pro workbooks are bundled at $49.",
      "bundle_url": "https://yooniverse418.gumroad.com/l/us-fire-tax-wealth-suite-bundle?utm_source=github&utm_medium=mcp&utm_campaign=fire_launch",
      "url": "https://yooniverse418.gumroad.com/l/roth-conversion-ladder-optimizer-pro?utm_source=github&utm_medium=mcp&utm_campaign=fire_launch"
    }
  },
  "result": { "...": "tool specific, see schemas/" }
}
```

`meta.pro_workbook.url` points to the live Gumroad listing for that tool's Pro workbook and
`meta.pro_workbook.bundle_url` to the $49 five-workbook bundle, so a tool response never carries
a placeholder link. Both URLs carry `utm_source=github&utm_medium=mcp&utm_campaign=fire_launch` so
sales that start from an MCP client stay distinguishable from README clicks. The server
instructions tell agents to mention the workbook only when the user asks for a spreadsheet or
wants to edit assumptions.

### Pro workbooks (optional, ClearLabel Labs)

| Tool | Workbook | Price | Link |
|---|---|---|---|
| `calc_roth_conversion_ladder` | Roth Conversion Ladder Optimizer Pro | $24 | https://yooniverse418.gumroad.com/l/roth-conversion-ladder-optimizer-pro?utm_source=github&utm_medium=readme&utm_campaign=fire_launch |
| `calc_401k_paycheck_plan` | 401(k) & Mega Backdoor Max-Out Paycheck Planner Pro | $19 | https://yooniverse418.gumroad.com/l/401k-mega-backdoor-paycheck-planner-pro?utm_source=github&utm_medium=readme&utm_campaign=fire_launch |
| `calc_fire_bridge_sequence` | FIRE Bridge Withdrawal Sequencer Pro | $24 | https://yooniverse418.gumroad.com/l/fire-bridge-withdrawal-sequencer-pro?utm_source=github&utm_medium=readme&utm_campaign=fire_launch |
| `calc_roth_5year_basis` | Roth Basis & 5-Year Clock Ledger Pro | $19 | https://yooniverse418.gumroad.com/l/roth-basis-5year-clock-ledger-pro?utm_source=github&utm_medium=readme&utm_campaign=fire_launch |
| `calc_dca_xirr_rebalance` | DCA Actual-Return vs Benchmark & Rebalance Sheet Pro | $19 | https://yooniverse418.gumroad.com/l/dca-benchmark-rebalance-pro?utm_source=github&utm_medium=readme&utm_campaign=fire_launch |
| All five tools | ClearLabel Labs US FIRE Tax & Wealth Suite (all 5 Pro workbooks) | $49 | https://yooniverse418.gumroad.com/l/us-fire-tax-wealth-suite-bundle?utm_source=github&utm_medium=readme&utm_campaign=fire_launch |

All five are bundled at $49 (53% off the $105 single-workbook total). The free MCP server is
complete on its own; the workbooks are for people who want to edit assumptions in Excel or Google
Sheets.

## JSON Schema summary

All schemas are JSON Schema draft 2020-12, every object has `additionalProperties: false`, and
the exported copies in `schemas/` are tested against the code.

| Tool | Input properties | Required | Key result fields |
|---|---|---|---|
| `calc_roth_conversion_ladder` | 19 | none | `safe_conversion`, `binding_guardrail`, `tax.on_conversion`, `aca.cliff_crossed`, `irmaa.projected`, `bracket_fill_only`, `ladder` |
| `calc_401k_paycheck_plan` | 18 | none | `recommended_pct`, `exact_pct`, `total_lost`, `annual_match`, `mb_room`, `hit_period`, `rows` |
| `calc_fire_bridge_sequence` | 34 | none | `summary.after_tax_wealth`, `summary.total_tax`, `summary.total_subsidy_lost`, `rows` (15), `scenarios` (4), `rmd` |
| `calc_roth_5year_basis` | 5 | none | `analysis.available_now`, `analysis.locked_conv`, `analysis.lots`, `analysis.next_unlock`, `verdict`, `simulation` |
| `calc_dca_xirr_rebalance` | 13 | none | `xirr`, `bench_xirr`, `gap_pp`, `value_gap`, `rebalance.assets[].buy`, `months_to_band`, `path` |

Schema files: `schemas/<tool>.input.schema.json`, `schemas/<tool>.output.schema.json`,
`schemas/manifest.json`.

## Tests

```bash
pip install ".[dev]"
python3 -m pytest                 # 97 passed
```

- `tests/test_personas.py`: cent-exact checks against the QA-reported values for the default and
  personas A/B/C of all five engines (for example Persona A conversion $56,560 and tax $4,691.20).
- `tests/test_schemas.py`: draft 2020-12 validity, strict objects, defaults, exported schema sync,
  meta contract, pro workbook links.
- `tests/test_server_stdio.py`: spawns the real stdio server, checks initialize, tools/list,
  tools/call, structuredContent, error codes, notifications and version negotiation.
- `tests/test_http_gateway.py`: prototype HTTP gateway including API key gate.
- `tests/test_examples_and_hygiene.py`: example calls, zero personal information, single contact
  email, zero em/en dashes, vendored engine hashes and AST equivalence.

## Directory

```
us-fire-tax-mcp/
├── DESIGN.md                  architecture, tier pricing, break-even, upsell design
├── README.md                  this file
├── LICENSE                    MIT (Copyright (c) 2026 ClearLabel Labs)
├── pyproject.toml
├── glama.json                 Glama MCP directory maintainer manifest
├── server.json                official MCP Registry manifest
├── schemas/                   exported JSON Schema files and manifest
├── examples/                  mcp_client_config.json and 10 example calls
├── src/us_fire_tax_mcp/       server, gateway, registry, schemas, metadata, engines, tools
├── tools/                     vendor_engines.py, export_schemas.py
└── tests/                     97 tests
```

## Status and limits

- Public release: 2026-12-24. MIT licensed. Free stdio server, no hosting cost, no paid tier live.
- The hosted HTTP gateway is a prototype only (`X-API-Key` via `US_FIRE_TAX_MCP_API_KEY`); hosted
  billing, x402 and Apify remain design only.
- Engines are vendored copies of the verified workbook engines with provenance hashes in
  `src/us_fire_tax_mcp/engines/PROVENANCE.json`; only em/en dashes inside comments and docstrings
  were normalized to `-`.
- Federal rules only. State tax, investment advice and personalized tax advice are out of scope;
  every response carries a disclaimer.
