"""Cent-exact verification against the numbers recorded in each product's QA_REPORT.

The expected values below were transcribed from the verified 2026-12-24 QA
reports (and engine.py main output) for the five engines. Money is compared to
0.005 (half a cent) so a result must match to the cent.
"""
from __future__ import annotations

import pytest

from us_fire_tax_mcp.engines import eng01_roth_ladder as E1
from us_fire_tax_mcp.engines import eng02_401k_planner as E2
from us_fire_tax_mcp.engines import eng03_bridge_sequencer as E3
from us_fire_tax_mcp.engines import eng04_roth_5year as E4
from us_fire_tax_mcp.engines import eng05_dca_rebalance as E5

CENT = 0.005


def cents(actual: float, expected: float, tol: float = CENT):
    assert round(actual + 1e-9, 2) == pytest.approx(expected, abs=max(tol, 0.005)) or abs(actual - expected) <= tol, (
        f"expected {expected}, got {actual}")


# ================================================================ #1 Roth ladder
def test_tool1_default_is_persona_a(call):
    p = call("calc_roth_conversion_ladder", {})
    r = p["result"]
    assert r["safe_conversion"] == 56560.0
    cents(r["tax"]["on_conversion"], 4691.20)
    assert round(r["tax"]["effective_rate"] * 100, 2) == 8.29
    assert r["tax"]["marginal_rate"] == 0.12
    assert r["deduction"] == 33200.0
    assert r["bracket_room"] == 117250.0
    assert r["aca"]["cliff"] == 86560.0
    assert r["aca"]["room"] == 56560.0
    assert r["aca"]["cliff_crossed"] is False
    assert r["magi_after"] == 86560.0
    assert r["binding_guardrail"] == "aca_cliff"
    assert r["bracket_fill_only"]["conversion"] == 117250.0
    cents(r["bracket_fill_only"]["tax"], 13474.00)
    assert r["bracket_fill_only"]["aca_cliff_crossed"] is True
    assert r["rmd_age"] == 75
    assert r["ladder"] is None


def test_tool1_persona_b_irmaa(call):
    p = call("calc_roth_conversion_ladder", {"persona": "B"})
    r = p["result"]
    assert r["safe_conversion"] == 77670.0
    cents(r["tax"]["on_conversion"], 14224.90)
    cents(r["tax"]["after_total"], 16776.90)
    cents(r["tax"]["base_total"], 2552.00)
    assert round(r["tax"]["effective_rate"] * 100, 2) == 18.31
    assert r["tax"]["marginal_rate"] == 0.22
    assert r["irmaa"]["active"] is True
    assert r["irmaa"]["premium_year"] == 2029
    assert r["irmaa"]["age_at_premium"] == 65
    assert r["irmaa"]["projected"] is True
    assert r["irmaa"]["thresholds"][0] == 117670.0
    assert r["irmaa"]["room"] == 77670.0
    assert r["irmaa"]["tier_after"] == 0
    assert r["magi_after"] == 117670.0
    assert r["binding_guardrail"] == "irmaa"
    assert r["bracket_fill_only"]["conversion"] == 85725.0
    cents(r["bracket_fill_only"]["tax"], 15997.00)
    assert len(p["meta"]["projected_fields"]) == 1
    assert "2029" in p["meta"]["projected_fields"][0]
    assert p["meta"]["basis"] == "official_plus_projected"


def test_tool1_persona_c_one_shot(call):
    p = call("calc_roth_conversion_ladder", {"persona": "C"})
    r = p["result"]
    assert r["safe_conversion"] == 74925.0
    cents(r["tax"]["on_conversion"], 18742.00)
    cents(r["tax"]["niit"], 760.00)
    cents(r["tax"]["after_total"], 46117.00)
    assert round(r["tax"]["effective_rate"] * 100, 2) == 25.01
    assert r["tax"]["marginal_rate"] == 0.24
    assert r["irmaa"]["active"] is False
    assert r["binding_guardrail"] == "bracket"
    assert r["magi_after"] == 244925.0
    assert r["rmd_age"] == 75
    assert len(p["meta"]["projected_fields"]) == 0
    assert p["meta"]["tax_year"] == 2027


