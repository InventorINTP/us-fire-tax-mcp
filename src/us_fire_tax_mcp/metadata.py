"""Official-source metadata and the compact Pro workbook pointer for each tool.

Every tool response echoes `meta` with the same shape:
  brand, contact, engine, version, tool, tax_year, basis, citations,
  projected_fields, assumptions, disclaimer, pro_workbook

Citations are drawn from the engine docstrings and QA_REPORT.md files that were
verified on 2026-12-24. URLs are included only where the QA report recorded the
exact address; otherwise url is null.
"""
from __future__ import annotations

from . import BRAND, CONTACT, SERVER_NAME, __version__

DISCLAIMER = (
    "Educational planning tool only. Not tax, legal, investment, or financial advice. "
    "Federal rules only; state tax and individual facts are not modeled. "
    "Verify with a qualified professional before acting."
)

BUNDLE_PRICE_USD = 49
BUNDLE_NOTE = "All five ClearLabel Labs US FIRE Pro workbooks are bundled at $49."
GUMROAD_UTM = "utm_source=github&utm_medium=mcp&utm_campaign=fire_launch"
BUNDLE_URL = "https://yooniverse418.gumroad.com/l/us-fire-tax-wealth-suite-bundle?" + GUMROAD_UTM


def _c(cid: str, authority: str, reference: str, url: str | None = None) -> dict:
    return {"id": cid, "authority": authority, "reference": reference, "url": url}


