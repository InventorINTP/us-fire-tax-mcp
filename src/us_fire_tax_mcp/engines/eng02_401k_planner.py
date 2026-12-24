#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""401(k) & Mega Backdoor Max-Out Paycheck Planner - reference engine.

Single source of truth for the numbers. The Lite web calculator (JS) and the
Pro workbook (Excel formulas) implement the same logic; this module is used to
cross-check both to the cent.

Verified IRS limits (checked 2026-12-24 against IRS releases):
  2026 - IR-2025-111 / Notice 2025-67 (retirement), Rev. Proc. 2025-19 (HSA)
  2027 - IR-2026-136 / Notice 2026-66 (retirement), Rev. Proc. 2026-24 (HSA)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict

LIMITS = {
    2026: {
        "elective": 24500,        # 402(g) - 401(k)/403(b)/457 employee elective deferrals
        "catchup50": 8000,        # 414(v)(2)(B)(i) - age 50-59 and 64+
        "catchup6063": 11250,     # 414(v)(2)(E)(i) - SECURE 2.0 super catch-up, age 60-63
        "dc415c": 72000,          # 415(c) - defined-contribution annual additions
        "ira": 7500,              # 219(b)(5)(A)
        "ira_cu": 1100,           # IRA catch-up 50+
        "hsa_self": 4400,         # 223 - self-only HDHP
        "hsa_fam": 8750,          # 223 - family HDHP
        "hsa_cu": 1000,           # HSA catch-up, age 55+ (fixed by statute)
        "comp": 360000,           # 401(a)(17) annual compensation limit
        "roth_cu_wage": 150000,   # 414(v)(7)(A) wage threshold (2025 FICA wages) -> Roth catch-up in 2026
    },
    2027: {
        "elective": 25500,
        "catchup50": 8500,
        "catchup6063": 11750,
        "dc415c": 75000,
        "ira": 7500,
        "ira_cu": 1100,
        "hsa_self": 4500,
        "hsa_fam": 9000,
        "hsa_cu": 1000,
        "comp": 375000,
        "roth_cu_wage": 155000,   # 2026 FICA wages -> Roth catch-up in 2027
    },
}

SOURCES = {
    "2026": "IRS IR-2025-111 · Notice 2025-67 (Nov 13, 2025) · HSA: Rev. Proc. 2025-19",
    "2027": "IRS IR-2026-136 · Notice 2026-66 (Nov 12, 2026) · HSA: Rev. Proc. 2026-24",
}

PAY_FREQ = {52: "Weekly (52)", 26: "Bi-weekly (26)", 24: "Semi-monthly (24)", 12: "Monthly (12)"}


def catchup_info(age: int, year: int) -> dict:
    """Catch-up limit based on age at the end of the tax year."""
    L = LIMITS[year]
    if age is None:
        age = 0
    if 60 <= age <= 63:
        return {"amount": L["catchup6063"], "kind": "super", "label": "Age 60-63 super catch-up (SECURE 2.0)"}
    if age >= 50:
        return {"amount": L["catchup50"], "kind": "regular", "label": "Age 50+ catch-up"}
    return {"amount": 0, "kind": "none", "label": "No catch-up (under 50)"}


def bonus_placement(n: int, count: int) -> list[int]:
    """Which of the n remaining paychecks carry a bonus (1-indexed).

    Bonuses are spread evenly: the k-th bonus lands on paycheck ceil(k*n/count).
    count=1 -> the last paycheck; count=4 with n=12 -> paychecks 3, 6, 9, 12.
    Formula (mirrors Excel): bonus at i if INT(i*count/n) > INT((i-1)*count/n).
    """
    if n <= 0 or count <= 0:
        return []
    out = []
    for i in range(1, n + 1):
        if int(i * count / n) > int((i - 1) * count / n):
            out.append(i)
    return out