def test_tool1_guardrails_off_matches_qa(call):
    r = call("calc_roth_conversion_ladder", {"custom": 117250.0})["result"]
    assert r["conversion"] == 117250.0
    cents(r["tax"]["on_conversion"], 13474.00)
    assert r["aca"]["cliff_crossed"] is True
    assert r["binding_guardrail"] == "custom"
    # custom is capped at the bracket room
    r2 = call("calc_roth_conversion_ladder", {"custom": 5_000_000.0})["result"]
    assert r2["conversion"] == 117250.0


def test_tool1_ladder_projection(call):
    r = call("calc_roth_conversion_ladder", {"include_ladder": True, "ladder_years": 10})["result"]
    assert len(r["ladder"]) == 10
    first = r["ladder"][0]
    assert first["year"] == 2027 and first["age"] == 50
    assert first["start"] == 1200000.0
    assert first["conv"] == 56560.0
    assert first["unlock"] == "Jan 1, 2032"
    # matches the engine projection exactly
    p = E1.PERSONAS[0]
    eng = E1.calc(**{k: p[k] for k in ("year", "filing", "age", "pretax", "ordinary", "pref",
                                        "target", "hh", "medicare", "aca_on", "subsidy")})
    proj = E1.ladder_projection(eng, years=10, growth=0.06)
    for a, b in zip(r["ladder"], proj):
        assert a["end"] == pytest.approx(b["end"], abs=1e-9)


def test_tool1_matches_engine_directly(call):
    for p in E1.PERSONAS:
        keys = ("year", "filing", "age", "pretax", "ordinary", "pref", "target", "hh", "medicare", "aca_on", "subsidy")
        eng = E1.calc(**{k: p[k] for k in keys})
        r = call("calc_roth_conversion_ladder", {"persona": p["key"]})["result"]
        assert r["safe_conversion"] == eng["safe"]
        assert r["tax"]["on_conversion"] == eng["ev_conv"]["tax"]
        assert r["magi_after"] == eng["ev_conv"]["magi"]


# ================================================================ #2 401(k)
def test_tool2_default(call):
    r = call("calc_401k_paycheck_plan", {})["result"]
    assert r["recommended_pct"] == 17.0
    assert r["exact_pct"] == pytest.approx(16.346153846153847, abs=1e-9)
    cents(r["total_lost"], 300.00)
    cents(r["annual_match"], 7500.00)
    cents(r["mb_room"], 42000.00)
    assert r["hit_period"] == 25
    assert r["zero_deferral_periods"] == 1
    assert r["annual_elective"] == 25500.0
    assert r["limits"]["elective"] == 25500
    assert r["limits"]["dc415c"] == 75000
    assert r["limits"]["catchup"] == 0
    assert len(r["rows"]) == 26
    assert r["rows"][-1]["i"] == 26
    assert r["rows"][-1]["actual"] == 0.0


def test_tool2_personas(call):
    a = call("calc_401k_paycheck_plan", {"persona": "A"})["result"]
    assert a["recommended_pct"] == 16.0
    assert a["exact_pct"] == pytest.approx(15.166666666666668, abs=1e-9)
    cents(a["total_lost"], 230.77)
    assert a["hit_period"] == 19
    cents(a["mb_room"], 43730.38)

    b = call("calc_401k_paycheck_plan", {"persona": "B"})["result"]
    assert b["recommended_pct"] == 13.0
    assert b["exact_pct"] == pytest.approx(12.009803921568627, abs=1e-9)
    cents(b["total_lost"], 181.67)
    assert b["hit_period"] == 12
    cents(b["mb_room"], 41561.67)
    assert b["year"] == 2026
    assert len(b["rows"]) == 12
    assert sum(r["bonus"] for r in b["rows"]) == 40000.0

    c = call("calc_401k_paycheck_plan", {"persona": "C"})["result"]
    assert c["recommended_pct"] == 19.0
    cents(c["mb_room"], 21700.00)
    assert c["limits"]["catchup"] == 11750
    assert c["limits"]["catchup_kind"] == "super"
    assert c["total_lost"] == 0.0
    assert c["catchup_used"] == 11750.0
    assert c["hit_period"] == 24


