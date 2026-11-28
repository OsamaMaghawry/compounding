#!/usr/bin/env python3
"""Breakeven at 0.5x the range vs 1x, 11 months, 5 stocks a day, $25,000, TTP commission."""
import pickle
import pandas as pd
import orb_backtest as o
import orb_exits as ox
import orb_frozen as fz
import orb_tune as tu
import os
ALL_MONTHS = {"2025-11": ("2025-11-17", "2025-12-16"), "2025-12": ("2025-12-17", "2026-01-16"),
              "2026-01": ("2026-01-17", "2026-02-16"), "2026-02": ("2026-02-17", "2026-03-16"),
              "2026-03": ("2026-03-17", "2026-04-16"), "2026-04": ("2026-04-17", "2026-05-16"),
              "2026-05": ("2026-05-17", "2026-06-16"), "2026-06": ("2026-06-17", "2026-07-16"),
              "2026-07": ("2026-07-17", "2026-08-16"), "2026-08": ("2026-08-17", "2026-09-16"),
              "2026-09": ("2026-09-17", "2026-10-16")}
MONTHS = list(ALL_MONTHS.values())   # all 11 months
o.CAPITAL = 25_000
ADR, DATR = ox.adr_table(), ox.atr_table()
FILT = fz.VERSIONS["A: long+short"][1]
T1 = {"targets": [(1, 1.0, "R")], "trail": [], "exit_at_m": o.hm("12:00")}
T2 = {"targets": [(2, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:55")}
STEP = [(0.5, -0.25)]          # at +0.5x the range: stop to the upper quarter of the range (entry - 0.25x range)
VERSIONS = [("All out at 1x, BE at 1x (current)", dict(T1, be=1.0)),
            ("All out at 1x, BE at 0.5x", dict(T1, be=0.5)),
            ("All out at 1x, at 0.5x stop to upper quarter", dict(T1, be=1.0, steps=STEP)),
            ("All out at 2x, BE at 1x", dict(T2, be=1.0)),
            ("All out at 2x, BE at 0.5x", dict(T2, be=0.5)),
            ("All out at 2x, at 0.5x stop to upper quarter, at 1x BE", dict(T2, be=1.0, steps=STEP))]
CANDS = {m: pickle.load(open(f"/tmp/claude-0/orb_days_v3_{m[0]}_{m[1]}.pkl", "rb")) for m in MONTHS}
rows = []
for name, x in VERSIONS:
    r = {"version": name}
    allt = []
    for s, e in MONTHS:
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
        for c in CANDS[(s, e)]:
            c.pop("gap_thru", None)
        ts = [dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(CANDS[(s, e)], x, ADR, datr_tab=DATR)]
        tk = o.portfolio([t for t in ts if tu.keep(t, FILT, {})], 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
        r[s[:7]] = round(sum(t["pnl"] for t in tk))
        allt += tk
    d = pd.DataFrame(allt)
    days = [x_ for x_ in o.trading_days() if any(a_ <= x_ <= b_ for a_, b_ in MONTHS)]
    st = o.stats(allt, days)
    r.update(total=st["total"], win_rate=st["win_pct"], profit_factor=st["pf"], avg_win=round(d[d.pnl > 0].pnl.mean(), 1),
             avg_loss=round(d[d.pnl < 0].pnl.mean(), 1), worst_day=st["worst_day"], max_dd_pct=round(st["max_dd"] / 250, 1))
    rows.append(r)
    print(r, flush=True)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/stop_steps_11months.csv", index=False)
print("ALL DONE")
