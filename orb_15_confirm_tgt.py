#!/usr/bin/env python3
"""orb_15_confirm.py rules (volume > previous 5-min), target 1x / 1.5x / 2x range."""
import sys, pandas as pd
sys.argv = ["x"]
src = open("orb_15_confirm.py").read().split("VERSIONS = {")[0]
exec(src)
import orb_backtest as o
rows = []
for tgt in (1.0, 1.5, 2.0):
    ts_all = run(1.0, tgt)
    for fname, f in {"no 'exploded' filter": lambda t: True,
                     "not exploded (b)": lambda t: t["range_adr"] <= 0.5 and t["move_adr"] <= 1.0}.items():
        ts = [t for t in ts_all if f(t)]
        r, allt = {"target": f"{tgt}x range", "not exploded": fname}, []
        for mth in MONTHS:
            tk = o.portfolio([t for t in ts if mth[0] <= t["day"] <= mth[1]], 5, False, news_required=False,
                             commission_pct="TTP", max_per_day=5)
            r[mth[0][:7]] = round(sum(t["pnl"] for t in tk)); allt += tk
        d = pd.DataFrame(allt); st = o.stats(allt, DAYS); ms = [r[m[0][:7]] for m in MONTHS]
        r.update(total=st["total"], win_rate=st["win_pct"], profit_factor=st["pf"],
                 avg_win=round(d[d.pnl > 0].pnl.mean(), 1), avg_loss=round(d[d.pnl < 0].pnl.mean(), 1),
                 positive_months=sum(v > 0 for v in ms), max_dd_pct=round(st["max_dd"] / 250, 1))
        rows.append(r)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/orb15_confirm_targets_11months.csv", index=False)
print(pd.DataFrame(rows).T.to_string())
