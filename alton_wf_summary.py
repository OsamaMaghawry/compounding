#!/usr/bin/env python3
"""Year-by-year walk-forward summary (2020-2026) of the Alton live signal: 10 / 15 / 20-day forecast."""
import os
import pandas as pd
YEARS = range(2020, 2027)
CONF = {"65% + monthly SH": ("65%", True), "50% + monthly SH": ("50%", True),
        "65% + SH 25% all year": ("live model, 65% + SH 25% all year", True),
        "50% + SH 25% all year": ("live model, any flip (50%) + SH 25% all year", True)}
rows = []
for h in (10, 15, 20):
    for y in YEARS:
        f = f"results/alton/strategy_backtest_summary{'' if h == 10 else f'_h{h}'}_wf{y}.csv"
        if not os.path.exists(f):
            continue
        d = pd.read_csv(f)
        bh = d[d.threshold == "buy & hold"].iloc[0]
        for name, (th, hd) in CONF.items():
            r = d[(d.threshold == th) & (d.hedge == hd)].iloc[0]
            rows.append(dict(horizon=f"{h} days", setting=name, year=y, ret=r.total, dd=r.max_dd, switches=r.switches))
        if h == 10:
            rows.append(dict(horizon="-", setting="buy & hold Alton ETFs", year=y, ret=bh.total, dd=bh.max_dd, switches=0))
df = pd.DataFrame(rows)
df.to_csv("results/alton/walkforward_2020_2026_long.csv", index=False)
piv = df.pivot_table(index=["horizon", "setting"], columns="year", values="ret")
comp = df.groupby(["horizon", "setting"]).apply(lambda g: ((1 + g.ret / 100).prod() - 1) * 100 if len(g) == len(YEARS) else float("nan"))
piv["total 2020-26 %"] = comp.round(1)
piv["worst year DD %"] = df.groupby(["horizon", "setting"]).dd.min()
piv["switches/yr"] = df.groupby(["horizon", "setting"]).switches.mean().round(0)
piv["years beating B&H"] = df.merge(df[df.setting == "buy & hold Alton ETFs"][["year", "ret"]], on="year", suffixes=("", "_bh")) \
    .assign(b=lambda x: x.ret > x.ret_bh).groupby(["horizon", "setting"]).b.sum()
piv.to_csv("results/alton/walkforward_2020_2026_summary.csv")
pd.set_option("display.width", 250)
print(piv.round(1).to_string())
