"""Tool 5: calc_dca_xirr_rebalance (wraps eng05_dca_rebalance)."""
from __future__ import annotations

from ..engines import eng05_dca_rebalance as E
from ..metadata import build_meta
from ._shared import clean_json, ToolInputError

TOOL_NAME = "calc_dca_xirr_rebalance"
TITLE = "DCA XIRR vs benchmark and no-sell rebalance"
DESCRIPTION = (
    "Deterministic dollar-cost-averaging analyzer. Computes the money-weighted return (XIRR, "
    "actual/365, Newton method), the same cash flows in a benchmark at an assumed annual total "
    "return (shadow XIRR and value gap), per-asset drift against target weights and a drift band, "
    "a no-sell cash-flow rebalance plan for the next contribution, and a 24-month drift path. "
    "Use this tool instead of estimating XIRR or rebalance buys by hand. Defaults reproduce "
    "verified Persona A (shipped default: 3-Fund steady, $1,500/mo, 36 months)."
)

_BASE_DEFAULTS = dict(
    valuation_date="2026-12-31", monthly=1500.0, start_month="2024-01", n_months=36,
    benchmark="VOO · S&P 500", benchmark_return=0.08, band_pp=5.0, next_contribution=1500.0,
)

_SCENARIO_KEYS = ("valuation_date", "monthly", "start_month", "n_months", "ledger", "assets",
                  "benchmark", "benchmark_return", "band_pp", "next_contribution")


def _persona(key: str) -> dict:
    for p in E.PERSONAS:
        if p["key"] == key:
            return E.persona_state(p)
    raise KeyError(key)


def run(args: dict) -> dict:
    args = dict(args or {})
    persona = args.pop("persona", None)
    include_rows = bool(args.pop("include_rows", False))
    include_path = bool(args.pop("include_path", False))

    state = _persona(persona) if persona else _persona("A")
    state.setdefault("assets", [dict(t) for t in []])

    for k in _SCENARIO_KEYS:
        if k not in args or args[k] is None:
            continue
        if k == "ledger":
            led = {}
            for item in args["ledger"]:
                led[str(item["month"])[:7]] = float(item.get("amount") or 0.0)
            state["ledger"] = led
        elif k == "assets":
            state["assets"] = [dict(ticker=a.get("ticker", ""), value=float(a.get("value") or 0.0),
                                    target=float(a.get("target") or 0.0)) for a in args["assets"]]
        else:
            state[k] = args[k]

    # keep assets length <= 4 and pad
    assets_in = list(state.get("assets") or [])
    if len(assets_in) > E.N_ASSETS:
        raise ToolInputError(f"at most {E.N_ASSETS} assets are supported")
    while len(assets_in) < E.N_ASSETS:
        assets_in.append(dict(ticker="", value=0.0, target=0.0))
    state["assets"] = [dict(ticker=str(a.get("ticker", "") or ""),
                            value=float(a.get("value") or 0.0),
                            target=float(a.get("target") or 0.0)) for a in assets_in]

    sm = state.get("start_month")
    if isinstance(sm, str) and len(sm) == 7:
        if sm < "2017-01" or sm > "2026-12":
            raise ToolInputError("start_month must be between 2017-01 and 2026-12")
    if not state.get("ledger"):
        state.pop("ledger", None)

    A = E.analyze(state)
    rb = A["rebalance"]

    assets_out = [{k: a[k] for k in ("ticker", "value", "target", "weight", "drift_pp", "status")}
                  for a in A["assets"]]
    rebalance = {k: rb[k] for k in ("total_before", "contribution", "total_after", "band_pp",
                                    "sum_deficits", "outside_now", "outside_after", "buys_total",
                                    "sells_total", "rebalance_needed", "buys_match", "assets")}

    result = {
        "valuation_date": A["valuation_date"],
        "monthly": A["monthly"],
        "start_month": A["start_month"],
        "n_months": A["n_months"],
        "benchmark": A["benchmark"],
        "benchmark_return": A["benchmark_return"],
        "band_pp": A["band_pp"],
        "next_contribution": A["next_contribution"],
        "funded_months": A["funded_months"],
        "first_date": A["first_date"],
        "last_date": A["last_date"],
        "contrib_total": A["contrib_total"],
        "total_value": A["total_value"],
        "total_gain": A["total_gain"],
        "multiple": A["multiple"],
        "xirr": A["xirr"],
        "npv_at_xirr": A["npv_at_xirr"],
        "converged": A["converged"],
        "bench_value": A["bench_value"],
        "bench_xirr": A["bench_xirr"],
        "bench_npv": A["bench_npv"],
        "bench_converged": A["bench_converged"],
        "last_active_index": A["last_active_index"],
        "gap_pp": A["gap_pp"],
        "value_gap": A["value_gap"],
        "targets_sum": A["targets_sum"],
        "targets_ok": A["targets_ok"],
        "assets": assets_out,
        "rebalance": rebalance,
        "months_to_band": A["months_to_band"],
        "verdict": A["verdict"],
        "rows": (A["rows"] if include_rows else None),
        "path": (A["path"] if include_path else None),
    }
    valuation_year = int(str(A["valuation_date"])[:4])
    meta = build_meta(TOOL_NAME, valuation_year, projected_fields=[])
    return clean_json({"meta": meta, "result": result})
