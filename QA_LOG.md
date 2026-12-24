# QA_LOG.md - us-fire-tax-mcp v0.1.0

Date: 2026-12-24 (KST) · Brand: ClearLabel Labs · Contact: medireply.team@gmail.com

## 1. Test run

```
cd work/us-fire-tax-mcp
python3 -m pytest
97 passed in 3.60s
```

Suites:

| File | Focus |
|---|---|
| tests/test_personas.py | Cent-exact values from each product QA_REPORT for defaults and personas A/B/C; direct engine comparison |
| tests/test_schemas.py | Draft 2020-12 validity, strict objects, defaults, exported schema sync, meta contract, bad input rejection |
| tests/test_server_stdio.py | Real stdio subprocess: initialize, tools/list, 5 tools/call, structuredContent, error codes, notifications, protocol negotiation, CLI |
| tests/test_http_gateway.py | Health, tools, schema, POST run, 400/401/404/422, API key gate |
| tests/test_examples_and_hygiene.py | 10 example calls, zero blocked personal patterns, single email, zero em/en dashes, provenance hashes, engine AST equivalence |

## 2. Default call results (empty arguments)

| Tool | Default persona | Key values |
|---|---|---|
| calc_roth_conversion_ladder | Persona A | safe_conversion $56,560.00; tax $4,691.20; effective 8.29%; binding guardrail aca_cliff; MAGI after $86,560 |
| calc_401k_paycheck_plan | Shipped default (2027, 45, $156k bi-weekly) | recommended 17.00%; exact 16.3462%; lost $300.00; match $7,500.00; 415(c) room $42,000.00; hit period 25 |
| calc_fire_bridge_sequence | Persona A | bridge years 10; total tax $0.00; after-tax wealth $2,516,474.63; end pre-tax $2,156,902.37 |
| calc_roth_5year_basis | Persona B | available now $54,500.00; locked conversions $165,000.00; next unlock Jan 1, 2028 ($40,000) |
| calc_dca_xirr_rebalance | Persona A | XIRR 5.4908%; benchmark 8.0021%; gap -2.51 pp; buys VXUS $508.18 / BND $991.82; months to band 1 |

## 3. Other persona checkpoints

| Tool | Persona B | Persona C |
|---|---|---|
| Roth ladder | safe $77,670; tax $14,224.90; IRMAA premium year 2029 projected; tier 1 line $117,670 | safe $74,925; tax $18,742.00 (NIIT $760); RMD age 75; all official |
| 401(k) | rec 13.00%; lost $181.67; room $41,561.67; 4 bonuses x $10,000 | rec 19.00%; super catch-up $11,750; room $21,700; lost $0 (true-up) |
| Bridge | SEPP $43,348.99 (5.91%, ends 2032); total tax $41,504.56; after-tax $1,482,323.64 | 15 bridge years; total tax $98,368.86; after-tax $1,659,903.66 |
| Roth 5-year | $100k withdrawal: $4,550 penalty on locked lots | $50k withdrawal: $1,530 penalty; $100k Disability: $0 penalty |
| DCA | XIRR 9.1851%; gap +1.19 pp; buys BND $800.00 | XIRR 10.9379%; gap +2.93 pp; buys VXUS $1,602.11 / BND $897.89; months to band 3 |

## 4. Packaging check

- Built wheel with setuptools in an isolated venv (no runtime dependencies).
- Wheel contents included `engines/PROVENANCE.json` and `engines/qa/ref_tables.json`.
- Installed wheel in a clean venv and ran `us-fire-tax-mcp --version`, `--call calc_fire_bridge_sequence {}`,
  and a stdio initialize + tools/call round trip: all succeeded.

## 5. Hygiene scan

- Blocked personal patterns (base64-encoded in the test): 0 hits across all text files.
- Email addresses in repo: only medireply.team@gmail.com.
- Em dash and en dash: 0 files.
- TODOs/FIXMEs/placeholder keys in src: 0.
- Vendored engine AST (docstrings stripped): identical to work/fire-01..05 sources.
- External side effects: none (no push, publish, payment or hosting).
