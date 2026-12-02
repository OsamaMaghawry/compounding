#!/usr/bin/env python3
"""Continuous 2007-01-03 .. 2026-12-01: old 10-day Alton signal (walk-forward, 65%, calendar SH in SELL cycles) with the
mean-reversion add-on (RSI(2) < 10 on SPY and QQQ, exit above the 5-day average) at 0/20/30/40%, vs SPY and buy & hold.
Before the real ETFs existed, proxies are used (see market-data PROXY2001 files). Costs and margin interest not counted."""
import os
os.environ.setdefault("DATA", "PROXY2001"); os.environ.setdefault("RS_START", "2007-01-03"); os.environ.setdefault("RS_END", "2026-12-01")
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
exec(open("alton_mr_exit_ma.py").read().split("cfg = {")[0])

ret, sw, expo = alton(signals("old", 10), .65)
(ms, ps, _), (mq, pq, _) = mr("SPY", 5), mr("QQQ", 5)
idx = ret.index
mrs, mrq = ms.reindex(idx).fillna(0), mq.reindex(idx).fillna(0)
series = {f"Main + MR {s:.0%}" if s else "Main model alone": ret + s / 2 * mrs + s / 2 * mrq for s in (0, .2, .3, .4)}
series["Buy & hold Alton ETFs"] = (R[list(W)] * pd.Series(W)).sum(axis=1).reindex(idx).fillna(0) * .995
series["SPY"] = R.SPY.reindex(idx).fillna(0)
rows = [stats(v, k) for k, v in series.items()]
out = pd.DataFrame(rows)
out.to_csv("results/alton/alton_2007_2026.csv", index=False)
pd.set_option("display.width", 400); pd.set_option("display.max_columns", 50)
print(out[["strategy"] + [str(y) for y in YEARS]].to_string(index=False))
print(out[["strategy", "total_pct", "CAGR_pct", "vol_pct", "sharpe", "sortino", "max_dd_pct", "max_dd_date", "calmar", "beta",
           "alpha_pct_yr", "worst_month_pct", "pos_months_pct"]].to_string(index=False))
yr = out.set_index("strategy")[[str(y) for y in YEARS]]
for k in yr.index:
    print(f"{k}: beat SPY in {(yr.loc[k] > yr.loc['SPY']).sum()} of {len(YEARS)} years, negative years {(yr.loc[k] < 0).sum()}")

m = (idx >= START) & (idx <= END)
fig, (a1, a2) = plt.subplots(2, 1, figsize=(15, 10), dpi=140, gridspec_kw={"height_ratios": [2.2, 1]}, sharex=True)
cols = {"Main model alone": "#ef6c00", "Main + MR 20%": "#66bb6a", "Main + MR 30%": "#2e7d32", "Main + MR 40%": "#1b5e20",
        "Buy & hold Alton ETFs": "#7e57c2", "SPY": "#1f3b57"}
for k, v in series.items():
    e = (1 + v[m]).cumprod()
    st = out.set_index("strategy").loc[k]
    a1.plot(e.index, e * 100000, color=cols[k], lw=1.8 if "40" in k else 1.3, ls=":" if k == "SPY" else "-",
            label=f"{k}: ${e.iloc[-1]*100000:,.0f} ({st.CAGR_pct:.1f}%/yr, max DD {st.max_dd_pct:.0f}%)")
    a2.plot(e.index, (e / e.cummax() - 1) * 100, color=cols[k], lw=1.0, ls=":" if k == "SPY" else "-")
a1.set_yscale("log"); a1.grid(alpha=.3, which="both"); a1.legend(loc="upper left", frameon=False, fontsize=9)
a1.set_title("$100,000 from Jan 2007 to Dec 2026 (log scale) - old 10-day Alton signal + mean-reversion add-on vs SPY",
             loc="left", fontsize=11)
a2.set_title("Drawdown %", loc="left", fontsize=10); a2.grid(alpha=.3)
plt.tight_layout(); plt.savefig("results/alton/alton_2007_2026.png"); print("chart saved")
