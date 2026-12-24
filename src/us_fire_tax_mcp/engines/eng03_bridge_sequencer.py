#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reference engine for the FIRE Bridge Withdrawal Sequencer (Lite + Pro).

Models the years between an early retirement and age 59 1/2: in what order to
pull money from cash, a taxable brokerage account, Roth contribution basis,
seasoned Roth conversions, a 72(t) SEPP series, and (last, penalized) the
pre-tax 401(k)/IRA. Every year it computes federal income tax (ordinary +
long-term capital gains + NIIT), the 10% early-distribution penalty, MAGI,
the ACA 400% FPL cliff and the 2-year IRMAA lookback.

Official figures (verified 2026-12-24)
--------------------------------------
2026 brackets / standard deduction / LTCG breakpoints: IRS Rev. Proc. 2025-32
2027 brackets / standard deduction / LTCG breakpoints: IRS Rev. Proc. 2026-35
IRMAA 2026 / 2027: CMS fact sheets Nov 14 2025 / Nov 17 2026; SSA POMS
    HI 01101.010 / .020.  Premium year Y uses the tax return from Y-2
    (42 U.S.C. §1395r(i)(4)(B)(i); Social Security Act §1839(i)(4)(B)(i)):
    2026 and 2027 premium years read the 2024 / 2025 return.
ACA 400% FPL cliff: enhanced PTC expired Dec 31 2025; the cliff is back for
    2026 and (under current law) 2027.  HHS 2025 guideline ($15,650 + $5,500)
    sets 2026 coverage; HHS 2026 guideline ($15,960 + $5,680) sets 2027.
NIIT: IRC §1411, 3.8% over $200,000 single / $250,000 MFJ / $125,000 married filing separately (not indexed).
Early-distribution penalty: IRC §72(t) 10%.
72(t) SEPP: IRS Notice 2022-6 (three methods); life-expectancy / mortality
    tables from 26 CFR 1.401(a)(9)-9(b), (c) and (e); interest-rate cap =
    greater of 5% or 120% of the federal mid-term AFR for either of the two
    months before the first distribution (Rev. Rul. 2026-24: 5.91% for Dec
    2026; Rev. Rul. 2027-02: 5.90% for Jan 2027).
RMD: SECURE 2.0 §107 (age 73 if born 1951-1959, 75 if born 1960+); Uniform
    Lifetime Table, IRS Pub. 590-B / 26 CFR 1.401(a)(9)-9(c).

Projection convention: year 1 uses the official start-year table; later years
scale thresholds, deductions, LTCG breakpoints and the FPL by (1+idx)^(t-1)
and are labeled projected.  IRMAA thresholds for premium years after 2027 are
projected the same way from the 2027 CMS table.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
_REF = json.loads((HERE / "qa" / "ref_tables.json").read_text())
SINGLE_LIFE = {int(k): float(v) for k, v in _REF["single"].items()}   # 0..120
ULT = {int(k): float(v) for k, v in _REF["ult"].items()}             # 72..120
MORT = {int(k): float(v) for k, v in _REF["mort"].items()}           # 0..120

# ---------------------------------------------------------------- 2026 tables
BRACKETS_2026 = {
    "single": [(0, 0.10), (12400, 0.12), (50400, 0.22), (105700, 0.24),
               (201775, 0.32), (256225, 0.35), (640600, 0.37)],
    "mfj": [(0, 0.10), (24800, 0.12), (100800, 0.22), (211400, 0.24),
            (403550, 0.32), (512450, 0.35), (768700, 0.37)],
}
STD_2026 = {"single": 16100, "mfj": 32200}
ADDL65_2026 = {"single": 2050, "mfj": 1650}
LTCG_2026 = {"single": (49450, 545500), "mfj": (98900, 613700)}
IRMAA_2026 = {
    "single": dict(thresholds=[109000, 137000, 171000, 205000, 500000],
                   part_b=[81.20, 202.90, 324.60, 446.30, 487.00],
                   part_d=[14.50, 37.50, 60.40, 83.30, 91.00]),
    "mfj": dict(thresholds=[218000, 274000, 342000, 410000, 750000],
                part_b=[81.20, 202.90, 324.60, 446.30, 487.00],
                part_d=[14.50, 37.50, 60.40, 83.30, 91.00]),
}
FPL_2026 = (15650, 5500)   # HHS 2025 guideline, used for 2026 coverage
FPL_2027 = (15960, 5680)   # HHS 2026 guideline, used for 2027 coverage

# ---------------------------------------------------------------- 2027 tables
BRACKETS_2027 = {
    "single": [(0, 0.10), (12800, 0.12), (52025, 0.22), (109125, 0.24),
               (208325, 0.32), (264550, 0.35), (661375, 0.37)],
    "mfj": [(0, 0.10), (25600, 0.12), (104050, 0.22), (218250, 0.24),
            (416650, 0.32), (529100, 0.35), (793650, 0.37)],
}
STD_2027 = {"single": 16600, "mfj": 33200}
ADDL65_2027 = {"single": 2100, "mfj": 1700}
LTCG_2027 = {"single": (51050, 563200), "mfj": (102100, 633600)}
IRMAA_2027 = {
    "single": dict(thresholds=[112000, 141000, 177000, 212000, 500000],
                   part_b=[83.70, 209.40, 335.00, 460.60, 502.40],
                   part_d=[15.40, 39.70, 64.00, 88.30, 96.40]),
    "mfj": dict(thresholds=[224000, 282000, 354000, 424000, 750000],
                part_b=[83.70, 209.40, 335.00, 460.60, 502.40],
                part_d=[15.40, 39.70, 64.00, 88.30, 96.40]),
}