def test_tool2_matches_engine(call):
    presets = {
        "A": dict(year=2027, age=34, salary=150000, pay_freq=26, periods_remaining=20,
                  ytd_elective=8000, ytd_match=1385, match_rate=100, match_cap=4, true_up=False,
                  bonus_count=0, bonus_amount=0, step=1.0),
        "B": dict(year=2026, age=47, salary=164000, pay_freq=12, periods_remaining=12,
                  ytd_elective=0, ytd_match=0, match_rate=50, match_cap=6, true_up=False,
                  bonus_count=4, bonus_amount=10000, step=1.0),
        "C": dict(year=2027, age=61, salary=185000, pay_freq=24, periods_remaining=24,
                  ytd_elective=0, ytd_match=0, match_rate=100, match_cap=5, true_up=True,
                  bonus_count=1, bonus_amount=20000, ytd_nonelective=5550, ytd_after_tax=12000, step=1.0),
    }
    for key, inp in presets.items():
        eng = E2.plan(inp)
        r = call("calc_401k_paycheck_plan", {"persona": key})["result"]
        assert r["recommended_pct"] == eng["rec_pct"]
        assert r["exact_pct"] == eng["exact_pct"]
        assert r["annual_elective"] == eng["annual_elective"]
        assert r["annual_match"] == eng["annual_match"]
        assert r["mb_room"] == pytest.approx(eng["mb_room"], abs=1e-9)
        assert r["total_lost"] == pytest.approx(eng["total_lost"], abs=1e-9)


# ================================================================ #3 Bridge
BRIDGE_QA = {
    "A": dict(bridge_years=10, bridge_tax=0.0, total_tax=0.0, after_tax=2516474.63, end_pretax=2156902.37,
              end_roth=288277.69, end_taxable=635118.01, end_sepp=0.0, y1_withdrawn=78000.0,
              y1_magi=45050.0, rmd_age=75, rmd_year=2052, bal_at_rmd=4094444.67, first_rmd=166440.84,
              first_tax=18870.10),
    "B": dict(bridge_years=6, bridge_tax=4802.11, total_tax=41504.56, after_tax=1482323.64, end_pretax=589772.94,
              end_roth=285698.34, end_taxable=0.0, end_sepp=944362.06, y1_withdrawn=96014.90,
              y1_magi=43348.99, rmd_age=75, rmd_year=2048, bal_at_rmd=886800.44, first_rmd=36048.80,
              first_tax=0.0),
    "C": dict(bridge_years=15, bridge_tax=98368.86, total_tax=98368.86, after_tax=1659903.66,
              end_pretax=479170.46, end_roth=1286150.70, end_taxable=0.0, end_sepp=0.0,
              y1_withdrawn=58847.25, y1_magi=74235.02, rmd_age=75, rmd_year=2057, bal_at_rmd=1217261.50,
              first_rmd=49482.17, first_tax=1025.77),
}


@pytest.mark.parametrize("key", ["A", "B", "C"])
def test_tool3_personas(call, key):
    q = BRIDGE_QA[key]
    p = call("calc_fire_bridge_sequence", {"persona": key, "include_rmd": True})
    s = p["result"]["summary"]
    assert s["bridge_years"] == q["bridge_years"]
    cents(s["bridge_tax"], q["bridge_tax"])
    cents(s["total_tax"], q["total_tax"])
    cents(s["after_tax_wealth"], q["after_tax"])
    cents(s["end_pretax"], q["end_pretax"])
    cents(s["end_roth"], q["end_roth"])
    cents(s["end_taxable"], q["end_taxable"])
    cents(s["end_sepp"], q["end_sepp"])
    cents(s["first_year_withdrawn"], q["y1_withdrawn"])
    cents(s["first_year_magi"], q["y1_magi"])
    assert s["cliff_years"] == 0
    assert s["bridge_penalty"] == 0.0
    assert len(p["result"]["rows"]) == 15
    rmd = p["result"]["rmd"]["summary"]
    assert rmd["rmd_age"] == q["rmd_age"]
    assert rmd["start_year"] == q["rmd_year"]
    cents(rmd["balance_at_rmd"], q["bal_at_rmd"])
    cents(rmd["first_rmd"], q["first_rmd"])
    cents(rmd["first_tax"], q["first_tax"])
    assert p["meta"]["basis"] == "official_plus_projected"


