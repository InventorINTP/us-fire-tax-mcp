"""Strict JSON Schema (draft 2020-12) input and output definitions for 5 tools.

Every object sets additionalProperties: false. Inputs use enums and numeric
bounds. Outputs declare the exact fields the wrapper returns, including the
common `meta` block with citations, tax_year, projected_fields and disclaimer.
"""
from __future__ import annotations

# ---------------------------------------------------------------- primitives
def _num(desc: str, minimum=None, maximum=None, nullable=False, default=None) -> dict:
    s: dict = {"type": ["number", "null"] if nullable else "number", "description": desc}
    if minimum is not None:
        s["minimum"] = minimum
    if maximum is not None:
        s["maximum"] = maximum
    if default is not None:
        s["default"] = default
    return s


def _int(desc: str, minimum=None, maximum=None, nullable=False, default=None) -> dict:
    s: dict = {"type": ["integer", "null"] if nullable else "integer", "description": desc}
    if minimum is not None:
        s["minimum"] = minimum
    if maximum is not None:
        s["maximum"] = maximum
    if default is not None:
        s["default"] = default
    return s


def _bool(desc: str, default=None) -> dict:
    s: dict = {"type": "boolean", "description": desc}
    if default is not None:
        s["default"] = default
    return s


def _str(desc: str, nullable=False, enum=None, pattern=None, max_length=None, default=None) -> dict:
    s: dict = {"type": ["string", "null"] if nullable else "string", "description": desc}
    if enum is not None:
        s["enum"] = enum + ([None] if nullable else [])
    if pattern is not None:
        s["pattern"] = pattern
    if max_length is not None:
        s["maxLength"] = max_length
    if default is not None:
        s["default"] = default
    return s


def _obj(props: dict, required: list[str] | None = None, desc: str | None = None) -> dict:
    s: dict = {"type": "object", "additionalProperties": False, "properties": props}
    if required:
        s["required"] = required
    if desc:
        s["description"] = desc
    return s


def _arr(items: dict, desc: str, nullable=False, min_items=None, max_items=None) -> dict:
    s: dict = {"type": ["array", "null"] if nullable else "array", "items": items, "description": desc}
    if min_items is not None:
        s["minItems"] = min_items
    if max_items is not None:
        s["maxItems"] = max_items
    return s


NUM_MAP = {"type": "object", "additionalProperties": {"type": "number", "nullable": True}}

# ---------------------------------------------------------------- common meta
CITATION_SCHEMA = _obj({
    "id": _str("Stable citation id"),
    "authority": _str("Issuing body, for example IRS, CMS, HHS, IRC"),
    "reference": _str("Full citation text"),
    "url": _str("Verified URL or null", nullable=True),
}, required=["id", "authority", "reference", "url"])

PRO_WORKBOOK_SCHEMA = _obj({
    "title": _str("Pro workbook name"),
    "price_usd": _int("One-time Gumroad price in USD", 0),
    "bundle_price_usd": _int("Five-workbook bundle price in USD", 0),
    "bundle_note": _str("Short bundle description"),
    "bundle_url": _str("Gumroad URL for the five-workbook bundle, or null when unavailable", nullable=True),
    "url": _str("Gumroad URL once published, otherwise null", nullable=True),
}, required=["title", "price_usd", "bundle_price_usd", "bundle_note", "bundle_url", "url"])

META_SCHEMA = _obj({
    "brand": _str("Publisher brand", enum=["ClearLabel Labs"]),
    "contact": _str("Contact address", enum=["medireply.team@gmail.com"]),
    "engine": _str("Server name", enum=["us-fire-tax-mcp"]),
    "version": _str("Package version"),
    "tool": _str("Tool name"),
    "tax_year": _int("Tax year or valuation year used for the official tables; null if not applicable", nullable=True),
    "basis": _str("official when every figure is official; official_plus_projected when projected fields exist",
                  enum=["official", "official_plus_projected"]),
    "citations": _arr(CITATION_SCHEMA, "Official sources that back the calculation", min_items=1),
    "projected_fields": _arr({"type": "string"}, "Fields that are projected, not official; empty when none"),
    "assumptions": _arr({"type": "string"}, "Model assumptions and limits"),
    "disclaimer": _str("Plain-language disclaimer"),
    "pro_workbook": PRO_WORKBOOK_SCHEMA,
}, required=["brand", "contact", "engine", "version", "tool", "tax_year", "basis", "citations",
             "projected_fields", "assumptions", "disclaimer", "pro_workbook"])


def _output_schema(result_schema: dict) -> dict:
    return _obj({"meta": META_SCHEMA, "result": result_schema}, required=["meta", "result"],
                desc="Tool response envelope: official source metadata plus the deterministic result")


class _NullableNum(dict):
    """Helper alias: number or null."""
    def __init__(self):
        super().__init__(type=["number", "null"])


NULLABLE_NUM = _NullableNum()


# ================================================================ TOOL 1
T1 = "calc_roth_conversion_ladder"

T1_INPUT = _obj({
    "persona": _str("Verified preset to start from (A, B or C). Explicit fields override the preset.", nullable=True,
                    enum=["A", "B", "C"]),
    "year": _int("Tax year: 2026 or 2027 official tables", default=2027),
    "filing": _str("Filing status", enum=["single", "mfj"], default="mfj"),
    "age": _int("Age at the end of the tax year", 0, 100, default=50),
    "pretax": _num("Pre-tax IRA and 401(k) balance available for conversion", 0, default=1200000),
    "ordinary": _num("Other ordinary taxable income before the conversion", 0, default=20000),
    "pref": _num("Preferentially taxed income: long-term gains plus qualified dividends", 0, default=10000),
    "target": _int("Target bracket ceiling to fill: top of the 10, 12, 22 or 24 percent bracket", default=12),
    "hh": _int("Household size for the FPL calculation", 1, 12, default=2),
    "medicare": _int("Medicare age assumed by the model", 55, 80, default=65),
    "aca_on": _bool("True when an ACA Marketplace plan with a premium tax credit is active", default=True),
    "subsidy": _num("Annual premium tax credit at risk if the MAGI cliff is crossed", 0, default=14000),
    "tax_exempt": _num("Tax-exempt interest that enters MAGI but not taxable income", 0, default=0),
    "idx": _num("Annual indexation rate used to project IRMAA thresholds", 0, 0.2, default=0.025),
    "region": _num("FPL regional multiplier (Alaska and Hawaii are above 1.0)", 0.5, 3, default=1.0),
    "custom": _num("Optional explicit conversion amount, capped at the bracket room; null uses the safe amount",
                   0, nullable=True, default=None),
    "include_ladder": _bool("Include an illustrative constant-conversion ladder projection", default=False),
    "ladder_years": _int("Number of years in the ladder projection", 1, 30, default=10),
    "growth": _num("Annual growth rate of the pre-tax balance in the ladder projection", -0.5, 0.5, default=0.06),
}, desc="Roth conversion inputs. Any field may be omitted; the defaults reproduce verified Persona A (age 50, MFJ, ACA cliff).")
T1_INPUT["properties"]["target"]["enum"] = [10, 12, 22, 24]
T1_INPUT["properties"]["year"]["enum"] = [2026, 2027]

