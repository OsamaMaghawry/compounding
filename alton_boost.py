#!/usr/bin/env python3
"""Ways to raise the return of the current package (Alton ETFs 90% + sectors top 3 10% always + MR 40%) while keeping the
risk low. Weights are built explicitly; idle cash earns T-bills (BIL) and borrowed money costs BIL + 0.5% where noted.
2007-2026 (BIL from 2007-05-30; before that cash earns 0)."""
import gzip, json, os
os.environ.setdefault("DATA", "PROXY2001"); os.environ.setdefault("RS_START", "2007-01-03"); os.environ.setdefault("RS_END", "2026-12-01")
import pandas as pd
exec(open("alton_rotation.py").read().split("ret_etf, sw, expo")[0])

sig = signals("old", 10)
_, _, expo = alton(sig, .65)
idx = expo.index
e = (expo / .995).clip(0, 1)
sh_base = pd.Series([.995 * SH_M[d.month] for d in idx], index=idx) * (1 - e)
(ms, ps, _), (mq, pq, _) = mr("SPY", 5), mr("QQQ", 5)
ps, pq = ps.reindex(idx).fillna(0), pq.reindex(idx).fillna(0)
sec3 = picks("sectors", 3).reindex(idx).fillna(0)
bil = load("BIL").reindex(idx).pct_change().fillna(0)
r = lambda t: R[t].reindex(idx).fillna(0)


def package(mix=None, mr_size=.40, lev=1.0, cash_yield=True, margin_cost=True, alton_share=.90, sector_share=.10):
    mix = mix or W
    wt = {t: alton_share * .995 * e * lev * x for t, x in mix.items()}
    wt["SH"] = alton_share * sh_base
    mr_w = {"SPY": mr_size / 2 * ps, "QQQ": mr_size / 2 * pq}
    total = sum(wt.values()) + sector_share + mr_w["SPY"] + mr_w["QQQ"]
    cash = 1 - total
    ret = sum(wt[t].shift(1).fillna(0) * r(t) for t in wt) + sector_share * sec3 \
        + sum(mr_w[t].shift(1).fillna(0) * r(t) for t in mr_w)
    c = cash.shift(1).fillna(0)
    if cash_yield:
        ret = ret + c.clip(lower=0) * bil
    if margin_cost:
        ret = ret + c.clip(upper=0) * (bil + 0.005 / 252)
    return ret, total


MIX = {"75 S&P / 25 QQQ (now)": W, "50 SPY / 50 QQQ": {"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0},
       "100 QQQ": {"SPY": 0, "QQQ": 1.0, "IVV": 0, "VOO": 0}}
tests = [("Current package (no cash interest, no margin cost) - as reported", dict(cash_yield=False, margin_cost=False)),
         ("Current package, realistic: cash earns T-bills, margin costs T-bill+0.5%", {}),
         ("A. + nothing else (same as above)", {}),
         ("B1. mix 50 SPY / 50 QQQ", dict(mix=MIX["50 SPY / 50 QQQ"])),
         ("B2. mix 100 QQQ", dict(mix=MIX["100 QQQ"])),
         ("C1. MR 50%", dict(mr_size=.50)),
         ("C2. MR 60%", dict(mr_size=.60)),
         ("D1. Alton ETFs 1.2x in BUY", dict(lev=1.2)),
         ("D2. Alton ETFs 1.3x in BUY", dict(lev=1.3)),
         ("COMBO 1: 50/50 + MR 50%", dict(mix=MIX["50 SPY / 50 QQQ"], mr_size=.50)),
         ("COMBO 2: 50/50 + MR 50% + 1.2x", dict(mix=MIX["50 SPY / 50 QQQ"], mr_size=.50, lev=1.2)),
         ("COMBO 3: 100 QQQ + MR 50%", dict(mix=MIX["100 QQQ"], mr_size=.50)),
         ("COMBO 4: 50/50 + MR 60% + 1.2x", dict(mix=MIX["50 SPY / 50 QQQ"], mr_size=.60, lev=1.2))]
rows = []
for name, kw in tests[:2] + tests[3:]:
    ret, tot = package(**kw)
    st = stats(ret, name)
    st["max_exposure_pct"] = round(tot.max() * 100); st["days_on_margin_pct"] = round((tot > 1.0001).mean() * 100)
    rows.append(st)
rows.append(stats(R.SPY.reindex(idx).fillna(0), "SPY"))
out = pd.DataFrame(rows)
out.to_csv("results/alton/boost_2007_2026.csv", index=False)
pd.set_option("display.width", 400); pd.set_option("display.max_columns", 40)
print(out[["strategy", "total_pct", "CAGR_pct", "vol_pct", "sharpe", "max_dd_pct", "calmar", "2008", "2020", "2022",
           "worst_month_pct", "max_exposure_pct", "days_on_margin_pct"]].to_string(index=False))
