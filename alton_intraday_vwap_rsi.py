#!/usr/bin/env python3
"""TQQQ intraday (1-min, 2025): buy when the price is k standard deviations below VWAP (standard VWAP bands:
volume-weighted spread of prices around VWAP since the open), k = 2 / 3 / 4. Exit when the 1-min RSI(14) recovers to
40 / 50 / 60 (or, for comparison, when the price touches VWAP), -2% stop, or 15:55. Long only, entries 10:00-15:00,
signals on completed bars, fills at the next minute's open, 0.02% per side. Then added to the main strategy at 10%."""
import os
import numpy as np
import pandas as pd
exec(open("alton_intraday_tqqq.py").read().split("days = sorted(raw.day.unique())")[0])


def rsi14(c):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.clip(d, 0, None)).ewm(alpha=1 / 14, adjust=False).mean()
    dn = pd.Series(np.clip(-d, 0, None)).ewm(alpha=1 / 14, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).values


def run_day2(b, k, exit_rsi):
    o, h, l, c, v, m = (b[x].values for x in ("open", "high", "low", "close", "volume", "m"))
    tp = (h + l + c) / 3
    cv = np.maximum(np.cumsum(v), 1)
    vwap = np.cumsum(tp * v) / cv
    band = np.sqrt(np.maximum(np.cumsum(v * tp ** 2) / cv - vwap ** 2, 0))
    rs = rsi14(c)
    trades, pos, entry, stop = [], False, 0.0, 0.0
    for i in range(len(b) - 1):
        if pos:
            if l[i] <= stop:
                trades.append(stop / entry * (1 - COST) / (1 + COST) - 1); pos = False; continue
            done = m[i] >= 384 or (h[i] >= vwap[i] if exit_rsi == "vwap" else rs[i] >= exit_rsi)
            if done:
                trades.append(o[i + 1] / entry * (1 - COST) / (1 + COST) - 1); pos = False
            continue
        if 30 <= m[i] <= 330 and band[i] > 0 and c[i] < vwap[i] - k * band[i]:
            pos, entry = True, o[i + 1]
            stop = entry * 0.98
    if pos:
        trades.append(c[-1] / entry * (1 - COST) / (1 + COST) - 1)
    return trades


ret_main, _ = package(mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}, mr_size=.50)
ret_main = ret_main[(ret_main.index >= "2025-01-02") & (ret_main.index <= "2025-12-31")]
base = stats(ret_main, "main")
groups = [(d, b.reset_index(drop=True)) for d, b in raw.groupby("day")]
rows = []
for k in (2, 3, 4):
    for ex in (40, 50, 60, "vwap"):
        tr, dr = [], {}
        for d, b in groups:
            t = run_day2(b, k, ex)
            tr += t
            dr[pd.Timestamp(d)] = float(np.prod([1 + x for x in t]) - 1) if t else 0.0
        tr = np.array(tr)
        dr = pd.Series(dr).reindex(ret_main.index).fillna(0)
        st = stats(ret_main + .10 * dr, "x")
        rows.append(dict(entry=f"{k} SD below VWAP", exit=("price back at VWAP" if ex == "vwap" else f"RSI(14) back to {ex}"),
                         trades=len(tr), win_rate=round((tr > 0).mean() * 100, 1) if len(tr) else None,
                         avg_trade_pct=round(tr.mean() * 100, 3) if len(tr) else None,
                         profit_factor=round(tr[tr > 0].sum() / -tr[tr < 0].sum(), 2) if (tr < 0).any() else None,
                         sleeve_100pct_return=round((np.prod(1 + tr) - 1) * 100, 1),
                         main_plus_10pct_return=st["total_pct"], main_plus_10pct_dd=st["max_dd_pct"], main_plus_10pct_sharpe=st["sharpe"]))
out = pd.DataFrame(rows)
out.to_csv("results/alton/intraday_tqqq_vwap_rsi_2025.csv", index=False)
pd.set_option("display.width", 300)
print(f"MAIN alone 2025: {base['total_pct']}% | max DD {base['max_dd_pct']}% | Sharpe {base['sharpe']}")
print(out.to_string(index=False))