_T1_LADDER_ROW = _obj({
    "year": _int("Calendar year"),
    "age": _int("Age in that year"),
    "start": _num("Pre-tax balance at the start of the year"),
    "conv": _num("Conversion amount that year"),
    "end": _num("Pre-tax balance at the end of the year after growth"),
    "unlock": _str("Date the converted amount becomes penalty-free"),
}, required=["year", "age", "start", "conv", "end", "unlock"])

T1_RESULT = _obj({
    "year": _int("Tax year used"),
    "filing": _str("Filing status"),
    "age": _int("Age used"),
    "deduction": _num("Standard deduction incl. age 65 add-on"),
    "bracket_ceiling": _num("Top of the target bracket (taxable income)"),
    "bracket_room": _num("Room under the bracket ceiling after ordinary income and deduction"),
    "max_conversion_bracket": _num("Largest conversion that stays inside the bracket (capped by pre-tax balance)"),
    "aca": _obj({
        "active": _bool("ACA guardrail active (aca_on and age below Medicare)"),
        "fpl": _num("Federal poverty line for the household and year"),
        "cliff": _num("400% FPL MAGI cliff"),
        "room": NULLABLE_NUM,
        "cliff_crossed": _bool("MAGI after the conversion exceeds the 400% FPL cliff"),
        "subsidy_at_risk": _num("Subsidy amount reported in the input"),
    }, required=["active", "fpl", "cliff", "room", "cliff_crossed", "subsidy_at_risk"]),
    "irmaa": _obj({
        "active": _bool("IRMAA lookback applies (age at premium year >= Medicare age)"),
        "premium_year": _int("Medicare premium year tied to this tax year (year + 2)"),
        "age_at_premium": _int("Age in the premium year"),
        "base_tier": _int("IRMAA tier before the conversion", 0, 5),
        "tier_after": _int("IRMAA tier after the conversion", 0, 5),
        "surcharge_annual": _num("Annual Part B plus Part D surcharge after the conversion"),
        "room": NULLABLE_NUM,
        "thresholds": _arr({"type": "number"}, "IRMAA tier thresholds for the premium year"),
        "projected": _bool("Thresholds are projected (premium year after 2027)"),
    }, required=["active", "premium_year", "age_at_premium", "base_tier", "tier_after",
                 "surcharge_annual", "room", "thresholds", "projected"]),
    "safe_conversion": _num("Largest conversion inside every active guardrail"),
    "conversion": _num("Conversion actually evaluated (custom amount when supplied)"),
    "tax": _obj({
        "on_conversion": _num("Federal income tax caused by the conversion, including NIIT"),
        "effective_rate": _num("Tax on conversion divided by conversion"),
        "marginal_rate": _num("Marginal ordinary bracket at the top of the conversion"),
        "base_total": _num("Federal tax before the conversion"),
        "after_total": _num("Federal tax after the conversion"),
        "ordinary_tax": _num("Ordinary bracket tax after the conversion"),
        "pref_tax": _num("Tax on preferential income after the conversion"),
        "niit": _num("Net investment income tax after the conversion"),
    }, required=["on_conversion", "effective_rate", "marginal_rate", "base_total", "after_total",
                 "ordinary_tax", "pref_tax", "niit"]),
    "magi_before": _num("MAGI before the conversion"),
    "magi_after": _num("MAGI after the conversion"),
    "rmd_age": _int("RMD start age derived from the 2027 age"),
    "binding_guardrail": _str("Limiting constraint: bracket, aca_cliff, irmaa, pre_tax_balance, custom or none",
                              enum=["bracket", "aca_cliff", "irmaa", "pre_tax_balance", "custom", "none"]),
    "bracket_fill_only": _obj({
        "conversion": _num("Largest conversion inside the bracket ignoring ACA and IRMAA"),
        "tax": _num("Federal tax caused by that conversion"),
        "effective_rate": _num("Effective rate on that conversion"),
        "irmaa_tier": _int("IRMAA tier after that conversion", 0, 5),
        "aca_cliff_crossed": _bool("Whether that conversion crosses the ACA cliff"),
    }, required=["conversion", "tax", "effective_rate", "irmaa_tier", "aca_cliff_crossed"]),
    "ladder": _arr(_T1_LADDER_ROW, "Constant-conversion ladder projection, null when include_ladder is false",
                   nullable=True),
}, required=["year", "filing", "age", "deduction", "bracket_ceiling", "bracket_room",
             "max_conversion_bracket", "aca", "irmaa", "safe_conversion", "conversion", "tax",
             "magi_before", "magi_after", "rmd_age", "binding_guardrail", "bracket_fill_only", "ladder"])
T1_OUTPUT = _output_schema(T1_RESULT)


# ================================================================ TOOL 2
T2 = "calc_401k_paycheck_plan"

T2_INPUT = _obj({
    "persona": _str("Verified preset to start from (A, B or C). Explicit fields override the preset.", nullable=True,
                    enum=["A", "B", "C"]),
    "year": _int("Tax year: 2026 or 2027 IRS limits", default=2027),
    "age": _int("Age at the end of the tax year (drives catch-up)", 0, 100, default=45),
    "salary": _num("Annual base salary", 0, 10000000, default=156000),
    "pay_freq": _int("Paychecks per year: 52 weekly, 26 bi-weekly, 24 semi-monthly, 12 monthly", default=26),
    "periods_remaining": _int("Pay periods left in the year including the next one", 0, 52, default=26),
    "ytd_elective": _num("Year-to-date employee elective deferrals", 0, default=0),
    "ytd_match": _num("Year-to-date employer matching contributions", 0, default=0),
    "ytd_nonelective": _num("Year-to-date nonelective employer contributions", 0, default=0),
    "ytd_after_tax": _num("Year-to-date after-tax (Mega Backdoor) contributions", 0, default=0),
    "match_rate": _num("Employer match percent of each deferred dollar", 0, 300, default=100),
    "match_cap": _num("Match cap as percent of each paycheck gross", 0, 100, default=5),
    "true_up": _bool("True when the plan has a true-up so no match is lost", default=False),
    "bonus_count": _int("Number of bonuses spread across the remaining paychecks", 0, 52, default=0),
    "bonus_amount": _num("Amount of each bonus", 0, default=0),
    "bonus_eligible": _bool("True when bonuses are eligible for deferrals and match", default=True),
    "step": _num("Payroll deferral percent increment (for example 1.0, 0.25 or 0.01)", 0.01, 100, default=1.0),
    "include_rows": _bool("Include the per-paycheck schedule", default=True),
}, desc="Paycheck planner inputs. Any field may be omitted; the defaults reproduce the shipped default scenario (age 45, $156k bi-weekly, 100% match up to 5%).")
T2_INPUT["properties"]["year"]["enum"] = [2026, 2027]
T2_INPUT["properties"]["pay_freq"]["enum"] = [52, 26, 24, 12]

