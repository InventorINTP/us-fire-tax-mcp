"""Tool 3: calc_fire_bridge_sequence (wraps eng03_bridge_sequencer)."""
from __future__ import annotations

from ..engines import eng03_bridge_sequencer as E
from ..metadata import build_meta
from ._shared import clean_json

TOOL_NAME = "calc_fire_bridge_sequence"
TITLE = "FIRE bridge withdrawal sequencer (pre-59 1/2)"
DESCRIPTION = (
    "Deterministic pre-59 1/2 FIRE withdrawal model for 2026 and 2027. Orders withdrawals across "
    "cash, taxable brokerage, Roth contribution basis, seasoned Roth conversions, a 72(t) SEPP "
    "series and (last, penalized) the pre-tax 401(k)/IRA over a 15-year horizon. Each year "
    "computes federal income tax (ordinary, LTCG, NIIT), the 10% early-distribution penalty, "
    "MAGI, the ACA 400% FPL cliff and the 2-year IRMAA lookback. Optionally runs the four "
    "gross-withdrawal strategy comparisons and an RMD projection after the bridge. Use this tool "
    "instead of guessing withdrawal order or ACA cliff effects. Defaults reproduce verified "
    "Persona A (age 50, single, ACA cliff)."
)

_DEFAULTS = {
    "year": 2027, "filing": "single", "age": 50,
    "spend0": 78000.0, "infl": 0.025, "growth": 0.06, "idx": 0.025,
    "other_ord": 0.0, "tax_exempt": 0.0,
    "cash0": 25000.0, "taxable0": 1100000.0, "basis0": 165000.0,
    "roth_basis0": 135000.0, "roth_seasoned0": 0.0, "roth_unseasoned0": 0.0, "roth_earnings0": 60000.0,
    "pretax0": 900000.0,
    "sepp_on": 0, "sepp_bal0": 0.0, "sepp_annual": None, "sepp_end_year": 0,
    "ladder_conv": 0.0,
    "aca_on": 1, "hh": 1, "region": 1.0, "subsidy": 7200.0,
    "guard": 1,
    "pretax_rate": 0.22, "capgain_rate": 0.15,
}

_INPUT_KEYS = ("year", "filing", "age", "spend0", "infl", "growth", "idx", "other_ord", "tax_exempt",
               "cash0", "taxable0", "basis0", "roth_basis0", "roth_seasoned0", "roth_unseasoned0",
               "roth_earnings0", "pretax0", "sepp_on", "sepp_bal0", "sepp_annual", "sepp_end_year",
               "ladder_conv", "aca_on", "hh", "region", "subsidy", "guard", "pretax_rate", "capgain_rate")

_SCENARIO_KEYS = ("sequence", "naive", "sepp", "roth_first")


def _persona(key: str) -> dict:
    for p in E.PERSONAS:
        if p["key"] == key:
            return E.persona_inputs(p)
    raise KeyError(key)


def run(args: dict) -> dict:
    args = dict(args or {})
    persona = args.pop("persona", None)
    scenario = args.pop("scenario", "main") or "main"
    include_rows = bool(args.pop("include_rows", True))
    include_scenarios = bool(args.pop("include_scenarios", False))
    include_rmd = bool(args.pop("include_rmd", False))

    if scenario not in ("main",) + _SCENARIO_KEYS:
        raise ValueError(f"unknown scenario: {scenario}")

    inp = _persona(persona) if persona else dict(_DEFAULTS)
    for k, v in args.items():
        if k in _INPUT_KEYS and v is not None:
            inp[k] = v
    inp["filing"] = str(inp["filing"]).lower()
    inp = {k: inp.get(k) for k in _INPUT_KEYS}

    # auto-size the SEPP payment and compliance window when requested but not supplied
    if inp["sepp_on"] and inp["sepp_annual"] is None and (inp.get("sepp_bal0") or 0) > 0:
        rate = E.sepp_cap_rate(E.AFR_CAP_DEC2026)
        inp["sepp_annual"] = round(E.sepp_amortization(inp["sepp_bal0"], inp["age"], rate, "single"), 2)
    if inp["sepp_on"] and not inp.get("sepp_end_year"):
        _, inp["sepp_end_year"] = E.sepp_compliance(inp["year"], inp["age"])
    if inp["sepp_annual"] is None:
        inp["sepp_annual"] = 0.0

    if scenario == "main":
        rows, s = E.run_sequence(inp)
        summary = dict(s)
    else:
        rows, s = E.run_scenario(inp, scenario)
        summary = dict(s)

    scenarios = None
    if include_scenarios:
        scenarios = [dict(E.run_scenario(inp, k)[1]) for k in _SCENARIO_KEYS]

    rmd = None
    if include_rmd:
        r_rows, r_sum = E.rmd_projection(inp)
        rmd = {"summary": dict(r_sum), "rows": r_rows}

    projected = [
        "years 2-15: federal brackets, standard deduction, LTCG breakpoints, HHS FPL and IRMAA "
        "thresholds indexed at idx (default 2.5%/yr) from the official start-year table",
        "irmaa.thresholds: premium years after 2027 projected from the 2027 CMS table; surcharge "
        "amounts held at 2027 levels",
    ]
    result = {
        "mode": scenario,
        "inputs": {k: inp[k] for k in _INPUT_KEYS},
        "summary": summary,
        "rows": rows if include_rows else None,
        "scenarios": scenarios,
        "rmd": rmd,
    }
    meta = build_meta(TOOL_NAME, inp["year"], projected_fields=projected)
    return clean_json({"meta": meta, "result": result})
