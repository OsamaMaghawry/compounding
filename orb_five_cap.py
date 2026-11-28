#!/usr/bin/env python3
"""5 stocks a day, $25,000, current version (trail 25% ADR): stop capped at 2% / 3% from the entry. Full statistics."""
import pandas as pd
exec(open("orb_five_ema.py").read().split("rows = [")[0])
CUR = dict(SIM_A, exit=("ADR targets 25%/50%, trail 25%", (0.25, 0.50, 0.25)))


def capped(pct):
    out = []
    for m in MONTHS:
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
        for c in CANDS[m]:
            c.pop("gap_thru", None)
        x = dict(tu.exit_rule(CUR), stop_cap_pct=pct)
        ts = [dict(t, news=None, t1_dist=0.25 * t["adr"]) for t in ox.trades(CANDS[m], x, ADR, datr_tab=DATR)]
        out += [t for t in ts if tu.keep(t, FILT_A, {})]
    return out


rows = [full("Current: trail 25% ADR (no cap)", trades(CUR, FILT_A)), full("Stop cap 3%", capped(3.0)), full("Stop cap 2%", capped(2.0))]
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/five_stocks_25k_stop_cap.csv", index=False)
print("ALL DONE")