_T2_ROW = _obj({
    "i": _int("Paycheck number, 1-based"),
    "base": _num("Base gross pay for the paycheck"),
    "bonus": _num("Bonus on this paycheck"),
    "gross": _num("Total gross for the paycheck"),
    "pct": _num("Recommended deferral percent applied"),
    "want": _num("Deferral wanted at that percent"),
    "actual": _num("Deferral payroll actually withholds after the limit"),
    "limit_left_after": _num("Elective deferral room left after this paycheck"),
    "cum_deferral": _num("Cumulative elective deferral including YTD"),
    "cap_dollars": _num("Match cap dollars for this paycheck"),
    "full_match": _num("Full match available on this paycheck"),
    "match": _num("Match actually earned"),
    "lost": _num("Match lost on this paycheck (0 with true-up)"),
}, required=["i", "base", "bonus", "gross", "pct", "want", "actual", "limit_left_after",
             "cum_deferral", "cap_dollars", "full_match", "match", "lost"])

T2_RESULT = _obj({
    "year": _int("Tax year used"),
    "age": _int("Age used"),
    "salary": _num("Base salary used"),
    "pay_freq": _int("Paychecks per year"),
    "periods_remaining": _int("Remaining pay periods used"),
    "limits": _obj({
        "elective": _num("402(g) elective deferral limit"),
        "catchup": _num("Catch-up amount for this age"),
        "catchup_kind": _str("none, regular or super", enum=["none", "regular", "super"]),
        "catchup_label": _str("Human-readable catch-up label"),
        "elective_target": _num("Elective limit plus catch-up"),
        "dc415c": _num("415(c) annual additions limit"),
        "comp": _num("401(a)(17) compensation limit"),
        "ira": _num("IRA contribution limit"),
        "ira_cu": _num("IRA catch-up amount"),
        "hsa_self": _num("HSA self-only limit"),
        "hsa_fam": _num("HSA family limit"),
        "hsa_cu": _num("HSA catch-up amount"),
    }, required=["elective", "catchup", "catchup_kind", "catchup_label", "elective_target",
                 "dc415c", "comp", "ira", "ira_cu", "hsa_self", "hsa_fam", "hsa_cu"]),
    "per_period": _num("Base gross per paycheck"),
    "remaining_pay": _num("Remaining base pay plus eligible bonuses"),
    "rem_need": _num("Elective deferral still needed to reach the target"),
    "exact_pct": _num("Exact deferral percent needed"),
    "recommended_pct": _num("Smallest percent in the plan step that reaches the target"),
    "annual_elective": _num("Projected annual elective deferral including YTD"),
    "counted_elective": _num("Elective deferral counted against the 402(g) limit"),
    "catchup_used": _num("Amount above the elective limit treated as catch-up"),
    "annual_match": _num("Projected annual employer match including YTD and true-up credit"),
    "total_lost": _num("Match lost this year without a true-up"),
    "true_up_credit": _num("Match restored by a true-up"),
    "dc_cap": _num("Applicable 415(c) cap after the compensation limit"),
    "additions": _num("Annual additions counted against 415(c)"),
    "mb_room": _num("Remaining Mega Backdoor Roth room"),
    "mb_pct_of_remaining_pay": _num("Mega Backdoor room as percent of remaining pay"),
    "hit_period": _int("Paycheck number where the elective limit is reached (0 if not reached)"),
    "zero_deferral_periods": _int("Paychecks with zero deferral after the limit is reached"),
    "first_zero_period": _int("First zero-deferral paycheck number or null", nullable=True),
    "final_check_shortfall": _num("Match shortfall on the final paycheck"),
    "short_of_target": _num("Elective deferral short of the annual target"),
    "rows": _arr(_T2_ROW, "Per-paycheck schedule, null when include_rows is false", nullable=True),
}, required=["year", "age", "salary", "pay_freq", "periods_remaining", "limits", "per_period",
             "remaining_pay", "rem_need", "exact_pct", "recommended_pct", "annual_elective",
             "counted_elective", "catchup_used", "annual_match", "total_lost", "true_up_credit",
             "dc_cap", "additions", "mb_room", "mb_pct_of_remaining_pay", "hit_period",
             "zero_deferral_periods", "first_zero_period", "final_check_shortfall",
             "short_of_target", "rows"])
T2_OUTPUT = _output_schema(T2_RESULT)


# ================================================================ TOOL 3
T3 = "calc_fire_bridge_sequence"

_T3_PLAN_PROPS = {
    "persona": _str("Verified preset to start from (A, B or C). Explicit fields override the preset.", nullable=True,
                    enum=["A", "B", "C"]),
    "scenario": _str("main runs the configured sequence with tax gross-up; the other values run the four gross-withdrawal strategies",
                     enum=["main", "sequence", "naive", "sepp", "roth_first"], default="main"),
    "year": _int("First planning year: 2026 or 2027 official tables", default=2027),
    "filing": _str("Filing status", enum=["single", "mfj"], default="single"),
    "age": _int("Age in the first planning year", 20, 80, default=50),
    "spend0": _num("Year 1 annual spending need", 0, default=78000),
    "infl": _num("Spending inflation rate", -0.1, 0.2, default=0.025),
    "growth": _num("Annual portfolio growth rate", -0.2, 0.5, default=0.06),
    "idx": _num("Annual indexation rate for projected thresholds", 0, 0.2, default=0.025),
    "other_ord": _num("Year 1 other ordinary taxable income", 0, default=0),
    "tax_exempt": _num("Year 1 tax-exempt interest", 0, default=0),
    "cash0": _num("Year 1 starting cash", 0, default=25000),
    "taxable0": _num("Year 1 starting taxable brokerage value", 0, default=1100000),
    "basis0": _num("Taxable brokerage cost basis", 0, default=165000),
    "roth_basis0": _num("Roth IRA contribution basis", 0, default=135000),
    "roth_seasoned0": _num("Roth conversion principal already past its 5-year clock", 0, default=0),
    "roth_unseasoned0": _num("Roth conversion principal still inside its 5-year clock", 0, default=0),
    "roth_earnings0": _num("Roth earnings", 0, default=60000),
    "pretax0": _num("Pre-tax 401(k) and IRA balance", 0, default=900000),
    "sepp_on": _int("1 when a 72(t) SEPP series is active", default=0),
    "sepp_bal0": _num("Separate IRA balance used for the SEPP", 0, default=0),
    "sepp_annual": _num("Annual SEPP payment; null auto-sizes fixed amortization at the cap rate",
                        0, nullable=True, default=None),
    "sepp_end_year": _int("Last year of the SEPP compliance period (0 auto-calculates)", 2020, 2060, default=0),
    "ladder_conv": _num("Annual Roth conversion ladder amount while under age 59 1/2", 0, default=0),
    "aca_on": _int("1 when ACA Marketplace coverage with a premium tax credit is active", default=1),
    "hh": _int("Household size for the FPL calculation", 1, 12, default=1),
    "region": _num("FPL regional multiplier", 0.5, 3, default=1.0),
    "subsidy": _num("Year 1 annual premium tax credit at risk", 0, default=7200),
    "guard": _int("1 to hold MAGI under the 400% FPL ACA cliff", default=1),
    "pretax_rate": _num("Assumed tax rate on leftover pre-tax dollars for after-tax wealth", 0, 1, default=0.22),
    "capgain_rate": _num("Assumed tax rate on embedded taxable gains for after-tax wealth", 0, 1, default=0.15),
    "include_rows": _bool("Include the 15-year yearly rows", default=True),
    "include_scenarios": _bool("Also run all four gross-withdrawal scenarios", default=False),
    "include_rmd": _bool("Also project RMDs after the bridge", default=False),
}
T3_INPUT = _obj(_T3_PLAN_PROPS, desc="FIRE bridge inputs. Any field may be omitted; the defaults reproduce verified Persona A (age 50, single, ACA cliff).")
T3_INPUT["properties"]["year"]["enum"] = [2026, 2027]
for _k in ("sepp_on", "aca_on", "guard"):
    T3_INPUT["properties"][_k]["enum"] = [0, 1]

