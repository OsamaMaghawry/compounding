#!/usr/bin/env python3
"""Alton signal (old 10-day, 65%, 3-day execution, calendar SH in SELL cycles) with the Alton money in the top sector or
industry ETFs (RSI(50) of ratio to SPY, rebalanced every Thursday, equal weight) instead of SPY/QQQ/IVV/VOO.
On SELL: (a) sell all, or (b) keep 10% always invested in the picks. Plus the MR add-on (SPY/QQQ 20% each).
2007-2026, proxies before the real ETFs existed; costs not counted."""
import gzip, json, os
os.environ.setdefault("DATA", "PROXY2001"); os.environ.setdefault("RS_START", "2007-01-03"); os.environ.setdefault("RS_END", "2026-12-01")
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
exec(open("alton_mr_exit_ma.py").read().split("cfg = {")[0])

UNIVS = {"sectors": ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"],
         "industries": ["XBI", "IBB", "XPH", "IHI", "XHE", "XHS", "XSD", "SMH", "SOXX", "IGV", "XSW", "XHB", "ITB", "XRT", "KRE",
                        "KBE", "XOP", "XES", "OIH", "XME", "GDX", "ITA", "XAR", "IYT", "XTN", "XTL"]}
load = lambda t: (lambda d: d.set_index(pd.to_datetime(d.date)).adjusted_close)(pd.DataFrame(json.load(gzip.open(
    f"/home/user/market-data/eodhd_cache/json/eod_{t}.US_2001-01-01_2026-12-02.json.gz"))))
days = P.index
wk = pd.Series(days, index=days).dt.isocalendar()
REB = {g[g.index.dayofweek >= 3].index[0] for _, g in pd.Series(days, index=days).groupby([wk.year, wk.week]) if (g.index.dayofweek >= 3).any()}


def picks(univ, n):
    px_ = pd.DataFrame({t: load(t) for t in UNIVS[univ]}).reindex(days)
    d_ = px_.div(P.SPY, axis=0).diff()
    rsi = 100 - 100 / (1 + d_.clip(lower=0).rolling(50, min_periods=50).mean() / (-d_.clip(upper=0)).rolling(50, min_periods=50).mean())
    rsi[px_.notna().cumsum() < 70] = np.nan
    w = np.zeros((len(days), len(UNIVS[univ]))); cur = None; cols = list(px_.columns)
    for i, t in enumerate(days):
        if t in REB:
            r = rsi.loc[t].dropna()
            if len(r) >= n:
                cur = [cols.index(c) for c in r.sort_values(ascending=False).index[:n]]
        if cur:
            w[i, cur] = 1.0 / n
    w = pd.DataFrame(w, index=days, columns=cols)
    return (w.shift(1).fillna(0) * px_.pct_change().fillna(0)).sum(axis=1)   # daily return of the picks basket


ret_etf, sw, expo = alton(signals("old", 10), .65)
idx = ret_etf.index
e = (expo / .995).clip(0, 1)                                       # Alton BUY progress 0..1 (set at each close)
sh_w = pd.Series([.995 * SH_M[d.month] for d in idx], index=idx) * (1 - e)
sh_ret = sh_w.shift(1).fillna(0) * R.SH.reindex(idx).fillna(0)
(ms, _, _), (mq, _, _) = mr("SPY", 5), mr("QQQ", 5)
MR40 = 0.20 * ms.reindex(idx).fillna(0) + 0.20 * mq.reindex(idx).fillna(0)

series = {}
etf_basket = (R[list(W)] * pd.Series(W)).sum(axis=1).reindex(idx).fillna(0)
for name, basket in (("Alton ETFs (current)", etf_basket), ("Top 5 sectors", picks("sectors", 5).reindex(idx).fillna(0)),
                     ("Top 10 industries", picks("industries", 10).reindex(idx).fillna(0))):
    for floor, fname in ((0.0, "sell all on SELL"), (0.10, "keep 10% on SELL")):
        expo_b = .995 * (floor + (1 - floor) * e)
        series[f"{name}, {fname} + MR 40%"] = expo_b.shift(1).fillna(0) * basket + sh_ret + MR40
    if name != "Alton ETFs (current)":
        series[f"{name} alone, always invested (no signal)"] = basket
sec3 = picks("sectors", 3).reindex(idx).fillna(0)
series["CURRENT PACKAGE: Alton ETFs 90% + sectors top 3 10% always + MR 40%"] = 0.9 * (ret_etf) + 0.1 * sec3 + MR40
series["SPY"] = R.SPY.reindex(idx).fillna(0)
out = pd.DataFrame([stats(v, k) for k, v in series.items()])
out.to_csv("results/alton/rotation_2007_2026.csv", index=False)
pd.set_option("display.width", 400); pd.set_option("display.max_columns", 40)
print(out[["strategy", "total_pct", "CAGR_pct", "vol_pct", "sharpe", "max_dd_pct", "max_dd_date", "calmar", "beta", "alpha_pct_yr"]].to_string(index=False))
print(out[["strategy"] + [str(y) for y in YEARS]].to_string(index=False))

keep = [k for k in series if "+ MR" in k or k == "SPY"]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(15, 10), dpi=140, gridspec_kw={"height_ratios": [2.2, 1]}, sharex=True)
pal = ["#1f3b57", "#7e57c2", "#2e7d32", "#66bb6a", "#ef6c00", "#ffb74d", "#c62828", "#90a4ae"]
for c, k in zip(pal[1:], keep[:-1]):
    eq = (1 + series[k]).cumprod(); st = out.set_index("strategy").loc[k]
    a1.plot(eq.index, eq * 1e5, color=c, lw=1.3, label=f"{k}: {st.CAGR_pct:.1f}%/yr, max DD {st.max_dd_pct:.0f}%")
    a2.plot(eq.index, (eq / eq.cummax() - 1) * 100, color=c, lw=.9)
eq = (1 + series["SPY"]).cumprod()
a1.plot(eq.index, eq * 1e5, color=pal[0], ls=":", lw=1.3, label=f"SPY: {out.set_index('strategy').loc['SPY'].CAGR_pct:.1f}%/yr, max DD {out.set_index('strategy').loc['SPY'].max_dd_pct:.0f}%")
a2.plot(eq.index, (eq / eq.cummax() - 1) * 100, color=pal[0], ls=":", lw=.9)
a1.set_yscale("log"); a1.grid(alpha=.3, which="both"); a1.legend(loc="upper left", frameon=False, fontsize=8)
a1.set_title("$100,000, 2007-2026: Alton signal with the money in ETFs vs top 5 sectors vs top 10 industries (+ MR 40%)", loc="left")
a2.set_title("Drawdown %", loc="left", fontsize=10); a2.grid(alpha=.3)
plt.tight_layout(); plt.savefig("results/alton/rotation_2007_2026.png"); print("chart saved")
