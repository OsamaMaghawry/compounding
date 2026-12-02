#!/usr/bin/env python3
"""One year of the Alton strategy from a saved daily signal file, with three SH hedge versions:
 none | calendar % (SH_MONTHLY_ALLOCATION) only during SELL cycles (current code) | calendar % held ALL YEAR (BUY cycles too,
 on top of the ETFs, using margin). 3-day execution as plan_cycle_step. Usage: SIG=<csv> COL=old|live TH=0.65 START END"""
import gzip, json, os
import pandas as pd
W = {"SPY": .50, "QQQ": .25, "IVV": .15, "VOO": .10}
SH_M = {1: 0, 2: 0, 3: .10, 4: .10, 5: .25, 6: .25, 7: .20, 8: .25, 9: .30, 10: .15, 11: 0, 12: 0}
px = lambda t: (lambda d: d.set_index(pd.to_datetime(d.date)).adjusted_close)(pd.DataFrame(json.load(gzip.open(
    f"/home/user/market-data/eodhd_cache/json/eod_{t}.US_2014-01-01_2026-12-02.json.gz"))))
R = pd.DataFrame({t: px(t) for t in list(W) + ["SH"]}).pct_change()
sig = pd.read_csv(os.environ["SIG"]); sig["d"] = pd.to_datetime(sig.date)
col, th, START, END = os.environ.get("COL", "old"), float(os.environ.get("TH", "0.65")), os.environ["START"], os.environ["END"]


def run(mode):
    direction, day, start, prog, rows = None, 3, 0.0, 0.0, []
    for r in sig.itertuples():
        sg, cf = getattr(r, f"{col}_signal"), getattr(r, f"{col}_conf")
        if direction is None:
            direction, prog = sg, (100.0 if sg == "BUY" else 0.0)
        elif sg != direction and cf >= th:
            start, direction, day = prog, sg, 1
        elif day < 3:
            day += 1
        prog = start + ((100.0 if direction == "BUY" else 0.0) - start) * min(day, 3) / 3
        w = {t: .995 * prog / 100 * x for t, x in W.items()}
        m = 0.25 if mode.startswith("flat25") else SH_M[r.d.month]
        w["SH"] = 0.0 if mode == "none" else .995 * m * ((1 - prog / 100) if mode.endswith("sell_only") else 1.0)
        rows.append(dict(date=r.d, **w))
    df = pd.DataFrame(rows).set_index("date")
    ret = (df.shift(1).fillna(0) * R.reindex(df.index)[df.columns].fillna(0)).sum(axis=1)
    y = ret[(ret.index >= START) & (ret.index <= END)]
    eq = (1 + y).cumprod()
    return round((eq.iloc[-1] - 1) * 100, 1), round((eq / eq.cummax() - 1).min() * 100, 1)


for mode, name in (("none", "no SH"), ("sell_only", "SH calendar % only in SELL cycles (current code)"),
                   ("all_year", "SH calendar % ALL YEAR (BUY cycles too)"),
                   ("flat25_sell_only", "SH 25% in every month, only in SELL cycles"),
                   ("flat25_all_year", "SH 25% ALL YEAR, every day (BUY cycles too)")):
    tot, dd = run(mode)
    print(f"{col} {th:.0%} | {name}: return {tot:+.1f}%, max drawdown {dd}%")
