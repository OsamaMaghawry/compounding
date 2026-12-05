#!/usr/bin/env python3
"""Lift the EXCESS Sharpe ((return - T-bills) / volatility) of the Alton package above 1, 2007-2026.
Levers: volatility target on Alton, the asset that holds Alton's idle money in SELL cycles (T-bills / IEF / GLD / half
IEF half GLD), Alton mix, MR size. Sectors follow the signal in all versions. Costs not counted."""
import os, itertools
import numpy as np
import pandas as pd
exec(open("alton_sharpe.py").read().split("\ndef row(")[0])
for t in ("IEF", "GLD"):
    R[t] = px(t).pct_change()
BILR = bil


def pkg2(mix, mr_size, vt, sell_asset, alton_share=.90, sector_share=.10):
    mix_ret = sum(R[t].reindex(idx).fillna(0) * x for t, x in mix.items())
    scale = (vt / (mix_ret.rolling(20).std() * np.sqrt(252))).clip(upper=1.0).fillna(1.0) if vt else pd.Series(1.0, index=idx)
    ee = e * scale
    wt = {t: alton_share * .995 * ee * x for t, x in mix.items()}
    wt["SH"] = alton_share * sh_base
    idle = alton_share * .995 * (1 - e)                                  # Alton's money while out of the market (SELL cycles)
    for t, x in sell_asset.items():
        wt[t] = wt.get(t, 0) + idle * x
    sec_w = sector_share * e
    mr_w = {"SPY": mr_size / 2 * ps, "QQQ": mr_size / 2 * pq}
    total = sum(wt.values()) + sec_w + mr_w["SPY"] + mr_w["QQQ"]
    c = (1 - total).shift(1).fillna(0)
    ret = sum(wt[t].shift(1).fillna(0) * R[t].reindex(idx).fillna(0) for t in wt) + sec_w.shift(1).fillna(0) * sec3 \
        + sum(mr_w[t].shift(1).fillna(0) * R[t].reindex(idx).fillna(0) for t in mr_w) \
        + c.clip(lower=0) * BILR + c.clip(upper=0) * (BILR + 0.005 / 252)
    return ret[(ret.index >= START) & (ret.index <= END)]


def ex_stats(r):
    b = BILR.reindex(r.index).fillna(0)
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    yearly = {y: round(((1 + r[r.index.year == y]).prod() - 1) * 100, 1) for y in (2008, 2011, 2015, 2018, 2020, 2022, 2025)}
    return dict(CAGR=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1), vol=round(r.std() * np.sqrt(252) * 100, 1),
                excess_sharpe=round((r - b).mean() / r.std() * np.sqrt(252), 2),
                max_dd=round((eq / eq.cummax() - 1).min() * 100, 1), **{str(k): v for k, v in yearly.items()})


MIXES = {"50/50": {"SPY": .5, "QQQ": .5}, "25/75": {"SPY": .25, "QQQ": .75}}
SELL = {"T-bills": {}, "IEF": {"IEF": 1.0}, "GLD": {"GLD": 1.0}, "IEF+GLD": {"IEF": .5, "GLD": .5}}
rows = []
for (mn, mix), mr_, vt, (sn, sa) in itertools.product(MIXES.items(), (.50, .60), (None, .20, .15, .12, .10), SELL.items()):
    rows.append(dict(mix=mn, MR=f"{mr_:.0%}", vol_target=f"{vt:.0%}" if vt else "none", sell_cycles_in=sn, **ex_stats(pkg2(mix, mr_, vt, sa))))
rows.append(dict(mix="COMBO 1 now (50/50, MR 50%, no vol target, sectors always, T-bills)", **ex_stats(pkg(mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}))))
spy = R.SPY.reindex(idx).fillna(0); spy = spy[(spy.index >= START) & (spy.index <= END)]
rows.append(dict(mix="S&P 500", **ex_stats(spy)))
out = pd.DataFrame(rows).sort_values("excess_sharpe", ascending=False)
out.to_csv("results/alton/excess_sharpe_grid_2007_2026.csv", index=False)
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 200)
print(out.head(22).to_string(index=False))
print("...\n", out[out.mix.str.startswith(("COMBO", "S&P"))].to_string(index=False))
print("\nbest excess Sharpe with CAGR >= 12.4%:\n", out[out.CAGR >= 12.4].head(8).to_string(index=False))
