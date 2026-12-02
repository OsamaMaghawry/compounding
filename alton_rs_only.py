#!/usr/bin/env python3
"""No Alton signal: 100% always invested in the RS picks (top 5 sectors / top 10 industries, weekly, equal weight) plus the
MR add-on (SPY/QQQ 20% each), 2007-2026. Compared with SPY + MR and the current package. Costs not counted."""
import os
os.environ.setdefault("DATA", "PROXY2001"); os.environ.setdefault("RS_START", "2007-01-03"); os.environ.setdefault("RS_END", "2026-12-01")
import pandas as pd
exec(open("alton_rotation.py").read().split("ret_etf, sw, expo")[0])

ret_etf, sw, expo = alton(signals("old", 10), .65)
idx = ret_etf.index
(ms, ps, _), (mq, pq, _) = mr("SPY", 5), mr("QQQ", 5)
MR40 = 0.20 * ms.reindex(idx).fillna(0) + 0.20 * mq.reindex(idx).fillna(0)
sec5, ind10 = picks("sectors", 5).reindex(idx).fillna(0), picks("industries", 10).reindex(idx).fillna(0)
spy = R.SPY.reindex(idx).fillna(0)
mr_on = (0.20 * ps.reindex(idx).fillna(0) + 0.20 * pq.reindex(idx).fillna(0))
series = {"Top 5 sectors 100% + MR 40%": sec5 + MR40, "Top 10 industries 100% + MR 40%": ind10 + MR40,
          "Top 5 sectors 100% (no MR)": sec5, "Top 10 industries 100% (no MR)": ind10,
          "SPY 100% + MR 40%": spy + MR40,
          "CURRENT PACKAGE: Alton ETFs 90% + sectors top 3 10% + MR 40%": 0.9 * ret_etf + 0.1 * picks("sectors", 3).reindex(idx).fillna(0) + MR40,
          "SPY": spy}
out = pd.DataFrame([stats(v, k) for k, v in series.items()])
out.to_csv("results/alton/rs_only_2007_2026.csv", index=False)
pd.set_option("display.width", 400); pd.set_option("display.max_columns", 40)
print(out[["strategy", "total_pct", "CAGR_pct", "vol_pct", "sharpe", "max_dd_pct", "max_dd_date", "calmar", "beta", "alpha_pct_yr", "worst_month_pct"]].to_string(index=False))
print(out[["strategy"] + [str(y) for y in YEARS]].to_string(index=False))
print(f"MR on top of 100% invested: total exposure up to 140%, days above 100%: {(mr_on > 0).mean()*100:.0f}%")