_T3_BAL = _obj({k: _num(k) for k in ("cash", "taxable", "basis", "roth_basis", "roth_seasoned",
                                     "roth_unseasoned", "roth_earnings", "pretax", "sepp")},
               required=["cash", "taxable", "basis", "roth_basis", "roth_seasoned",
                         "roth_unseasoned", "roth_earnings", "pretax", "sepp"])

_T3_ROW = _obj({
    "t": _int("Planning year index, 1 to 15"),
    "year": _int("Calendar year"),
    "age": _int("Age in that year"),
    "spend": _num("Spending need for the year"),
    "other_ord": _num("Other ordinary income for the year"),
    "conv": _num("Roth conversion ladder amount"),
    "matured": _num("Ladder conversion that completes its 5-year clock this year"),
    "sepp_taken": _num("SEPP distribution"),
    "cash_used": _num("Cash used"),
    "taxable_sold": _num("Taxable brokerage sold"),
    "ltcg": _num("Long-term capital gain realized"),
    "roth_basis_used": _num("Roth contribution basis used"),
    "roth_conv_used": _num("Seasoned Roth conversion principal used"),
    "pretax_used": _num("Pre-tax withdrawal (penalized before 59 1/2)"),
    "surplus": _num("SEPP surplus left in cash"),
    "shortfall": _num("Unmet spending need"),
    "need": _num("Gross withdrawal target after tax gross-up"),
    "tax_grossup": _num("Tax amount from the first gross-up pass"),
    "ordinary": _num("Ordinary taxable income"),
    "deduction": _num("Standard deduction for the year"),
    "fed_tax": _num("Total federal tax including NIIT"),
    "ord_tax": _num("Ordinary bracket tax"),
    "pref_tax": _num("Preferential rate tax"),
    "niit": _num("Net investment income tax"),
    "penalty": _num("10% early-distribution penalty"),
    "total_tax": _num("Federal tax plus penalty"),
    "marginal": _num("Marginal ordinary bracket rate"),
    "aca_active": _bool("ACA guardrail active this year"),
    "tax_passes": _arr({"type": "number"}, "Four tax gross-up passes", min_items=4, max_items=4),
    "spend_after_tax": _num("Spending covered after tax"),
    "magi": _num("Modified adjusted gross income"),
    "fpl": _num("Federal poverty line for the year"),
    "cliff": _num("400% FPL cliff"),
    "pct_fpl": _num("MAGI as a multiple of FPL (1.0 = 100%)"),
    "cliff_cross": _bool("MAGI exceeds the cliff"),
    "sub_lost": _num("Subsidy lost this year"),
    "irmaa_active": _bool("IRMAA lookback applies this year"),
    "prem_year": _int("Medicare premium year tied to this year"),
    "tier": _int("IRMAA tier after this year's MAGI", 0, 5),
    "surcharge": _num("Annual IRMAA surcharge"),
    "tier1_line": _num("IRMAA tier 1 threshold"),
    "bal_start": _T3_BAL,
    "cash_end": _num("Ending cash"),
    "taxable_end": _num("Ending taxable brokerage"),
    "basis_end": _num("Ending taxable basis"),
    "roth_basis_end": _num("Ending Roth contribution basis"),
    "roth_seasoned_end": _num("Ending seasoned Roth conversion principal"),
    "roth_unseasoned_end": _num("Ending unseasoned Roth conversion principal"),
    "roth_earn_end": _num("Ending Roth earnings"),
    "roth_total_end": _num("Ending total Roth balance"),
    "pretax_end": _num("Ending pre-tax balance"),
    "sepp_end": _num("Ending SEPP balance"),
}, required=["t", "year", "age", "spend", "conv", "sepp_taken", "cash_used", "taxable_sold",
             "ltcg", "roth_basis_used", "roth_conv_used", "pretax_used", "need", "ordinary",
             "deduction", "fed_tax", "penalty", "total_tax", "magi", "fpl", "cliff", "pct_fpl",
             "cliff_cross", "sub_lost", "tier", "surcharge", "bal_start", "cash_end",
             "taxable_end", "roth_total_end", "pretax_end", "sepp_end"])

