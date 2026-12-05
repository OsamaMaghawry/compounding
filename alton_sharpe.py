#!/usr/bin/env python3
"""Ways to lift the Sharpe of COMBO 1 above 1 (2007-2026): volatility targeting on Alton, sectors following the signal,
MR size, more QQQ. Sharpe shown two ways: plain (as before) and excess over T-bills (BIL; standard definition)."""
import os
import numpy as np
import pandas as pd
exec(open("alton_boost.py").read().split("MIX = {")[0])


def pkg(mix=None, mr_size=.50, vt=None, sector_follow=False, alton_share=.90, sector_share=.10):
    mix = mix or {"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}
    mix_ret = sum(R[t].reindex(idx).fillna(0) * x for t, x in mix.items())
    scale = pd.Series(1.0, index=idx)
    if vt:                                                               # 20-day realised vol of the Alton mix, known at the close
        rv = mix_ret.rolling(20).std() * np.sqrt(252)
        scale = (vt / rv).clip(upper=1.0).fillna(1.0)
    ee = e * scale
    wt = {t: alton_share * .995 * ee * x for t, x in mix.items()}
    wt["SH"] = alton_share * sh_base
    sec_w = sector_share * (e if sector_follow else 1.0)
    mr_w = {"SPY": mr_size / 2 * ps, "QQQ": mr_size / 2 * pq}
    total = sum(wt.values()) + sec_w + mr_w["SPY"] + mr_w["QQQ"]
    c = (1 - total).shift(1).fillna(0)
    sec_ret = (sec_w.shift(1).fillna(0) * sec3) if sector_follow else sector_share * sec3
    ret = sum(wt[t].shift(1).fillna(0) * R[t].reindex(idx).fillna(0) for t in wt) + sec_ret \
        + sum(mr_w[t].shift(1).fillna(0) * R[t].reindex(idx).fillna(0) for t in mr_w) \
        + c.clip(lower=0) * bil + c.clip(upper=0) * (bil + 0.005 / 252)
    return ret[(ret.index >= START) & (ret.index <= END)]


def row(name, r):
    st = stats(r, name)
    ex = r - bil.reindex(r.index).fillna(0)
    st["sharpe_excess"] = round(ex.mean() / r.std() * np.sqrt(252), 2)
    return st


M50 = {"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}; M25 = {"SPY": .25, "QQQ": .75, "IVV": 0, "VOO": 0}; M0 = {"SPY": 0, "QQQ": 1.0, "IVV": 0, "VOO": 0}
tests = [("COMBO 1 (now)", dict()),
         ("1a. vol target 20%", dict(vt=.20)), ("1b. vol target 15%", dict(vt=.15)),
         ("2. sectors follow the signal", dict(sector_follow=True)),
         ("3a. MR 40%", dict(mr_size=.40)), ("3b. MR 60%", dict(mr_size=.60)),
         ("4a. Alton 25 SPY / 75 QQQ", dict(mix=M25)), ("4b. Alton 100 QQQ", dict(mix=M0)),
         ("5a. vol 20% + sectors follow", dict(vt=.20, sector_follow=True)),
         ("5b. vol 20% + sectors follow + 25/75", dict(vt=.20, sector_follow=True, mix=M25)),
         ("5c. vol 20% + sectors follow + 25/75 + MR 60%", dict(vt=.20, sector_follow=True, mix=M25, mr_size=.60)),
         ("5d. vol 15% + sectors follow + 100 QQQ + MR 60%", dict(vt=.15, sector_follow=True, mix=M0, mr_size=.60)),
         ("5e. vol 20% + sectors follow + 100 QQQ + MR 50%", dict(vt=.20, sector_follow=True, mix=M0))]
rows = [row(n, pkg(**kw)) for n, kw in tests]
rows.append(row("S&P 500 (SPY)", R.SPY.reindex(idx).fillna(0)[(idx >= START) & (idx <= END)]))
out = pd.DataFrame(rows)
out.to_csv("results/alton/sharpe_lift_2007_2026.csv", index=False)
pd.set_option("display.width", 260)
print(out[["strategy", "CAGR_pct", "vol_pct", "sharpe", "sharpe_excess", "max_dd_pct", "calmar", "2008", "2020", "2022", "2025"]].to_string(index=False))
