#!/usr/bin/env python3
"""TQQQ intraday VWAP reversion, long AND short, 2025, as a 20% sleeve next to the main strategy (COMBO 1).
Long: price k SD below VWAP -> buy next minute; out when the price touches VWAP, -2% stop, or 15:55.
Short: price k SD above VWAP -> short next minute; out when the price touches VWAP, +2% stop, or 15:55.
k = 2 or 3 (standard VWAP bands). One position at a time, entries 10:00-15:00, flat by the close, 0.02% per side."""
import os
import numpy as np
import pandas as pd
exec(open("alton_intraday_vwap_rsi.py").read().split("def run_day2")[0])


def run_day_ls(b, k, sides=("long", "short")):
    o, h, l, c, v, m = (b[x].values for x in ("open", "high", "low", "close", "volume", "m"))
    tp = (h + l + c) / 3
    cv = np.maximum(np.cumsum(v), 1)
    vwap = np.cumsum(tp * v) / cv
    band = np.sqrt(np.maximum(np.cumsum(v * tp ** 2) / cv - vwap ** 2, 0))
    trades, pos, entry, stop = [], None, 0.0, 0.0
    for i in range(len(b) - 1):
        if pos == "long":
            if l[i] <= stop:
                trades.append(("long", stop / entry * (1 - COST) / (1 + COST) - 1)); pos = None; continue
            if m[i] >= 384 or h[i] >= vwap[i]:
                trades.append(("long", o[i + 1] / entry * (1 - COST) / (1 + COST) - 1)); pos = None
            continue
        if pos == "short":
            if h[i] >= stop:
                trades.append(("short", entry * (1 - COST) / (stop * (1 + COST)) - 1)); pos = None; continue
            if m[i] >= 384 or l[i] <= vwap[i]:
                trades.append(("short", entry * (1 - COST) / (o[i + 1] * (1 + COST)) - 1)); pos = None
            continue
        if not (30 <= m[i] <= 330 and band[i] > 0):
            continue
        if "long" in sides and c[i] < vwap[i] - k * band[i]:
            pos, entry = "long", o[i + 1]; stop = entry * 0.98
        elif "short" in sides and c[i] > vwap[i] + k * band[i]:
            pos, entry = "short", o[i + 1]; stop = entry * 1.02
    if pos == "long":
        trades.append(("long", c[-1] / entry * (1 - COST) / (1 + COST) - 1))
    elif pos == "short":
        trades.append(("short", entry * (1 - COST) / (c[-1] * (1 + COST)) - 1))
    return trades


ret_main, _ = package(mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}, mr_size=.50)
ret_main = ret_main[(ret_main.index >= "2025-01-02") & (ret_main.index <= "2025-12-31")]
groups = [(d, b.reset_index(drop=True)) for d, b in raw.groupby("day")]
SIZE = 0.20
variants = {"2 SD long only": (2, ("long",)), "2 SD short only": (2, ("short",)), "2 SD long + short": (2, ("long", "short")),
            "3 SD long only": (3, ("long",)), "3 SD short only": (3, ("short",)), "3 SD long + short": (3, ("long", "short"))}
rows, daily = [], {}
for name, (k, sides) in variants.items():
    tr, dr = [], {}
    for d, b in groups:
        t = run_day_ls(b, k, sides)
        tr += t
        dr[pd.Timestamp(d)] = float(np.prod([1 + x for _, x in t]) - 1) if t else 0.0
    r = np.array([x for _, x in tr]); dr = pd.Series(dr).reindex(ret_main.index).fillna(0); daily[name] = dr
    sleeve = SIZE * dr                                                   # sleeve's effect on the whole portfolio
    eq_s = (1 + sleeve).cumprod(); own = (1 + dr).cumprod()
    st = stats(ret_main + sleeve, "x")
    rows.append(dict(strategy=name, trades=len(r), longs=sum(s == "long" for s, _ in tr), shorts=sum(s == "short" for s, _ in tr),
                     win_rate=round((r > 0).mean() * 100, 1), avg_trade_pct=round(r.mean() * 100, 3),
                     profit_factor=round(r[r > 0].sum() / -r[r < 0].sum(), 2), worst_trade_pct=round(r.min() * 100, 2),
                     sleeve_return_on_its_20pct=round((own.iloc[-1] - 1) * 100, 1),
                     added_to_portfolio_pct=round((eq_s.iloc[-1] - 1) * 100, 2),
                     sleeve_max_dd_on_portfolio=round(((eq_s / eq_s.cummax()) - 1).min() * 100, 2),
                     TOTAL_main_plus_sleeve_pct=st["total_pct"], total_max_dd=st["max_dd_pct"], total_sharpe=st["sharpe"]))
both = 0.10 * daily["2 SD long + short"] + 0.10 * daily["3 SD long + short"]
st = stats(ret_main + both, "x"); eq_b = (1 + both).cumprod()
rows.append(dict(strategy="2 SD + 3 SD long+short, 10% each (20% total)", added_to_portfolio_pct=round((eq_b.iloc[-1] - 1) * 100, 2),
                 sleeve_max_dd_on_portfolio=round(((eq_b / eq_b.cummax()) - 1).min() * 100, 2),
                 TOTAL_main_plus_sleeve_pct=st["total_pct"], total_max_dd=st["max_dd_pct"], total_sharpe=st["sharpe"]))
out = pd.DataFrame(rows)
out.to_csv("results/alton/intraday_tqqq_vwap_long_short_2025.csv", index=False)
b = stats(ret_main, "main"); spy = stats(R.SPY.reindex(ret_main.index).fillna(0), "SPY")
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 30)
print(f"MAIN alone 2025: {b['total_pct']}% | max DD {b['max_dd_pct']}% | Sharpe {b['sharpe']}   ||   SPY {spy['total_pct']}% (DD {spy['max_dd_pct']}%)")
print(out.to_string(index=False))
best = "3 SD long + short"
m = (1 + pd.concat({"main": ret_main, "main+2SD L/S 20%": ret_main + SIZE * daily["2 SD long + short"],
                    "main+3SD L/S 20%": ret_main + SIZE * daily["3 SD long + short"]}, axis=1)).resample("ME").prod() - 1
print("\nMONTHLY %:\n", (m * 100).round(1).to_string())