_T3_SUMMARY_PROPS = {
    "key": _str("Scenario key (scenario mode only)", nullable=True),
    "label": _str("Scenario label (scenario mode only)", nullable=True),
    "sepp_available": _bool("Whether SEPP is configured (scenario mode only)"),
    "all_in_cost": _num("Total tax plus subsidy lost (scenario mode only)"),
    "subsidy_kept": _num("Subsidy baseline minus subsidy lost (scenario mode only)"),
    "score": _num("After-tax wealth plus subsidy kept minus shortfall (scenario mode only)"),
    "subsidy_baseline": _num("Subsidy if MAGI stays under the cliff every ACA year"),
    "bridge_years": _int("Years before age 59 1/2"),
    "bridge_tax": _num("Tax during the bridge"),
    "bridge_penalty": _num("Penalty during the bridge"),
    "bridge_subsidy_lost": _num("Subsidy lost during the bridge"),
    "bridge_cliff_years": _int("Bridge years over the ACA cliff"),
    "bridge_shortfall": _num("Bridge shortfall"),
    "bridge_pretax_tapped": _num("401(k) tapped before 59 1/2"),
    "first_pretax_year": _int("First year index that taps pre-tax money (0 if never)"),
    "total_withdrawn": _num("Total withdrawn over 15 years"),
    "total_add": _num("Total cash used"),
    "total_taxable": _num("Total taxable brokerage sold"),
    "total_ltcg": _num("Total long-term capital gain"),
    "total_roth_basis": _num("Total Roth basis used"),
    "total_roth_conv": _num("Total seasoned Roth conversion used"),
    "total_sepp": _num("Total SEPP distributions"),
    "total_pretax": _num("Total pre-tax withdrawals"),
    "total_conv": _num("Total Roth conversions"),
    "total_fed_tax": _num("Total federal tax"),
    "total_penalty": _num("Total 10% penalty"),
    "total_tax": _num("Total tax plus penalty"),
    "total_subsidy_lost": _num("Total subsidy lost"),
    "total_shortfall": _num("Total unmet spending"),
    "cliff_years": _int("Total years over the ACA cliff"),
    "irmaa_tier_years": _int("Years with an IRMAA tier above 0"),
    "first_year_tax": _num("Year 1 tax plus penalty"),
    "first_year_magi": _num("Year 1 MAGI"),
    "first_year_withdrawn": _num("Year 1 gross withdrawn"),
    "first_year_penalty": _num("Year 1 penalty"),
    "end_cash": _num("Ending cash after 15 years"),
    "end_taxable": _num("Ending taxable brokerage"),
    "end_basis": _num("Ending taxable basis"),
    "end_roth": _num("Ending Roth balance"),
    "end_pretax": _num("Ending pre-tax balance"),
    "end_sepp": _num("Ending SEPP balance"),
    "after_tax_wealth": _num("After-tax wealth after 15 years"),
    "deplete_cash": _int("Year cash is depleted (0 if not)"),
    "deplete_taxable": _int("Year taxable is depleted (0 if not)"),
    "deplete_roth_basis": _int("Year Roth basis is depleted (0 if not)"),
    "deplete_roth_seasoned": _int("Year seasoned Roth is depleted (0 if not)"),
    "deplete_pretax": _int("Year pre-tax is depleted (0 if not)"),
    "deplete_sepp": _int("Year SEPP is depleted (0 if not)"),
}
_T3_SUMMARY = _obj(_T3_SUMMARY_PROPS, required=[
    "bridge_years", "bridge_tax", "bridge_penalty", "bridge_subsidy_lost", "bridge_cliff_years",
    "bridge_shortfall", "bridge_pretax_tapped", "first_pretax_year", "total_withdrawn",
    "total_fed_tax", "total_penalty", "total_tax", "total_subsidy_lost", "total_shortfall",
    "cliff_years", "irmaa_tier_years", "first_year_tax", "first_year_magi", "first_year_withdrawn",
    "first_year_penalty", "end_cash", "end_taxable", "end_basis", "end_roth", "end_pretax",
    "end_sepp", "after_tax_wealth", "deplete_cash", "deplete_taxable", "deplete_roth_basis",
    "deplete_roth_seasoned", "deplete_pretax", "deplete_sepp"])

_T3_RMD_ROW = _obj({
    "year": _int("Calendar year"),
    "age": _int("Age"),
    "divisor": _num("Uniform Lifetime Table divisor"),
    "start_bal": _num("Balance at the start of the RMD year"),
    "rmd": _num("Required minimum distribution"),
    "fed_tax": _num("Federal tax on the RMD"),
    "marginal": _num("Marginal rate"),
    "eff": _num("Effective rate on the RMD"),
    "end_bal": _num("Ending balance after the RMD and growth"),
}, required=["year", "age", "divisor", "start_bal", "rmd", "fed_tax", "marginal", "eff", "end_bal"])

_T3_RMD_SUMMARY = _obj({
    "rmd_age": _int("RMD start age"),
    "start_year": _int("First RMD year"),
    "balance_at_rmd": _num("Pre-tax balance at the RMD start"),
    "first_rmd": _num("First RMD"),
    "first_tax": _num("Tax on the first RMD"),
    "first_eff": _num("Effective rate on the first RMD"),
    "first_marginal": _num("Marginal rate on the first RMD"),
    "total_rmds": _num("Total RMDs over the projection"),
    "total_tax": _num("Total tax on RMDs"),
    "end_bal": _num("Ending pre-tax balance"),
}, required=["rmd_age", "start_year", "balance_at_rmd", "first_rmd", "first_tax", "first_eff",
             "first_marginal", "total_rmds", "total_tax", "end_bal"])

T3_RESULT = _obj({
    "mode": _str("main or the scenario key that was run",
                 enum=["main", "sequence", "naive", "sepp", "roth_first"]),
    "inputs": _obj({k: {"type": v["type"]}
                    for k, v in _T3_PLAN_PROPS.items() if k in (
                        "year", "filing", "age", "spend0", "infl", "growth", "idx", "other_ord",
                        "tax_exempt", "cash0", "taxable0", "basis0", "roth_basis0", "roth_seasoned0",
                        "roth_unseasoned0", "roth_earnings0", "pretax0", "sepp_on", "sepp_bal0",
                        "sepp_annual", "sepp_end_year", "ladder_conv", "aca_on", "hh", "region",
                        "subsidy", "guard", "pretax_rate", "capgain_rate")},
                   desc="Effective inputs after applying any persona preset"),
    "summary": _T3_SUMMARY,
    "rows": _arr(_T3_ROW, "15 yearly rows, null when include_rows is false", nullable=True),
    "scenarios": _arr(_T3_SUMMARY, "Four gross-withdrawal scenario summaries, null when include_scenarios is false",
                      nullable=True, max_items=4),
    "rmd": {
        "type": ["object", "null"],
        "additionalProperties": False,
        "properties": {"summary": _T3_RMD_SUMMARY, "rows": _arr(_T3_RMD_ROW, "RMD projection rows")},
        "required": ["summary", "rows"],
    },
}, required=["mode", "inputs", "summary", "rows", "scenarios", "rmd"])
T3_OUTPUT = _output_schema(T3_RESULT)


# ================================================================ TOOL 4
T4 = "calc_roth_5year_basis"

_T4_EXCEPTIONS = ["None", "Disability", "First-time homebuyer", "SEPP (72(t))",
                  "Medical expenses > 7.5% AGI", "Unemployed health insurance", "Higher education",
                  "IRS levy", "Qualified reservist", "Terminal illness", "Birth or adoption",
                  "Domestic abuse victim", "Emergency personal expense", "Disaster recovery"]

