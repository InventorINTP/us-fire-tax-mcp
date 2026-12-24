#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reference engine for the Roth Basis & 5-Year Clock Ledger (Lite + Pro).

This module is the single source of truth for every number in the Lite
calculator, the Pro workbook and the QA harness. The workbook's live formulas
and the Lite's JavaScript mirror the functions below.

SOURCES (verified 2026-12-24)
-----------------------------
* IRS Publication 590-B (2025), Chapter 2 - Roth IRAs:
    - Ordering Rules for Distributions: 1. Regular contributions; 2. Conversion
      and rollover contributions, first-in first-out by tax year (taxable
      portion first, then nontaxable portion); 3. Earnings on contributions.
    - What Are Qualified Distributions: 5-year period beginning with the first
      tax year for which a contribution was made to any Roth IRA, plus age
      59-1/2, disability, death, or first-time homebuyer ($10,000 lifetime).
    - Additional Tax on Early Distributions: a separate 5-year period applies
      to each conversion and rollover, starting January 1 of the tax year of
      the conversion; the 10% additional tax applies only to the portion of
      the conversion that had to be included in income (the recapture amount).
    - IRS example (Pub. 590-B): a conversion made February 25, 2026 has a
      5-year period that begins January 1, 2026 (not February 25), while a
      regular contribution for 2025 made the same day begins January 1, 2025.
* 26 CFR 1.408A-6 Q&A-2 (5-taxable-year period for qualified distributions),
  Q&A-5 (10% additional tax on conversion contributions, separately determined
  per conversion, taxable portion only), Q&A-8 and Q&A-9 (ordering rules:
  regular -> conversions FIFO -> earnings; taxable portion of a conversion
  first; annual aggregation; rollovers from other Roth IRAs disregarded).
* 26 CFR 1.408A-10 Q&A-3, Q&A-4 (rollovers from a designated Roth account to
  a Roth IRA: the investment-in-the-contract portion is treated as a regular
  contribution for ordering; the 5-year clock for qualified distributions
  begins with the earlier of the Roth IRA first year or the rollover year).
* IRC 408A(d)(2)(B) (5-year period), 408A(d)(3)(F) (conversion recapture),
  408A(d)(4) (ordering), IRC 72(t) (10% additional tax and exceptions).
* Instructions for Form 8606 (2026), Part III: line 22 basis in regular Roth
  contributions; line 24 basis in conversions and rollovers from qualified
  plans; lines 25a-25c nonqualified distributions.
* IRS Notice 2026-66 / IR-2026-136 (2027: IRA limit $7,500, catch-up $1,100;
  Roth IRA MAGI phase-out $158,000-$173,000 single, $250,000-$260,000 MFJ).
* IRS Notice 2025-67 / IR-2025-111 (2026: $7,500 / $1,100; phase-out
  $153,000-$168,000 single, $242,000-$252,000 MFJ).
* IRS Publication 590-A, "How Much Can Be Contributed" table (limit history
  1997-2025).
* IRS Topic No. 557 and Instructions for Form 5329 (2026) Part I: the
  exception list to the 10% additional tax.

HONEST LIMITS
-------------
* Federal rules only. State tax is not modeled.
* Calendar-year taxpayer; the whole tax year is treated as a single period.
  The 5-taxable-year periods begin January 1 of the year of the contribution
  or conversion and end December 31 of the fifth year. A conversion made in
  December of 2027 resets on January 1 of 2027's clock; a withdrawal in the
  calendar year in which you turn 59-1/2 is treated as age 59-1/2.
* Contributions and conversions of a year are assumed to be made before any
  withdrawal entered for that same year (annual aggregation, 26 CFR
  1.408A-6 A-9).
* No growth is modeled inside the ledger: you enter the Roth balance as of
  December 31 of the analysis year, and the earnings bucket is
  MAX(0, balance - remaining basis).
