#!/usr/bin/env python3
"""What happens right after the fill: winners (reach +1x the range before the stop) vs losers (stop first),
for every trade the 5-stock version took over 11 months. Writes results/orb/fill_study_trades.csv"""
import pickle
import numpy as np
import pandas as pd
import orb_backtest as o
import orb_exits as ox
import orb_frozen as fz
import orb_tune as tu
from orb_risk import spy_state

MONTHS = [("2025-11-17", "2025-12-16"), ("2025-12-17", "2026-01-16"), ("2026-01-17", "2026-02-16"),
          ("2026-02-17", "2026-03-16"), ("2026-03-17", "2026-04-16"), ("2026-04-17", "2026-05-16"),
          ("2026-05-17", "2026-06-16"), ("2026-06-17", "2026-07-16"), ("2026-07-17", "2026-08-16"),
          ("2026-08-17", "2026-09-16"), ("2026-09-17", "2026-10-16")]
o.CAPITAL = 25_000
ADR, DATR = ox.adr_table(), ox.atr_table()
FILT = fz.VERSIONS["A: long+short"][1]
X = {"be": 1.0, "targets": [(1, 1.0, "R")], "trail": [], "exit_at_m": o.hm("12:00")}
o.TEST_START, o.TEST_END = MONTHS[0][0], MONTHS[-1][1]
SPY = spy_state()
rows = []
for s_, e_ in MONTHS:
    cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{s_}_{e_}.pkl", "rb"))
    by = {(c["ticker"], c["day"]): c for c in cands}
    o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
    ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
    for c in cands:
        c.pop("gap_thru", None)
    ts = [dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(cands, X, ADR, datr_tab=DATR)]
    taken = o.portfolio([t for t in ts if tu.keep(t, FILT, {})], 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
    for t in taken:
        a = by[(t["ticker"], t["day"])]["bars"]
        m, op, h, l, c, v = a.T
        s = 1 if t["side"] == "long" else -1
        R = t["R"]; entry = t["entry"]
        orh, orl = a[m < 5][:, 2].max(), a[m < 5][:, 3].min()
        level, far = (orh, orl) if s == 1 else (orl, orh)
        tp = (h + l + c) / 3; vwap = np.cumsum(tp * v) / np.maximum(np.cumsum(v), 1)
        j = int(np.where(m == t["entry_m"])[0][0])          # fill bar
        # outcome from the bar after the fill until 12:00
        res, t_res, mae_r, mfe_r = "neither", None, 0.0, 0.0
        for k in range(j + 1, len(a)):
            if m[k] >= o.hm("12:00"):
                break
            adv = (entry - l[k]) / R if s == 1 else (h[k] - entry) / R
            fav = (h[k] - entry) / R if s == 1 else (entry - l[k]) / R
            if (l[k] <= far) if s == 1 else (h[k] >= far):
                res, t_res = "loser", m[k] - m[j]; break
            mae_r = max(mae_r, adv)
            if fav >= 1.0:
                res, t_res = "winner", m[k] - m[j]; break
            mfe_r = max(mfe_r, fav)
        def path(n):    # worst dip and best move in the first n minutes after the fill (in x of the range)
            seg = a[j + 1:j + 1 + n]
            if not len(seg):
                return np.nan, np.nan, np.nan
            dip = ((entry - seg[:, 3].min()) if s == 1 else (seg[:, 2].max() - entry)) / R
            run = ((seg[:, 2].max() - entry) if s == 1 else (entry - seg[:, 3].min())) / R
            back_in = bool(((seg[:, 4] < level) if s == 1 else (seg[:, 4] > level)).any())   # a 1-min CLOSE back inside the range
            return dip, run, back_in
        d1, r1, b1 = path(1); d3, r3, b3 = path(3); d5, r5, b5 = path(5)
        fb = a[j]                                             # the fill bar
        bar_close_pos = ((fb[4] - fb[3]) / (fb[2] - fb[3]) if fb[2] > fb[3] else 0.5)
        bar_close_pos = bar_close_pos if s == 1 else 1 - bar_close_pos
        sp = SPY.get(t["day"]); spy_ok = None
        if sp is not None:
            i = np.searchsorted(sp["m"], t["entry_m"]) - 1
            spy_ok = bool((sp["c"][i] - sp["vwap"][i]) * s > 0) if i >= 0 else None
        rows.append(dict(month=s_[:7], day=t["day"], ticker=t["ticker"], side=t["side"], entry_min=int(t["entry_m"]), result=res,
                         minutes_to_result=t_res, dip_1m=d1, dip_3m=d3, dip_5m=d5, run_1m=r1, run_3m=r3, run_5m=r5,
                         back_in_range_3m=b3, back_in_range_5m=b5, max_dip_before_result=mae_r,
                         fill_bar_close_pos=bar_close_pos, fill_bar_vol_vs_range=fb[5] / max(1, a[m < 5][:, 5].mean()),
                         fill_vs_vwap_r=(entry - vwap[j - 1]) * s / R if j else np.nan, open_gap_r=(op[j] - level) * s / R,
                         range_adr=R / t["adr"], rvol=t["rvol"], gap=t["gap"], spy_with=spy_ok, pnl=t["pnl"]))
    print("done", s_, flush=True)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/fill_study_trades.csv", index=False)
print("ALL DONE")
