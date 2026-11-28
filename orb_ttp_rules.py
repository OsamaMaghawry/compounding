#!/usr/bin/env python3
"""The strategy against Trade The Pool Day Trading rules (FLEX: 6% target, 2% Daily Pause, 4% max loss that moves to
the starting balance once equity is +6%; MAX: 6% target, 1% pause, 3% max loss that moves at +3%; best position <= 50%/30%
of profit). Positions are scaled down from the $5,000-per-stock version. An evaluation (and a funded account) is started
on every trading day of the 11 months; end-of-day balances. Writes results/orb/ttp_rules_check.csv"""
import numpy as np
import pandas as pd
src = open("orb_grades_abc.py").read().split("data = {m: run_month(*m) for m in MONTHS}")[0]
exec(src)
import orb_backtest as o

data = {m: run_month(*m) for m in MONTHS}
days = [d for d in o.trading_days() if MONTHS[0][0] <= d <= MONTHS[-1][1]]
VERS = {"Current (any stock that touches, 5 x $5,000)": ("touch", 5000, 0, False),
        "Strong breakout bar, A + B": ("strong", 5000, 2500, True)}
PLANS = {"FLEX": dict(target=6, pause=2, maxloss=4, lock_at=6, best=50), "MAX": dict(target=6, pause=1, maxloss=3, lock_at=3, best=30)}
rows = []
for vname, (kind, a_sz, b_sz, top5) in VERS.items():
    trades = pd.concat([portfolio(data[m][kind], a_sz, b_sz, top5, data[m]["alist_" + kind] if top5 else None)
                        for m in MONTHS])
    for scale in (1.0, 0.5, 0.33, 0.25, 0.2, 0.15):
        t = trades.copy()
        t["pnl"] *= scale                                # smaller positions (commission scaled too: close enough)
        dl = t.groupby("day").pnl.sum().reindex(days, fill_value=0.0) / CAP * 100      # daily P&L in % of the account
        best_trade = t.groupby("day").pnl.max().reindex(days, fill_value=0.0) / CAP * 100
        for pname, p in PLANS.items():
            passed, breached, open_, days_to_pass, pauses, cons_fail = 0, 0, 0, [], 0, 0
            for i in range(len(days)):
                eq, floor, best = 0.0, -p["maxloss"], 0.0
                res = None
                for k in range(i, len(days)):
                    if dl.iloc[k] <= -p["pause"]:
                        pauses += 1
                    eq += dl.iloc[k]
                    best = max(best, best_trade.iloc[k])
                    if eq >= p["lock_at"]:
                        floor = max(floor, 0.0)          # max loss moves up to the starting balance
                    if eq <= floor:
                        res = "breached"; break
                    if eq >= p["target"]:
                        res = "passed"
                        if best > p["best"] / 100 * eq:
                            cons_fail += 1
                        days_to_pass.append(k - i + 1); break
                if res == "passed":
                    passed += 1
                elif res == "breached":
                    breached += 1
                else:
                    open_ += 1
            n = len(days)
            eqc = dl.cumsum()
            rows.append({"version": vname, "plan": pname, "position_per_A_stock": round(a_sz * scale),
                         "total_11m_pct": round(dl.sum(), 1), "avg_month_pct": round(dl.sum() / 11, 2),
                         "worst_day_pct": round(dl.min(), 2), "days_over_daily_pause": int((dl <= -p["pause"]).sum()),
                         "max_dd_pct": round((eqc - eqc.cummax().clip(lower=0)).min(), 2),
                         "start_days": n, "pass_pct": round(passed / n * 100), "breach_pct": round(breached / n * 100),
                         "still_open_pct": round(open_ / n * 100),
                         "median_days_to_pass": int(np.median(days_to_pass)) if days_to_pass else None,
                         "consistency_problems": cons_fail})
            print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/ttp_rules_check.csv", index=False)
print("ALL DONE")