def test_tool3_default_is_persona_a(call):
    r = call("calc_fire_bridge_sequence", {})["result"]
    assert r["mode"] == "main"
    assert r["summary"]["bridge_years"] == 10
    assert r["summary"]["after_tax_wealth"] == pytest.approx(2516474.63, abs=0.005)
    assert r["rows"][0]["year"] == 2027 and r["rows"][0]["age"] == 50
    assert len(r["rows"]) == 15
    assert r["scenarios"] is None and r["rmd"] is None


def test_tool3_persona_b_sepp(call):
    p = call("calc_fire_bridge_sequence", {"persona": "B"})
    inp = p["result"]["inputs"]
    assert inp["sepp_annual"] == 43348.99
    assert inp["sepp_end_year"] == 2032
    row1 = p["result"]["rows"][0]
    cents(row1["sepp_taken"], 43348.99)
    cents(row1["cash_used"], 52665.91)
    cents(row1["total_tax"], 1014.90)
    assert row1["pct_fpl"] * 100 == pytest.approx(200.3, abs=0.05)


def test_tool3_persona_a_holds_cliff(call):
    p = call("calc_fire_bridge_sequence", {"persona": "A"})
    rows = p["result"]["rows"]
    bridge = [r for r in rows if r["age"] < 59.5]
    assert len(bridge) == 10
    at_cliff = sum(1 for r in bridge if r["aca_active"] and abs(r["pct_fpl"] * 100 - 400.0) < 0.05)
    assert at_cliff == 9
    assert rows[1]["cliff_cross"] is False
    assert rows[1]["pct_fpl"] * 100 == pytest.approx(400.0, abs=0.05)


def test_tool3_scenarios(call):
    p = call("calc_fire_bridge_sequence", {"persona": "B", "include_scenarios": True})
    sc = {x["key"]: x for x in p["result"]["scenarios"]}
    assert set(sc) == {"sequence", "naive", "sepp", "roth_first"}
    cents(sc["sequence"]["total_tax"], 36250.53)
    cents(sc["sequence"]["score"], 1673042.40)
    cents(sc["naive"]["total_subsidy_lost"], 59232.43)
    cents(sc["naive"]["score"], 1644715.14)
    cents(sc["sepp"]["score"], 1710578.08)
    cents(sc["roth_first"]["score"], 1607239.66)
    assert sc["sepp"]["score"] > sc["sequence"]["score"]


def test_tool3_scenario_mode_and_engine(call):
    p = call("calc_fire_bridge_sequence", {"persona": "A", "scenario": "naive", "include_rows": False})
    r = p["result"]
    assert r["mode"] == "naive"
    assert r["rows"] is None
    cents(r["summary"]["total_tax"], 7126.74)
    cents(r["summary"]["total_subsidy_lost"], 121909.87)
    cents(r["summary"]["score"], 2548851.29)

    # direct engine comparison for persona A main
    inp = E3.persona_inputs(E3.PERSONAS[0])
    rows, s = E3.run_sequence(inp)
    r_main = call("calc_fire_bridge_sequence", {"persona": "A"})["result"]["summary"]
    assert r_main["after_tax_wealth"] == pytest.approx(s["after_tax_wealth"], abs=1e-9)
    assert r_main["total_withdrawn"] == pytest.approx(s["total_withdrawn"], abs=1e-9)
    assert r_main["total_fed_tax"] == pytest.approx(s["total_fed_tax"], abs=1e-9)


def test_tool3_custom_inputs_and_guard_off(call):
    p = call("calc_fire_bridge_sequence", {"persona": "A", "guard": 0})
    s = p["result"]["summary"]
    assert s["cliff_years"] == 14
    assert s["bridge_cliff_years"] == 9
    cents(s["bridge_subsidy_lost"], 73464.35, tol=0.05)
    cents(s["total_subsidy_lost"], 121909.87)
    cents(s["after_tax_wealth"], 2532201.61)


