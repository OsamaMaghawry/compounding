#!/usr/bin/env python3
"""Hedge choices for COMBO 1 (Alton 50 SPY / 50 QQQ, sectors top 3 10% always, MR 50%, cash in T-bills): none / calendar SH
(current) / calendar split SH+PSQ by the mix / flat 25% / flat 50% in SELL cycles. PSQ = -1x QQQ daily."""
import os
import pandas as pd
exec(open("alton_boost.py").read().split("MIX = {")[0])
R["PSQ"] = -R["QQQ"]


def combo(hedge="calendar_sh", mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}, mr_size=.50):
    wt = {t: .90 * .995 * e * x for t, x in mix.items()}
    months = pd.Series([SH_M[d.month] for d in idx], index=idx)
    lvl = {"none": 0 * months, "calendar_sh": months, "calendar_split": months, "flat25": 0 * months + .25,
           "flat50": 0 * months + .50}[hedge]
    hw = .90 * .995 * lvl * (1 - e)
    q_share = mix.get("QQQ", 0) / sum(mix.values())
    if hedge == "calendar_split":
        wt["SH"], wt["PSQ"] = hw * (1 - q_share), hw * q_share
    else:
        wt["SH"] = hw
    mr_w = {"SPY": mr_size / 2 * ps, "QQQ": mr_size / 2 * pq}
    total = sum(wt.values()) + .10 + mr_w["SPY"] + mr_w["QQQ"]
    c = (1 - total).shift(1).fillna(0)
    ret = sum(wt[t].shift(1).fillna(0) * R[t].reindex(idx).fillna(0) for t in wt) + .10 * sec3 \
        + sum(mr_w[t].shift(1).fillna(0) * R[t].reindex(idx).fillna(0) for t in mr_w) \
        + c.clip(lower=0) * bil + c.clip(upper=0) * (bil + 0.005 / 252)
    return ret


rows = []
for h, name in (("none", "No hedge"), ("calendar_sh", "Calendar, SH only (current code)"),
                ("calendar_split", "Calendar, split SH 50% / PSQ 50% (matches the mix)"),
                ("flat25", "SH 25% every SELL month"), ("flat50", "SH 50% every SELL month")):
    rows.append(stats(combo(h), f"COMBO 1 - {name}"))
out = pd.DataFrame(rows)
out.to_csv("results/alton/combo1_hedges_2007_2026.csv", index=False)
pd.set_option("display.width", 400)
print(out[["strategy", "total_pct", "CAGR_pct", "vol_pct", "sharpe", "max_dd_pct", "calmar", "2008", "2011", "2015", "2018",
           "2020", "2022", "2025"]].to_string(index=False))