* Excess contributions, recharacterizations, excess-contribution corrections,
  qualified charitable distributions, divorce transfers and inherited Roth
  IRAs are out of scope.
* A rollover from another Roth IRA is disregarded for ordering (as the rules
  require); only enter designated Roth (Roth 401(k)) rollovers in the
  dedicated column.
* Educational planning tool, not tax advice.
"""

START_YEAR = 1998
END_YEAR = 2037
YEARS = list(range(START_YEAR, END_YEAR + 1))
N_YEARS = len(YEARS)

PENALTY_RATE = 0.10
FIVE_YEARS = 5
FTHB_CAP = 10000.0
BIRTH_CAP = 5000.0

EXCEPTIONS = [
    "None",
    "Disability",
    "First-time homebuyer",
    "SEPP (72(t))",
    "Medical expenses > 7.5% AGI",
    "Unemployed health insurance",
    "Higher education",
    "IRS levy",
    "Qualified reservist",
    "Terminal illness",
    "Birth or adoption",
    "Domestic abuse victim",
    "Emergency personal expense",
    "Disaster recovery",
]

# Exceptions that also make a distribution a "qualified distribution" for the
# earnings layer once the 5-year clock is met (IRC 408A(d)(2)(A)).
QUALIFYING_PURPOSE = {"Disability", "First-time homebuyer"}

# ---------------------------------------------------------------- limits (reference)
# year -> (limit under 50, catch-up 50+)   IRS Pub. 590-A / Notices
LIMITS = {
    1998: (2000, 0), 1999: (2000, 0), 2000: (2000, 0), 2001: (2000, 0),
    2002: (3000, 500), 2003: (3000, 500), 2004: (3000, 500), 2005: (4000, 500),
    2006: (4000, 1000), 2007: (4000, 1000), 2008: (5000, 1000), 2009: (5000, 1000),
    2010: (5000, 1000), 2011: (5000, 1000), 2012: (5000, 1000), 2013: (5500, 1000),
    2014: (5500, 1000), 2015: (5500, 1000), 2016: (5500, 1000), 2017: (5500, 1000),
    2018: (5500, 1000), 2019: (6000, 1000), 2020: (6000, 1000), 2021: (6000, 1000),
    2022: (6000, 1000), 2023: (6500, 1000), 2024: (7000, 1000), 2025: (7000, 1000),
    2026: (7500, 1100), 2027: (7500, 1100),
}

ROTH_PHASEOUT = {
    2026: dict(single=(153000, 168000), mfj=(242000, 252000), mfs=(0, 10000)),
    2027: dict(single=(158000, 173000), mfj=(250000, 260000), mfs=(0, 10000)),
}


# ---------------------------------------------------------------- ledger helpers
def new_ledger():
    return [dict(year=y, regular=0.0, conv_tax=0.0, conv_non=0.0, roll401k=0.0, withdrawal=0.0)
            for y in YEARS]


def set_entry(ledger, year, regular=0.0, conv_tax=0.0, conv_non=0.0, roll401k=0.0, withdrawal=0.0):
    year = int(year)
    for row in ledger:
        if row["year"] == year:
            row.update(regular=float(regular), conv_tax=float(conv_tax), conv_non=float(conv_non),
                       roll401k=float(roll401k), withdrawal=float(withdrawal))
            return row
    raise ValueError(f"year {year} outside {START_YEAR}-{END_YEAR}")


def build_ledger(entries):
    """entries: iterable of (year, {regular, conv_tax, conv_non, roll401k, withdrawal})."""
    led = new_ledger()
    for item in entries:
        y, kw = item
        set_entry(led, y, **kw)
    return led


def turns_59_5_year(birth_year, birth_month):
    """Calendar tax year in which the taxpayer reaches age 59-1/2."""
    return int(birth_year) + (59 if int(birth_month) <= 6 else 60)


def first_roth_year(ledger):
    ys = [r["year"] for r in ledger
          if (r["regular"] + r["conv_tax"] + r["conv_non"] + r["roll401k"]) > 0]
    return min(ys) if ys else 0


# ---------------------------------------------------------------- core analysis
def analyze(profile, ledger):
    """Apply the IRS ordering rules year by year and report the state at the
    end of profile['tax_year']."""
    tax_year = int(profile["tax_year"])
    birth_year = int(profile["birth_year"])
    birth_month = int(profile["birth_month"])
    balance = float(profile.get("roth_balance", 0.0))
    y595 = turns_59_5_year(birth_year, birth_month)
    fy = first_roth_year(ledger)
    clock_year = (fy + FIVE_YEARS) if fy > 0 else 0
    qual_from = max(clock_year, y595) if fy > 0 else y595

    # per-lot metadata
    lot = {}
    cum = 0.0
    for r in ledger:
        y = r["year"]
        size = r["conv_tax"] + r["conv_non"]
        lot[y] = dict(year=y, taxable=r["conv_tax"], non=r["conv_non"], size=size, before=cum)
        cum += size

    rows = []
    prev_reg_used = prev_K = prev_earn = 0.0
    cum_reg = cum_ct = cum_cn = cum_w = 0.0

    for r in ledger:
        y = r["year"]
        cum_reg += r["regular"] + r["roll401k"]
        cum_ct += r["conv_tax"]
        cum_cn += r["conv_non"]
        cum_w += r["withdrawal"]
        cum_conv = cum_ct + cum_cn

        reg_used = min(cum_w, cum_reg)
        reg_rem = cum_reg - reg_used
        K = min(max(0.0, cum_w - cum_reg), cum_conv)
        earn_used = max(0.0, cum_w - cum_reg - cum_conv)

        from_reg = reg_used - prev_reg_used
        from_conv = K - prev_K
        from_earn = earn_used - prev_earn

        tax_matured = tax_young = tax_consumed_cum = 0.0
        for c in YEARS:
            if c > y:
                break
            L = lot[c]
            if L["size"] <= 0:
                continue
            cons_t = min(max(0.0, K - L["before"]), L["size"])
            cons_p = min(max(0.0, prev_K - L["before"]), L["size"])
            tt = min(cons_t, L["taxable"]) - min(cons_p, L["taxable"])
            tax_consumed_cum += min(cons_t, L["taxable"])
            if y >= c + FIVE_YEARS:
                tax_matured += tt
            else:
                tax_young += tt
        from_conv_non = from_conv - tax_matured - tax_young

        penalty_conv = PENALTY_RATE * tax_young if y < y595 else 0.0
        qualified = (fy > 0) and (y >= clock_year) and (y >= y595)
        earnings_taxable = from_earn if not qualified else 0.0
        penalty_earn = PENALTY_RATE * earnings_taxable if y < y595 else 0.0
        total_penalty = penalty_conv + penalty_earn

        conv_rem_tax = cum_ct - tax_consumed_cum
        conv_rem_total = cum_conv - K
        conv_rem_non = conv_rem_total - conv_rem_tax
        basis_rem = reg_rem + conv_rem_total

        rows.append(dict(
            year=y, age=y - birth_year,
            regular=r["regular"] + r["roll401k"], conv_tax=r["conv_tax"], conv_non=r["conv_non"],
            withdrawal=r["withdrawal"],
            cum_regular=cum_reg, cum_conv=cum_conv, cum_withdraw=cum_w,
            reg_used=reg_used, reg_rem=reg_rem, K=K,
            from_regular=from_reg, from_conv=from_conv,
            from_conv_tax_matured=tax_matured, from_conv_tax_young=tax_young,
            from_conv_non=from_conv_non, from_earnings=from_earn,
            penalty_conv=penalty_conv, earnings_taxable=earnings_taxable,
            penalty_earn=penalty_earn, total_penalty=total_penalty,
            qualified=qualified,
            conv_rem_tax=conv_rem_tax, conv_rem_non=conv_rem_non,
            conv_rem_total=conv_rem_total, basis_rem=basis_rem,
        ))
        prev_reg_used, prev_K, prev_earn = reg_used, K, earn_used

    rowY = next(r for r in rows if r["year"] == tax_year)
    K_Y = rowY["K"]

    age_ok = tax_year >= y595
    lots = []
    blocked = False
    for r in ledger:
        y = r["year"]
        L = lot[y]
        if L["size"] <= 0:
            continue
        cons = min(max(0.0, K_Y - L["before"]), L["size"]) if y <= tax_year else 0.0
        rem_total = (L["size"] - cons) if y <= tax_year else 0.0
        rem_tax = (L["taxable"] - min(cons, L["taxable"])) if y <= tax_year else 0.0
        rem_non = rem_total - rem_tax
        matured = (y + FIVE_YEARS) <= tax_year
        if y > tax_year:
            status = "Planned"
            avail = 0.0
        elif rem_total <= 0.005:
            status = "Used"
            avail = 0.0
        elif matured:
            status = "Matured"
            avail = rem_total
        elif age_ok:
            # Once you reach 59-1/2 the 10% penalty does not apply to
            # conversion principal, so the 5-year conversion clock stops mattering.
            status = "59\u00bd \u00b7 no penalty"
            avail = rem_total
        elif (not blocked) and rem_tax <= 0.005:
            status = "Available now"
            avail = rem_total
        else:
            blocked = True
            status = "Locked"
            avail = 0.0
        locked = blocked and (not matured) and (not age_ok) and rem_total > 0.005 and y <= tax_year
        lots.append(dict(
            year=y, taxable=L["taxable"], non=L["non"], size=L["size"],
            cons=cons, rem_total=rem_total, rem_tax=rem_tax, rem_non=rem_non,
            matured=matured, status=status, avail=avail, locked=locked,
            unlock_year=y + FIVE_YEARS, period_start=f"Jan 1, {y}",
            period_end=f"Dec 31, {y + FIVE_YEARS - 1}",
            unlock_date=f"Jan 1, {y + FIVE_YEARS}",
            penalty_if_cashed_now=(PENALTY_RATE * rem_tax if (y + FIVE_YEARS > tax_year and tax_year < y595) else 0.0),
        ))

    regular_rem_Y = rowY["reg_rem"]
    conv_rem_tax_Y = rowY["conv_rem_tax"]
    conv_rem_non_Y = rowY["conv_rem_non"]
    conv_rem_total_Y = rowY["conv_rem_total"]
    basis_rem_Y = rowY["basis_rem"]
    earnings_pool = max(0.0, balance - basis_rem_Y)

    matured_conv = sum(L["avail"] for L in lots if L["status"] == "Matured")
    nontax_avail = sum(L["avail"] for L in lots if L["status"] == "Available now")
    age595_avail = sum(L["avail"] for L in lots if L["status"].startswith("59\u00bd"))
    avail_conv = sum(L["avail"] for L in lots)
    locked_conv = sum(L["rem_total"] for L in lots if L["locked"])
    clock_met = (fy > 0) and (tax_year >= clock_year)
    qualified_now = clock_met and (tax_year >= y595)
    available_now = regular_rem_Y + avail_conv + (earnings_pool if qualified_now else 0.0)

    upcoming = [dict(year=L["year"], unlock_year=L["unlock_year"], unlock_date=L["unlock_date"],
                     amount=L["rem_total"], taxable=L["rem_tax"])
                for L in lots if L["locked"]]
    upcoming.sort(key=lambda d: (d["unlock_year"], d["year"]))

    ledger_penalty = sum(r["total_penalty"] for r in rows)
    ledger_earn_taxable = sum(r["earnings_taxable"] for r in rows)

    return dict(
        tax_year=tax_year, birth_year=birth_year, birth_month=birth_month, age=tax_year - birth_year,
        y595=y595, first_roth_year=fy, clock_year=clock_year, qual_from=qual_from,
        clock_met=clock_met, qualified_now=qualified_now, earnings_qualified_now=qualified_now,
        balance=balance, earnings_pool=earnings_pool,
        rows=rows, lots=lots,
        regular_rem=regular_rem_Y, conv_rem_tax=conv_rem_tax_Y, conv_rem_non=conv_rem_non_Y,
        conv_rem_total=conv_rem_total_Y, basis_rem=basis_rem_Y,
        age_ok=age_ok, matured_conv=matured_conv, nontax_avail=nontax_avail,
        age595_avail=age595_avail, avail_conv=avail_conv,
        locked_conv=locked_conv, available_now=available_now,
        upcoming=upcoming,
        next_unlock=(upcoming[0] if upcoming else None),
        ledger_penalty=ledger_penalty, ledger_earn_taxable=ledger_earn_taxable,
        K=K_Y,
    )


# ---------------------------------------------------------------- withdrawal simulator
def simulate(A, amount, exception="None", fthb_used=0.0, birth_used=0.0, marginal=0.22):
    """Simulate an extra withdrawal at the end of the analysis year of `A`."""
    amt = max(0.0, float(amount))
    exc = exception or "None"
    tax_year = A["tax_year"]
    y595 = A["y595"]
    age_ok = tax_year >= y595

    from_regular = min(amt, A["regular_rem"])
    need = amt - from_regular
    from_tax_matured = from_tax_locked = from_non = 0.0
    for L in A["lots"]:
        if need <= 0:
            break
        if L["rem_total"] <= 0:
            continue
        take = min(need, L["rem_total"])
        t_tax = min(take, L["rem_tax"])
        t_non = take - t_tax
        if L["matured"]:
            from_tax_matured += t_tax
        else:
            from_tax_locked += t_tax
        from_non += t_non
        need -= take
    from_earnings = min(need, A["earnings_pool"])
    shortfall = max(0.0, need - from_earnings)

    # ---- earnings: qualified distribution?
    if not A["clock_met"]:
        qual_earn_cap = 0.0
    elif age_ok or exc == "Disability":
        qual_earn_cap = from_earnings
    elif exc == "First-time homebuyer":
        qual_earn_cap = min(max(0.0, FTHB_CAP - float(fthb_used)), from_earnings)
    else:
        qual_earn_cap = 0.0
    earnings_taxable = max(0.0, from_earnings - qual_earn_cap)

    # ---- 10% additional tax base
    conv_pen_base = from_tax_locked if not age_ok else 0.0
    earn_pen_base = earnings_taxable if not age_ok else 0.0
    pen_base = conv_pen_base + earn_pen_base

    if exc == "None":
        cap = 0.0
    elif exc == "First-time homebuyer":
        cap = max(0.0, FTHB_CAP - float(fthb_used))
    elif exc == "Birth or adoption":
        cap = max(0.0, BIRTH_CAP - float(birth_used))
    elif exc in QUALIFYING_PURPOSE or exc in EXCEPTIONS:
        cap = 1e12
    else:
        cap = 0.0

    penalty_base_after = max(0.0, pen_base - cap)
    penalty = PENALTY_RATE * penalty_base_after
    income_tax = earnings_taxable * float(marginal)
    total_cost = penalty + income_tax
    net = amt - total_cost

    return dict(
        amount=amt, exception=exc,
        from_regular=from_regular, from_conv_matured=from_tax_matured,
        from_conv_locked=from_tax_locked, from_conv_non=from_non,
        from_earnings=from_earnings, shortfall=shortfall,
        qualified_earnings=qual_earn_cap, earnings_taxable=earnings_taxable,
        penalty_base=pen_base, exception_cap=cap, penalty_base_after=penalty_base_after,
        penalty=penalty, income_tax=income_tax, total_cost=total_cost, net=net,
        cost_pct=(total_cost / amt if amt > 0 else 0.0),
        max_zero_cost=A["available_now"],
        age_ok=age_ok, clock_met=A["clock_met"],
        tax_free=max(0.0, amt - earnings_taxable - from_tax_locked - shortfall),
    )


def verdict(A):
    """One-line plain-language verdict for the analysis year."""
    nxt = A["next_unlock"]
    if A["first_roth_year"] == 0:
        return "No Roth contributions in the ledger yet. Enter at least one year to start the clocks."
    if A["qualified_now"]:
        head = (f"Qualified: the 5-year clock (met {A['clock_year']}) and age 59\u00bd ({A['y595']}) are both passed, "
                f"so earnings come out tax-free.")
    elif A["clock_met"]:
        head = (f"Earnings clock met ({A['clock_year']}), but age 59\u00bd arrives in {A['y595']}: "
                f"earnings are taxable until then.")
    else:
        head = (f"Earnings clock completes {A['clock_year']} and age 59\u00bd arrives in {A['y595']}: "
                f"earnings are taxable until {A['qual_from']}.")
    if nxt:
        tail = (f" ${A['available_now']:,.0f} is available now with $0 tax and $0 penalty; "
                f"the next conversion lot ($ {nxt['amount']:,.0f}) unlocks {nxt['unlock_date']}.").replace("$ ", "$")
    else:
        tail = f" ${A['available_now']:,.0f} is available now with $0 tax and $0 penalty; nothing is locked.".replace("$ ", "$")
    return head + tail


# ---------------------------------------------------------------- personas
def build_personas():
    A = dict(
        key="A", name="Backdoor Roth saver · age 37 · single",
        desc=("Regular contributions 2013-2021, backdoor Roth conversions 2022-2027 (all nontaxable "
              "after-tax basis) and one $4,000 withdrawal in 2026."),
        profile=dict(tax_year=2027, birth_year=1990, birth_month=4, roth_balance=124000.0, marginal_rate=0.22),
        entries=[(2013, dict(regular=5500)), (2014, dict(regular=5500)), (2015, dict(regular=5500)),
                 (2016, dict(regular=5500)), (2017, dict(regular=5500)), (2018, dict(regular=5500)),
                 (2019, dict(regular=6000)), (2020, dict(regular=6000)), (2021, dict(regular=6000)),
                 (2022, dict(conv_non=6000)), (2023, dict(conv_non=6500)), (2024, dict(conv_non=7000)),
                 (2025, dict(conv_non=7000)), (2026, dict(conv_non=7500, withdrawal=4000)),
                 (2027, dict(conv_non=7500))],
    )
    B = dict(
        key="B", name="FIRE bridge · age 51 · Roth conversion ladder",
        desc=("Regular contributions 2008-2015, then taxable Roth conversions 2021-2027. "
              "Spent the regular contributions and the 2021 lot; the 2023 lot is still inside its 5-year clock."),
        profile=dict(tax_year=2027, birth_year=1976, birth_month=9, roth_balance=520000.0, marginal_rate=0.22),
        entries=[(2008, dict(regular=5000)), (2009, dict(regular=5000)), (2010, dict(regular=5000)),
                 (2011, dict(regular=5000)), (2012, dict(regular=5000)), (2013, dict(regular=5500)),
                 (2014, dict(regular=5500)), (2015, dict(regular=5500)),
                 (2021, dict(conv_tax=50000)), (2022, dict(conv_tax=45000)), (2023, dict(conv_tax=40000)),
                 (2024, dict(conv_tax=35000)), (2025, dict(conv_tax=30000)),
                 (2026, dict(conv_tax=30000, withdrawal=40000)),
                 (2027, dict(conv_tax=30000, withdrawal=42000))],
    )
    C = dict(
        key="C", name="Late starter · age 58 · big 2027 conversion",
        desc=("Regular contributions 2021-2027 and large taxable conversions in 2026 and 2027. "
              "Turns 59-1/2 in 2029, which switches off the conversion penalty for good."),
        profile=dict(tax_year=2027, birth_year=1969, birth_month=11, roth_balance=285000.0, marginal_rate=0.22),
        entries=[(2021, dict(regular=7000)), (2022, dict(regular=7000)), (2023, dict(regular=7500)),
                 (2024, dict(regular=8000)), (2025, dict(regular=8000)),
                 (2026, dict(regular=8600, conv_tax=90000)),
                 (2027, dict(regular=8600, conv_tax=100000, withdrawal=20000))],
    )
    for p in (A, B, C):
        p["ledger"] = build_ledger(p["entries"])
    return [A, B, C]


PERSONAS = build_personas()


def persona_inputs(p):
    """(profile, ledger) for a persona dict."""
    return dict(p["profile"]), p["ledger"]


# ---------------------------------------------------------------- test scenarios
# Each scenario is a small edit of a persona: profile overrides, ledger edits
# (or a cleared ledger) and one withdrawal to test in PENALTY_CHECK.
def scenario_defs():
    return [
        dict(id="S1", name="Persona A default · backdoor saver", base="A",
             profile={}, ledger={}, clear=False, sim=dict(amount=50000, exception="None")),
        dict(id="S2", name="Persona B default · FIRE bridge", base="B",
             profile={}, ledger={}, clear=False, sim=dict(amount=50000, exception="None")),
        dict(id="S3", name="Persona C default · late starter", base="C",
             profile={}, ledger={}, clear=False, sim=dict(amount=50000, exception="None")),
        dict(id="S4", name="Persona B · $100k test hits the locked 2023/2024 lots", base="B",
             profile={}, ledger={}, clear=False, sim=dict(amount=100000, exception="None")),
        dict(id="S5", name="Persona B in 2028 · the 2023 lot just matured", base="B",
             profile=dict(tax_year=2028), ledger={}, clear=False, sim=dict(amount=100000, exception="None")),
        dict(id="S6", name="Persona B in 2029 · two more lots matured, $0 cost", base="B",
             profile=dict(tax_year=2029), ledger={}, clear=False, sim=dict(amount=100000, exception="None")),
        dict(id="S7", name="Persona C in 2029 · turns 59½, conversion penalty switches off", base="C",
             profile=dict(tax_year=2029), ledger={}, clear=False, sim=dict(amount=100000, exception="None")),
        dict(id="S8", name="Persona B in 2030 · $250k reaches earnings under 59½", base="B",
             profile=dict(tax_year=2030), ledger={}, clear=False, sim=dict(amount=250000, exception="None")),
        dict(id="S9", name="Persona C · first-time homebuyer $10,000 cap", base="C",
             profile={}, ledger={}, clear=False,
             sim=dict(amount=60000, exception="First-time homebuyer", fthb_used=0)),
        dict(id="S10", name="Persona C · disability waives the penalty", base="C",
             profile={}, ledger={}, clear=False, sim=dict(amount=100000, exception="Disability")),
        dict(id="S11", name="Persona A · $70k, nontaxable backdoor basis is available now", base="A",
             profile={}, ledger={}, clear=False, sim=dict(amount=70000, exception="None")),
        dict(id="S12", name="Age 65, first Roth 2024 · earnings clock not met, taxable but no penalty", base="A",
             profile=dict(tax_year=2027, birth_year=1962, birth_month=1, roth_balance=20000.0),
             ledger={"clear": True, "entries": [(2024, dict(regular=7000))]},
             clear=True, sim=dict(amount=10000, exception="None")),
    ]


def apply_scenario(s):
    """Return (profile, ledger) for a scenario definition."""
    by_key = {p["key"]: p for p in PERSONAS}
    p = by_key[s["base"]]
    prof = dict(p["profile"])
    prof.update(s.get("profile", {}))
    if s.get("clear"):
        led = new_ledger()
    else:
        led = [dict(r) for r in p["ledger"]]
    for y, kw in (s.get("ledger") or {}).get("entries", []):
        set_entry(led, y, **kw)
    if not s.get("clear"):
        for y, kw in (s.get("ledger") or {}).items():
            if y == "entries":
                continue
            set_entry(led, y, **kw)
    return prof, led


def run_scenario(s):
    prof, led = apply_scenario(s)
    A = analyze(prof, led)
    sim = s.get("sim", {})
    sm = simulate(A, sim.get("amount", 0), sim.get("exception", "None"),
                  fthb_used=sim.get("fthb_used", 0), birth_used=sim.get("birth_used", 0),
                  marginal=prof.get("marginal_rate", 0.22))
    nxt = A["next_unlock"]
    return dict(
        key=A["tax_year"], age=A["age"], y595=A["y595"], first_roth=A["first_roth_year"],
        clock_year=A["clock_year"], qual_from=A["qual_from"], qualified_now=A["qualified_now"],
        regular_rem=A["regular_rem"], basis_rem=A["basis_rem"], earnings_pool=A["earnings_pool"],
        matured_conv=A["matured_conv"], nontax_avail=A["nontax_avail"], age595_avail=A["age595_avail"],
        locked_conv=A["locked_conv"], available_now=A["available_now"],
        next_unlock_year=(nxt["unlock_year"] if nxt else None),
        next_unlock_amount=(nxt["amount"] if nxt else 0.0),
        ledger_penalty=A["ledger_penalty"],
        sim=sm,
    )


if __name__ == "__main__":
    for p in PERSONAS:
        prof, led = persona_inputs(p)
        A = analyze(prof, led)
        print("=" * 90)
        print(p["key"], p["name"])
        print(f"  age {A['age']}  y595 {A['y595']}  first Roth {A['first_roth_year']}  clock {A['clock_year']}  qual_from {A['qual_from']}")
        print(f"  regular_rem {A['regular_rem']:,.2f}  conv_rem tax {A['conv_rem_tax']:,.2f} non {A['conv_rem_non']:,.2f} total {A['conv_rem_total']:,.2f}")
        print(f"  basis_rem {A['basis_rem']:,.2f}  earnings {A['earnings_pool']:,.2f}  balance {A['balance']:,.2f}")
        print(f"  matured_conv {A['matured_conv']:,.2f}  nontax_avail {A['nontax_avail']:,.2f}  locked {A['locked_conv']:,.2f}")
        print(f"  AVAILABLE NOW {A['available_now']:,.2f}   next unlock {A['next_unlock']}")
        print(f"  ledger penalty {A['ledger_penalty']:,.2f}  ledger earnings taxable {A['ledger_earn_taxable']:,.2f}")
        for L in A["lots"]:
            print(f"    lot {L['year']}: size {L['size']:>10,.0f} cons {L['cons']:>10,.0f} rem {L['rem_total']:>10,.0f} "
                  f"(tax {L['rem_tax']:>10,.0f}) {L['status']:<14} unlock {L['unlock_date']}")
        print("  " + verdict(A))
        for amt, exc in ((50000, "None"), (100000, "None"), (100000, "Disability")):
            s = simulate(A, amt, exc)
            print(f"   sim {amt:,} {exc:<16} reg {s['from_regular']:,.0f} mat {s['from_conv_matured']:,.0f} "
                  f"lock {s['from_conv_locked']:,.0f} non {s['from_conv_non']:,.0f} earn {s['from_earnings']:,.0f} "
                  f"taxable {s['earnings_taxable']:,.0f} pen {s['penalty']:,.0f} tax {s['income_tax']:,.0f}")