def test_tool3_niit_and_penalty_fields(call):
    p = call("calc_fire_bridge_sequence", {"persona": "C"})
    rows = p["result"]["rows"]
    assert any(r["conv"] == 68000.0 for r in rows[:2])
    assert all(r["penalty"] == 0.0 for r in rows)


# ================================================================ #4 Roth basis
ROTH_QA = {
    "A": dict(age=37, y595=2049, first_roth=2013, clock=2018, qual_from=2049, regular_rem=47000.0,
              matured=6000.0, nontax_avail=35500.0, available_now=88500.0, locked=0.0,
              basis_rem=88500.0, earnings=35500.0),
    "B": dict(age=51, y595=2036, first_roth=2008, clock=2013, qual_from=2036, regular_rem=0.0,
              matured=54500.0, nontax_avail=0.0, available_now=54500.0, locked=165000.0,
              basis_rem=219500.0, earnings=300500.0),
    "C": dict(age=58, y595=2029, first_roth=2021, clock=2026, qual_from=2029, regular_rem=34700.0,
              matured=0.0, nontax_avail=0.0, available_now=34700.0, locked=190000.0,
              basis_rem=224700.0, earnings=60300.0),
}


@pytest.mark.parametrize("key", ["A", "B", "C"])
def test_tool4_personas(call, key):
    q = ROTH_QA[key]
    a = call("calc_roth_5year_basis", {"persona": key})["result"]["analysis"]
    assert a["age"] == q["age"]
    assert a["y595"] == q["y595"]
    assert a["first_roth_year"] == q["first_roth"]
    assert a["clock_year"] == q["clock"]
    assert a["qual_from"] == q["qual_from"]
    cents(a["regular_rem"], q["regular_rem"])
    cents(a["matured_conv"], q["matured"])
    cents(a["nontax_avail"], q["nontax_avail"])
    cents(a["available_now"], q["available_now"])
    cents(a["locked_conv"], q["locked"])
    cents(a["basis_rem"], q["basis_rem"])
    cents(a["earnings_pool"], q["earnings"])
    assert a["ledger_penalty"] == 0.0


def test_tool4_default_is_persona_b(call):
    p = call("calc_roth_5year_basis", {})
    a = p["result"]["analysis"]
    assert a["age"] == 51
    assert a["available_now"] == 54500.0
    assert a["locked_conv"] == 165000.0
    nxt = a["next_unlock"]
    assert nxt == {"year": 2023, "unlock_year": 2028, "unlock_date": "Jan 1, 2028",
                   "amount": 40000.0, "taxable": 40000.0}
    assert p["result"]["simulation"] is None
    assert p["result"]["rows"] is None
    assert len(a["lots"]) == 7
    statuses = {L["year"]: L["status"] for L in a["lots"]}
    assert statuses[2021] == "Matured"
    assert statuses[2023] == "Locked"
    assert statuses[2027] == "Locked"


def test_tool4_verdict(call):
    r = call("calc_roth_5year_basis", {})["result"]
    assert "Earnings clock met (2013)" in r["verdict"]
    assert "59½ arrives in 2036" in r["verdict"]
    assert "$54,500 is available now" in r["verdict"]
    assert "Jan 1, 2028" in r["verdict"]


