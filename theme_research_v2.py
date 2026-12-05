#!/usr/bin/env python3
"""Theme detector v2 (Fama-French 49 industries, walk-forward month-end decisions, data up to each date only).
Entry (two month-ends in a row): beats the market over 6, 12 and 24 months; top 8 of 49 by 12-month relative strength;
12-month relative-strength line rising smoothly (R2 >= 0.5); above the 200-day average; 6-month RS positive at >= 9 of
the last 12 month-ends. Breadth is NOT required at entry (narrow, leader-driven themes like AI can enter).
Exit: half when 6-month RS < 0, or breadth (equal-weighted industry) lags the market over 6 months, or a blow-off
(> 1.6 x the 200-day average); all when 12-month RS < 0 AND below the 200-day average, only after >= 6 months held;
crash exit any time: 25% below the industry's high since entry. Top 2 held, idle money in T-bills."""
import numpy as np
import pandas as pd
exec(open("theme_research.py").read().split("rows, logs = [], {}")[0])


def snapshot2(d):
    s = snapshot(d)
    if s is None:
        return None
    i = PX.index.get_loc(d)
    s["r24"] = RS.iloc[i] / RS.iloc[i - 504] - 1 if i >= 504 else np.nan
    s["e6"] = RSE.iloc[i] / RSE.iloc[i - 126] - 1
    s["rank12"] = s.r12.rank(ascending=False)
    return s


snaps = {d: snapshot2(d) for d in ME}
snaps = {d: s for d, s in snaps.items() if s is not None}
dates = sorted(snaps)
r6_hist = pd.DataFrame({d: snaps[d]["r6"] for d in dates}).T
persist = (r6_hist > 0).rolling(12).mean()


def ok2(d):
    s = snaps[d]
    return ((s.r6 > 0) & (s.r12 > 0) & (s.r24 > 0) & (s.rank12 <= 8) & (s.r2 >= 0.5) & s.above200
            & (persist.loc[d] >= 0.75)).fillna(False)


def run_theme2(n_hold=2, min_hold_m=6, trail=0.25):
    w_by_date, log, held, prev_ok = {}, [], {}, None
    for d in dates:
        s, ok = snaps[d], ok2(d)
        conf = ok & prev_ok if prev_ok is not None else ok & False
        prev_ok = ok
        i = PX.index.get_loc(d)
        for c in list(held):
            h = held[c]
            h["peak"] = max(h["peak"], PX[c].iloc[h["i0"]: i + 1].max())
            months = (d - h["d0"]).days / 30.4
            crash = PX[c].iloc[i] < h["peak"] * (1 - trail)
            broken = (s.r12[c] < 0) and (not s.above200[c]) and months >= min_hold_m
            if crash or broken:
                log.append((d, c, "EXIT (crash)" if crash else "EXIT (theme broken)", 0.0)); del held[c]; continue
            if h["w"] > 0.5 and ((s.r6[c] < 0) or (s.e6[c] < 0) or (s.ext[c] > 1.6)):
                h["w"] = 0.5
                log.append((d, c, "HALF (" + ("blow-off" if s.ext[c] > 1.6 else "weakening") + ")", 0.5))
        cand = s[conf].assign(score=lambda x: x.r12 * x.r2).sort_values("score", ascending=False)
        for c in cand.index:
            if len(held) >= n_hold:
                break
            if c not in held:
                held[c] = {"w": 1.0, "d0": d, "i0": i, "peak": PX[c].iloc[i]}
                log.append((d, c, "ENTER", 1.0))
        w_by_date[d] = {c: h["w"] / n_hold for c, h in held.items()}
    return w_by_date, log


rows, logs, series = [], {}, {}
for name, fn in (("THEME v2 top 2", lambda: run_theme2(2)), ("THEME v2 top 1", lambda: run_theme2(1)),
                 ("THEME v1 top 2", lambda: run_theme(2)), ("Momentum top 2", lambda: run_momentum(2))):
    w, log = fn()
    r, held = daily_returns(w)
    series[name] = r
    if log:
        logs[name] = log
    for p, (a, b) in PERIODS.items():
        inv = held.sum(axis=1); inv = inv[(inv.index >= a) & (inv.index <= b)]
        rows.append(dict(strategy=name, period=p, invested_pct=round(inv.mean() * 100), **stats(r, a, b)))
for p, (a, b) in PERIODS.items():
    rows.append(dict(strategy="Market", period=p, invested_pct=100, **stats(MKT, a, b)))
out = pd.DataFrame(rows)
out.to_csv("results/themes/theme_v2_vs_others.csv", index=False)
pd.DataFrame({k: v for k, v in series.items()}).to_csv("results/themes/theme_daily_returns.csv")
pd.set_option("display.width", 220)
print(out.pivot_table(index="strategy", columns="period", values=["CAGR", "excess_sharpe", "max_dd"]).round(2).to_string())
tl, open_ = [], {}
for d, c, a, x in logs["THEME v2 top 2"]:
    if a == "ENTER":
        open_[c] = d
    elif a.startswith("EXIT") and c in open_:
        a0 = open_.pop(c)
        tl.append((c, a0.date(), d.date(), a, round((PX[c].loc[d] / PX[c].loc[a0] - 1) * 100), round((PM.loc[d] / PM.loc[a0] - 1) * 100)))
for c, a0 in open_.items():
    tl.append((c, a0.date(), "open", "", round((PX[c].iloc[-1] / PX[c].loc[a0] - 1) * 100), round((PM.iloc[-1] / PM.loc[a0] - 1) * 100)))
tl = pd.DataFrame(tl, columns=["industry", "in", "out", "why", "industry_pct", "market_pct"])
tl.to_csv("results/themes/theme_v2_top2_timeline.csv", index=False)
tl["months"] = ((pd.to_datetime(tl["out"].replace("open", "2026-09-30")) - pd.to_datetime(tl["in"])).dt.days / 30.4).round(0)
print(f"\n{len(tl)} holdings, median {tl.months.median()} months, {(tl.months >= 12).sum()} held >= 12 months")
print(tl.to_string(index=False))
