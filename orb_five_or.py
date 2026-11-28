#!/usr/bin/env python3
"""5 stocks a day, $25,000, best version (trail 25% ADR, no range filter, no stop cap): opening range of
5 / 10 / 15 / 30 minutes. Each range uses relative volume and price measured over its own length."""
import pickle
from pathlib import Path
import pandas as pd
import orb_backtest as o
import orb_variants as v
exec(open("orb_five_ema.py").read().split("rows = [")[0].replace(
    'CANDS = {m: pickle.load(open(f"/tmp/claude-0/orb_days_p10_{m[0]}_{m[1]}.pkl", "rb")) for m in MONTHS}', ''))


def cands_v3(m):
    f = Path(f"/tmp/claude-0/orb_days_v3_{m[0]}_{m[1]}.pkl")
    if not f.exists():
        o.TEST_START, o.TEST_END, o.MIN_PRICE, o.MIN_RVOL = m[0], m[1], 10.0, 2.0
        v.CACHE = f
        v.load_candidates()
        print(f"stock list built: {m}", flush=True)
    return pickle.load(open(f, "rb"))


CANDS = {m: cands_v3(m) for m in MONTHS}
CUR = dict(SIM_A, exit=("ADR targets 25%/50%, trail 25%", (0.25, 0.50, 0.25)))


def or_trades(n):
    out = []
    for m in MONTHS:
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": n, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
        for c in CANDS[m]:
            c.pop("gap_thru", None)
        ts = [dict(t, news=None, t1_dist=0.25 * t["adr"]) for t in ox.trades(CANDS[m], tu.exit_rule(CUR), ADR, datr_tab=DATR)]
        out += [t for t in ts if tu.keep(t, FILT_A, {})]
    return out


rows = [full(f"{n}-min opening range", or_trades(n)) for n in (5, 10, 15, 30)]
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/five_stocks_25k_range_length.csv", index=False)
print("ALL DONE")