# ---------------------------------------------------------------- citations
CITE_RP_2025_32 = _c(
    "irs-rev-proc-2025-32", "IRS",
    "Rev. Proc. 2025-32 (IR-2025-103): 2026 federal brackets, standard deduction and LTCG thresholds",
)
CITE_RP_2026_35 = _c(
    "irs-rev-proc-2026-35", "IRS",
    "Rev. Proc. 2026-35 (IR-2026-133): 2027 federal brackets, standard deduction and LTCG thresholds",
)
CITE_IRMAA_2026 = _c(
    "cms-irmaa-2026", "CMS / SSA",
    "2026 Medicare Part B and Part D IRMAA thresholds (CMS fact sheet, Nov 14, 2025; SSA POMS HI 01101.010/.020)",
)
CITE_IRMAA_2027 = _c(
    "cms-irmaa-2027", "CMS / SSA",
    "2027 Medicare Part B and Part D IRMAA thresholds (CMS fact sheet, Nov 17, 2026; SSA POMS HI 01101.010/.020)",
)
CITE_HHS_FPL = _c(
    "hhs-fpl-2025-2026", "HHS",
    "2025 and 2026 HHS poverty guidelines: $15,650 + $5,500 (2026 coverage) and $15,960 + $5,680 (2027 coverage)",
)
CITE_ACA_8962 = _c(
    "irs-form-8962-aca", "IRS",
    "Form 8962 instructions; enhanced PTC expired after 2025, 400% FPL hard cliff reinstated for tax years beginning after 2025",
)
CITE_RMD = _c(
    "secure2-rmd", "IRS",
    "SECURE 2.0 Sec. 107 and final regs (89 FR 58886): RMD age 73 or 75; IRS Pub. 590-B Uniform Lifetime Table (26 CFR 1.401(a)(9)-9)",
)
CITE_NIIT = _c(
    "irc-1411-niit", "IRC",
    "IRC Sec. 1411: 3.8% net investment income tax over $200,000 single / $250,000 MFJ (not indexed)",
)
CITE_NIIT_MFS = _c(
    "irc-1411-niit", "IRC",
    "IRC Sec. 1411: 3.8% net investment income tax over $200,000 single / $250,000 MFJ / $125,000 married filing separately (not indexed)",
)
CITE_NOTICE_2025_67 = _c(
    "irs-notice-2025-67", "IRS",
    "IR-2025-111 / Notice 2025-67 (Nov 13, 2025): 2026 retirement plan limits",
    "https://www.irs.gov/pub/irs-drop/n-25-67.pdf",
)
CITE_NOTICE_2026_66 = _c(
    "irs-notice-2026-66", "IRS",
    "IR-2026-136 / Notice 2026-66 (Nov 12, 2026): 2027 retirement plan limits",
    "https://www.irs.gov/pub/irs-drop/n-26-66.pdf",
)
CITE_RP_2025_19 = _c(
    "irs-rev-proc-2025-19", "IRS",
    "Rev. Proc. 2025-19: 2026 HSA contribution limits",
    "https://www.irs.gov/pub/irs-drop/rp-25-19.pdf",
)
CITE_RP_2026_24 = _c(
    "irs-rev-proc-2026-24", "IRS",
    "Rev. Proc. 2026-24: 2027 HSA contribution limits",
    "https://www.irs.gov/pub/irs-drop/rp-26-24.pdf",
)
CITE_401K_STATUTE = _c(
    "irc-401k-limits", "IRC",
    "IRC Sec. 402(g), Sec. 414(v)(2)(B)(i), Sec. 414(v)(2)(E)(i) (SECURE 2.0 ages 60-63), Sec. 414(v)(7), Sec. 415(c), Sec. 219, Sec. 223, Sec. 401(a)(17)",
)
CITE_IRMAA_LOOKBACK = _c(
    "ssa-irmaa-lookback", "U.S. Code / SSA",
    "42 U.S.C. Sec. 1395r(i)(4)(B)(i); Social Security Act Sec. 1839(i)(4)(B)(i): premium year Y uses the Y-2 tax return",
)
CITE_PENALTY_72T = _c(
    "irc-72t-penalty", "IRC",
    "IRC Sec. 72(t): 10% additional tax on early distributions before age 59 1/2",
)
CITE_SEPP = _c(
    "irs-notice-2022-6-sepp", "IRS",
    "Notice 2022-6 (three 72(t) SEPP methods); 26 CFR 1.401(a)(9)-9(b),(c),(e); Rev. Rul. 2026-24 (5.91% Dec 2026), Rev. Rul. 2027-02 (5.90% Jan 2027)",
)
CITE_PUB_590_B = _c(
    "irs-pub-590-b", "IRS",
    "Pub. 590-B (2025) Ch. 2: Roth ordering rules, qualified distributions, 5-year periods, conversion recapture",
)
CITE_CFR_408A_6 = _c(
    "cfr-1-408a-6", "Treasury",
    "26 CFR 1.408A-6 Q&A-2, Q&A-5, Q&A-8, Q&A-9",
)
CITE_CFR_408A_10 = _c(
    "cfr-1-408a-10", "Treasury",
    "26 CFR 1.408A-10 Q&A-3, Q&A-4: rollovers from a designated Roth account to a Roth IRA",
)
CITE_IRC_408A = _c(
    "irc-408a", "IRC",
    "IRC Sec. 408A(d)(2)(B), Sec. 408A(d)(3)(F), Sec. 408A(d)(4); Sec. 72(t)",
)
CITE_FORM_8606 = _c(
    "irs-form-8606", "IRS",
    "Instructions for Form 8606 (2026), Part III: lines 22, 24, 25a-25c",
)
CITE_FORM_5329 = _c(
    "irs-topic-557-form-5329", "IRS",
    "IRS Topic No. 557 and Instructions for Form 5329 (2026) Part I: exceptions to the 10% additional tax",
)
CITE_PUB_590_A = _c(
    "irs-pub-590-a", "IRS",
    "Pub. 590-A contribution limit history (1997-2025); Notice 2025-67 (2026); Notice 2026-66 (2027)",
)
CITE_EXCEL_XIRR = _c(
    "excel-xirr", "Microsoft",
    "Excel XIRR documentation: NPV(r) = sum CF_i * (1 + r)^(days_i / 365) = 0, actual/365 money-weighted return",
)
CITE_TOTAL_RETURN = _c(
    "total-return-convention", "Vanguard / SEC",
    "Total return with dividends and distributions reinvested; taxes, fees and expense ratios are not modeled",
)
CITE_BOGLEHEADS = _c(
    "bogleheads-rebalancing", "Bogleheads Wiki",
    "Rebalancing: band rule and rebalancing with new contributions (no-sell cash-flow rebalancing)",
)

