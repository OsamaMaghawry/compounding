#!/usr/bin/env python3
"""Pullback entries only, tighter stops, EMA-close exit, targets >= 2x the risk. Full account: 5 stocks a day,
$25,000 ($5,000 each), 11 months, exit by 15:45, TTP commission, saved data.
Run one part per process: ORB_PB_ENTRY=pb1|pullhold ORB_PB_STOP=0.5|0.67"""
import itertools, os, pickle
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
CANDS = {m: pickle.load(open(f"/tmp/claude-0/orb_days_v3_{m[0]}_{m[1]}.pkl", "rb")) for m in MONTHS}
DAYS = [d for d in o.trading_days() if MONTHS[0][0] <= d <= MONTHS[-1][1]]
ENTRY = os.environ["ORB_PB_ENTRY"]
STOP = float(os.environ["ORB_PB_STOP"])
ENTRY_NAME = {"pb1": "PB1: pullback candle, buy break of latest 5-min high",
              "pullhold": "Pullback that holds outer quarter, buy its high"}[ENTRY]
STOP_NAME = {0.5: "middle of the range", 0.67: "1/3 into the range"}[STOP]
EMAS = [("no EMA exit", []), ("close vs 9 EMA 1-min, from entry", [{"type": "ema9", "start": "entry"}]),
        ("close vs 9 EMA 1-min, after +0.5 range", [{"type": "ema9", "start": "R0.5"}]),
        ("close vs 9 EMA 5-min, from entry", [{"type": "ema9_5", "start": "entry"}]),
        ("close vs 9 EMA 5-min, after +0.5 range", [{"type": "ema9_5", "start": "R0.5"}])]
rows = []
for (ename, trail), be, tgt in itertools.product(EMAS, (None, 0.5), (2.0, 2.5, 3.0)):
    x = {"be": be, "targets": [(tgt, 1.0, "RISK")], "trail": trail, "exit_at_m": o.hm("15:45"), "force_stop_frac": STOP}
    allt, r = [], {"entry": ENTRY_NAME, "stop": STOP_NAME, "ema_exit": ename, "breakeven": "at +0.5 range" if be else "none",
                   "target": f"all out at {tgt:g}x the risk"}
    for m in MONTHS:
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = ENTRY
        for c in CANDS[m]:
            c.pop("gap_thru", None)
        ts = [dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(CANDS[m], x, ADR, datr_tab=DATR)]
        tk = o.portfolio([t for t in ts if tu.keep(t, FILT, {})], 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
        r[m[0][:7]] = round(sum(t["pnl"] for t in tk))
        allt += tk
    d = pd.DataFrame(allt)
    st = o.stats(allt, DAYS)
    ms = [r[m[0][:7]] for m in MONTHS]
    win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
    r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), win_rate=st["win_pct"], profit_factor=st["pf"],
             avg_win=round(win.mean(), 1), avg_loss=round(loss.mean(), 1), win_loss=round(win.mean() / -loss.mean(), 2),
             avg_risk_pct=round((d.risk / d.entry * 100).mean(), 2), positive_months=sum(v > 0 for v in ms),
             worst_month=min(ms), worst_day=st["worst_day"], max_dd_pct=round(st["max_dd"] / 250, 1))
    r["return_per_dd"] = round(r["pct"] / max(0.1, -r["max_dd_pct"]), 2)
    rows.append(r)
    pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/pb_grid_{ENTRY}_{STOP}.csv", index=False)
    print(r, flush=True)
print("ALL DONE")