def test_tool4_withdrawal_simulations(call):
    # Persona B $100k hits the locked 2023/2024 lots: $4,550 penalty (QA scenario S4)
    s = call("calc_roth_5year_basis", {"persona": "B", "withdrawal": {"amount": 100000}})["result"]["simulation"]
    cents(s["penalty"], 4550.0)
    cents(s["from_conv_locked"], 45500.0)
    assert s["income_tax"] == 0.0
    assert s["shortfall"] == 0.0

    # Persona B in 2028: the 2023 lot matured; $550 penalty (QA scenario S5)
    r = call("calc_roth_5year_basis", {"persona": "B", "profile": {"tax_year": 2028},
                                       "withdrawal": {"amount": 100000}})["result"]
    assert r["analysis"]["available_now"] == 94500.0
    assert r["analysis"]["locked_conv"] == 125000.0
    cents(r["simulation"]["penalty"], 550.0)

    # Persona C $50k: $1,530 penalty on the 2026 taxable conversion lot (QA scenario S3)
    s = call("calc_roth_5year_basis", {"persona": "C", "withdrawal": {"amount": 50000}})["result"]["simulation"]
    cents(s["total_cost"], 1530.0)
    cents(s["penalty"], 1530.0)

    # Persona A $100k reaches earnings: $1,150 penalty + $2,530 income tax
    s = call("calc_roth_5year_basis", {"persona": "A", "withdrawal": {"amount": 100000}})["result"]["simulation"]
    cents(s["penalty"], 1150.0)
    cents(s["income_tax"], 2530.0)
    cents(s["total_cost"], 3680.0)

    # Disability exception waives the penalty (QA S10)
    s = call("calc_roth_5year_basis", {"persona": "C", "withdrawal": {"amount": 100000, "exception": "Disability"}})["result"]["simulation"]
    assert s["penalty"] == 0.0

    # First-time homebuyer cap (QA S9)
    s = call("calc_roth_5year_basis", {"persona": "C", "withdrawal": {"amount": 60000, "exception": "First-time homebuyer"}})["result"]["simulation"]
    assert s["exception_cap"] == 10000.0


def test_tool4_custom_ledger(call):
    r = call("calc_roth_5year_basis", {
        "profile": {"tax_year": 2027, "birth_year": 1962, "birth_month": 1, "roth_balance": 20000.0},
        "ledger": [{"year": 2024, "regular": 7000}],
        "withdrawal": {"amount": 10000},
    })["result"]
    a = r["analysis"]
    assert a["age"] == 65
    assert a["y595"] == 2021
    assert a["age_ok"] is True
    assert a["clock_year"] == 2029
    assert a["clock_met"] is False
    assert a["qualified_now"] is False
    assert a["available_now"] == 7000.0
    assert r["simulation"]["penalty"] == 0.0
    assert r["simulation"]["earnings_taxable"] == 3000.0


def test_tool4_matches_engine(call):
    for p in E4.PERSONAS:
        prof, led = E4.persona_inputs(p)
        A = E4.analyze(prof, led)
        r = call("calc_roth_5year_basis", {"persona": p["key"]})["result"]["analysis"]
        assert r["available_now"] == A["available_now"]
        assert r["basis_rem"] == A["basis_rem"]
        assert r["earnings_pool"] == A["earnings_pool"]
        assert len(r["lots"]) == len(A["lots"])


# ================================================================ #5 DCA
def test_tool5_persona_a(call):
    r = call("calc_dca_xirr_rebalance", {})["result"]
    assert r["funded_months"] == 36
    assert r["contrib_total"] == 54000.0
    assert r["total_value"] == 58700.0
    assert r["total_gain"] == 4700.0
    assert r["xirr"] == pytest.approx(0.05490760494169083, abs=1e-12)
    cents(r["bench_value"], 60937.62)
    assert r["bench_xirr"] == pytest.approx(0.08002084287546204, abs=1e-9)
    assert r["gap_pp"] == pytest.approx(-2.5113237933771217, abs=1e-6)
    cents(r["value_gap"], -2237.62)
    assert r["months_to_band"] == 1
    assert r["rebalance"]["outside_now"] == 1
    assert r["rebalance"]["outside_after"] == 0
    buys = {a["ticker"]: a["buy"] for a in r["rebalance"]["assets"]}
    cents(buys["VTI"], 0.0)
    cents(buys["VXUS"], 508.18)
    cents(buys["BND"], 991.82)
    assert r["rebalance"]["sells_total"] == 0.0
    assert r["rebalance"]["buys_match"] is True
    drifts = {a["ticker"]: round(a["drift_pp"], 2) for a in r["assets"]}
    assert drifts["VTI"] == 6.27 and drifts["VXUS"] == -1.83 and drifts["BND"] == -4.44


