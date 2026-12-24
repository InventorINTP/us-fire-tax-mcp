#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reference tax engine for the Roth Conversion Ladder Optimizer (Lite + Pro).

Every official figure below is sourced (see SOURCES). Projected figures are
computed from an explicit, editable indexing rate and flagged as projected.

SOURCES
-------
2026 federal brackets / standard deduction / LTCG thresholds:
    IRS Rev. Proc. 2025-32 (Oct 9, 2025) - IR-2025-103
2027 federal brackets / standard deduction / LTCG thresholds:
    IRS Rev. Proc. 2026-35 (Nov 5, 2026) - IR-2026-133
2026 / 2027 Medicare IRMAA thresholds, Part B & Part D IRMAA:
    CMS fact sheets (Nov 14, 2025 / Nov 17, 2026); SSA POMS HI 01101.010/.020
ACA 400% FPL: Form 8962 instructions (enhanced PTC expired after 2025; 400%
    hard cliff reinstated for tax years beginning after 2025); CMS APTC
    webinar. 2025 HHS guidelines (used for 2026 coverage): $15,650 + $5,500.
    2026 HHS guidelines (used for 2027 coverage): $15,960 + $5,680.
RMD: SECURE 2.0 §107 + final regs (89 FR 58886): age 73 (born 1951-1959),
    age 75 (born 1960+). Uniform Lifetime Table: IRS Pub. 590-B / 26 CFR
    1.401(a)(9)-9.