def plan(inp: dict) -> dict:
    """Run the full planner for one person.

    Inputs (dict):
      year (2026|2027), age, salary (annual base), pay_freq (52|26|24|12),
      periods_remaining (1..pay_freq), ytd_elective, ytd_match,
      ytd_nonelective, ytd_after_tax,
      match_rate (% of each deferred dollar), match_cap (% of pay),
      true_up (bool), bonus_count, bonus_amount, bonus_eligible (bool),
      step (percent increment allowed by payroll, e.g. 1.0, 0.25, 0.01)
    """
    year = int(inp["year"])
    L = LIMITS[year]
    age = int(inp.get("age", 0))
    salary = float(inp.get("salary", 0) or 0)
    N = int(inp["pay_freq"])
    n = max(0, min(int(inp.get("periods_remaining", N)), N))
    ytd_elective = float(inp.get("ytd_elective", 0) or 0)
    ytd_match = float(inp.get("ytd_match", 0) or 0)
    ytd_nonelective = float(inp.get("ytd_nonelective", 0) or 0)
    ytd_after_tax = float(inp.get("ytd_after_tax", 0) or 0)
    match_rate = float(inp.get("match_rate", 0) or 0) / 100.0
    match_cap = float(inp.get("match_cap", 0) or 0) / 100.0
    true_up = bool(inp.get("true_up", False))
    bonus_count = int(inp.get("bonus_count", 0) or 0)
    bonus_amount = float(inp.get("bonus_amount", 0) or 0)
    bonus_eligible = bool(inp.get("bonus_eligible", True))
    step = float(inp.get("step", 1.0) or 1.0)

    cu = catchup_info(age, year)
    elective_limit = L["elective"]
    catchup = cu["amount"]
    elective_target = elective_limit + catchup

    per_period = salary / N if N else 0.0
    rem_need = max(0.0, elective_target - ytd_elective)

    # Bonus placement across the remaining paychecks (not eligible -> treated as 0 for deferral & match)
    bonus_rows = [0.0] * n
    if bonus_eligible and bonus_count > 0:
        for i in bonus_placement(n, min(bonus_count, n)):
            bonus_rows[i - 1] = bonus_amount
    bonus_total = sum(bonus_rows)

    remaining_base_pay = per_period * n
    remaining_pay = remaining_base_pay + bonus_total

    exact_pct = (rem_need / remaining_pay * 100.0) if remaining_pay > 0 else 0.0
    # Smallest % in the plan's step that reaches the target (never round down)
    if step > 0 and exact_pct > 0:
        rec_pct = math.ceil(exact_pct / step - 1e-9) * step
    else:
        rec_pct = 0.0
    rec_pct = min(rec_pct, 100.0)

    # Simulate with the recommended % (payroll stops at the limit)
    rows = []
    limit_left = rem_need
    cum_deferral = ytd_elective
    cum_match = ytd_match
    total_actual = 0.0
    total_match = 0.0
    total_lost = 0.0
    hit_period = 0
    for i in range(1, n + 1):
        gross = per_period + bonus_rows[i - 1]
        want = gross * rec_pct / 100.0
        actual = max(0.0, min(want, limit_left))
        limit_left -= actual
        if remaining_pay > 0 and limit_left <= 1e-9 and hit_period == 0 and want > 0:
            hit_period = i
        if actual > 0 and limit_left <= 1e-9 and hit_period == 0 and want > 0:
            hit_period = i
        cum_deferral += actual
        cap_dollars = match_cap * gross
        full_match = match_rate * cap_dollars
        match = match_rate * min(actual, cap_dollars)
        lost = 0.0 if (true_up or rem_need <= 1e-9) else (full_match - match)
        cum_match += match
        total_actual += actual
        total_match += match
        total_lost += lost
        rows.append({
            "i": i,
            "base": per_period,
            "bonus": bonus_rows[i - 1],
            "gross": gross,
            "pct": rec_pct,
            "want": want,
            "actual": actual,
            "limit_left_after": max(0.0, limit_left),
            "cum_deferral": cum_deferral,
            "cap_dollars": cap_dollars,
            "full_match": full_match,
            "match": match,
            "lost": lost,
        })

    if hit_period == 0 and n > 0 and limit_left <= 1e-9 and rem_need > 1e-9:
        hit_period = n  # limit filled on the last paycheck

    zero_deferral_periods = sum(1 for r in rows if r["actual"] <= 1e-9 and r["want"] > 1e-9)
    first_zero = next((r["i"] for r in rows if r["actual"] <= 1e-9 and r["want"] > 1e-9), None)

    true_up_credit = total_lost if true_up else 0.0
    if rem_need <= 1e-9:
        total_lost = 0.0; true_up_credit = 0.0; hit_period = 0; zero_deferral_periods = 0; first_zero = None
    annual_elective = ytd_elective + total_actual
    counted_elective = min(annual_elective, elective_limit)
    catchup_used = max(0.0, annual_elective - elective_limit)
    annual_match = ytd_match + total_match + true_up_credit
    comp_annual = salary + bonus_total
    dc_cap = min(float(L["dc415c"]), comp_annual) if comp_annual > 0 else float(L["dc415c"])
    additions = counted_elective + annual_match + ytd_nonelective + ytd_after_tax
    mb_room = max(0.0, dc_cap - additions)

    final = rows[-1] if rows else None
    final_shortfall = 0.0
    if final is not None and not true_up and rem_need > 1e-9:
        final_shortfall = max(0.0, final["full_match"] - final["match"])

    return {
        "inputs": {
            "year": year, "age": age, "salary": salary, "pay_freq": N, "periods_remaining": n,
            "ytd_elective": ytd_elective, "ytd_match": ytd_match, "ytd_nonelective": ytd_nonelective,
            "ytd_after_tax": ytd_after_tax, "match_rate_pct": match_rate * 100, "match_cap_pct": match_cap * 100,
            "true_up": true_up, "bonus_count": bonus_count, "bonus_amount": bonus_amount,
            "bonus_eligible": bonus_eligible, "step_pct": step,
        },
        "limits": {
            "elective": elective_limit, "catchup": catchup, "catchup_kind": cu["kind"],
            "catchup_label": cu["label"], "elective_target": elective_target, "dc415c": L["dc415c"],
            "comp": L["comp"], "ira": L["ira"], "ira_cu": L["ira_cu"], "hsa_self": L["hsa_self"],
            "hsa_fam": L["hsa_fam"], "hsa_cu": L["hsa_cu"],
        },
        "per_period": per_period,
        "rem_need": rem_need,
        "remaining_base_pay": remaining_base_pay,
        "bonus_total": bonus_total,
        "remaining_pay": remaining_pay,
        "exact_pct": exact_pct,
        "rec_pct": rec_pct,
        "rows": rows,
        "total_actual": total_actual,
        "annual_elective": annual_elective,
        "counted_elective": counted_elective,
        "catchup_used": catchup_used,
        "total_match": total_match,
        "total_lost": total_lost,
        "true_up_credit": true_up_credit,
        "annual_match": annual_match,
        "nonelective": ytd_nonelective,
        "after_tax": ytd_after_tax,
        "comp_annual": comp_annual,
        "dc_cap": dc_cap,
        "additions": additions,
        "mb_room": mb_room,
        "mb_pct_of_remaining_pay": (mb_room / remaining_pay * 100.0) if remaining_pay > 0 else 0.0,
        "hit_period": hit_period,
        "zero_deferral_periods": zero_deferral_periods,
        "first_zero_period": first_zero,
        "final_check_actual": final["actual"] if final else 0.0,
        "final_check_want": final["want"] if final else 0.0,
        "final_check_match": final["match"] if final else 0.0,
        "final_check_full_match": final["full_match"] if final else 0.0,
        "final_check_shortfall": final_shortfall,
        "short_of_target": max(0.0, rem_need - total_actual),
    }


def brief(p: dict) -> str:
    """One-line summary for logs/tests."""
    return (
        f"{p['inputs']['year']} age {p['inputs']['age']}: exact {p['exact_pct']:.4f}% -> rec {p['rec_pct']:.2f}% | "
        f"annual elective {p['annual_elective']:,.2f} (target {p['limits']['elective_target']:,}) | "
        f"match {p['annual_match']:,.2f} | lost(no true-up) {p['total_lost']:,.2f} | "
        f"hit #{p['hit_period']} | zero checks {p['zero_deferral_periods']} | "
        f"fin ${p['final_check_actual']:,.2f} shortfall ${p['final_check_shortfall']:,.2f} | "
        f"415c room ${p['mb_room']:,.2f}"
    )


if __name__ == "__main__":
    # Smoke test
    p = plan(dict(year=2027, age=34, salary=150000, pay_freq=26, periods_remaining=20,
                  ytd_elective=8000, ytd_match=1385, match_rate=100, match_cap=4, true_up=False,
                  bonus_count=0, bonus_amount=0, step=1.0))
    print(brief(p))