NIIT_THRESHOLD = {"single": 200000, "mfj": 250000}
NIIT_RATE = 0.038
PENALTY_RATE = 0.10
PENALTY_AGE = 59.5
MEDICARE_AGE = 65
ACA_CLIFF_MULT = 4.0
HORIZON = 15

# 72(t) interest-rate cap (120% mid-term AFR, annual compounding)
AFR_CAP_DEC2026 = 0.0591   # Rev. Rul. 2026-24 (Dec 2026); Rev. Rul. 2027-02 Jan 2027 = 5.90%
AFR_CAP_JAN2027 = 0.0590
SEPP_RATE_FLOOR = 0.05


def table_year(year):
    if year not in (2026, 2027):
        raise ValueError("year must be 2026 or 2027")
    return year


def scale(t, idx):
    """Projection factor for planning year t (1-based). t=1 is official."""
    return (1.0 + idx) ** (t - 1)


def bracket_tax(taxable, brackets):
    t = max(0.0, taxable)
    tax = 0.0
    for i, (lo, rate) in enumerate(brackets):
        if t <= lo:
            break
        hi = brackets[i + 1][0] if i + 1 < len(brackets) else float("inf")
        tax += (min(t, hi) - lo) * rate
    return tax


def marginal_rate(taxable, brackets):
    t = max(0.0, taxable)
    r = brackets[0][1]
    for lo, rate in brackets:
        if t > lo:
            r = rate
    return r


def table_for(year):
    return {
        "brackets": BRACKETS_2026 if year == 2026 else BRACKETS_2027,
        "std": STD_2026 if year == 2026 else STD_2027,
        "addl65": ADDL65_2026 if year == 2026 else ADDL65_2027,
        "ltcg": LTCG_2026 if year == 2026 else LTCG_2027,
        "fpl": FPL_2026 if year == 2026 else FPL_2027,
    }


def deduction_for(filing, age, year, t, idx):
    tb = table_for(year)
    sc = scale(t, idx)
    addl = tb["addl65"][filing] * (2 if filing == "mfj" else 1) if age >= 65 else 0.0
    return (tb["std"][filing] + addl) * sc


def fed_tax(ordinary, pref, deduction, filing, year, t=1, idx=0.0, tax_exempt=0.0):
    """Federal income tax + NIIT. ordinary and pref are in year-t dollars."""
    tb = table_for(year)
    sc = scale(t, idx)
    br = [(lo * sc, r) for lo, r in tb["brackets"][filing]]
    z0, z15 = tb["ltcg"][filing]
    z0 *= sc
    z15 *= sc
    ord_taxable = max(0.0, ordinary - deduction)
    total_taxable = max(0.0, ordinary + pref - deduction)
    pref_taxable = min(pref, max(0.0, total_taxable - ord_taxable))
    t_ord = bracket_tax(ord_taxable, br)
    g0 = min(pref_taxable, max(0.0, min(total_taxable, z0) - ord_taxable))
    g15 = min(pref_taxable - g0, max(0.0, min(total_taxable, z15) - max(ord_taxable, z0)))
    g20 = pref_taxable - g0 - g15
    pref_tax = 0.15 * g15 + 0.20 * g20
    magi = ordinary + pref + tax_exempt
    niit = NIIT_RATE * min(max(0.0, pref), max(0.0, ordinary + pref - NIIT_THRESHOLD[filing]))
    return dict(ord_taxable=ord_taxable, total_taxable=total_taxable,
                pref_taxable=pref_taxable, g0=g0, g15=g15, g20=g20,
                ord_tax=t_ord, pref_tax=pref_tax, niit=niit,
                total=t_ord + pref_tax + niit,
                marginal=marginal_rate(ord_taxable, br))


def irmaa_tier(magi, thresholds):
    if magi <= thresholds[0]:
        return 0
    for k in range(1, 4):
        if magi <= thresholds[k]:
            return k
    if magi < thresholds[4]:
        return 4
    return 5


def irmaa_for_premium_year(premium_year, filing, idx=0.025):
    """2026 / 2027 = official CMS.  After 2027 = projected from 2027 at idx."""
    if premium_year <= 2026:
        base = IRMAA_2026[filing]
        return dict(thresholds=list(base["thresholds"]), part_b=list(base["part_b"]),
                    part_d=list(base["part_d"]), projected=False)
    if premium_year == 2027:
        base = IRMAA_2027[filing]
        return dict(thresholds=list(base["thresholds"]), part_b=list(base["part_b"]),
                    part_d=list(base["part_d"]), projected=False)
    base = IRMAA_2027[filing]
    f = (1 + idx) ** (premium_year - 2027)
    return dict(thresholds=[round(x * f, 2) for x in base["thresholds"]],
                part_b=list(base["part_b"]), part_d=list(base["part_d"]),
                projected=True)


