#!/usr/bin/env python3
"""Quality trades only (ORB_Q_I=0..4): ADR exit kept (50% at 25% ADR, 25% at 50% ADR, trail 25% ADR, BE 1x, out 12:00);
breakout-volume confirmation; top-5 RVOL stocks only (no replacement). $5,000 per stock, 11 months, TTP commission."""
import os, pickle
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
DAYS = [d for d in o.trading_days() if MONTHS[0][0] <= d <= MONTHS[-1][1]]
EXIT = {"be": 1.0, "targets": [(.25, .5, "ADR"), (.5, .25, "ADR")], "trail": [{"type": "ADR", "k": .25, "start": "t2"}],
        "exit_at_m": o.hm("12:00")}
V = [("0. Baseline: any stock, stop order at the edge, stop other side", "breakout", {}, None, False),
     ("1. Top-5 only, breakout bar vol >= 0.5x range avg (top 36%), stop other side", "volbar", {"vol_mult": 0.5}, None, True),
     ("2. Top-5 only, breakout bar vol >= 0.5x, stop middle of range", "volbar", {"vol_mult": 0.5}, 0.5, True),
     ("3. Top-5 only, breakout bar vol >= 0.75x (top 21%), stop middle", "volbar", {"vol_mult": 0.75}, 0.5, True),
     ("4. Top-5 only, breakout bar vol >= 1x (top 13%), stop middle", "volbar", {"vol_mult": 1.0}, 0.5, True)]
name, mode, ent, stop_frac, top5 = V[int(os.environ["ORB_Q_I"])]
x = dict(EXIT, force_stop_frac=stop_frac)
allt, r = [], {"version": name}
for s_, e_ in MONTHS:
    cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{s_}_{e_}.pkl", "rb"))
    rank = {}
    for day in sorted({c["day"] for c in cands}):
        lst = [c for c in cands if c["day"] == day and c["rvol_n"][5] >= 2 and c["price_n"][5] >= 20]
        for i, c in enumerate(sorted(lst, key=lambda c: -c["rvol_n"][5]), 1):
            rank[(c["ticker"], day)] = i
    o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
    ox.ENTRY = {"name": "q", "or": 5, "type": "stop_order", **ent}; ox.ENTRY_MODE = mode
    for c in cands:
        c.pop("gap_thru", None)
    ts = [dict(t, news=None, t1_dist=.25 * t["adr"]) for t in ox.trades(cands, x, ADR, datr_tab=DATR)]
    ts = [t for t in ts if tu.keep(t, FILT, {})]
    if top5:
        ts = [t for t in ts if rank.get((t["ticker"], t["day"]), 999) <= 5]
    tk = o.portfolio(ts, 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
    r[s_[:7]] = round(sum(t["pnl"] for t in tk))
    allt += tk
d = pd.DataFrame(allt); st = o.stats(allt, DAYS)
ms = [r[m[0][:7]] for m in MONTHS]
win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
cap_day = d.groupby("day").value.sum().reindex(DAYS, fill_value=0)
r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), trades_per_day=round(len(d) / len(DAYS), 1),
         avg_capital_per_day=round(cap_day.mean()), win_rate=st["win_pct"], profit_factor=st["pf"],
         avg_win=round(win.mean(), 1), avg_loss=round(loss.mean(), 1), win_loss=round(win.mean() / -loss.mean(), 2),
         positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"], max_dd_pct=round(st["max_dd"] / 250, 1))
pd.DataFrame([r]).to_csv(f"{o.OUT_DIR}/quality_{os.environ['ORB_Q_I']}.csv", index=False)
print("ALL DONE", flush=True)