T4_INPUT = _obj({
    "persona": _str("Verified preset ledger and profile (A, B or C). Omitted profile or ledger fields use the preset.",
                    nullable=True, enum=["A", "B", "C"]),
    "profile": _obj({
        "tax_year": _int("Analysis year, 1998 to 2037", 1998, 2037, default=2027),
        "birth_year": _int("Birth year", 1930, 2015, default=1976),
        "birth_month": _int("Birth month, 1 to 12 (decides the 59 1/2 calendar year)", 1, 12, default=9),
        "roth_balance": _num("Total Roth IRA balance at December 31 of the analysis year", 0, default=520000),
        "marginal_rate": _num("Marginal tax rate applied to taxable earnings", 0, 1, default=0.22),
    }, desc="Taxpayer profile. May be omitted when a persona is given."),
    "ledger": _arr(_obj({
        "year": _int("Tax year, 1998 to 2037", 1998, 2037),
        "regular": _num("Regular Roth IRA contributions", 0, default=0),
        "conv_tax": _num("Taxable Roth conversions (included in income)", 0, default=0),
        "conv_non": _num("Nontaxable Roth conversions (backdoor after-tax basis)", 0, default=0),
        "roll401k": _num("Designated Roth 401(k) rollovers to a Roth IRA", 0, default=0),
        "withdrawal": _num("Roth IRA withdrawals", 0, default=0),
    }, required=["year"], desc="One year of Roth activity"), "Roth activity by year. Replaces the persona ledger when supplied.",
        nullable=True),
    "withdrawal": _obj({
        "amount": _num("Extra withdrawal amount to test", 0),
        "exception": _str("Penalty exception", enum=_T4_EXCEPTIONS, default="None"),
        "fthb_used": _num("First-time homebuyer $10,000 lifetime cap already used", 0, default=0),
        "birth_used": _num("Birth or adoption $5,000 cap already used", 0, default=0),
        "marginal": _num("Marginal rate for taxable earnings on this withdrawal (defaults to profile rate)",
                         0, 1, nullable=True, default=None),
    }, required=["amount"], desc="Optional single withdrawal simulation"),
    "include_rows": _bool("Include the 40 yearly ordering-rule rows", default=False),
}, desc="Roth Basis and 5-Year Clock inputs. Any field may be omitted; the defaults reproduce verified Persona B (shipped default: age 51, conversion ladder).")
T4_INPUT["properties"]["ledger"]["items"]["required"] = ["year"]

_T4_LOT = _obj({
    "year": _int("Conversion year"),
    "taxable": _num("Taxable portion of the conversion"),
    "non": _num("Nontaxable portion of the conversion"),
    "size": _num("Total conversion amount"),
    "cons": _num("Conversion principal consumed by withdrawals to date"),
    "rem_total": _num("Remaining conversion principal"),
    "rem_tax": _num("Remaining taxable portion subject to recapture"),
    "rem_non": _num("Remaining nontaxable portion"),
    "matured": _bool("5-year conversion clock is complete"),
    "status": _str("Matured, Available now, Locked, Used, Planned or 59 1/2 no penalty"),
    "avail": _num("Amount available with no tax and no penalty"),
    "locked": _bool("Blocked by the FIFO ordering rule until maturity"),
    "unlock_year": _int("Year the 5-year clock completes"),
    "period_start": _str("First day of the 5-year period"),
    "period_end": _str("Last day of the 5-year period"),
    "unlock_date": _str("First date the lot is penalty-free"),
    "penalty_if_cashed_now": _num("10% penalty if cashed today"),
}, required=["year", "taxable", "non", "size", "cons", "rem_total", "rem_tax", "rem_non",
             "matured", "status", "avail", "locked", "unlock_year", "period_start", "period_end",
             "unlock_date", "penalty_if_cashed_now"])

_T4_UPCOMING = _obj({
    "year": _int("Conversion year"),
    "unlock_year": _int("Year the lot unlocks"),
    "unlock_date": _str("Unlock date, for example Jan 1, 2028"),
    "amount": _num("Locked amount"),
    "taxable": _num("Taxable portion"),
}, required=["year", "unlock_year", "unlock_date", "amount", "taxable"])

_T4_ROW = _obj({
    "year": _int("Tax year"),
    "age": _int("Age in that year"),
    "regular": _num("Regular contributions plus Roth 401(k) rollover"),
    "conv_tax": _num("Taxable conversions"),
    "conv_non": _num("Nontaxable conversions"),
    "withdrawal": _num("Withdrawals"),
    "cum_regular": _num("Cumulative regular contributions"),
    "cum_conv": _num("Cumulative conversions"),
    "cum_withdraw": _num("Cumulative withdrawals"),
    "reg_used": _num("Regular contributions consumed"),
    "reg_rem": _num("Regular contributions remaining"),
    "K": _num("Conversion principal consumed (FIFO)"),
    "from_regular": _num("Withdrawal taken from regular contributions"),
    "from_conv": _num("Withdrawal taken from conversions"),
    "from_conv_tax_matured": _num("Taxable conversion portion withdrawn after maturity"),
    "from_conv_tax_young": _num("Taxable conversion portion withdrawn inside the 5-year clock"),
    "from_conv_non": _num("Nontaxable conversion portion withdrawn"),
    "from_earnings": _num("Withdrawal taken from earnings"),
    "penalty_conv": _num("10% penalty on conversion recapture"),
    "earnings_taxable": _num("Taxable earnings withdrawn"),
    "penalty_earn": _num("10% penalty on earnings"),
    "total_penalty": _num("Total 10% penalty for the year"),
    "qualified": _bool("Qualified distribution for earnings"),
    "conv_rem_tax": _num("Remaining taxable conversion principal"),
    "conv_rem_non": _num("Remaining nontaxable conversion principal"),
    "conv_rem_total": _num("Remaining conversion principal"),
    "basis_rem": _num("Remaining basis"),
}, required=["year", "age", "regular", "conv_tax", "conv_non", "withdrawal", "reg_used", "reg_rem",
             "K", "from_regular", "from_conv", "from_earnings", "penalty_conv", "earnings_taxable",
             "total_penalty", "qualified", "basis_rem"])

