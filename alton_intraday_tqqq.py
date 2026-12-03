#!/usr/bin/env python3
"""Intraday mean-reversion sleeve on TQQQ (1-minute bars, long only, flat by 15:55) added to the main strategy (COMBO 1),
calendar year 2025. Signals use completed bars; trades fill at the next minute's open; 0.02% cost per side.
V1 RSI(2) on 5-min bars < 10 and below VWAP -> exit on a 5-min close above the 5-bar average / -1.5% stop / 15:55
V2 price more than 2 standard deviations below the day's VWAP -> exit at VWAP / -2% stop / 15:55
V3 down more than 2% from the open at 10:30 -> buy 10:30, exit +1.5% / -1.5% / 15:55"""
import os
YEAR = int(os.environ.get("INTRADAY_YEAR", "2025"))
os.environ.setdefault("DATA", "PROXY2001"); os.environ.setdefault("RS_START", f"{YEAR}-01-02"); os.environ.setdefault("RS_END", f"{YEAR}-12-31")
import numpy as np
import pandas as pd
exec(open("alton_boost.py").read().split("MIX = {")[0])

COST = 0.0002
M = "/home/user/market-data/eodhd_cache/minutes"
raw = pd.concat([pd.read_csv(f"{M}/{w}/TQQQ.csv.gz") for w in ("2025-01-01_2025-11-02", "2025-11-03_2026-02-25", "2026-02-26_2026-06-20", "2026-06-21_2026-10-13", "2026-10-14_2026-11-27")])
raw = raw.drop_duplicates("timestamp").sort_values("timestamp")
raw["t"] = pd.to_datetime(raw.timestamp, unit="s", utc=True).dt.tz_convert("America/New_York")
raw = raw[raw.t.dt.year == YEAR]
raw["day"] = raw.t.dt.date
raw["m"] = raw.t.dt.hour * 60 + raw.t.dt.minute - 570                     # minutes after 9:30


def rsi2(x):
    d = x.diff(); up = d.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def run_day(b, rule):
    """b: one day's 1-min bars. Returns list of trade returns (net of costs)."""
    o, h, l, c, v, m = (b[k].values for k in ("open", "high", "low", "close", "volume", "m"))
    tp = (h + l + c) / 3
    vwap = np.cumsum(tp * v) / np.maximum(np.cumsum(v), 1)
    dev = c - vwap
    sd = pd.Series(dev).expanding(20).std().values
    five = pd.Series(c).groupby(m // 5).last()
    r5 = rsi2(five); sma5 = five.rolling(5).mean()
    trades, pos, entry, stop, tgt = [], False, 0.0, 0.0, None
    for i in range(len(b) - 1):
        nxt = o[i + 1]
        if pos:
            if l[i] <= stop:                                                  # stop hit inside this minute
                trades.append(stop / entry * (1 - COST) / (1 + COST) - 1); pos = False; continue
            exit_now = m[i] >= 384                                            # 15:54 bar done -> out at 15:55
            if rule == "V1" and m[i] % 5 == 4:
                k = m[i] // 5
                exit_now |= bool(five.get(k, np.nan) > sma5.get(k, np.inf))
            if rule == "V2":
                exit_now |= h[i] >= vwap[i]
            if rule == "V3" and h[i] >= tgt:
                trades.append(tgt / entry * (1 - COST) / (1 + COST) - 1); pos = False; continue
            if exit_now:
                trades.append(nxt / entry * (1 - COST) / (1 + COST) - 1); pos = False
            continue
        if not (30 <= m[i] <= 330):                                           # entries 10:00 - 15:00
            continue
        go = False
        if rule == "V1" and m[i] % 5 == 4:
            k = m[i] // 5
            go = bool(r5.get(k, 100) < 10 and c[i] < vwap[i])
        elif rule == "V2":
            go = bool(sd[i] > 0 and dev[i] < -2 * sd[i])
        elif rule == "V3":
            go = m[i] == 59 and c[i] < o[0] * 0.98 and not trades
        if go:
            pos, entry = True, nxt
            stop = entry * (1 - {"V1": .015, "V2": .02, "V3": .015}[rule])
            tgt = entry * 1.015 if rule == "V3" else None
    if pos:
        trades.append(c[-1] / entry * (1 - COST) / (1 + COST) - 1)
    return trades


days = sorted(raw.day.unique())
res, daily = {}, {}
for rule in ("V1", "V2", "V3"):
    tr, dr = [], {}
    for d, b in raw.groupby("day"):
        t = run_day(b.reset_index(drop=True), rule)
        tr += t
        dr[pd.Timestamp(d)] = float(np.prod([1 + x for x in t]) - 1) if t else 0.0
    tr = np.array(tr)
    res[rule] = dict(trades=len(tr), trades_per_day=round(len(tr) / len(days), 2), win_rate=round((tr > 0).mean() * 100, 1),
                     avg_trade_pct=round(tr.mean() * 100, 3), profit_factor=round(tr[tr > 0].sum() / -tr[tr < 0].sum(), 2),
                     sleeve_return_if_100pct=round((np.prod(1 + tr) - 1) * 100, 1), worst_trade_pct=round(tr.min() * 100, 2))
    daily[rule] = pd.Series(dr)
print("INTRADAY RULES ON TQQQ, 2025 (each trade's return, after 0.02% per side):")
print(pd.DataFrame(res).T.to_string())

ret_main, tot = package(mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}, mr_size=.50)
ret_main = ret_main[(ret_main.index >= "2025-01-02") & (ret_main.index <= "2025-12-31")]
rows = [stats(ret_main, "MAIN (COMBO 1) alone")]
for rule in ("V1", "V2", "V3"):
    dr = daily[rule].reindex(ret_main.index).fillna(0)
    for size in (.10, .20):
        rows.append(stats(ret_main + size * dr, f"MAIN + TQQQ intraday {rule} at {size:.0%}"))
rows.append(stats(R.SPY.reindex(ret_main.index).fillna(0), "SPY"))
out = pd.DataFrame(rows)
out.to_csv("results/alton/intraday_tqqq_2025.csv", index=False)
pd.DataFrame(res).T.to_csv("results/alton/intraday_tqqq_rules_2025.csv")
m = (1 + pd.concat({k: ret_main + .10 * daily[k].reindex(ret_main.index).fillna(0) for k in daily} | {"MAIN": ret_main}, axis=1)).resample("ME").prod() - 1
print("\n", out[["strategy", "total_pct", "vol_pct", "sharpe", "max_dd_pct", "calmar", "worst_month_pct", "pos_months_pct"]].to_string(index=False))
print("\nMONTHLY (%), sleeves at 10%:\n", (m * 100).round(1).to_string())
