"""Tool 4: calc_roth_5year_basis (wraps eng04_roth_5year)."""
from __future__ import annotations

from ..engines import eng04_roth_5year as E
from ..metadata import build_meta
from ._shared import clean_json, ToolInputError

TOOL_NAME = "calc_roth_5year_basis"
TITLE = "Roth basis and 5-year clock ledger"
DESCRIPTION = (
    "Deterministic Roth IRA ordering-rule and 5-year clock model. Applies regular contributions "
    "first, then conversions FIFO by tax year (taxable portion first), then earnings. Tracks the "
    "one earnings 5-year clock (first tax year of any Roth contribution), the separate 5-year "
    "clock per conversion, the age 59 1/2 gate, the taxable conversion recapture, and an optional "
    "withdrawal simulation with a penalty exception. Use this tool instead of guessing whether a "
    "Roth withdrawal is tax and penalty free. Defaults reproduce verified Persona B (shipped "
    "default: age 51, conversion ladder). Source: IRS Pub. 590-B, 26 CFR 1.408A-6 and 1.408A-10."
)

_DEFAULT_PROFILE = dict(tax_year=2027, birth_year=1976, birth_month=9, roth_balance=520000.0,
                        marginal_rate=0.22)

_ANALYSIS_KEYS = ("tax_year", "birth_year", "birth_month", "age", "y595", "first_roth_year",
                  "clock_year", "qual_from", "clock_met", "qualified_now", "earnings_qualified_now",
                  "balance", "earnings_pool", "regular_rem", "conv_rem_tax", "conv_rem_non",
                  "conv_rem_total", "basis_rem", "age_ok", "matured_conv", "nontax_avail",
                  "age595_avail", "avail_conv", "locked_conv", "available_now", "upcoming",
                  "next_unlock", "lots", "ledger_penalty", "ledger_earn_taxable", "K")

_ENTRY_KEYS = ("regular", "conv_tax", "conv_non", "roll401k", "withdrawal")


def _persona(key: str):
    for p in E.PERSONAS:
        if p["key"] == key:
            return p
    raise KeyError(key)


def run(args: dict) -> dict:
    args = dict(args or {})
    persona = args.pop("persona", None)
    include_rows = bool(args.pop("include_rows", False))
    prof_in = args.pop("profile", None)
    ledger_in = args.pop("ledger", None)
    withdrawal = args.pop("withdrawal", None)

    p = _persona(persona) if persona else _persona("B")

    profile = dict(_DEFAULT_PROFILE)
    profile.update(p["profile"])
    if prof_in:
        for k, v in prof_in.items():
            if v is not None:
                profile[k] = v
    profile["tax_year"] = int(profile["tax_year"])
    profile["birth_year"] = int(profile["birth_year"])
    profile["birth_month"] = int(profile["birth_month"])
    profile["roth_balance"] = float(profile.get("roth_balance") or 0.0)
    profile["marginal_rate"] = float(profile.get("marginal_rate") or 0.0)

    if ledger_in is not None:
        entries = []
        for item in ledger_in:
            year = int(item["year"])
            if year < E.START_YEAR or year > E.END_YEAR:
                raise ToolInputError(f"ledger year {year} outside {E.START_YEAR}-{E.END_YEAR}")
            entries.append((year, {k: float(item.get(k, 0.0) or 0.0) for k in _ENTRY_KEYS}))
        ledger = E.build_ledger(entries)
    else:
        ledger = [dict(r) for r in p["ledger"]]

    A = E.analyze(profile, ledger)
    analysis = {k: A[k] for k in _ANALYSIS_KEYS}

    sim = None
    if withdrawal is not None:
        amount = float(withdrawal.get("amount") or 0.0)
        exception = withdrawal.get("exception") or "None"
        if exception not in E.EXCEPTIONS:
            raise ToolInputError(f"exception must be one of {E.EXCEPTIONS}")
        marginal = withdrawal.get("marginal")
        if marginal is None:
            marginal = profile.get("marginal_rate", 0.22)
        sim = E.simulate(A, amount, exception,
                         fthb_used=float(withdrawal.get("fthb_used") or 0.0),
                         birth_used=float(withdrawal.get("birth_used") or 0.0),
                         marginal=float(marginal))

    result = {
        "analysis": analysis,
        "verdict": E.verdict(A),
        "simulation": sim,
        "rows": (A["rows"] if include_rows else None),
    }
    projected = []
    meta = build_meta(TOOL_NAME, profile["tax_year"], projected_fields=projected)
    return clean_json({"meta": meta, "result": result})