def irmaa_surcharge(tier, tables):
    if tier <= 0:
        return 0.0
    return (tables["part_b"][tier - 1] + tables["part_d"][tier - 1]) * 12


def fpl_for(year, hh, region=1.0):
    base, inc = FPL_2026 if year == 2026 else FPL_2027
    return (base + inc * (max(1, int(hh)) - 1)) * region


def rmd_age_for(age_in_start_year, start_year):
    birth = start_year - age_in_start_year
    if birth >= 1960:
        return 75
    if birth >= 1951:
        return 73
    return 72


# ---------------------------------------------------------------- 72(t) SEPP
def life_expectancy(age, table="single"):
    age = int(round(age))
    if table == "ult":
        if age >= 72:
            return ULT[min(age, 120)]
        # The Uniform Lifetime Table starts at 72; below that the Single Life
        # Table is the permitted table under Notice 2022-6 §3.02(a).
        return SINGLE_LIFE[max(0, min(age, 120))]
    return SINGLE_LIFE[max(0, min(age, 120))]


def sepp_rmd(balance, age, table="single"):
    return balance / life_expectancy(age, table)


def sepp_amortization(balance, age, rate, table="single"):
    n = life_expectancy(age, table)
    r = max(1e-9, rate)
    return balance * r / (1 - (1 + r) ** (-n))


def annuity_factor(age, rate):
    """Present value of $1/yr for life, 26 CFR 1.401(a)(9)-9(e) mortality."""
    age = int(round(age))
    p = 1.0
    af = 0.0
    for t in range(1, 121 - age):
        p *= (1 - MORT.get(age + t - 1, 0.4))
        af += p / (1 + rate) ** t
    return af


def sepp_annuitization(balance, age, rate):
    return balance / annuity_factor(age, rate)


def sepp_cap_rate(afr_120=AFR_CAP_DEC2026):
    return max(SEPP_RATE_FLOOR, afr_120)