# ---------------------------------------------------------------- tool metadata
TOOL_META = {
    "calc_roth_conversion_ladder": dict(
        basis="official_plus_projected",
        citations=[CITE_RP_2025_32, CITE_RP_2026_35, CITE_IRMAA_2026, CITE_IRMAA_2027,
                   CITE_HHS_FPL, CITE_ACA_8962, CITE_RMD, CITE_NIIT],
        assumptions=[
            "Federal income tax only; state tax and Social Security taxability are not modeled.",
            "ACA guardrail uses the 400% FPL cliff on MAGI only; the sliding subsidy scale is not modeled.",
            "IRMAA uses the 2-year lookback: the conversion year maps to the premium year two years later.",
            "The ladder projection holds the first-year conversion amount constant and grows the pre-tax balance at the growth rate.",
        ],
        default_assumptions=[
            "2026 and 2027 tables are official IRS, CMS and HHS figures.",
            "IRMAA thresholds for premium years after 2027 are scaled from the 2027 CMS table by the indexation rate; surcharge amounts stay at 2027 levels.",
        ],
        pro=dict(title="Roth Conversion Ladder Optimizer Pro (Excel workbook, 6 tabs)", price_usd=24,
                 url="https://yooniverse418.gumroad.com/l/roth-conversion-ladder-optimizer-pro?" + GUMROAD_UTM),
    ),
    "calc_401k_paycheck_plan": dict(
        basis="official",
        citations=[CITE_NOTICE_2025_67, CITE_NOTICE_2026_66, CITE_RP_2025_19,
                   CITE_RP_2026_24, CITE_401K_STATUTE],
        assumptions=[
            "All IRS limits for 2026 and 2027 are official figures; none are projected.",
            "Payroll stops elective deferrals at the limit; the recommended percentage is rounded up to the plan's step.",
            "Matching contribution uses the stated match rate and match cap per paycheck; no true-up means a cap is lost.",
            "Mega Backdoor room is the 415(c) limit minus employee elective deferrals, employer match and year-to-date nonelective and after-tax contributions; compensation cap applied.",
        ],
        default_assumptions=[],
        pro=dict(title="401(k) & Mega Backdoor Max-Out Paycheck Planner Pro (Excel workbook, 6 tabs)", price_usd=19,
                 url="https://yooniverse418.gumroad.com/l/401k-mega-backdoor-paycheck-planner-pro?" + GUMROAD_UTM),
    ),
    "calc_fire_bridge_sequence": dict(
        basis="official_plus_projected",
        citations=[CITE_RP_2025_32, CITE_RP_2026_35, CITE_IRMAA_2026, CITE_IRMAA_2027,
                   CITE_IRMAA_LOOKBACK, CITE_HHS_FPL, CITE_ACA_8962, CITE_NIIT_MFS,
                   CITE_PENALTY_72T, CITE_SEPP, CITE_RMD],
        assumptions=[
            "Federal income tax, the 10% early-distribution penalty, ACA 400% FPL cliff and 2-year IRMAA lookback only; state tax not modeled.",
            "Year 1 uses the official start-year table; later years scale brackets, standard deduction, LTCG breakpoints, FPL and IRMAA thresholds by the indexation rate.",
            "SEPP compliance is shown, not enforced. Starting a 72(t) series is a legal commitment: if it is changed or stopped before the later of 5 years and age 59 1/2, the IRS applies the 10% penalty and interest retroactively to every dollar already distributed.",
            "Gross_mode is used for scenario comparisons so strategies withdraw the same amount before tax.",
        ],
        default_assumptions=[
            "IRMAA thresholds for premium years after 2027 are projected from the 2027 CMS table; surcharge amounts stay at 2027 levels.",
        ],
        pro=dict(title="FIRE Bridge Withdrawal Sequencer Pro (Excel workbook, 8 tabs)", price_usd=24,
                 url="https://yooniverse418.gumroad.com/l/fire-bridge-withdrawal-sequencer-pro?" + GUMROAD_UTM),
    ),
    "calc_roth_5year_basis": dict(
        basis="official",
        citations=[CITE_PUB_590_B, CITE_CFR_408A_6, CITE_CFR_408A_10, CITE_IRC_408A,
                   CITE_FORM_8606, CITE_FORM_5329, CITE_PUB_590_A, CITE_NOTICE_2025_67,
                   CITE_NOTICE_2026_66],
        assumptions=[
            "Federal rules only; state tax not modeled. Calendar-year taxpayer; the whole year is one period.",
            "Contributions and conversions of a year are assumed to happen before any withdrawal entered for that same year.",
            "No growth is modeled inside the ledger: earnings pool = max(0, balance - remaining basis).",
            "Excess contributions, recharacterizations, QCDs, divorce transfers and inherited Roth IRAs are out of scope.",
            "Ledger years after 2027 hold the 2027 IRA limit and MAGI phase-out constant.",
        ],
        default_assumptions=[],
        pro=dict(title="Roth Basis & 5-Year Clock Ledger Pro (Excel workbook, 8 tabs + helper lots)", price_usd=19,
                 url="https://yooniverse418.gumroad.com/l/roth-basis-5year-clock-ledger-pro?" + GUMROAD_UTM),
    ),
    "calc_dca_xirr_rebalance": dict(
        basis="official",
        citations=[CITE_EXCEL_XIRR, CITE_TOTAL_RETURN, CITE_BOGLEHEADS],
        assumptions=[
            "Contributions are dated the 1st of each month; valuation is one date; months after the valuation date are excluded.",
            "Total return only: dividends and distributions are assumed reinvested; taxes, fees, expense ratios and tracking error are not modeled.",
            "Benchmark shadow uses an assumed constant annual total return (default 8.00%); it is a what-if, not a prediction.",
            "The rebalance plan never sells: every buy is >= 0. The drift path assumes no market moves and a constant contribution.",
        ],
        default_assumptions=[],
        pro=dict(title="DCA Actual-Return vs Benchmark & Rebalance Sheet Pro (Excel workbook, 8 tabs)", price_usd=19,
                 url="https://yooniverse418.gumroad.com/l/dca-benchmark-rebalance-pro?" + GUMROAD_UTM),
    ),
}


def build_meta(tool: str, tax_year: int | None, projected_fields: list[str] | None = None,
               assumptions: list[str] | None = None, basis: str | None = None) -> dict:
    cfg = TOOL_META[tool]
    projected = list(projected_fields or [])
    if basis is None:
        basis = "official_plus_projected" if projected else cfg["basis"]
    if projected == [] and cfg["basis"] == "official_plus_projected":
        basis = "official"
    merged_assumptions = list(cfg["assumptions"]) + list(assumptions or [])
    pro = cfg["pro"]
    return {
        "brand": BRAND,
        "contact": CONTACT,
        "engine": SERVER_NAME,
        "version": __version__,
        "tool": tool,
        "tax_year": tax_year,
        "basis": basis,
        "citations": [dict(c) for c in cfg["citations"]],
        "projected_fields": projected,
        "assumptions": merged_assumptions,
        "disclaimer": DISCLAIMER,
        "pro_workbook": {
            "title": pro["title"],
            "price_usd": pro["price_usd"],
            "bundle_price_usd": BUNDLE_PRICE_USD,
            "bundle_note": BUNDLE_NOTE,
            "bundle_url": BUNDLE_URL,
            "url": pro["url"],
        },
    }
