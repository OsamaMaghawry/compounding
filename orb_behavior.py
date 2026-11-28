#!/usr/bin/env python3
"""How the trades of 'All out at 1x the range' ended, month by month (5 stocks, $25,000): full stop / breakeven /
target / time exit, minutes to the stop, whether losers first moved in our favour, longs vs shorts, stock traits."""
import pickle
import numpy as np
import pandas as pd
import orb_backtest as o
import orb_exits as ox
import orb_frozen as fz
import orb_tune as tu

MONTHS = [("2025-11-17", "2025-12-16"), ("2025-12-17", "2026-01-16"), ("2026-01-17", "2026-02-16"),
          ("2026-02-17", "2026-03-16"), ("2026-03-17", "2026-04-16"), ("2026-04-17", "2026-05-16"),
          ("2026-05-17", "2026-06-16"), ("2026-06-17", "2026-07-16"), ("2026-07-17", "2026-08-16"),
          ("2026-08-17", "2026-09-16"), ("2026-09-17", "2026-10-16")]
o.CAPITAL = 25_000
ADR, DATR = ox.adr_table(), ox.atr_table()
FILT = fz.VERSIONS["A: long+short"][1]
X = {"be": 1.0, "targets": [(1, 1.0, "R")], "trail": [], "exit_at_m": o.hm("12:00")}
rows = []
for s, e in MONTHS:
    cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{s}_{e}.pkl", "rb"))
    o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
    ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
    for c in cands:
        c.pop("gap_thru", None)
    ts = [dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(cands, X, ADR, datr_tab=DATR)]
    ts = [t for t in ts if tu.keep(t, FILT, {})]
    taken = o.portfolio(ts, 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
    for t in taken:
        r = t["pnl_ps"] / t["risk"]
        how = ("target" if t["targets_hit"] >= 1 else "breakeven stop" if t["be_hit"] and r < 0.2 and t["exit_m"] < o.hm("12:00")
               else "time exit 12:00" if t["exit_m"] >= o.hm("12:00") else "full stop")
        rows.append(dict(month=s[:7], day=t["day"], ticker=t["ticker"], side=t["side"], pnl=t["pnl"], r=r, how=how,
                         minutes=t["exit_m"] - t["entry_m"], mfe_r=t["mfe_r"], gap=t["gap"], rvol=t["rvol"],
                         range_pct=t["R"] / t["entry"] * 100, range_adr=t["R"] / t["adr"], price=t["entry"]))
    print("done", s, flush=True)
d = pd.DataFrame(rows)
d.to_csv(f"{o.OUT_DIR}/behavior_allout1x_trades.csv", index=False)
print("ALL DONE")
