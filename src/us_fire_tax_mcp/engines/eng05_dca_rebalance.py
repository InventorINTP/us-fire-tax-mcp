#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reference engine for the DCA Actual-Return vs Benchmark & Rebalance Sheet (Lite + Pro).

Single source of truth for every number in the Lite calculator, the Pro
workbook and the QA harness. The workbook's live formulas and the Lite's
JavaScript mirror the functions below.

WHAT THIS MODEL DOES
--------------------
1. DCA XIRR (money-weighted return). You contributed C_m on the 1st of each
   month (negative cash flow). On the valuation date your portfolio is worth V
   (one positive cash flow). XIRR is the annual rate r that makes
       NPV(r) = SUM_i  CF_i * (1 + r) ^ (days_i / 365) = 0
   where days_i is the number of days from flow i to the valuation date. This
   is the same equation as Excel's XIRR function (actual/365), multiplied by a
   positive constant (1+r)^(T/365). It is solved with Newton's method
   (30 iterations from an 8% guess).
2. Benchmark shadow. The same contributions, on the same dates, go into a
   benchmark instead. A price index starts at 1.000 at the start of the first
   window month and grows every month by f = (1 + r_b)^(1/12), where r_b is the
   benchmark's annual total return (dividends reinvested). Each contribution
   buys units at the start-of-month price, so a contribution made i months
   before the last active month is worth C * f^(L - i + 1) at the valuation
   date. The Pro BENCHMARK_SHADOW tab exposes the monthly return column: the
   default is that constant f - 1, and you can overwrite any month with the
   benchmark's actual monthly total return. The shadow XIRR is then solved on
   the shadow cash flows with the same Newton engine.
3. No-sell rebalance (cash-flow rebalancing). Given current values V_i, target
   weights t_i, and next contribution B:
       new total        N = SUM(V_i) + B
       target dollars   T_i = t_i * N
       deficit          D_i = MAX(0, T_i - V_i)
       if SUM(D) <= B:  buy_i = D_i + (B - SUM(D)) * t_i      (hit target, then pro rata)
       else:            buy_i = B * D_i / SUM(D)              (spread over the shortfalls)
   Every buy_i is >= 0: nothing is sold.
4. Drift band. An asset is "Outside band" when |current weight - target| > band
   (default 5.0 percentage points). "Inside band" otherwise.
5. Drift path. Repeat the no-sell allocation for up to 24 months with no market
   moves and the same contribution, and report how many months until every
   asset is back inside the band.

HONEST LIMITS
-------------
* Total return only: prices/values are assumed to include dividends and
  distributions reinvested. Taxes, fees, expense ratios and tracking error are
  not modeled.
* Contributions are dated the 1st of each month and the valuation is a single
  date. Intra-month timing, contributions on other days, withdrawals, and
  rebalancing by selling are out of scope (the rebalance plan never sells).
* The benchmark shadow is a what-if on the cash flows you enter: it is not a
  tax-adjusted comparison and not a prediction.
