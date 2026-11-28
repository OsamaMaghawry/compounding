#!/usr/bin/env python3
"""4 frozen exit versions, 5 stocks a day, $25,000, on ONE unseen month: python orb_unseen.py 2026-05-17 2026-06-16"""
import pickle, sys
from pathlib import Path
import pandas as pd
import orb_backtest as o
import orb_variants as v
S, E = sys.argv[1], sys.argv[2]
f = Path(f"/tmp/claude-0/orb_days_v3_{S}_{E}.pkl")
if not f.exists():
    o.TEST_START, o.TEST_END, o.MIN_PRICE, o.MIN_RVOL = S, E, 10.0, 2.0
    v.CACHE = f
    v.load_candidates()
import orb_exits as ox
import orb_tune as tu
import orb_frozen as fz
MONTHS = [(S, E)]
DAYS = [d for d in o.trading_days() if S <= d <= E]
o.CAPITAL = 25_000
ADR, DATR = ox.adr_table(), ox.atr_table()
FILT_A = fz.VERSIONS["A: long+short"][1]
CANDS = {(S, E): pickle.load(open(f, "rb"))}


def full(name, ts):
    taken = o.portfolio(ts, 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
    d = pd.DataFrame(taken)
    st = o.stats(taken, DAYS)
    win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
    r = {"version": name, "trades": len(d), "win_rate": st["win_pct"], "profit_factor": st["pf"],
         "avg_win": round(win.mean(), 1), "avg_loss": round(loss.mean(), 1), "win_loss_ratio": round(win.mean() / -loss.mean(), 2),
         "total": st["total"], "pct": round(st["total"] / o.CAPITAL * 100, 1), "best_trade": round(d.pnl.max()),
         "worst_trade": round(d.pnl.min()), "worst_day": st["worst_day"], "max_dd": st["max_dd"],
         "max_dd_pct": round(st["max_dd"] / o.CAPITAL * 100, 1), "days_up": st["days_up"], "days_down": st["days_down"]}
    print(r, flush=True)
    return r


VERSIONS = [
    ("Current: ADR 25%/50%, trail 25% ADR, BE 1x, out 12:00",
     {"be": 1.0, "targets": [(.25, .5, "ADR"), (.5, .25, "ADR")], "trail": [{"type": "ADR", "k": .25, "start": "t2"}], "exit_at_m": o.hm("12:00")}, .25, "ADR"),
    ("All out at 2x the range, BE 1x, out 15:55", {"be": 1.0, "targets": [(2, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:55")}, 2, "R"),
    ("1x / 2x the range, trail 25% ADR, BE 1x, out 15:55",
     {"be": 1.0, "targets": [(1, .5, "R"), (2, .25, "R")], "trail": [{"type": "ADR", "k": .25, "start": "t2"}], "exit_at_m": o.hm("15:55")}, 1, "R"),
    ("All out at 1x the range, BE 1x, out 12:00", {"be": 1.0, "targets": [(1, 1.0, "R")], "trail": [], "exit_at_m": o.hm("12:00")}, 1, "R"),
]
rows = []
for name, x, t1, unit in VERSIONS:
    o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
    ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
    for c in CANDS[(S, E)]:
        c.pop("gap_thru", None)
    ts = [dict(t, news=None, t1_dist=t1 * (t["adr"] if unit == "ADR" else t["R"])) for t in ox.trades(CANDS[(S, E)], x, ADR, datr_tab=DATR)]
    rows.append(full(name, [t for t in ts if tu.keep(t, FILT_A, {})]))
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/unseen_{S}_{E}.csv", index=False)
print("ALL DONE")
