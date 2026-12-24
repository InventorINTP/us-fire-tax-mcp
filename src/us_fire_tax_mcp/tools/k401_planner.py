"""Tool 2: calc_401k_paycheck_plan (wraps eng02_401k_planner.plan)."""
from __future__ import annotations

from ..engines import eng02_401k_planner as E
from ..metadata import build_meta
from ._shared import clean_json

TOOL_NAME = "calc_401k_paycheck_plan"
TITLE = "401(k) and Mega Backdoor paycheck planner"
DESCRIPTION = (
    "Deterministic 401(k) max-out planner for 2026 and 2027 IRS limits. Returns the exact "
    "per-paycheck deferral percentage rounded up to the plan step, the final-paycheck match trap "
    "when the plan has no true-up, the projected annual deferral and match, and the remaining "
    "Mega Backdoor Roth (415(c)) room. Use this tool instead of estimating contribution limits. "
    "All limits are official IRS figures (Notice 2025-67, Notice 2026-66, Rev. Proc. 2025-19 and "
    "2026-24). Defaults reproduce the shipped scenario: 2027, age 45, $156,000 bi-weekly, 100% "
    "match up to 5%."
)

_DEFAULTS = dict(
    year=2027, age=45, salary=156000.0, pay_freq=26, periods_remaining=26,
    ytd_elective=0.0, ytd_match=0.0, ytd_nonelective=0.0, ytd_after_tax=0.0,
    match_rate=100.0, match_cap=5.0, true_up=False, bonus_count=0, bonus_amount=0.0,
    bonus_eligible=True, step=1.0,
)

_PRESETS = {
    "A": dict(year=2027, age=34, salary=150000.0, pay_freq=26, periods_remaining=20,
              ytd_elective=8000.0, ytd_match=1385.0, match_rate=100.0, match_cap=4.0,
              true_up=False, bonus_count=0, bonus_amount=0.0, bonus_eligible=True,
              ytd_nonelective=0.0, ytd_after_tax=0.0, step=1.0),
    "B": dict(year=2026, age=47, salary=164000.0, pay_freq=12, periods_remaining=12,
              ytd_elective=0.0, ytd_match=0.0, match_rate=50.0, match_cap=6.0,
              true_up=False, bonus_count=4, bonus_amount=10000.0, bonus_eligible=True,
              ytd_nonelective=0.0, ytd_after_tax=0.0, step=1.0),
    "C": dict(year=2027, age=61, salary=185000.0, pay_freq=24, periods_remaining=24,
              ytd_elective=0.0, ytd_match=0.0, match_rate=100.0, match_cap=5.0,
              true_up=True, bonus_count=1, bonus_amount=20000.0, bonus_eligible=True,
              ytd_nonelective=5550.0, ytd_after_tax=12000.0, step=1.0),
}


def run(args: dict) -> dict:
    args = dict(args or {})
    persona = args.pop("persona", None)
    include_rows = bool(args.pop("include_rows", True))
    inp = dict(_PRESETS[persona]) if persona else dict(_DEFAULTS)
    for k, v in args.items():
        if v is not None:
            inp[k] = v

    p = E.plan(inp)
    L = p["limits"]
    lim = {
        "elective": L["elective"], "catchup": L["catchup"], "catchup_kind": L["catchup_kind"],
        "catchup_label": L["catchup_label"], "elective_target": L["elective_target"],
        "dc415c": L["dc415c"], "comp": L["comp"], "ira": L["ira"], "ira_cu": L["ira_cu"],
        "hsa_self": L["hsa_self"], "hsa_fam": L["hsa_fam"], "hsa_cu": L["hsa_cu"],
    }
    result = {
        "year": p["inputs"]["year"],
        "age": p["inputs"]["age"],
        "salary": p["inputs"]["salary"],
        "pay_freq": p["inputs"]["pay_freq"],
        "periods_remaining": p["inputs"]["periods_remaining"],
        "limits": lim,
        "per_period": p["per_period"],
        "remaining_pay": p["remaining_pay"],
        "rem_need": p["rem_need"],
        "exact_pct": p["exact_pct"],
        "recommended_pct": p["rec_pct"],
        "annual_elective": p["annual_elective"],
        "counted_elective": p["counted_elective"],
        "catchup_used": p["catchup_used"],
        "annual_match": p["annual_match"],
        "total_lost": p["total_lost"],
        "true_up_credit": p["true_up_credit"],
        "dc_cap": p["dc_cap"],
        "additions": p["additions"],
        "mb_room": p["mb_room"],
        "mb_pct_of_remaining_pay": p["mb_pct_of_remaining_pay"],
        "hit_period": p["hit_period"],
        "zero_deferral_periods": p["zero_deferral_periods"],
        "first_zero_period": p["first_zero_period"],
        "final_check_shortfall": p["final_check_shortfall"],
        "short_of_target": p["short_of_target"],
        "rows": (p["rows"] if include_rows else None),
    }
    meta = build_meta(TOOL_NAME, p["inputs"]["year"], projected_fields=[])
    return clean_json({"meta": meta, "result": result})