* The drift path assumes no market moves and a constant monthly contribution.
* Educational planning tool, not investment, tax or legal advice.
"""

import datetime as dt

# ---------------------------------------------------------------- calendar
START_YEAR, START_MONTH = 2017, 1
N_MONTHS = 120  # Jan 2017 .. Dec 2026


def _month_seq():
    out = []
    for i in range(N_MONTHS):
        y = START_YEAR + (START_MONTH - 1 + i) // 12
        m = (START_MONTH - 1 + i) % 12 + 1
        out.append(dt.date(y, m, 1))
    return out


MONTHS = _month_seq()
MONTH_KEYS = [f"{d.year:04d}-{d.month:02d}" for d in MONTHS]
MONTH_INDEX = {k: i for i, k in enumerate(MONTH_KEYS)}
DEFAULT_VALUATION = "2026-12-31"
ITERS = 30
GUESS = 0.08
R_LO, R_HI = -0.95, 5.0
PATH_MONTHS = 24
N_ASSETS = 4
BENCHMARKS = ["VOO · S&P 500", "VTI · US total market", "VXUS · Intl developed", "3-Fund 60/30/10", "Custom"]


def month_key(d):
    return f"{d.year:04d}-{d.month:02d}"


def parse_date(s):
    if isinstance(s, dt.date):
        return s
    y, m, d = (int(x) for x in str(s).split("-")[:3])
    return dt.date(y, m, d if d else 1)


def parse_month(s):
    """'YYYY-MM' -> date(first of month)."""
    y, m = str(s).split("-")[:2]
    return dt.date(int(y), int(m), 1)


def month_add(d, k):
    y = d.year + (d.month - 1 + k) // 12
    m = (d.month - 1 + k) % 12 + 1
    return dt.date(y, m, 1)


def last_day_of_month(d):
    nxt = month_add(d, 1)
    return nxt - dt.timedelta(days=1)


# ---------------------------------------------------------------- state
def new_state():
    return dict(
        valuation_date=DEFAULT_VALUATION,
        monthly=1500.0, start_month="2024-01", n_months=36,
        ledger={},  # optional: {"2024-01": 1500.0, ...} overrides monthly/start/n_months
        assets=[dict(ticker="", value=0.0, target=0.0) for _ in range(N_ASSETS)],
        benchmark="VOO · S&P 500",
        benchmark_return=0.08,
        band_pp=5.0,
        next_contribution=1500.0,
    )


def schedule(state):
    """month key -> contribution amount (only funded months)."""
    led = state.get("ledger")
    out = {}
    if led:
        for k, v in led.items():
            try:
                c = float(v or 0)
            except Exception:
                c = 0.0
            if c > 0:
                kk = str(k)[:7]
                if kk in MONTH_INDEX:
                    out[kk] = out.get(kk, 0.0) + c
        return out
    monthly = float(state.get("monthly") or 0)
    n = int(state.get("n_months") or 0)
    if monthly > 0 and n > 0 and state.get("start_month"):
        d0 = parse_month(state["start_month"])
        for i in range(n):
            d = month_add(d0, i)
            kk = month_key(d)
            if kk in MONTH_INDEX:
                out[kk] = out.get(kk, 0.0) + monthly
    return out


def _assets(state):
    a = list(state.get("assets") or [])
    out = []
    for i in range(N_ASSETS):
        item = a[i] if i < len(a) else {}
        out.append(dict(ticker=str(item.get("ticker", "") or ""),
                        value=max(0.0, float(item.get("value") or 0)),
                        target=float(item.get("target") or 0)))
    return out


# ---------------------------------------------------------------- XIRR
def xirr(flows, guess=GUESS, iters=ITERS, lo=R_LO, hi=R_HI):
    """flows: list of (days_from_valuation, cash_flow). Newton's method.

    Returns (rate, npv_at_rate, converged, trace) where trace is the list of
    (iteration, rate, npv, dnpv) actually visited (length iters).
    """
    r = float(guess)
    trace = []
    for k in range(iters):
        npv = 0.0
        dnpv = 0.0
        base = 1.0 + r
        for days, cf in flows:
            if cf == 0:
                continue
            y = days / 365.0
            f = base ** y
            npv += cf * f
            dnpv += cf * y * (base ** (y - 1.0))
        trace.append((k, r, npv, dnpv))
        if abs(dnpv) < 1e-12:
            break
        nr = r - npv / dnpv
        if nr < lo:
            nr = lo
        if nr > hi:
            nr = hi
        r = nr
    # final npv at the answer
    npv = 0.0
    base = 1.0 + r
    for days, cf in flows:
        if cf == 0:
            continue
        npv += cf * base ** (days / 365.0)
    return r, npv, abs(npv) < 0.01, trace


# ---------------------------------------------------------------- rebalance
def rebalance(values, targets, contribution, band_pp, tickers=None):
    """No-sell cash-flow rebalancing (see module docstring)."""
    values = [max(0.0, float(v or 0)) for v in values]
    targets = [float(t or 0) for t in targets]
    tickers = list(tickers or []) + [""] * N_ASSETS
    V = sum(values)
    B = max(0.0, float(contribution or 0))
    new_total = V + B
    out_assets = []
    deficits = [max(0.0, t * new_total - v) if new_total > 0 else 0.0 for v, t in zip(values, targets)]
    sum_d = sum(deficits)
    buys = []
    for v, t, d in zip(values, targets, deficits):
        if B <= 0 or new_total <= 0:
            b = 0.0
        elif sum_d <= B + 1e-12:
            b = d + (B - sum_d) * t
        elif sum_d > 0:
            b = B * d / sum_d
        else:
            b = 0.0
        if b < 0:
            b = 0.0
        buys.append(b)
    # fix tiny rounding: keep the buys summing to B exactly
    if B > 0 and buys:
        diff = B - sum(buys)
        buys[-1] += diff
        if buys[-1] < 0:
            buys[-1] = 0.0
    for i, (v, t, d, b) in enumerate(zip(values, targets, deficits, buys)):
        cur_w = (v / V) if V > 0 else 0.0
        cur_drift = (cur_w - t) * 100.0
        post_v = v + b
        post_w = (post_v / new_total) if new_total > 0 else 0.0
        post_drift = (post_w - t) * 100.0
        out_assets.append(dict(
            ticker=str(tickers[i] or ""), value=v, target=t,
            current_weight=cur_w, current_drift_pp=cur_drift,
            current_status=("Outside band" if abs(cur_drift) > band_pp + 1e-9 else "Inside band"),
            target_dollars=(t * new_total),
            deficit=d, buy=b, sell=0.0,
            post_value=post_v, post_weight=post_w, post_drift_pp=post_drift,
            post_status=("Outside band" if abs(post_drift) > band_pp + 1e-9 else "Inside band"),
        ))
    outside_now = sum(1 for a in out_assets if a["current_status"] == "Outside band")
    outside_after = sum(1 for a in out_assets if a["post_status"] == "Outside band")
    return dict(
        total_before=V, contribution=B, total_after=new_total, band_pp=band_pp,
        sum_deficits=sum_d, assets=out_assets,
        outside_now=outside_now, outside_after=outside_after,
        buys_total=sum(a["buy"] for a in out_assets),
        sells_total=sum(a["sell"] for a in out_assets),
        rebalance_needed=(outside_now > 0),
        buys_match=(abs(sum(a["buy"] for a in out_assets) - B) < 0.01),
    )


def drift_path(values, targets, contribution, band_pp, months=PATH_MONTHS, tickers=None):
    """Repeat the no-sell allocation for `months` months with no market moves."""
    vals = [max(0.0, float(v or 0)) for v in values]
    out = []
    first_inside = 0 if sum(1 for v, t in zip(vals, targets) if abs((v / sum(vals) if sum(vals) > 0 else 0) - t) * 100 > band_pp + 1e-9) == 0 else None
    for k in range(1, months + 1):
        rb = rebalance(vals, targets, contribution, band_pp, tickers)
        vals = [a["post_value"] for a in rb["assets"]]
        out.append(dict(month=k, total=sum(vals), values=list(vals),
                        buys=[a["buy"] for a in rb["assets"]],
                        outside=rb["outside_after"]))
        if first_inside is None and rb["outside_after"] == 0:
            first_inside = k
    return out, first_inside


# ---------------------------------------------------------------- analysis
def analyze(state):
    valdate = parse_date(state.get("valuation_date", DEFAULT_VALUATION))
    sched = schedule(state)
    assets = _assets(state)
    values = [a["value"] for a in assets]
    targets = [a["target"] for a in assets]
    total_value = sum(values)
    band_pp = float(state.get("band_pp", 5.0))

    rows = []
    contrib_total = 0.0
    funded = 0
    first_date = None
    last_date = None
    flows = []
    for i, d in enumerate(MONTHS):
        c = float(sched.get(MONTH_KEYS[i], 0.0))
        active = 1 if d <= valdate else 0
        eff = c if active else 0.0
        days = max(0, (valdate - d).days)
        rows.append(dict(index=i + 1, date=d.isoformat(), month=MONTH_KEYS[i], contribution=c,
                         active=active, counted=eff, days=days))
        if eff > 0:
            funded += 1
            contrib_total += eff
            first_date = first_date or d
            last_date = d
        if eff > 0:
            flows.append((days, -eff))
    flows.append((0, total_value))

    rate, npv, converged, trace = xirr(flows)
    b = float(state.get("benchmark_return", 0.08))
    f = (1.0 + b) ** (1.0 / 12.0)
    fflows = []        # shadow cash flows for the XIRR solver
    bench_value = 0.0
    last_active = -1
    for i, r in enumerate(rows):
        if r["active"]:
            last_active = i
    for i, r in enumerate(rows):
        if r["active"]:
            fflows.append((r["days"], -r["counted"]))
    for i, r in enumerate(rows):
        if r["counted"] > 0 and last_active >= i:
            bench_value += r["counted"] * (f ** (last_active - i + 1))
    fflows.append((0, bench_value))
    bench_rate, bench_npv, bench_conv, _btrace = xirr(fflows)
    gap_pp = (rate - bench_rate) * 100.0
    value_gap = total_value - bench_value

    tickers = [a["ticker"] for a in assets]
    rb = rebalance(values, targets, state.get("next_contribution", 0.0), band_pp, tickers)
    path, months_to_band = drift_path(values, targets, state.get("next_contribution", 0.0), band_pp, tickers=tickers)

    for i, a in enumerate(assets):
        a["weight"] = (a["value"] / total_value) if total_value > 0 else 0.0
        a["drift_pp"] = (a["weight"] - a["target"]) * 100.0
        a["status"] = ("Outside band" if abs(a["drift_pp"]) > band_pp + 1e-9 else "Inside band")

    targets_sum = sum(targets)
    targets_ok = abs(targets_sum - 1.0) < 1e-6
    total_gain = total_value - contrib_total
    multiple = (total_value / contrib_total) if contrib_total > 0 else 0.0

    return dict(
        valuation_date=valdate.isoformat(),
        monthly=float(state.get("monthly") or 0), start_month=state.get("start_month"),
        n_months=int(state.get("n_months") or 0),
        benchmark=state.get("benchmark", BENCHMARKS[0]), benchmark_return=b,
        band_pp=band_pp, next_contribution=float(state.get("next_contribution") or 0),
        rows=rows, assets=assets, values=values, targets=targets,
        targets_sum=targets_sum, targets_ok=targets_ok,
        total_value=total_value, contrib_total=contrib_total, funded_months=funded,
        first_date=(first_date.isoformat() if first_date else None),
        last_date=(last_date.isoformat() if last_date else None),
        total_gain=total_gain, multiple=multiple,
        xirr=rate, npv_at_xirr=npv, converged=converged, trace=trace,
        bench_value=bench_value, bench_xirr=bench_rate, bench_npv=bench_npv, bench_converged=bench_conv,
        last_active_index=last_active, gap_pp=gap_pp, value_gap=value_gap,
        rebalance=rb, path=path, months_to_band=months_to_band,
        verdict=verdict_text(dict(
            xirr=rate, bench_xirr=bench_rate, gap_pp=gap_pp, value_gap=value_gap,
            total_value=total_value, bench_value=bench_value, benchmark=state.get("benchmark", BENCHMARKS[0]),
            bench_return=b, rebalance=rb, band_pp=band_pp, months_to_band=months_to_band,
            total_gain=total_gain, contrib_total=contrib_total,
        )),
    )


def _money(v):
    return "$" + format(round(v), ",d")


def verdict_text(d):
    x = d["xirr"] * 100
    bx = d["bench_xirr"] * 100
    gap = d["gap_pp"]
    if abs(gap) < 0.005:
        rel = "level with the benchmark"
    elif gap > 0:
        rel = f"ahead of the benchmark by {gap:.2f} pp a year"
    else:
        rel = f"behind the benchmark by {abs(gap):.2f} pp a year"
    name = str(d["benchmark"]).split(" ·")[0]
    head = (f"Your money-weighted return (XIRR) is {x:.2f}% a year. The same cash flows in {name} at "
            f"{d['bench_return']*100:.2f}% a year would be {_money(d['bench_value'])} vs your {_money(d['total_value'])}: "
            f"{rel} ({_money(abs(d['value_gap']))} {'ahead' if d['value_gap'] >= 0 else 'behind'}).")
    rb = d["rebalance"]
    out = [a for a in rb["assets"] if a["current_status"] == "Outside band" and a["value"] + a["buy"] > 0]
    buys = ", ".join(f"{a['ticker'] or ('Asset ' + str(i + 1))} {_money(a['buy'])}" for i, a in enumerate(rb["assets"]) if a["buy"] > 0.5) or "nothing (no contribution entered)"
    if rb["outside_now"] == 0:
        tail = f" All assets are inside the ±{rb['band_pp']:.0f} pp band, so no rebalance is needed: the next {_money(rb['contribution'])} just goes to target ({buys})."
    else:
        names = ", ".join((a["ticker"] or "Asset") for a in rb["assets"] if a["current_status"] == "Outside band")
        tail = f" {names} outside the ±{rb['band_pp']:.0f} pp band. Without selling, the next {_money(rb['contribution'])} buys: {buys}."
        if rb["outside_after"] == 0:
            tail += " That is enough to bring every asset back inside the band."
        else:
            mtb = d["months_to_band"]
            tail += (" After this buy some assets are still outside the band; with no market moves and the same contribution, "
                     + (f"it takes about {mtb} month(s) to get back inside." if mtb else "it takes more than 24 months to get back inside.")
                     )
    return head + tail


# ---------------------------------------------------------------- personas
def build_personas():
    A = dict(
        key="A", name="3-Fund steady · $1,500/mo · 36 months",
        desc=("$1,500 a month from Jan 2024 to Dec 2026 into VTI / VXUS / BND. VTI has run 6.3 pp over target; "
              "one more $1,500 contribution brings it back inside the ±5 pp band without selling."),
        state=dict(
            valuation_date="2026-12-31", monthly=1500.0, start_month="2024-01", n_months=36,
            assets=[dict(ticker="VTI", value=38900.0, target=0.60),
                    dict(ticker="VXUS", value=13600.0, target=0.25),
                    dict(ticker="BND", value=6200.0, target=0.15),
                    dict(ticker="", value=0.0, target=0.0)],
            benchmark="VOO · S&P 500", benchmark_return=0.08, band_pp=5.0, next_contribution=1500.0,
        ),
    )
    B = dict(
        key="B", name="Two-fund inside band · $800/mo · 60 months",
        desc=("$800 a month from Jan 2022 to Dec 2026 into VOO / BND. Both funds are inside the ±5 pp band; "
              "the next contribution only tops up the underweight bond fund."),
        state=dict(
            valuation_date="2026-12-31", monthly=800.0, start_month="2022-01", n_months=60,
            assets=[dict(ticker="VOO", value=51200.0, target=0.80),
                    dict(ticker="BND", value=9300.0, target=0.20),
                    dict(ticker="", value=0.0, target=0.0),
                    dict(ticker="", value=0.0, target=0.0)],
            benchmark="VOO · S&P 500", benchmark_return=0.08, band_pp=5.0, next_contribution=800.0,
        ),
    )
    C = dict(
        key="C", name="Late starter, big drift · $2,500/mo · 18 months",
        desc=("$2,500 a month from Jul 2025 to Dec 2026 into VTI / VXUS / BND. VTI is 11.8 pp over target; "
              "new money alone cannot fix that in one month."),
        state=dict(
            valuation_date="2026-12-31", monthly=2500.0, start_month="2025-07", n_months=18,
            assets=[dict(ticker="VTI", value=30300.0, target=0.50),
                    dict(ticker="VXUS", value=8300.0, target=0.25),
                    dict(ticker="BND", value=10300.0, target=0.25),
                    dict(ticker="", value=0.0, target=0.0)],
            benchmark="VOO · S&P 500", benchmark_return=0.08, band_pp=5.0, next_contribution=2500.0,
        ),
    )
    return [A, B, C]


PERSONAS = build_personas()


def persona_state(p):
    s = dict(p["state"])
    s["assets"] = [dict(a) for a in p["state"]["assets"]]
    return s


# ---------------------------------------------------------------- scenarios
def scenario_defs():
    return [
        dict(id="S1", name="Persona A default · 3-Fund steady", base="A", edit={}),
        dict(id="S2", name="Persona B default · inside band, no rebalance needed", base="B", edit={}),
        dict(id="S3", name="Persona C default · big drift, new money only partly closes it", base="C", edit={}),
        dict(id="S4", name="Persona A · next contribution doubled to $3,000", base="A",
             edit=dict(next_contribution=3000.0)),
        dict(id="S5", name="Persona C · next contribution $11,700 equals the total deficit", base="C",
             edit=dict(next_contribution=11700.0)),
        dict(id="S6", name="Persona C + a legacy fund at 0% target: it stays overweight and is never sold", base="C",
             edit=dict(assets=[dict(ticker="VTI", value=30300.0, target=0.50),
                                dict(ticker="VXUS", value=8300.0, target=0.25),
                                dict(ticker="BND", value=10300.0, target=0.25),
                                dict(ticker="OLD", value=5000.0, target=0.0)])),
        dict(id="S7", name="Persona A · no next contribution ($0), buys stay zero", base="A",
             edit=dict(next_contribution=0.0)),
        dict(id="S8", name="Persona A · tight 3 pp band flags VTI and BND", base="A",
             edit=dict(band_pp=3.0)),
        dict(id="S9", name="Persona A valued at Dec 31, 2025 · only 24 months count", base="A",
             edit=dict(valuation_date="2025-12-31", assets=[dict(ticker="VTI", value=24200.0, target=0.60),
                                                              dict(ticker="VXUS", value=9100.0, target=0.25),
                                                              dict(ticker="BND", value=5100.0, target=0.15),
                                                              dict(ticker="", value=0.0, target=0.0)])),
        dict(id="S10", name="Persona B · benchmark assumption raised to 10%", base="B",
             edit=dict(benchmark_return=0.10)),
        dict(id="S11", name="Persona B · re-enter holdings at exact target (zero drift)", base="B",
             edit=dict(assets=[dict(ticker="VOO", value=48400.0, target=0.80),
                                dict(ticker="BND", value=12100.0, target=0.20),
                                dict(ticker="", value=0.0, target=0.0),
                                dict(ticker="", value=0.0, target=0.0)])),
        dict(id="S12", name="Persona A · losing portfolio (value below contributions, negative XIRR)", base="A",
             edit=dict(assets=[dict(ticker="VTI", value=33100.0, target=0.60),
                                dict(ticker="VXUS", value=10800.0, target=0.25),
                                dict(ticker="BND", value=4100.0, target=0.15),
                                dict(ticker="", value=0.0, target=0.0)])),
    ]


def apply_scenario(s):
    by_key = {p["key"]: p for p in PERSONAS}
    state = persona_state(by_key[s["base"]])
    ed = s.get("edit") or {}
    for k, v in ed.items():
        if k == "assets":
            state["assets"] = [dict(a) for a in v]
        else:
            state[k] = v
    return state


def run_scenario(s):
    A = analyze(apply_scenario(s))
    rb = A["rebalance"]
    return dict(
        valuation_date=A["valuation_date"], funded_months=A["funded_months"],
        contrib_total=A["contrib_total"], total_value=A["total_value"],
        xirr=A["xirr"], npv=A["npv_at_xirr"], converged=A["converged"],
        bench_value=A["bench_value"], bench_xirr=A["bench_xirr"],
        gap_pp=A["gap_pp"], value_gap=A["value_gap"],
        outside_now=rb["outside_now"], outside_after=rb["outside_after"],
        buys=[a["buy"] for a in rb["assets"]],
        post_weights=[a["post_weight"] for a in rb["assets"]],
        post_drifts=[a["post_drift_pp"] for a in rb["assets"]],
        months_to_band=A["months_to_band"],
        sim=dict(assets=rb["assets"]),
    )


def money_s(v):
    return "$" + format(round(v), ",d")


if __name__ == "__main__":
    for p in PERSONAS:
        A = analyze(persona_state(p))
        print("=" * 100)
        print(p["key"], p["name"])
        print(f"  valuation {A['valuation_date']} · funded {A['funded_months']} months · contributed ${A['contrib_total']:,.0f} · value ${A['total_value']:,.0f} · gain ${A['total_gain']:,.0f}")
        print(f"  XIRR {A['xirr']*100:.4f}%  (NPV ${A['npv_at_xirr']:.4f}, converged {A['converged']})")
        print(f"  benchmark {A['benchmark']} @ {A['benchmark_return']*100:.2f}% → shadow ${A['bench_value']:,.2f} · gap {A['gap_pp']:+.2f} pp · value gap ${A['value_gap']:+,.2f}")
        for i, a in enumerate(A["assets"]):
            if a["value"] > 0 or a["target"] > 0:
                rb = A["rebalance"]["assets"][i]
                print(f"    {a['ticker']:<5} value {a['value']:>10,.0f} w {a['weight']*100:6.2f}% target {a['target']*100:5.1f}% drift {a['drift_pp']:+6.2f} pp {a['status']:<13} | deficit {rb['deficit']:>9,.0f} buy {rb['buy']:>9,.0f} post w {rb['post_weight']*100:6.2f}% drift {rb['post_drift_pp']:+6.2f} {rb['post_status']}")
        print(f"  outside now {A['rebalance']['outside_now']} → after next {A['rebalance']['outside_after']} · months to band {A['months_to_band']}")
        print("  " + A["verdict"])
        print("  path:", [(x["month"], round(x["total"]), x["outside"]) for x in A["path"][:6]])
    print("=" * 100)
    for s in scenario_defs():
        r = run_scenario(s)
        print(f"{s['id']:<4} {s['name'][:58]:<58} XIRR {r['xirr']*100:7.3f}%  bench ${r['bench_value']:>10,.0f}  val ${r['total_value']:>10,.0f}  gap {r['gap_pp']:+6.2f}pp  outside {r['outside_now']}→{r['outside_after']}  mtb {r['months_to_band']}")