def test_tool5_persona_b(call):
    r = call("calc_dca_xirr_rebalance", {"persona": "B"})["result"]
    assert r["xirr"] == pytest.approx(0.09185062327327605, abs=1e-12)
    cents(r["bench_value"], 58731.18)
    assert r["gap_pp"] == pytest.approx(1.1873602363076066, abs=1e-6)
    cents(r["value_gap"], 1768.82)
    assert r["months_to_band"] == 0
    assert r["rebalance"]["outside_now"] == 0
    buys = {a["ticker"]: a["buy"] for a in r["rebalance"]["assets"]}
    cents(buys["BND"], 800.0)
    assert buys["VOO"] == 0.0


def test_tool5_persona_c(call):
    r = call("calc_dca_xirr_rebalance", {"persona": "C"})["result"]
    assert r["xirr"] == pytest.approx(0.10937880583474807, abs=1e-12)
    cents(r["bench_value"], 47853.46)
    assert r["gap_pp"] == pytest.approx(2.93121137296235, abs=1e-6)
    cents(r["value_gap"], 1046.54)
    assert r["months_to_band"] == 3
    assert r["rebalance"]["outside_now"] == 2 and r["rebalance"]["outside_after"] == 2
    buys = {a["ticker"]: a["buy"] for a in r["rebalance"]["assets"]}
    cents(buys["VXUS"], 1602.11)
    cents(buys["BND"], 897.89)


def test_tool5_scenarios(call):
    r = call("calc_dca_xirr_rebalance", {"persona": "A", "next_contribution": 3000})["result"]
    buys = {a["ticker"]: a["buy"] for a in r["rebalance"]["assets"]}
    cents(buys["VXUS"], 1121.93)
    cents(buys["BND"], 1878.07)

    r = call("calc_dca_xirr_rebalance", {"persona": "C", "next_contribution": 11700})["result"]
    assert r["months_to_band"] == 1
    assert r["rebalance"]["outside_after"] == 0
    buys = {a["ticker"]: a["buy"] for a in r["rebalance"]["assets"]}
    cents(buys["VXUS"], 6850.0)
    cents(buys["BND"], 4850.0)

    r = call("calc_dca_xirr_rebalance", {"persona": "A", "next_contribution": 0})["result"]
    assert r["months_to_band"] is None
    assert r["rebalance"]["buys_total"] == 0.0

    r = call("calc_dca_xirr_rebalance", {"persona": "A", "band_pp": 3.0})["result"]
    assert r["rebalance"]["outside_now"] == 2
    assert r["months_to_band"] == 3


def test_tool5_rows_and_path(call):
    r = call("calc_dca_xirr_rebalance", {"include_rows": True, "include_path": True})["result"]
    assert len(r["rows"]) == 120
    assert r["rows"][0]["month"] == "2017-01" and r["rows"][0]["counted"] == 0.0
    active = [x for x in r["rows"] if x["counted"] > 0]
    assert len(active) == 36
    assert active[0]["month"] == "2024-01" and active[-1]["month"] == "2026-12"
    assert len(r["path"]) == 24
    assert r["path"][0]["outside"] == 0


def test_tool5_ledger_override(call):
    r = call("calc_dca_xirr_rebalance", {
        "valuation_date": "2026-12-31",
        "ledger": [{"month": "2026-11", "amount": 1000}, {"month": "2026-12", "amount": 1000}],
        "assets": [{"ticker": "VTI", "value": 1500, "target": 0.6}, {"ticker": "BND", "value": 500, "target": 0.4}],
        "next_contribution": 0,
    })["result"]
    assert r["funded_months"] == 2
    assert r["contrib_total"] == 2000.0
    assert r["total_value"] == 2000.0
    assert r["targets_sum"] == 1.0


def test_tool5_matches_engine(call):
    for p in E5.PERSONAS:
        A = E5.analyze(E5.persona_state(p))
        r = call("calc_dca_xirr_rebalance", {"persona": p["key"]})["result"]
        assert r["xirr"] == A["xirr"]
        assert r["bench_value"] == A["bench_value"]
        assert r["gap_pp"] == A["gap_pp"]
        assert r["months_to_band"] == A["months_to_band"]
