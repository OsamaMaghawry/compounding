#!/usr/bin/env python3
"""TQQQ intraday VWAP reversion with a half exit, 2025. Entry: a 1-min close k SD below VWAP (long) / above VWAP (short),
k = 2 or 3; fill at the next minute's open. Half the position closes when the price reaches the halfway point back to
VWAP (k/2 SD: 1 SD for a 2 SD entry, 1.5 SD for 3 SD); the other half at VWAP or 15:55. 2% stop on what is still open.
Fills at the next minute's open after a level is touched (stop: at the stop price). 0.02% per side. Sleeve 20%."""
import os
import numpy as np
import pandas as pd
exec(open("alton_intraday_vwap_tickers.py").read().split("\nret_main, _ = package(")[0])


def run_day_half(b, k, sides, half=True):
    o, h, l, c, v, m = (b[x].values for x in ("open", "high", "low", "close", "volume", "m"))
    tp = (h + l + c) / 3
    cv = np.maximum(np.cumsum(v), 1)
    vwap = np.cumsum(tp * v) / cv
    band = np.sqrt(np.maximum(np.cumsum(v * tp ** 2) / cv - vwap ** 2, 0))
    trades, pos = [], None
    for i in range(len(b) - 1):
        if pos:
            s, entry, frac, got, stop = pos["s"], pos["entry"], pos["frac"], pos["got"], pos["stop"]
            ret = lambda px: (px / entry * (1 - COST) / (1 + COST) - 1) if s == 1 else (entry * (1 - COST) / (px * (1 + COST)) - 1)
            adverse = l[i] if s == 1 else h[i]
            if (adverse - stop) * s <= 0:                                # stop on what is still open
                trades.append((pos["side"], got + frac * ret(stop))); pos = None; continue
            fav = h[i] if s == 1 else l[i]
            if m[i] >= 384:
                trades.append((pos["side"], got + frac * ret(o[i + 1]))); pos = None; continue
            if (fav - vwap[i]) * s >= 0:                                 # back at VWAP: the rest goes
                trades.append((pos["side"], got + frac * ret(o[i + 1]))); pos = None; continue
            if half and frac == 1.0 and (fav - (vwap[i] - s * k / 2 * band[i])) * s >= 0:
                pos["got"], pos["frac"] = 0.5 * ret(o[i + 1]), 0.5     # halfway back: half out
            continue
        if not (30 <= m[i] <= 330 and band[i] > 0):
            continue
        if "long" in sides and c[i] < vwap[i] - k * band[i]:
            pos = dict(side="long", s=1, entry=o[i + 1], frac=1.0, got=0.0, stop=o[i + 1] * 0.98)
        elif "short" in sides and c[i] > vwap[i] + k * band[i]:
            pos = dict(side="short", s=-1, entry=o[i + 1], frac=1.0, got=0.0, stop=o[i + 1] * 1.02)
    if pos:
        s, entry = pos["s"], pos["entry"]
        r = (c[-1] / entry * (1 - COST) / (1 + COST) - 1) if s == 1 else (entry * (1 - COST) / (c[-1] * (1 + COST)) - 1)
        trades.append((pos["side"], pos["got"] + pos["frac"] * r))
    return trades


ret_main, _ = package(mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}, mr_size=.50)
ret_main = ret_main[(ret_main.index >= f"{YEAR}-01-02") & (ret_main.index <= f"{YEAR}-12-31")]
base = stats(ret_main, "main")
groups = load_minutes("TQQQ")
rows = []
for k in (2, 3):
    for sides, sname in ((("long",), "long"), (("short",), "short"), (("long", "short"), "long+short")):
        for half in (True, False):
            tr, dr = [], {}
            for d, b in groups:
                x = run_day_half(b, k, sides, half)
                tr += x
                dr[pd.Timestamp(d)] = float(np.prod([1 + y for _, y in x]) - 1) if x else 0.0
            r = np.array([y for _, y in tr]); dr = pd.Series(dr).reindex(ret_main.index).fillna(0)
            st = stats(ret_main + .20 * dr, "x")
            rows.append(dict(rule=f"{k} SD {sname}", exit=(f"half at {k / 2:g} SD, rest at VWAP" if half else "all at VWAP"),
                             trades=len(r), win_rate=round((r > 0).mean() * 100, 1), avg_trade_pct=round(r.mean() * 100, 3),
                             profit_factor=round(r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9), 2), worst_pct=round(r.min() * 100, 2),
                             sleeve_own_return=round((np.prod(1 + r) - 1) * 100, 1), TOTAL_year=st["total_pct"],
                             vs_main=round(st["total_pct"] - base["total_pct"], 1), max_dd=st["max_dd_pct"], sharpe=st["sharpe"]))
out = pd.DataFrame(rows)
out.to_csv(f"results/alton/intraday_tqqq_vwap_half_{YEAR}.csv", index=False)
pd.set_option("display.width", 260)
print(f"MAIN alone {YEAR}: {base['total_pct']}% | max DD {base['max_dd_pct']}% | Sharpe {base['sharpe']}")
print(out.to_string(index=False))