_T4_ANALYSIS = _obj({
    "tax_year": _int("Analysis year"),
    "birth_year": _int("Birth year"),
    "birth_month": _int("Birth month"),
    "age": _int("Age in the analysis year"),
    "y595": _int("Calendar year the taxpayer turns 59 1/2"),
    "first_roth_year": _int("First tax year any Roth contribution was made (0 if none)"),
    "clock_year": _int("Year the earnings 5-year clock completes (0 if no Roth activity)"),
    "qual_from": _int("First year a qualified distribution is possible"),
    "clock_met": _bool("Earnings 5-year clock is met by the analysis year"),
    "qualified_now": _bool("Qualified distribution (clock and age 59 1/2) achieved"),
    "earnings_qualified_now": _bool("Same as qualified_now"),
    "balance": _num("Roth balance entered"),
    "earnings_pool": _num("Remaining earnings pool"),
    "regular_rem": _num("Regular contribution basis remaining"),
    "conv_rem_tax": _num("Remaining taxable conversion principal"),
    "conv_rem_non": _num("Remaining nontaxable conversion principal"),
    "conv_rem_total": _num("Remaining conversion principal"),
    "basis_rem": _num("Total remaining basis"),
    "age_ok": _bool("Age 59 1/2 reached"),
    "matured_conv": _num("Matured conversion principal"),
    "nontax_avail": _num("Nontaxable conversion basis available now"),
    "age595_avail": _num("Conversion principal available because age 59 1/2 is reached"),
    "avail_conv": _num("All conversion principal available now"),
    "locked_conv": _num("Conversion principal locked by a 5-year clock"),
    "available_now": _num("Amount available now with $0 tax and $0 penalty"),
    "upcoming": _arr(_T4_UPCOMING, "Locked conversions ordered by unlock year"),
    "next_unlock": {"type": ["object", "null"], "additionalProperties": False,
                    "properties": _T4_UPCOMING["properties"],
                    "required": _T4_UPCOMING["required"], "description": "Next locked lot or null"},
    "lots": _arr(_T4_LOT, "Per-conversion lots with status and unlock dates"),
    "ledger_penalty": _num("Total 10% penalty booked in the ledger"),
    "ledger_earn_taxable": _num("Total taxable earnings withdrawn in the ledger"),
    "K": _num("Conversion principal consumed to date"),
}, required=["tax_year", "birth_year", "birth_month", "age", "y595", "first_roth_year", "clock_year",
             "qual_from", "clock_met", "qualified_now", "earnings_qualified_now", "balance",
             "earnings_pool", "regular_rem", "conv_rem_tax", "conv_rem_non", "conv_rem_total",
             "basis_rem", "age_ok", "matured_conv", "nontax_avail", "age595_avail", "avail_conv",
             "locked_conv", "available_now", "upcoming", "next_unlock", "lots", "ledger_penalty",
             "ledger_earn_taxable", "K"])

_T4_SIM = _obj({
    "amount": _num("Withdrawal amount tested"),
    "exception": _str("Penalty exception used"),
    "from_regular": _num("From regular contributions"),
    "from_conv_matured": _num("Taxable conversion portion withdrawn after maturity"),
    "from_conv_locked": _num("Taxable conversion portion withdrawn inside the 5-year clock"),
    "from_conv_non": _num("Nontaxable conversion portion withdrawn"),
    "from_earnings": _num("From earnings"),
    "shortfall": _num("Amount beyond the Roth balance"),
    "qualified_earnings": _num("Earnings withdrawn tax-free"),
    "earnings_taxable": _num("Earnings withdrawn that are taxable"),
    "penalty_base": _num("Amount exposed to the 10% penalty before exceptions"),
    "exception_cap": _num("Exception cap applied"),
    "penalty_base_after": _num("Penalty base after the exception cap"),
    "penalty": _num("10% additional tax"),
    "income_tax": _num("Income tax on taxable earnings"),
    "total_cost": _num("Penalty plus income tax"),
    "net": _num("Amount kept after cost"),
    "cost_pct": _num("Total cost divided by amount"),
    "max_zero_cost": _num("Largest zero-cost withdrawal available now"),
    "age_ok": _bool("Age 59 1/2 reached"),
    "clock_met": _bool("Earnings clock met"),
    "tax_free": _num("Tax-free and penalty-free portion of the withdrawal"),
}, required=["amount", "exception", "from_regular", "from_conv_matured", "from_conv_locked",
             "from_conv_non", "from_earnings", "shortfall", "qualified_earnings", "earnings_taxable",
             "penalty_base", "exception_cap", "penalty_base_after", "penalty", "income_tax",
             "total_cost", "net", "cost_pct", "max_zero_cost", "age_ok", "clock_met", "tax_free"])

T4_RESULT = _obj({
    "analysis": _T4_ANALYSIS,
    "verdict": _str("Plain-language one-line verdict"),
    "simulation": {"type": ["object", "null"], "additionalProperties": False,
                   "properties": _T4_SIM["properties"], "required": _T4_SIM["required"],
                   "description": "Withdrawal simulation result or null when not requested"},
    "rows": _arr(_T4_ROW, "40 yearly ordering-rule rows, null when include_rows is false", nullable=True),
}, required=["analysis", "verdict", "simulation", "rows"])
T4_OUTPUT = _output_schema(T4_RESULT)


# ================================================================ TOOL 5
T5 = "calc_dca_xirr_rebalance"

_T5_BENCHMARKS = ["VOO · S&P 500", "VTI · US total market", "VXUS · Intl developed",
                  "3-Fund 60/30/10", "Custom"]

T5_INPUT = _obj({
    "persona": _str("Verified preset to start from (A, B or C). Explicit fields override the preset.", nullable=True,
                    enum=["A", "B", "C"]),
    "valuation_date": _str("Valuation date YYYY-MM-DD; months after it are excluded", pattern=r"^\d{4}-\d{2}-\d{2}$",
                           default="2026-12-31"),
    "monthly": _num("Contribution on the 1st of each month", 0, default=1500),
    "start_month": _str("First contribution month YYYY-MM within 2017-01 to 2026-12",
                        pattern=r"^\d{4}-\d{2}$", default="2024-01"),
    "n_months": _int("Number of monthly contributions", 0, 120, default=36),
    "ledger": _arr(_obj({
        "month": _str("Month YYYY-MM within 2017-01 to 2026-12", pattern=r"^\d{4}-\d{2}$"),
        "amount": _num("Contribution amount", 0),
    }, required=["month", "amount"]),
        "Optional explicit monthly contributions; replaces monthly, start_month and n_months.", nullable=True),
    "assets": _arr(_obj({
        "ticker": _str("Fund ticker, up to 12 characters", max_length=12),
        "value": _num("Current value", 0),
        "target": _num("Target weight as a fraction (0.60 = 60%)", 0, 1),
    }, required=["ticker", "value", "target"]), "Holdings, up to 4 entries; missing entries are zero", max_items=4),
    "benchmark": _str("Benchmark label", enum=_T5_BENCHMARKS, default="VOO · S&P 500"),
    "benchmark_return": _num("Assumed constant annual total return for the benchmark shadow", -0.5, 1, default=0.08),
    "band_pp": _num("Rebalance drift band in percentage points", 0.1, 100, default=5.0),
    "next_contribution": _num("Next contribution amount to allocate without selling", 0, default=1500),
    "include_rows": _bool("Include the 120-month contribution ledger", default=False),
    "include_path": _bool("Include the 24-month drift path", default=False),
}, desc="DCA, benchmark and rebalance inputs. Any field may be omitted; the defaults reproduce verified Persona A (shipped default: 3-Fund steady, $1,500/mo, 36 months).")

