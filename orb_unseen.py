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
src = open("orb_five_ema.py").read().split("rows = [")[0]
src = src.replace('CANDS = {m: pickle.load(open(f"/tmp/claude-0/orb_days_p10_{m[0]}_{m[1]}.pkl", "rb")) for m in MONTHS}',
                  'CANDS = {m: pickle.load(open(f"/tmp/claude-0/orb_days_v3_{m[0]}_{m[1]}.pkl", "rb")) for m in MONTHS}')
exec(src.replace("MONTHS = [", "MONTHS = [(S, E)]\n_OLD = [", 1).replace("DAYS = [", "DAYS = [d for d in o.trading_days() if S <= d <= E]\n_OLD_DAYS = [", 1))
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