def sepp_compliance(start_year, age_at_start):
    """Later of the 5th anniversary and age 59 1/2, as (years active, end year)."""
    active_years = int(-(-max(5.0, PENALTY_AGE - age_at_start) // 1))  # ceil
    end_year = start_year + active_years - 1
    return active_years, end_year


# ---------------------------------------------------------------- plan model
DEFAULTS = dict(
    year=2027, filing="single", age=48,
    spend0=58000.0, infl=0.025, growth=0.06, idx=0.025,
    other_ord=0.0, tax_exempt=0.0,
    cash0=40000.0, taxable0=420000.0, basis0=300000.0,
    roth_basis0=90000.0, roth_seasoned0=0.0, roth_unseasoned0=0.0, roth_earnings0=30000.0,
    pretax0=780000.0,
    sepp_on=0, sepp_bal0=0.0, sepp_annual=0.0, sepp_end_year=0,
    ladder_conv=0.0,
    aca_on=1, hh=1, region=1.0, subsidy=6000.0,
    guard=1,
    pretax_rate=0.22, capgain_rate=0.15,
)

# Order presets used by the 4 scenarios
ORDER_SEQUENCE = ["cash", "taxable", "roth_basis", "roth_conv", "pretax"]
ORDER_NAIVE = ["cash", "taxable", "pretax"]
ORDER_ROTH_FIRST = ["cash", "roth_basis", "roth_conv", "taxable", "pretax"]
ORDER_SEPP = ["cash", "taxable", "roth_basis", "roth_conv", "pretax"]


def _allocate(need, bal, gain_ratio, magi_pre, cliff, aca_active, guard, order, sepp_taken):
    """Waterfall. SEPP is mandatory first, then `order`, then pre-tax penalty."""
    rem = max(0.0, need)
    out = dict(sepp=0.0, cash=0.0, taxable=0.0, ltcg=0.0, roth_basis=0.0,
               roth_conv=0.0, pretax=0.0, surplus=0.0, shortfall=0.0)
    if sepp_taken > 0:
        out["sepp"] = min(sepp_taken, bal["sepp"])
        used = min(rem, out["sepp"])
        out["surplus"] = out["sepp"] - used
        rem -= used
    ltcg_so_far = 0.0
    for layer in order:
        if rem <= 1e-9:
            break
        if layer == "cash":
            x = min(rem, bal["cash"])
            out["cash"] += x
            rem -= x
        elif layer == "taxable":
            cap = bal["taxable"]
            if guard and aca_active and gain_ratio > 1e-12:
                magi_room = max(0.0, cliff - (magi_pre + ltcg_so_far))
                cap = min(cap, magi_room / gain_ratio)
            x = min(rem, cap)
            out["taxable"] += x
            out["ltcg"] += x * gain_ratio
            ltcg_so_far += x * gain_ratio
            rem -= x
        elif layer == "roth_basis":
            x = min(rem, bal["roth_basis"])
            out["roth_basis"] += x
            rem -= x
        elif layer == "roth_conv":
            x = min(rem, bal["roth_seasoned"])
            out["roth_conv"] += x
            rem -= x
        elif layer == "pretax":
            x = min(rem, bal["pretax"])
            out["pretax"] += x
            rem -= x
    out["shortfall"] = rem
    return out


def _year_tax(inp, t, age, ordinary, pref, pretax_taken, tax_exempt_t=None):
    filing = inp["filing"]
    ded = deduction_for(filing, age, inp["year"], t, inp["idx"])
    te = inp["tax_exempt"] if tax_exempt_t is None else tax_exempt_t
    ft = fed_tax(ordinary, pref, ded, filing, inp["year"], t, inp["idx"], te)
    penalty = (PENALTY_RATE * pretax_taken) if age < PENALTY_AGE else 0.0
    return dict(deduction=ded, fed=ft, penalty=penalty, total=ft["total"] + penalty,
                magi=ordinary + pref + te)


def run_sequence(inp=None, order=None, guard=None, use_sepp=None, ladder=None,
                 gross_mode=False):
    """Run the 15-year plan.

    gross_mode=False (main sheet): each year's need = spending + that year's tax
        (one-pass gross-up, computed by the helper pass).
    gross_mode=True (scenario compare): each year withdraws the same gross
        amount (spending need before tax) so strategies are like-for-like.
    """
    p = dict(DEFAULTS)
    if inp:
        p.update(inp)
    order = ORDER_SEQUENCE if order is None else order
    guard = p["guard"] if guard is None else guard
    use_sepp = p["sepp_on"] if use_sepp is None else use_sepp
    ladder = p["ladder_conv"] if ladder is None else ladder
    idx = p["idx"]
    g = p["growth"]

    bal = dict(cash=p["cash0"], taxable=p["taxable0"], basis=p["basis0"],
               roth_basis=p["roth_basis0"], roth_seasoned=p["roth_seasoned0"],
               roth_unseasoned=p["roth_unseasoned0"], roth_earnings=p["roth_earnings0"],
               pretax=p["pretax0"], sepp=p["sepp_bal0"])
    rows = []
    conv_hist = []  # ladder conversions by planning year index
    for t in range(1, HORIZON + 1):
        year = p["year"] + t - 1
        age = p["age"] + t - 1
        sc = scale(t, idx)
        spend = p["spend0"] * (1 + p["infl"]) ** (t - 1)
        other_ord = p["other_ord"] * (1 + p["infl"]) ** (t - 1)
        tax_exempt_t = p["tax_exempt"] * (1 + p["infl"]) ** (t - 1)
        gain_ratio = (1 - bal["basis"] / bal["taxable"]) if bal["taxable"] > 1e-9 else 0.0
        gain_ratio = max(0.0, min(1.0, gain_ratio))
        matured = conv_hist[t - 6] if t >= 6 else 0.0   # conversion from year t-5

        # ladder conversion (while still pre-59 1/2)
        conv = min(ladder, bal["pretax"]) if (age < PENALTY_AGE and ladder > 0) else 0.0
        pretax_avail = max(0.0, bal["pretax"] - conv)

        sepp_active = bool(use_sepp) and year <= p["sepp_end_year"] and bal["sepp"] > 1e-9
        sepp_taken = min(p["sepp_annual"], bal["sepp"]) if sepp_active else 0.0

        fpl_v = fpl_for(p["year"], p["hh"], p["region"]) * sc
        cliff = ACA_CLIFF_MULT * fpl_v
        aca_active = bool(p["aca_on"]) and age < MEDICARE_AGE
        magi_pre = other_ord + conv + sepp_taken + tax_exempt_t

        bal_avail = dict(cash=bal["cash"], taxable=bal["taxable"],
                         roth_basis=bal["roth_basis"],
                         roth_seasoned=bal["roth_seasoned"] + matured,
                         pretax=pretax_avail, sepp=bal["sepp"])

        # ---- gross-up: Aitken-accelerated fixed point on the tax bill.
        # Pass A (need = spend) -> T0, Pass B (need = spend + T0) -> T1,
        # Pass C (need = spend + T1) -> T2, extrapolate T*, then the final pass.
        def pass_tax(need_x):
            ax = _allocate(need_x, bal_avail, gain_ratio, magi_pre, cliff, aca_active,
                           guard, order, sepp_taken)
            ordx = other_ord + conv + ax["sepp"] + ax["pretax"]
            txx = _year_tax(p, t, age, ordx, ax["ltcg"], ax["pretax"], tax_exempt_t)
            return ax, txx

        a1, tx1 = pass_tax(spend)
        T0 = tx1["total"]
        a2, tx2 = pass_tax(spend + T0)
        T1 = tx2["total"]
        a3, tx3 = pass_tax(spend + T1)
        T2 = tx3["total"]
        if gross_mode:
            That = 0.0
            need = spend
        else:
            den = (T2 - T1) - (T1 - T0)
            if abs(den) > 1e-6 and T1 >= T0 - 1e-6:
                That = T0 - (T1 - T0) ** 2 / den
                if That < T2 - 1e-6 or That > T2 * 3 + 10:
                    That = T2
            else:
                That = T2
            need = spend + That

        # ---- final allocation
        a = _allocate(need, bal_avail, gain_ratio, magi_pre, cliff, aca_active,
                      guard, order, sepp_taken)
        ordinary = other_ord + conv + a["sepp"] + a["pretax"]
        pref = a["ltcg"]
        tx = _year_tax(p, t, age, ordinary, pref, a["pretax"], tax_exempt_t)
        magi = tx["magi"]
        pct_fpl = magi / fpl_v if fpl_v > 0 else 0.0
        cliff_cross = aca_active and magi > cliff + 0.01   # 1-cent tolerance: the guardrail lands exactly on the line
        sub_lost = p["subsidy"] * sc if cliff_cross else 0.0

        # IRMAA 2-year lookback
        prem_year = year + 2
        age_prem = age + 2
        irmaa_active = age_prem >= MEDICARE_AGE
        itab = irmaa_for_premium_year(prem_year, p["filing"], idx)
        tier = irmaa_tier(magi, itab["thresholds"]) if irmaa_active else 0
        surcharge = (irmaa_surcharge(tier, itab) * (2 if p["filing"] == "mfj" else 1)
                     if irmaa_active else 0.0)
        tier1_line = itab["thresholds"][0]

        # ---- balances roll forward
        cash_end = bal["cash"] - a["cash"] + a["surplus"]
        taxable_end = (bal["taxable"] - a["taxable"]) * (1 + g)
        basis_end = bal["basis"] - (a["taxable"] * bal["basis"] / bal["taxable"]
                                    if bal["taxable"] > 1e-9 else 0.0)
        basis_end = max(0.0, min(basis_end, taxable_end)) if taxable_end > 0 else 0.0
        roth_basis_end = bal["roth_basis"] - a["roth_basis"]
        roth_seasoned_end = bal["roth_seasoned"] - a["roth_conv"] + matured
        roth_unseasoned_end = bal["roth_unseasoned"] + conv - matured
        roth_total_start = (bal["roth_basis"] + bal["roth_seasoned"]
                            + bal["roth_unseasoned"] + bal["roth_earnings"])
        roth_earn_end = bal["roth_earnings"] + g * max(0.0, roth_total_start + conv - a["roth_basis"] - a["roth_conv"])
        pretax_end = max(0.0, bal["pretax"] - conv - a["pretax"]) * (1 + g)
        sepp_end = max(0.0, bal["sepp"] - a["sepp"]) * (1 + g)
        roth_total_end = roth_basis_end + roth_seasoned_end + roth_unseasoned_end + roth_earn_end

        row = dict(
            t=t, year=year, age=age, spend=spend, other_ord=other_ord,
            conv=conv, matured=matured,
            sepp_taken=a["sepp"], cash_used=a["cash"], taxable_sold=a["taxable"],
            ltcg=pref, roth_basis_used=a["roth_basis"], roth_conv_used=a["roth_conv"],
            pretax_used=a["pretax"], surplus=a["surplus"], shortfall=a["shortfall"],
            need=need, tax_grossup=tx1["total"],
            ordinary=ordinary, deduction=tx["deduction"], fed_tax=tx["fed"]["total"],
            ord_tax=tx["fed"]["ord_tax"], pref_tax=tx["fed"]["pref_tax"],
            niit=tx["fed"]["niit"], penalty=tx["penalty"], total_tax=tx["total"],
            marginal=tx["fed"]["marginal"], aca_active=aca_active,
            tax_passes=[T0, T1, T2, That],
            spend_after_tax=need - tx["total"],
            magi=magi, fpl=fpl_v, cliff=cliff, pct_fpl=pct_fpl,
            cliff_cross=cliff_cross, sub_lost=sub_lost,
            irmaa_active=irmaa_active, prem_year=prem_year, tier=tier,
            surcharge=surcharge, tier1_line=tier1_line,
            bal_start=dict(bal), cash_end=cash_end, taxable_end=taxable_end,
            basis_end=basis_end, roth_basis_end=roth_basis_end,
            roth_seasoned_end=roth_seasoned_end, roth_unseasoned_end=roth_unseasoned_end,
            roth_earn_end=roth_earn_end, roth_total_end=roth_total_end,
            pretax_end=pretax_end, sepp_end=sepp_end,
        )
        rows.append(row)
        conv_hist.append(conv)
        bal = dict(cash=cash_end, taxable=taxable_end, basis=basis_end,
                   roth_basis=roth_basis_end, roth_seasoned=roth_seasoned_end,
                   roth_unseasoned=roth_unseasoned_end, roth_earnings=roth_earn_end,
                   pretax=pretax_end, sepp=sepp_end)

    last = rows[-1]
    cash = last["cash_end"]
    taxable = last["taxable_end"]
    basis = last["basis_end"]
    roth = last["roth_total_end"]
    pretax = last["pretax_end"]
    sepp = last["sepp_end"]
    embedded_gain_tax = max(0.0, taxable - basis) * p["capgain_rate"]
    after_tax_wealth = (cash + taxable - embedded_gain_tax + roth
                        + (pretax + sepp) * (1 - p["pretax_rate"]))

    def depletion(key):
        ek = key + "_end"
        for r in rows:
            if r[ek] <= 1.0 and r["bal_start"][key] > 1.0:
                return r["t"]
        return 0

    bridge = [r for r in rows if r["age"] < PENALTY_AGE]
    summary = dict(
        subsidy_baseline=sum(p["subsidy"] * scale(r["t"], idx) for r in rows if r["aca_active"]),
        bridge_years=len(bridge),
        bridge_tax=sum(r["total_tax"] for r in bridge),
        bridge_penalty=sum(r["penalty"] for r in bridge),
        bridge_subsidy_lost=sum(r["sub_lost"] for r in bridge),
        bridge_cliff_years=sum(1 for r in bridge if r["cliff_cross"]),
        bridge_shortfall=sum(r["shortfall"] for r in bridge),
        bridge_pretax_tapped=sum(r["pretax_used"] for r in bridge),
        first_pretax_year=next((r["t"] for r in rows if r["pretax_used"] > 1e-6), 0),
        total_withdrawn=sum(r["cash_used"] + r["taxable_sold"] + r["roth_basis_used"]
                            + r["roth_conv_used"] + r["pretax_used"] + r["sepp_taken"]
                            for r in rows),
        total_add = sum(r["cash_used"] for r in rows),
        total_taxable=sum(r["taxable_sold"] for r in rows),
        total_ltcg=sum(r["ltcg"] for r in rows),
        total_roth_basis=sum(r["roth_basis_used"] for r in rows),
        total_roth_conv=sum(r["roth_conv_used"] for r in rows),
        total_sepp=sum(r["sepp_taken"] for r in rows),
        total_pretax=sum(r["pretax_used"] for r in rows),
        total_conv=sum(r["conv"] for r in rows),
        total_fed_tax=sum(r["fed_tax"] for r in rows),
        total_penalty=sum(r["penalty"] for r in rows),
        total_tax=sum(r["total_tax"] for r in rows),
        total_subsidy_lost=sum(r["sub_lost"] for r in rows),
        total_shortfall=sum(r["shortfall"] for r in rows),
        cliff_years=sum(1 for r in rows if r["cliff_cross"]),
        irmaa_tier_years=sum(1 for r in rows if r["tier"] > 0),
        first_year_tax=rows[0]["total_tax"],
        first_year_magi=rows[0]["magi"],
        first_year_withdrawn=rows[0]["cash_used"] + rows[0]["taxable_sold"]
        + rows[0]["roth_basis_used"] + rows[0]["roth_conv_used"]
        + rows[0]["pretax_used"] + rows[0]["sepp_taken"],
        first_year_penalty=rows[0]["penalty"],
        end_cash=cash, end_taxable=taxable, end_basis=basis, end_roth=roth,
        end_pretax=pretax, end_sepp=sepp,
        after_tax_wealth=after_tax_wealth,
        deplete_cash=depletion("cash"),
        deplete_taxable=depletion("taxable"),
        deplete_roth_basis=depletion("roth_basis"),
        deplete_roth_seasoned=depletion("roth_seasoned"),
        deplete_pretax=depletion("pretax"),
        deplete_sepp=depletion("sepp"),
    )
    return rows, summary


def run_scenario(inp, key):
    """4 like-for-like strategies (gross annual withdrawal, no gross-up).

    S1 As configured: the BRIDGE_INPUTS policy (ACA guard, ladder, SEPP on/off).
    S2 Taxable first, then 401(k) + penalty: no guard, no Roth.
    S3 72(t) SEPP bridge, no Roth: SEPP first, then taxable (guard), then 401(k).
    S4 Roth basis first: Roth basis and seasoned conversions before taxable.
    """
    p = dict(DEFAULTS); p.update(inp or {})
    if key == "sequence":
        rows, s = run_sequence(p, order=ORDER_SEQUENCE, guard=p["guard"],
                               use_sepp=p["sepp_on"], ladder=p["ladder_conv"], gross_mode=True)
        label = "Your sequence (as configured)"
    elif key == "naive":
        rows, s = run_sequence(p, order=ORDER_NAIVE, guard=0, use_sepp=0, ladder=0, gross_mode=True)
        label = "Taxable first, then 401(k) + penalty"
    elif key == "sepp":
        pp = dict(p)
        pp["sepp_on"] = 1
        if (pp.get("sepp_annual") or 0) <= 0 and pp.get("sepp_bal0", 0) > 0:
            pp["sepp_annual"] = round(sepp_amortization(pp["sepp_bal0"], pp["age"], AFR_CAP_DEC2026, "single"), 2)
        if not (pp.get("sepp_end_year") or 0):
            _, pp["sepp_end_year"] = sepp_compliance(pp["year"], pp["age"])
        rows, s = run_sequence(pp, order=ORDER_NAIVE, guard=1, use_sepp=1, ladder=0, gross_mode=True)
        label = "72(t) SEPP bridge (no Roth)"
    elif key == "roth_first":
        rows, s = run_sequence(p, order=ORDER_ROTH_FIRST, guard=0, use_sepp=0, ladder=0, gross_mode=True)
        label = "Roth basis first"
    else:
        raise ValueError(key)
    s = dict(s); s["key"] = key; s["label"] = label; s["sepp_available"] = bool(p["sepp_bal0"] > 0 and p["sepp_annual"] > 0)
    s["all_in_cost"] = s["total_tax"] + s["total_subsidy_lost"]
    s["subsidy_kept"] = s["subsidy_baseline"] - s["total_subsidy_lost"]
    s["score"] = s["after_tax_wealth"] + s["subsidy_kept"] - s["total_shortfall"]
    return rows, s


def rmd_projection(inp=None, years=15):
    """Pre-tax balance at the end of the bridge grows to RMD age (73/75)."""
    p = dict(DEFAULTS); p.update(inp or {})
    rows, s = run_sequence(p)
    end_year = p["year"] + HORIZON - 1
    end_age = p["age"] + HORIZON - 1
    bal = s["end_pretax"]
    rmd_age = rmd_age_for(p["age"], p["year"])
    # grow from end of year `end_year` to the RMD start year
    start_year = p["year"] + (rmd_age - p["age"])
    for _ in range(max(0, start_year - end_year)):
        bal *= (1 + p["growth"])
    out = []
    b = bal
    for k in range(years):
        age = rmd_age + k
        t_k = start_year + k - p["year"] + 1
        div = ULT[min(age, 120)]
        rmd = b / div
        ded = deduction_for(p["filing"], age, p["year"], t_k, p["idx"])
        ft = fed_tax(rmd, 0.0, ded, p["filing"], p["year"], t_k, p["idx"])
        out.append(dict(year=start_year + k, age=age, divisor=div, start_bal=b,
                        rmd=rmd, fed_tax=ft["total"], marginal=ft["marginal"],
                        eff=ft["total"] / rmd if rmd > 0 else 0.0,
                        end_bal=(b - rmd) * (1 + p["growth"])))
        b = out[-1]["end_bal"]
    summary = dict(rmd_age=rmd_age, start_year=start_year, balance_at_rmd=bal,
                   first_rmd=out[0]["rmd"], first_tax=out[0]["fed_tax"],
                   first_eff=out[0]["eff"], first_marginal=out[0]["marginal"],
                   total_rmds=sum(r["rmd"] for r in out),
                   total_tax=sum(r["fed_tax"] for r in out),
                   end_bal=out[-1]["end_bal"])
    return out, summary


# ---------------------------------------------------------------- personas
PERSONAS = [
    dict(key="A", name="Age 50 · single · ACA cliff",
         desc="Retires at 50 with a highly appreciated $1.1M taxable brokerage (basis $165k), "
              "$135k of Roth contribution basis and a $900k 401(k). Spends $78,000 a year and "
              "wants to stay under the 400% FPL ACA cliff until Medicare.",
         year=2027, filing="single", age=50, spend0=78000, infl=0.025, growth=0.06, idx=0.025,
         other_ord=0, tax_exempt=0, cash0=25000, taxable0=1100000, basis0=165000,
         roth_basis0=135000, roth_seasoned0=0, roth_unseasoned0=0, roth_earnings0=60000,
         pretax0=900000, sepp_on=0, sepp_bal0=0, sepp_annual=0, sepp_end_year=0,
         ladder_conv=0, aca_on=1, hh=1, region=1, subsidy=7200, guard=1,
         pretax_rate=0.22, capgain_rate=0.15),
    dict(key="B", name="Age 54 · MFJ · 72(t) SEPP bridge",
         desc="Couple, both 54. A separate $620k IRA runs a 72(t) SEPP (fixed amortization, "
              "5.91%) alongside a $520k taxable account, $180k of Roth money and a $500k 401(k). "
              "ACA family of 2, $12,000 subsidy.",
         year=2027, filing="mfj", age=54, spend0=95000, infl=0.025, growth=0.06, idx=0.025,
         other_ord=0, tax_exempt=0, cash0=60000, taxable0=520000, basis0=380000,
         roth_basis0=60000, roth_seasoned0=120000, roth_unseasoned0=0, roth_earnings0=40000,
         pretax0=500000, sepp_on=1, sepp_bal0=620000, sepp_annual=None, sepp_end_year=0,
         ladder_conv=0, aca_on=1, hh=2, region=1, subsidy=12000, guard=1,
         pretax_rate=0.22, capgain_rate=0.15),
    dict(key="C", name="Age 45 · single · Roth conversion ladder",
         desc="Retires at 45 with a 14.5-year bridge and retiree health coverage (no ACA credit). "
              "Converts $68,000 a year to Roth (top of the 12% bracket), spends taxable, Roth "
              "basis and in year 9 starts drawing the seasoned ladder.",
         year=2027, filing="single", age=45, spend0=52000, infl=0.025, growth=0.06, idx=0.025,
         other_ord=0, tax_exempt=0, cash0=25000, taxable0=380000, basis0=310000,
         roth_basis0=80000, roth_seasoned0=0, roth_unseasoned0=30000, roth_earnings0=15000,
         pretax0=900000, sepp_on=0, sepp_bal0=0, sepp_annual=0, sepp_end_year=0,
         ladder_conv=68000, aca_on=0, hh=1, region=1, subsidy=0, guard=1,
         pretax_rate=0.22, capgain_rate=0.15),
]


def persona_inputs(p):
    d = {k: p[k] for k in DEFAULTS if k in p}
    if d.get("sepp_annual") is None:
        # fixed amortization on the SEPP IRA at the 2026/2027 cap rate
        rate = sepp_cap_rate(AFR_CAP_DEC2026)
        d["sepp_annual"] = round(sepp_amortization(p["sepp_bal0"], p["age"], rate, "single"), 2)
        _, d["sepp_end_year"] = sepp_compliance(p["year"], p["age"])
    return d


if __name__ == "__main__":
    for p in PERSONAS:
        inp = persona_inputs(p)
        rows, s = run_sequence(inp)
        print("=" * 92)
        print(p["key"], p["name"])
        r = rows[0]
        print(f"  Y1 {r['year']} age {r['age']}: spend {r['spend']:,.0f} need {r['need']:,.2f} "
              f"(tax1 {r['tax_grossup']:,.2f})")
        print(f"     cash {r['cash_used']:,.2f} taxable {r['taxable_sold']:,.2f} (LTCG {r['ltcg']:,.2f}) "
              f"rothBasis {r['roth_basis_used']:,.2f} rothConv {r['roth_conv_used']:,.2f} "
              f"SEPP {r['sepp_taken']:,.2f} pretax {r['pretax_used']:,.2f} conv {r['conv']:,.2f} short {r['shortfall']:,.2f}")
        print(f"     ordinary {r['ordinary']:,.2f} pref {r['ltcg']:,.2f} ded {r['deduction']:,.2f} "
              f"fed {r['fed_tax']:,.2f} penalty {r['penalty']:,.2f} total {r['total_tax']:,.2f} "
              f"marg {r['marginal']*100:.0f}%")
        print(f"     MAGI {r['magi']:,.2f} FPL {r['fpl']:,.2f} = {r['pct_fpl']*100:.1f}% "
              f"cliff {r['cliff']:,.2f} cross={r['cliff_cross']} subLost {r['sub_lost']:,.2f} "
              f"tier {r['tier']} surcharge {r['surcharge']:,.2f}")
        print(f"  SUM wd {s['total_withdrawn']:,.0f} fed {s['total_fed_tax']:,.2f} "
              f"pen {s['total_penalty']:,.2f} subLost {s['total_subsidy_lost']:,.0f} "
              f"short {s['total_shortfall']:,.2f} cliffYrs {s['cliff_years']}")
        print(f"  BRIDGE yrs {s['bridge_years']} tax {s['bridge_tax']:,.2f} pen {s['bridge_penalty']:,.2f} "
              f"subLost {s['bridge_subsidy_lost']:,.0f} cliffYrs {s['bridge_cliff_years']} "
              f"short {s['bridge_shortfall']:,.0f} pretaxTapped {s['bridge_pretax_tapped']:,.0f} "
              f"firstPretaxYr {s['first_pretax_year']} subsidyBase {s['subsidy_baseline']:,.0f}")
        print(f"      end: cash {s['end_cash']:,.0f} taxable {s['end_taxable']:,.0f} "
              f"roth {s['end_roth']:,.0f} pretax {s['end_pretax']:,.0f} sepp {s['end_sepp']:,.0f} "
              f"afterTax {s['after_tax_wealth']:,.0f}")
        print(f"      deplete: cash {s['deplete_cash']} taxable {s['deplete_taxable']} "
              f"rothBasis {s['deplete_roth_basis']} rothConv {s['deplete_roth_seasoned']} "
              f"pretax {s['deplete_pretax']} sepp {s['deplete_sepp']}")
        for rr in rows[:6]:
            print(f"     y{rr['t']:>2} {rr['year']} age{rr['age']}: need {rr['need']:>10,.0f} | "
                  f"cash {rr['cash_used']:>8,.0f} tax {rr['taxable_sold']:>9,.0f} rb {rr['roth_basis_used']:>8,.0f} "
                  f"rc {rr['roth_conv_used']:>8,.0f} sepp {rr['sepp_taken']:>8,.0f} pt {rr['pretax_used']:>8,.0f} "
                  f"| conv {rr['conv']:>7,.0f} tax {rr['total_tax']:>8,.0f} MAGI {rr['magi']:>9,.0f} "
                  f"({rr['pct_fpl']*100:5.1f}% FPL) {'CLIFF' if rr['cliff_cross'] else ''} {'T%d' % rr['tier'] if rr['tier'] else ''}")
        for k in ("sequence", "naive", "sepp", "roth_first"):
            _, sc = run_scenario(inp, k)
            print(f"     scen {k:>10}: tax {sc['total_tax']:>10,.2f} (pen {sc['total_penalty']:>9,.2f}) "
                  f"subLost {sc['total_subsidy_lost']:>8,.0f} afterTax {sc['after_tax_wealth']:>11,.0f} "
                  f"score {sc['score']:>11,.0f} cost {sc['all_in_cost']:>10,.0f} short {sc['total_shortfall']:>8,.0f}")
        rm, rs = rmd_projection(inp)
        print(f"     RMD age {rs['rmd_age']} start {rs['start_year']} bal {rs['balance_at_rmd']:,.0f} "
              f"first RMD {rs['first_rmd']:,.2f} tax {rs['first_tax']:,.2f} eff {rs['first_eff']*100:.2f}% "
              f"totalRMD {rs['total_rmds']:,.0f}")
