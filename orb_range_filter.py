#!/usr/bin/env python3
"""Current strategy + filter: opening range >= k x ADR (known at 09:35). Stop order at the edge, stop other side,
ADR exit (25%/50% ADR, trail 25%, BE 1x, out 12:00), up to 5 stocks x $5,000, 11 months, TTP commission."""
import pickle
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
X = {"be": 1.0, "targets": [(.25, .5, "ADR"), (.5, .25, "ADR")], "trail": [{"type": "ADR", "k": .25, "start": "t2"}],
     "exit_at_m": o.hm("12:00")}
ALL = {}
for m in MONTHS:
    cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{m[0]}_{m[1]}.pkl", "rb"))
    o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
    ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
    for c in cands:
        c.pop("gap_thru", None)
    ALL[m] = [t for t in (dict(t, news=None, t1_dist=.25 * t["adr"]) for t in ox.trades(cands, X, ADR, datr_tab=DATR))
              if tu.keep(t, FILT, {})]
rows = []
for k in (None, 0.75, 0.9, 1.0):
    r, allt = {"version": "No range filter (current)" if k is None else f"Range >= {int(k*100)}% of ADR"}, []
    for m in MONTHS:
        ts = ALL[m] if k is None else [t for t in ALL[m] if t["R"] >= k * t["adr"]]
        tk = o.portfolio(ts, 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
        r[m[0][:7]] = round(sum(t["pnl"] for t in tk))
        allt += tk
    d = pd.DataFrame(allt); st = o.stats(allt, DAYS)
    ms = [r[m[0][:7]] for m in MONTHS]
    win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
    cap = d.groupby("day").value.sum().reindex(DAYS, fill_value=0)
    r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), trades_per_day=round(len(d) / len(DAYS), 1),
             avg_capital_per_day=round(cap.mean()), return_on_capital_used=round(st["total"] / cap.mean() * 100, 1),
             win_rate=st["win_pct"], profit_factor=st["pf"], avg_win=round(win.mean(), 1), avg_loss=round(loss.mean(), 1),
             positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"],
             max_dd_pct=round(st["max_dd"] / 250, 1))
    rows.append(r)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/range_filter_adr_11months.csv", index=False)
print(pd.DataFrame(rows).T.to_string())