_T5_ASSET = _obj({
    "ticker": _str("Fund ticker"),
    "value": _num("Current value"),
    "target": _num("Target weight fraction"),
    "weight": _num("Current weight fraction"),
    "drift_pp": _num("Current weight minus target in percentage points"),
    "status": _str("Inside band or Outside band", enum=["Inside band", "Outside band"]),
}, required=["ticker", "value", "target", "weight", "drift_pp", "status"])

_T5_REBAL_ASSET = _obj({
    "ticker": _str("Fund ticker"),
    "value": _num("Current value"),
    "target": _num("Target weight fraction"),
    "current_weight": _num("Current weight fraction"),
    "current_drift_pp": _num("Current drift in percentage points"),
    "current_status": _str("Inside band or Outside band", enum=["Inside band", "Outside band"]),
    "target_dollars": _num("Target dollars after the next contribution"),
    "deficit": _num("Dollars short of target"),
    "buy": _num("Dollars of the next contribution to buy"),
    "sell": _num("Always 0: the plan never sells"),
    "post_value": _num("Value after the buy"),
    "post_weight": _num("Weight after the buy"),
    "post_drift_pp": _num("Drift after the buy in percentage points"),
    "post_status": _str("Inside band or Outside band after the buy", enum=["Inside band", "Outside band"]),
}, required=["ticker", "value", "target", "current_weight", "current_drift_pp", "current_status",
             "target_dollars", "deficit", "buy", "sell", "post_value", "post_weight",
             "post_drift_pp", "post_status"])

_T5_REBALANCE = _obj({
    "total_before": _num("Total value before the contribution"),
    "contribution": _num("Next contribution"),
    "total_after": _num("Total after the contribution"),
    "band_pp": _num("Drift band in percentage points"),
    "sum_deficits": _num("Total dollars short of target"),
    "outside_now": _int("Assets outside the band now"),
    "outside_after": _int("Assets outside the band after the buy"),
    "buys_total": _num("Total buys"),
    "sells_total": _num("Total sells (always 0)"),
    "rebalance_needed": _bool("True when any asset is outside the band now"),
    "buys_match": _bool("True when buys sum to the contribution within one cent"),
    "assets": _arr(_T5_REBAL_ASSET, "Per-asset rebalance plan"),
}, required=["total_before", "contribution", "total_after", "band_pp", "sum_deficits", "outside_now",
             "outside_after", "buys_total", "sells_total", "rebalance_needed", "buys_match", "assets"])

_T5_ROW = _obj({
    "index": _int("Month index, 1 to 120 (Jan 2017 = 1)"),
    "date": _str("First day of the month YYYY-MM-DD"),
    "month": _str("Month YYYY-MM"),
    "contribution": _num("Scheduled contribution"),
    "active": _int("1 when the month is on or before the valuation date"),
    "counted": _num("Contribution counted"),
    "days": _int("Days from the contribution date to the valuation date"),
}, required=["index", "date", "month", "contribution", "active", "counted", "days"])

_T5_PATH = _obj({
    "month": _int("Months from now, 1 to 24"),
    "total": _num("Total value"),
    "values": _arr({"type": "number"}, "Asset values after the buy"),
    "buys": _arr({"type": "number"}, "Buys allocated this month"),
    "outside": _int("Assets outside the band after the buy"),
}, required=["month", "total", "values", "buys", "outside"])

T5_RESULT = _obj({
    "valuation_date": _str("Valuation date"),
    "monthly": _num("Monthly contribution used"),
    "start_month": _str("First contribution month", nullable=True),
    "n_months": _int("Number of monthly contributions requested"),
    "benchmark": _str("Benchmark label"),
    "benchmark_return": _num("Assumed benchmark annual total return"),
    "band_pp": _num("Drift band in percentage points"),
    "next_contribution": _num("Next contribution"),
    "funded_months": _int("Months with a counted contribution"),
    "first_date": _str("Date of the first counted contribution", nullable=True),
    "last_date": _str("Date of the last counted contribution", nullable=True),
    "contrib_total": _num("Total contributed"),
    "total_value": _num("Portfolio value at the valuation date"),
    "total_gain": _num("Total value minus total contributed"),
    "multiple": _num("Total value divided by total contributed"),
    "xirr": _num("Money-weighted annual return"),
    "npv_at_xirr": _num("NPV residual at the solved XIRR (should be near 0)"),
    "converged": _bool("XIRR solver converged"),
    "bench_value": _num("Benchmark shadow value"),
    "bench_xirr": _num("Benchmark shadow XIRR"),
    "bench_npv": _num("Benchmark shadow NPV residual"),
    "bench_converged": _bool("Benchmark XIRR converged"),
    "last_active_index": _int("Index of the last month on or before the valuation date"),
    "gap_pp": _num("XIRR minus benchmark XIRR in percentage points"),
    "value_gap": _num("Portfolio value minus benchmark shadow value"),
    "targets_sum": _num("Sum of target weights"),
    "targets_ok": _bool("True when target weights sum to 100%"),
    "assets": _arr(_T5_ASSET, "Holdings with weight, drift and band status"),
    "rebalance": _T5_REBALANCE,
    "months_to_band": _int("Months to get every asset inside the band without market moves; null if over 24",
                           nullable=True),
    "verdict": _str("Plain-language verdict"),
    "rows": _arr(_T5_ROW, "120-month ledger, null when include_rows is false", nullable=True),
    "path": _arr(_T5_PATH, "24-month drift path, null when include_path is false", nullable=True),
}, required=["valuation_date", "monthly", "start_month", "n_months", "benchmark", "benchmark_return",
             "band_pp", "next_contribution", "funded_months", "first_date", "last_date",
             "contrib_total", "total_value", "total_gain", "multiple", "xirr", "npv_at_xirr",
             "converged", "bench_value", "bench_xirr", "bench_npv", "bench_converged",
             "last_active_index", "gap_pp", "value_gap", "targets_sum", "targets_ok", "assets",
             "rebalance", "months_to_band", "verdict", "rows", "path"])
T5_OUTPUT = _output_schema(T5_RESULT)


INPUT_SCHEMAS = {T1: T1_INPUT, T2: T2_INPUT, T3: T3_INPUT, T4: T4_INPUT, T5: T5_INPUT}
OUTPUT_SCHEMAS = {T1: T1_OUTPUT, T2: T2_OUTPUT, T3: T3_OUTPUT, T4: T4_OUTPUT, T5: T5_OUTPUT}
