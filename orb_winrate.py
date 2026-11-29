#!/usr/bin/env python3
"""Higher version tweaks for a higher win rate (ORB_W_I=0..5). Entry/stocks unchanged; 11 months, 5 x $5,000, 15:45."""
import os, pickle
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
B = {"be": 0.5, "targets": [(2, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:45")}
V = [("0. Higher version (BE at +0.5x, all out at 2x)", B),
     ("1. At +0.5x stop to entry +0.1x (small locked profit)", dict(B, be_lock=0.1)),
     ("2. Half out at 1x, half at 2x", dict(B, targets=[(1, .5, "R"), (2, .5, "R")])),
     ("3. BE at +0.5x, then at +1x stop to +0.5x, target 2x", dict(B, steps=[(1.0, 0.5)])),
     ("4. All out at 1.5x", dict(B, targets=[(1.5, 1.0, "R")])),
     ("5. Lock +0.1x at +0.5x, half out at 1x, half at 2x", dict(B, be_lock=0.1, targets=[(1, .5, "R"), (2, .5, "R")]))]
name, x = V[int(os.environ["ORB_W_I"])]
allt, r = [], {"version": name}
for m in MONTHS:
    cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{m[0]}_{m[1]}.pkl", "rb"))
    o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
    ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
    for c in cands:
        c.pop("gap_thru", None)
    ts = [t for t in (dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(cands, x, ADR, datr_tab=DATR)) if tu.keep(t, FILT, {})]
    tk = o.portfolio(ts, 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
    r[m[0][:7]] = round(sum(t["pnl"] for t in tk))
    allt += tk
d = pd.DataFrame(allt); st = o.stats(allt, DAYS)
ms = [r[m[0][:7]] for m in MONTHS]
win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), win_rate=st["win_pct"], profit_factor=st["pf"],
         avg_win=round(win.mean(), 1), avg_loss=round(loss.mean(), 1), win_loss=round(win.mean() / -loss.mean(), 2),
         positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"], max_dd_pct=round(st["max_dd"] / 250, 1))
pd.DataFrame([r]).to_csv(f"{o.OUT_DIR}/winrate_{os.environ['ORB_W_I']}.csv", index=False)
print("ALL DONE", flush=True)
