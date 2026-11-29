#!/usr/bin/env python3
"""Which opening-range sizes make money? Original entry (5-min range, stop order at the edge), ADR exit
(25%/50% ADR, trail 25% ADR, BE 1x, out 12:00), 5 stocks a day x $5,000, 11 months. Stop: other side or middle of range."""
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
STOP = None if os.environ["ORB_STOP"] == "side" else 0.5
X = {"be": 1.0, "targets": [(.25, .5, "ADR"), (.5, .25, "ADR")], "trail": [{"type": "ADR", "k": .25, "start": "t2"}],
     "exit_at_m": o.hm("12:00"), "force_stop_frac": STOP}
rows = []
for s_, e_ in MONTHS:
    cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{s_}_{e_}.pkl", "rb"))
    o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
    ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
    for c in cands:
        c.pop("gap_thru", None)
    ts = [dict(t, news=None, t1_dist=.25 * t["adr"]) for t in ox.trades(cands, X, ADR, datr_tab=DATR)]
    tk = o.portfolio([t for t in ts if tu.keep(t, FILT, {})], 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
    rows += [dict(month=s_[:7], day=t["day"], ticker=t["ticker"], side=t["side"], pnl=t["pnl"], entry=t["entry"],
                  range_pct=t["R"] / t["entry"] * 100, range_adr=t["R"] / t["adr"], adr_pct=t["adr"] / t["entry"] * 100,
                  rvol=t["rvol"]) for t in tk]
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/range_size_trades_{os.environ['ORB_STOP']}.csv", index=False)
print("ALL DONE")
