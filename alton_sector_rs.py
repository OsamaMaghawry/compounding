#!/usr/bin/env python3
"""Sector RS sleeve (10% of the portfolio) added to Alton (90%) + mean-reversion add-on (40%), 2007-2026.
Sector RS: the SPDR sector ETFs ranked every Thursday (next trading day if closed) by RSI(50) of their ratio to SPY (same
method as the stock RS); hold the top N equally. Version A: always invested. Version B: follows the Alton signal (invested
in the same proportion as Alton's ETFs: in on BUY, out on SELL, over the same 3 days). Costs not counted."""
import gzip, json, os
os.environ.setdefault("DATA", "PROXY2001"); os.environ.setdefault("RS_START", "2007-01-03"); os.environ.setdefault("RS_END", "2026-12-01")
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
exec(open("alton_mr_exit_ma.py").read().split("cfg = {")[0])

UNIV = os.environ.get("UNIVERSE", "sectors")
SECT = (["XBI", "IBB", "XPH", "IHI", "XHE", "XHS", "XSD", "SMH", "SOXX", "IGV", "XSW", "XHB", "ITB", "XRT", "KRE", "KBE",
         "XOP", "XES", "OIH", "XME", "GDX", "ITA", "XAR", "IYT", "XTN", "XTL"] if UNIV == "industries" else
        ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"])
TAG = "" if UNIV == "sectors" else f"_{UNIV}"
LABEL = "Sector" if UNIV == "sectors" else "Industry"
load = lambda t: (lambda d: d.set_index(pd.to_datetime(d.date)).adjusted_close)(pd.DataFrame(json.load(gzip.open(
    f"/home/user/market-data/eodhd_cache/json/eod_{t}.US_2001-01-01_2026-12-02.json.gz"))))
SP = pd.DataFrame({t: load(t) for t in SECT}).reindex(P.index)
SR = SP.pct_change()
ratio = SP.div(P.SPY, axis=0)
d_ = ratio.diff()
rsi50 = 100 - 100 / (1 + d_.clip(lower=0).rolling(50, min_periods=50).mean() / (-d_.clip(upper=0)).rolling(50, min_periods=50).mean())
rsi50[SP.notna().cumsum() < 70] = np.nan                          # need ~70 days of history

# rebalance days: the first trading day on/after Thursday in each week
days = P.index
wk = pd.Series(days, index=days).dt.isocalendar()
reb = [g[g.index.dayofweek >= 3].index[0] for _, g in pd.Series(days, index=days).groupby([wk.year, wk.week]) if (g.index.dayofweek >= 3).any()]


def sector_sleeve(n):
    w = pd.DataFrame(0.0, index=days, columns=SECT)
    cur = None
    rebs = set(reb)
    picks_log = []
    for t in days:
        if t in rebs:
            r = rsi50.loc[t].dropna()
            if len(r) >= n:
                cur = list(r.sort_values(ascending=False).index[:n]); picks_log.append((t, cur))
        if cur:
            w.loc[t, cur] = 1.0 / n
    ret = (w.shift(1).fillna(0) * SR.fillna(0)).sum(axis=1)
    return ret, w, picks_log


ret, sw_, expo = alton(signals("old", 10), .65)
idx = ret.index
(ms, ps, _), (mq, pq, _) = mr("SPY", 5), mr("QQQ", 5)
MR40 = 0.20 * ms.reindex(idx).fillna(0) + 0.20 * mq.reindex(idx).fillna(0)
invested = (expo / .995).clip(0, 1)                                 # Alton's BUY progress 0..1, set at each close
series = {"Alton 100% + MR 40% (current plan)": ret + MR40}
for n in [int(x) for x in os.environ.get("TOPN", "3,5").split(",")]:
    sret, w, log = sector_sleeve(n)
    sret = sret.reindex(idx).fillna(0)
    held = (w.reindex(idx).fillna(0) * 0 + 1)                       # placeholder to keep shapes
    follow = (w.reindex(idx).fillna(0).mul(invested, axis=0).shift(1).fillna(0) * SR.reindex(idx).fillna(0)).sum(axis=1)
    series[f"{LABEL} RS top {n} alone (always in)"] = sret
    series[f"{LABEL} RS top {n} alone (follows Alton signal)"] = follow
    series[f"Alton 90% + {LABEL} top {n} 10% ALWAYS IN + MR 40%"] = 0.9 * ret + 0.1 * sret + MR40
    series[f"Alton 90% + {LABEL} top {n} 10% FOLLOWS SIGNAL + MR 40%"] = 0.9 * ret + 0.1 * follow + MR40
    pd.DataFrame([(d.date(), ", ".join(p)) for d, p in log], columns=["rebalance_day", f"top{n}"]).to_csv(
        f"results/alton/{LABEL.lower()}_rs_top{n}_picks.csv", index=False)
series["Alton 90% + SPY 10% always in + MR 40% (comparison)"] = 0.9 * ret + 0.1 * R.SPY.reindex(idx).fillna(0) + MR40
series[f"Equal-weight all {UNIV} (always in)"] = SR.reindex(idx).mean(axis=1).fillna(0)
series["SPY"] = R.SPY.reindex(idx).fillna(0)
rows = [stats(v, k) for k, v in series.items()]
out = pd.DataFrame(rows)
out.to_csv(f"results/alton/{LABEL.lower()}_rs_2007_2026.csv", index=False)
pd.set_option("display.width", 400); pd.set_option("display.max_columns", 50)
print(out[["strategy", "total_pct", "CAGR_pct", "vol_pct", "sharpe", "max_dd_pct", "calmar", "beta", "alpha_pct_yr"]].to_string(index=False))
print(out[["strategy"] + [str(y) for y in YEARS]].to_string(index=False))
