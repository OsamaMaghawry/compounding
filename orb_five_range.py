#!/usr/bin/env python3
"""5 stocks a day, $25,000, current version (trail 25% ADR): opening range filter at 50% / 30% / 25% of ADR."""
import pandas as pd
exec(open("orb_five_ema.py").read().split("rows = [")[0])
CUR = dict(SIM_A, exit=("ADR targets 25%/50%, trail 25%", (0.25, 0.50, 0.25)))
ts = trades(CUR, dict(FILT_A, range_max_adr=None))
rows = [full("No range filter (current)", ts)]
for lim in (0.50, 0.30, 0.25):
    rows.append(full(f"Range <= {int(lim*100)}% of ADR", [t for t in ts if t["R"] <= lim * t["adr"]]))
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/five_stocks_25k_range_filter.csv", index=False)
print("ALL DONE")
