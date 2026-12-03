#!/usr/bin/env python3
"""VWAP-reversion sleeve (exit at VWAP, 2% stop, flat 15:55, 0.02% per side) on a BASKET of ETFs, 2025: the 20% sleeve split
equally across the ETFs, each trading its own signals. Compared with TQQQ alone. Single stocks deliberately left out."""
import os
import numpy as np
import pandas as pd
exec(open("alton_intraday_vwap_tickers.py").read().split("\nret_main, _ = package(")[0])
ret_main, _ = package(mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}, mr_size=.50)
ret_main = ret_main[(ret_main.index >= "2025-01-02") & (ret_main.index <= "2025-12-31")]
base = stats(ret_main, "main")
cache = {}


def daily(t, k, sides):
    key = (t, k, sides)
    if key not in cache:
        dr = {}
        for d, b in load_minutes(t):
            x = run_day_ls(b, k, sides)
            dr[pd.Timestamp(d)] = float(np.prod([1 + y for _, y in x]) - 1) if x else 0.0
        cache[key] = pd.Series(dr).reindex(ret_main.index).fillna(0)
    return cache[key]


baskets = {"1x ETFs: SPY + QQQ + XLK + VGT": ["SPY", "QQQ", "XLK", "VGT"], "1x tech ETFs: QQQ + XLK + VGT": ["QQQ", "XLK", "VGT"],
           "TQQQ alone": ["TQQQ"], "TQQQ + 1x tech ETFs: TQQQ + QQQ + XLK + VGT": ["TQQQ", "QQQ", "XLK", "VGT"]}
rows = []
for bname, tick in baskets.items():
    for k in (2, 3):
        for sides, sname in ((("long",), "long"), (("long", "short"), "long+short")):
            sleeve = sum(daily(t, k, sides) for t in tick) * (0.20 / len(tick))
            st = stats(ret_main + sleeve, "x"); eq = (1 + sleeve).cumprod()
            rows.append(dict(basket=bname, rule=f"{k} SD {sname}", sleeve_added=round((eq.iloc[-1] - 1) * 100, 2),
                             TOTAL_2025=st["total_pct"], vs_main=round(st["total_pct"] - base["total_pct"], 1),
                             max_dd=st["max_dd_pct"], sharpe=st["sharpe"]))
out = pd.DataFrame(rows)
out.to_csv("results/alton/intraday_vwap_etf_baskets_2025.csv", index=False)
pd.set_option("display.width", 250)
print(f"MAIN alone 2025: {base['total_pct']}% | max DD {base['max_dd_pct']}% | Sharpe {base['sharpe']}")
print(out.to_string(index=False))
