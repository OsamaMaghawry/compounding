#!/usr/bin/env python3
"""Confirmation / pullback layers before (or right after) the entry, 11 months, 5 stocks a day, $25,000.
Exit for all: all out at 2x the range, breakeven at 0.5x, closed 15:55. TTP commission, saved data."""
import pickle
import pandas as pd
import orb_backtest as o
import orb_exits as ox
import orb_frozen as fz
import orb_tune as tu
OUT = "entry_buffer_cents_11months.csv"

MONTHS = [("2025-11-17", "2025-12-16"), ("2025-12-17", "2026-01-16"), ("2026-01-17", "2026-02-16"),
          ("2026-02-17", "2026-03-16"), ("2026-03-17", "2026-04-16"), ("2026-04-17", "2026-05-16"),
          ("2026-05-17", "2026-06-16"), ("2026-06-17", "2026-07-16"), ("2026-07-17", "2026-08-16"),
          ("2026-08-17", "2026-09-16"), ("2026-09-17", "2026-10-16")]
o.CAPITAL = 25_000
ADR, DATR = ox.adr_table(), ox.atr_table()
FILT = fz.VERSIONS["A: long+short"][1]
X = {"be": 0.5, "targets": [(2, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:55")}
CANDS = {m: pickle.load(open(f"/tmp/claude-0/orb_days_v3_{m[0]}_{m[1]}.pkl", "rb")) for m in MONTHS}
DAYS = [d for d in o.trading_days() if MONTHS[0][0] <= d <= MONTHS[-1][1]]
VERSIONS = [("Base: buy stop exactly at the range high", "breakout", X, {}),
            ("+1 cent beyond the high/low", "breakout", X, {"buffer_cents": 1}),
            ("+3 cents", "breakout", X, {"buffer_cents": 3}),
            ("+5 cents", "breakout", X, {"buffer_cents": 5}),
            ("+10 cents", "breakout", X, {"buffer_cents": 10}),
            ("+0.1% of the price", "breakout", X, {"buffer_pct": 0.1})]
rows = []
for name, mode, x, buf in VERSIONS:
    r, allt = {"version": name}, []
    for s, e in MONTHS:
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order", **buf}; ox.ENTRY_MODE = mode
        for c in CANDS[(s, e)]:
            c.pop("gap_thru", None)
        ts = [dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(CANDS[(s, e)], x, ADR, datr_tab=DATR)]
        tk = o.portfolio([t for t in ts if tu.keep(t, FILT, {})], 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
        r[s[:7]] = round(sum(t["pnl"] for t in tk))
        allt += tk
    d = pd.DataFrame(allt)
    st = o.stats(allt, DAYS)
    ms = [r[s[:7]] for s, _ in MONTHS]
    r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), win_rate=st["win_pct"], profit_factor=st["pf"],
             avg_win=round(d[d.pnl > 0].pnl.mean(), 1), avg_loss=round(d[d.pnl < 0].pnl.mean(), 1),
             positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"],
             max_dd_pct=round(st["max_dd"] / 250, 1))
    rows.append(r)
    print(r, flush=True)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/" + OUT, index=False)
print("ALL DONE")