NIIT: IRC §1411 - 3.8% over $200,000 single / $250,000 MFJ (not indexed).
"""

# ---------------------------------------------------------------- 2026 tables
BRACKETS_2026 = {
    "single": [(0, 0.10), (12400, 0.12), (50400, 0.22), (105700, 0.24),
               (201775, 0.32), (256225, 0.35), (640600, 0.37)],
    "mfj": [(0, 0.10), (24800, 0.12), (100800, 0.22), (211400, 0.24),
            (403550, 0.32), (512450, 0.35), (768700, 0.37)],
}
STD_2026 = {"single": 16100, "mfj": 32200}
ADDL65_2026 = {"single": 2050, "mfj": 1650}  # mfj: per qualifying individual
LTCG_2026 = {"single": (49450, 545500), "mfj": (98900, 613700)}
IRMAA_2026 = {
    "single": dict(thresholds=[109000, 137000, 171000, 205000, 500000],
                   part_b=[81.20, 202.90, 324.60, 446.30, 487.00],
                   part_d=[14.50, 37.50, 60.40, 83.30, 91.00]),
    "mfj": dict(thresholds=[218000, 274000, 342000, 410000, 750000],
                part_b=[81.20, 202.90, 324.60, 446.30, 487.00],
                part_d=[14.50, 37.50, 60.40, 83.30, 91.00]),
}
FPL_2026 = (15650, 5500)  # 2025 HHS guidelines (2026 coverage)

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
FPL_2027 = (15960, 5680)  # 2026 HHS guidelines (2027 coverage)

NIIT_THRESHOLD = {"single": 200000, "mfj": 250000}
NIIT_RATE = 0.038
CAP_GAINS = 0.20

# Uniform Lifetime Table (26 CFR 1.401(a)(9)-9)
ULT = {72: 27.4, 73: 26.5, 74: 25.5, 75: 24.6, 76: 23.7, 77: 22.9, 78: 22.0,
       79: 21.1, 80: 20.2, 81: 19.4, 82: 18.5, 83: 17.7, 84: 16.8, 85: 16.0,
       86: 15.2, 87: 14.4, 88: 13.7, 89: 12.9, 90: 12.2, 91: 11.5, 92: 10.8,
       93: 10.1, 94: 9.5, 95: 8.9, 96: 8.4, 97: 7.8, 98: 7.3, 99: 6.8,
       100: 6.4, 101: 6.0, 102: 5.6, 103: 5.2, 104: 4.9, 105: 4.6,
       106: 4.3, 107: 4.1, 108: 3.9, 109: 3.7, 110: 3.5, 111: 3.4,
       112: 3.3, 113: 3.1, 114: 3.0, 115: 2.9, 116: 2.8, 117: 2.7,
       118: 2.5, 119: 2.3, 120: 2.0}

# Target-bracket ceilings, indexed by (filing, target)
def ceiling(filing: str, target: int, year: int) -> float:
    br = (BRACKETS_2026 if year == 2026 else BRACKETS_2027)[filing]
    order = [10, 12, 22, 24]
    idx = order.index(target)  # top of this bracket = lower bound of next one
    return float(br[idx + 1][0])


def bracket_tax(taxable: float, brackets) -> float:
    t = max(0.0, taxable)
    tax = 0.0
    for i, (lo, rate) in enumerate(brackets):
        if t <= lo:
            break
        hi = brackets[i + 1][0] if i + 1 < len(brackets) else float("inf")
        tax += (min(t, hi) - lo) * rate
    return tax


def marginal_rate(taxable: float, brackets) -> float:
    t = max(0.0, taxable)
    r = brackets[0][1]
    for lo, rate in brackets:
        if t > lo:
            r = rate
    return r


def fed_tax(ordinary: float, pref: float, deduction: float, filing: str, year: int,
            tax_exempt: float = 0.0):
    """Federal income tax + NIIT on ordinary + preferentially-taxed income."""
    br = (BRACKETS_2026 if year == 2026 else BRACKETS_2027)[filing]
    z0, z15 = (LTCG_2026 if year == 2026 else LTCG_2027)[filing]
    ord_taxable = max(0.0, ordinary - deduction)
    total_taxable = max(0.0, ordinary + pref - deduction)
    pref_taxable = min(pref, max(0.0, total_taxable - ord_taxable))
    t_ord = bracket_tax(ord_taxable, br)

    g0 = min(pref_taxable, max(0.0, min(total_taxable, z0) - ord_taxable))
    g15 = min(pref_taxable - g0, max(0.0, min(total_taxable, z15) - max(ord_taxable, z0)))
    g20 = pref_taxable - g0 - g15
    pref_tax = 0.15 * g15 + CAP_GAINS * g20

    magi = ordinary + pref + tax_exempt
    niit = NIIT_RATE * min(pref, max(0.0, magi - NIIT_THRESHOLD[filing]))
    return dict(
        ord_taxable=ord_taxable, total_taxable=total_taxable,
        pref_taxable=pref_taxable, g0=g0, g15=g15, g20=g20,
        ord_tax=t_ord, pref_tax=pref_tax, niit=niit,
        total=t_ord + pref_tax + niit,
        marginal=marginal_rate(ord_taxable, br),
    )


def irmaa_tier(magi: float, thresholds) -> int:
    """0 = standard premium, 1..5 = surcharge tiers."""
    if magi <= thresholds[0]:
        return 0
    for k in range(1, 4):
        if magi <= thresholds[k]:
            return k
    if magi < thresholds[4]:
        return 4
    return 5


def irmaa_for_premium_year(premium_year: int, filing: str, idx: float = 0.025):
    """Return IRMAA thresholds + surcharge amounts for a premium year.

    2026/2027 are official CMS tables. Years after 2027 are PROJECTED by
    scaling the 2027 thresholds at `idx` per year; surcharge amounts stay at
    the 2027 official level (conservative, not indexed).
    """
    if premium_year <= 2026:
        base = IRMAA_2026[filing]
        return dict(thresholds=list(base["thresholds"]),
                    part_b=list(base["part_b"]), part_d=list(base["part_d"]),
                    projected=False)
    if premium_year == 2027:
        base = IRMAA_2027[filing]
        return dict(thresholds=list(base["thresholds"]),
                    part_b=list(base["part_b"]), part_d=list(base["part_d"]),
                    projected=False)
    base = IRMAA_2027[filing]
    scale = (1 + idx) ** (premium_year - 2027)
    return dict(thresholds=[round(t * scale, 0) for t in base["thresholds"]],
                part_b=list(base["part_b"]), part_d=list(base["part_d"]),
                projected=True)


def irmaa_surcharge(tier: int, tables: dict) -> float:
    """Annual Part B + Part D IRMAA surcharge per person (0 for tier 0)."""
    if tier <= 0:
        return 0.0
    return (tables["part_b"][tier - 1] + tables["part_d"][tier - 1]) * 12


def fpl(year: int, hh: int, region: float = 1.0) -> float:
    base, inc = FPL_2026 if year == 2026 else FPL_2027
    h = max(1, int(hh))
    return (base + inc * (h - 1)) * region


def rmd_age_for(age_in_2027: int) -> int:
    birth = 2027 - age_in_2027
    if birth >= 1960:
        return 75
    if birth >= 1951:
        return 73
    return 72


def calc(year=2027, filing="single", age=50, pretax=1_000_000.0, ordinary=0.0,
         pref=0.0, target=12, hh=1, medicare=65, aca_on=False, subsidy=0.0,
         tax_exempt=0.0, idx=0.025, region=1.0, custom=None):
    """Single-year calculation matching the Lite calculator and the workbook."""
    if year not in (2026, 2027):
        raise ValueError("year must be 2026 or 2027")
    filing = filing.lower()
    std = (STD_2026 if year == 2026 else STD_2027)[filing]
    addl = (ADDL65_2026 if year == 2026 else ADDL65_2027)[filing]
    deduction = std + (addl * (2 if filing == "mfj" else 1) if age >= 65 else 0.0)

    ceil = ceiling(filing, target, year)
    taxable_before = max(0.0, ordinary - deduction)
    bracket_room = max(0.0, ceil + deduction - ordinary)
    max_conv_bracket = min(pretax, bracket_room)

    base = fed_tax(ordinary, pref, deduction, filing, year, tax_exempt)
    magi_before = ordinary + pref + tax_exempt

    # ---- ACA 400% FPL cliff (pre-Medicare only)
    aca_active = bool(aca_on) and age < medicare
    fpl_v = fpl(year, hh, region)
    cliff = 4.0 * fpl_v
    aca_room = max(0.0, cliff - magi_before) if aca_active else float("inf")

    # ---- IRMAA 2-year lookback
    premium_year = year + 2
    age_at_premium = age + 2
    irmaa_active = age_at_premium >= medicare
    itab = irmaa_for_premium_year(premium_year, filing, idx)
    th = itab["thresholds"]
    base_tier = irmaa_tier(magi_before, th)
    # Room before the NEXT IRMAA tier boundary (so the tier does not increase).
    next_bound = th[min(base_tier, 4)] if base_tier < 5 else float("inf")
    irmaa_room = max(0.0, next_bound - magi_before) if irmaa_active else float("inf")

    # ---- safe conversion = largest conversion inside every active guardrail
    safe = min(max_conv_bracket, aca_room, irmaa_room)
    safe = max(0.0, safe)

    conv = safe if custom is None else max(0.0, min(float(custom), max_conv_bracket))

    def evaluate(x):
        after = fed_tax(ordinary + x, pref, deduction, filing, year, tax_exempt)
        inc = after["total"] - base["total"]
        magi = magi_before + x
        tier = irmaa_tier(magi, th) if irmaa_active else 0
        aca_cross = aca_active and magi > cliff
        return dict(
            conv=x, after=after, tax=inc,
            marginal=marginal_rate(max(0.0, ordinary + x - deduction),
                                   (BRACKETS_2026 if year == 2026 else BRACKETS_2027)[filing]),
            eff=(inc / x if x > 0 else 0.0),
            magi=magi, tier=tier,
            irmaa_annual=(irmaa_surcharge(tier, itab) * (2 if filing == "mfj" else 1)
                          if irmaa_active else 0.0),
            aca_cross=aca_cross, aca_room=aca_room,
        )

    ev_safe = evaluate(safe)
    ev_conv = evaluate(conv)
    ev_bracket = evaluate(max_conv_bracket)

    return dict(
        year=year, filing=filing, age=age, pretax=pretax, ordinary=ordinary, pref=pref,
        target=target, hh=hh, medicare=medicare, aca_on=aca_on, subsidy=subsidy,
        tax_exempt=tax_exempt, idx=idx, region=region,
        deduction=deduction, ceiling=ceil, taxable_before=taxable_before,
        bracket_room=bracket_room, max_conv_bracket=max_conv_bracket,
        base=base, base_tier=base_tier,
        aca_active=aca_active, fpl=fpl_v, cliff=cliff, aca_room=aca_room,
        irmaa_active=irmaa_active, premium_year=premium_year, age_at_premium=age_at_premium,
        irmaa_tables=itab, base_surcharge=(irmaa_surcharge(base_tier, itab) * (2 if filing == "mfj" else 1)
                                           if irmaa_active else 0.0),
        irmaa_room=irmaa_room,
        safe=safe, ev_safe=ev_safe, ev_conv=ev_conv, ev_bracket=ev_bracket,
        marg_before=base["marginal"],
    )


# ------------------------------------------------------------------ personas
# Three end-to-end personas verified to the dollar in qa/ and documented in
# START_HERE + QA_REPORT.md. All use the 2027 official tables (workbook basis).
PERSONAS = [
    dict(
        key="A", name="Early retiree · age 50 · MFJ · ACA cliff",
        desc="Ages out of employer coverage, lives on a Marketplace silver plan with subsidies, "
             "wants to fill the 12% bracket without tripping the 400% FPL cliff.",
        year=2027, filing="mfj", age=50, pretax=1_200_000, ordinary=20_000, pref=10_000,
        target=12, hh=2, medicare=65, aca_on=True, subsidy=14_000, tax_exempt=0,
    ),
    dict(
        key="B", name="Pre-Medicare · age 63 · Single · IRMAA lookback",
        desc="Retiree health plan (no ACA credit), two years from Medicare, wants to fill the 22% "
             "bracket without triggering a 2029 IRMAA surcharge.",
        year=2027, filing="single", age=63, pretax=800_000, ordinary=40_000, pref=0,
        target=22, hh=1, medicare=65, aca_on=False, subsidy=0, tax_exempt=0,
    ),
    dict(
        key="C", name="High earner · age 58 · Single · 22%→24% before RMDs",
        desc="Still working, RMD age 75, converts the full 24% bracket room every year to shrink "
             "a $1.5M pre-tax balance and the 3.8% NIIT creep.",
        year=2027, filing="single", age=58, pretax=1_500_000, ordinary=150_000, pref=20_000,
        target=24, hh=1, medicare=65, aca_on=False, subsidy=0, tax_exempt=0,
    ),
]


def ladder_projection(r, years=10, growth=0.06):
    """Illustrative constant-conversion ladder from a calc() result."""
    conv = r["ev_conv"]["conv"]
    pretax = r["pretax"]
    rows = []
    for i in range(years):
        y = r["year"] + i
        start = pretax
        c = min(conv, start)
        end = (start - c) * (1 + growth)
        rows.append(dict(year=y, age=r["age"] + i, start=start, conv=c, end=end,
                         unlock=f"Jan 1, {y + 5}"))
        pretax = end
    return rows


if __name__ == "__main__":
    for p in PERSONAS:
        r = calc(**{k: p[k] for k in ("year", "filing", "age", "pretax", "ordinary", "pref",
                                       "target", "hh", "medicare", "aca_on", "subsidy")})
        print("=" * 78)
        print(p["key"], p["name"])
        print(f"  deduction={r['deduction']:,.0f} ceiling={r['ceiling']:,.0f} bracket_room={r['bracket_room']:,.0f} "
              f"max_conv_bracket={r['max_conv_bracket']:,.0f}")
        print(f"  ACA active={r['aca_active']} fpl={r['fpl']:,.0f} cliff={r['cliff']:,.0f} room={r['aca_room'] if r['aca_room']!=float('inf') else 'n/a'}")
        print(f"  IRMAA active={r['irmaa_active']} premium_year={r['premium_year']} tables(th)={r['irmaa_tables']['thresholds']} projected={r['irmaa_tables']['projected']}")
        print(f"  IRMAA room={r['irmaa_room'] if r['irmaa_room']!=float('inf') else 'n/a'}")
        print(f"  SAFE={r['safe']:,.2f}  conv={r['ev_conv']['conv']:,.2f}")
        e = r["ev_conv"]
        print(f"  tax_on_conv={e['tax']:,.2f} eff={e['eff']*100:.2f}% marginal={e['marginal']*100:.0f}% "
              f"ord_tax={e['after']['ord_tax']:,.2f} pref_tax={e['after']['pref_tax']:,.2f} niit={e['after']['niit']:,.2f}")
        print(f"  base tax={r['base']['total']:,.2f}  after tax={e['after']['total']:,.2f}")
        print(f"  MAGI after={e['magi']:,.2f} tier={e['tier']} surcharge={e['irmaa_annual']:,.2f} ACA cross={e['aca_cross']}")
        eb = r["ev_bracket"]
        print(f"  [bracket-fill only] conv={eb['conv']:,.0f} tax={eb['tax']:,.2f} eff={eb['eff']*100:.2f}% tier={eb['tier']} aca_cross={eb['aca_cross']}")
        print(f"  RMD age (from 2027 age) = {rmd_age_for(r['age'])}")
