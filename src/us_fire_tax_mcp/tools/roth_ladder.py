"""Tool 1: calc_roth_conversion_ladder (wraps eng01_roth_ladder.calc)."""
from __future__ import annotations

from ..engines import eng01_roth_ladder as E
from ..metadata import build_meta
from ._shared import clean_json, num_or_none

TOOL_NAME = "calc_roth_conversion_ladder"
TITLE = "Roth conversion ladder optimizer"
DESCRIPTION = (
    "Deterministic US federal Roth conversion calculator for tax years 2026 and 2027. "
    "Returns the largest conversion that stays inside the target bracket, the ACA 400% FPL cliff "
    "and the 2-year IRMAA lookback, the federal tax caused by the conversion, and an optional "
    "constant-conversion ladder. Use this tool instead of estimating tax from memory. "
    "Defaults reproduce verified Persona A (age 50, MFJ, ACA cliff). Source: IRS Rev. Proc. "
    "2025-32 and 2026-35, CMS IRMAA tables, HHS poverty guidelines."
)

_PERSONA_KEYS = ("year", "filing", "age", "pretax", "ordinary", "pref", "target", "hh",
                 "medicare", "aca_on", "subsidy", "tax_exempt")

# Persona A (the shipped default), used when no persona and no explicit value is given.
_ENGINE_KEYS = ("year", "filing", "age", "pretax", "ordinary", "pref", "target", "hh",
                "medicare", "aca_on", "subsidy", "tax_exempt", "idx", "region")


def _persona(key: str) -> dict:
    for p in E.PERSONAS:
        if p["key"] == key:
            return p
    raise KeyError(key)


def run(args: dict) -> dict:
    args = dict(args or {})
    persona = args.pop("persona", None)
    include_ladder = bool(args.pop("include_ladder", False))
    ladder_years = int(args.pop("ladder_years", 10))
    growth = float(args.pop("growth", 0.06))
    custom = args.pop("custom", None)

    base: dict = {}
    if persona:
        p = _persona(persona)
        base.update({k: p[k] for k in _PERSONA_KEYS})
    else:
        p = _persona("A")
        base.update({k: p[k] for k in _PERSONA_KEYS})
    base.setdefault("idx", 0.025)
    base.setdefault("region", 1.0)

    for k in _ENGINE_KEYS:
        if k in args and args[k] is not None:
            base[k] = args[k]
    base["filing"] = str(base["filing"]).lower()
    base["aca_on"] = bool(base["aca_on"])

    r = E.calc(custom=custom, **base)
    ev = r["ev_conv"]
    eb = r["ev_bracket"]

    # binding guardrail
    safe = r["safe"]
    if custom is not None:
        binding = "custom"
    elif safe <= 1e-9:
        binding = "none"
    elif r["pretax"] <= safe + 1e-6 and r["pretax"] <= r["bracket_room"] + 1e-6:
        binding = "pre_tax_balance"
    elif r["aca_active"] and r["aca_room"] <= safe + 1e-6:
        binding = "aca_cliff"
    elif r["irmaa_active"] and r["irmaa_room"] <= safe + 1e-6:
        binding = "irmaa"
    else:
        binding = "bracket"

    projected = []
    if r["irmaa_active"] and r["irmaa_tables"]["projected"]:
        projected.append(
            f"irmaa.thresholds: premium year {r['premium_year']} thresholds projected at idx "
            f"from the 2027 CMS table; surcharge amounts held at 2027 levels"
        )

    ladder = None
    if include_ladder:
        ladder = E.ladder_projection(r, years=ladder_years, growth=growth)
        ladder = clean_json(ladder)

    result = {
        "year": r["year"],
        "filing": r["filing"],
        "age": r["age"],
        "deduction": r["deduction"],
        "bracket_ceiling": r["ceiling"],
        "bracket_room": r["bracket_room"],
        "max_conversion_bracket": r["max_conv_bracket"],
        "aca": {
            "active": r["aca_active"],
            "fpl": r["fpl"],
            "cliff": r["cliff"],
            "room": num_or_none(r["aca_room"]),
            "cliff_crossed": ev["aca_cross"],
            "subsidy_at_risk": r["subsidy"],
        },
        "irmaa": {
            "active": r["irmaa_active"],
            "premium_year": r["premium_year"],
            "age_at_premium": r["age_at_premium"],
            "base_tier": r["base_tier"],
            "tier_after": ev["tier"],
            "surcharge_annual": ev["irmaa_annual"],
            "room": num_or_none(r["irmaa_room"]),
            "thresholds": list(r["irmaa_tables"]["thresholds"]),
            "projected": bool(r["irmaa_tables"]["projected"]),
        },
        "safe_conversion": r["safe"],
        "conversion": ev["conv"],
        "tax": {
            "on_conversion": ev["tax"],
            "effective_rate": ev["eff"],
            "marginal_rate": ev["marginal"],
            "base_total": r["base"]["total"],
            "after_total": ev["after"]["total"],
            "ordinary_tax": ev["after"]["ord_tax"],
            "pref_tax": ev["after"]["pref_tax"],
            "niit": ev["after"]["niit"],
        },
        "magi_before": r["ordinary"] + r["pref"] + r["tax_exempt"],
        "magi_after": ev["magi"],
        "rmd_age": E.rmd_age_for(r["age"]),
        "binding_guardrail": binding,
        "bracket_fill_only": {
            "conversion": eb["conv"],
            "tax": eb["tax"],
            "effective_rate": eb["eff"],
            "irmaa_tier": eb["tier"],
            "aca_cliff_crossed": eb["aca_cross"],
        },
        "ladder": ladder,
    }
    meta = build_meta(TOOL_NAME, r["year"], projected_fields=projected)
    return clean_json({"meta": meta, "result": result})
