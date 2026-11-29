#!/usr/bin/env python3
"""Cut losers early when the breakout fails. Tested on
 (1) 15-min range, 1-min close + volume confirmation, stop mid-range, BE +0.5x, all out at 1x range, out 15:45
 (2) the higher version: 5-min range, stop order at the edge, stop other side, BE +0.5x, all out at 2x, out 15:45
Exit variants: current stop only | out on a 1-min close back inside the range | out on a 5-min close back inside the range
| (1 only) stop 5 cents beyond the breakout candle. Up to 5 stocks x $5,000, TTP commission, 11 months."""
import sys, pickle
import pandas as pd
sys.argv = ["x"]
exec(open("orb_15_confirm_1m.py").read().split("entries = entries_1m")[0])
import orb_backtest as o
import orb_exits as ox
import orb_frozen as fz
import orb_tune as tu


def run15(extra, candle_stop=False):
    X = dict({"be": 0.5, "targets": [(1.0, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:45")}, **extra)
    ts = []
    for mth in MONTHS:
        for cand in pickle.load(open(f"/tmp/claude-0/orb_days_v3_{mth[0]}_{mth[1]}.pkl", "rb")):
            adr = ADR.get((cand["ticker"], cand["day"]))
            if not adr or cand["rvol_n"][15] < 2.0 or cand["price_n"][15] < 20.0:
                continue
            bars = cand["bars"]; ser = ox.series(bars)
            for side, (em, entry, orh, orl, nxt) in entries_1m(cand, 1.0).items():
                if nxt >= len(bars):
                    continue
                s = 1 if side == "long" else -1
                R = orh - orl
                stop = (orh + orl) / 2
                if candle_stop:
                    stop = (bars[nxt - 1, 3] - 0.05) if s == 1 else (bars[nxt - 1, 2] + 0.05)
                risk = (entry - stop) * s
                if risk <= 0:
                    continue
                xx = dict(X, stop=stop, risk_abs=risk, fail_level=orh if s == 1 else orl)
                pnl, exit_m, fills = ox.manage(s, entry, R, adr, bars, nxt, ser, xx)
                ts.append({"ticker": cand["ticker"], "day": cand["day"], "side": side, "entry_m": int(em), "entry": entry,
                           "risk": risk, "pnl_ps": pnl, "r": pnl / risk, "exit_m": int(exit_m), "rvol": cand["rvol_n"][15],
                           "gap": cand["gap"], "fills": fills, "R": R, "adr": adr, "news": None})
    return ts


ADR5, DATR = ox.adr_table(), ox.atr_table()
FILT = fz.VERSIONS["A: long+short"][1]


def run5(extra):
    X = dict({"be": 0.5, "targets": [(2, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:45")}, **extra)
    ts = []
    for mth in MONTHS:
        cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{mth[0]}_{mth[1]}.pkl", "rb"))
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
        for c in cands:
            c.pop("gap_thru", None)
        ts += [t for t in (dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(cands, X, ADR5, datr_tab=DATR))
               if tu.keep(t, FILT, {})]
    return ts


TESTS = [("15-min, 1-min confirm", "current: stop mid-range", lambda: run15({})),
         ("15-min, 1-min confirm", "out on a 1-min close back inside the range", lambda: run15({"fail_exit_min": 999})),
         ("15-min, 1-min confirm", "out on a 5-min close back inside the range", lambda: run15({"fail_exit_5m": True})),
         ("15-min, 1-min confirm", "stop 5c beyond the breakout candle", lambda: run15({}, candle_stop=True)),
         ("Higher version (5-min, stop order)", "current: stop other side", lambda: run5({})),
         ("Higher version (5-min, stop order)", "out on a 1-min close back inside the range", lambda: run5({"fail_exit_min": 999})),
         ("Higher version (5-min, stop order)", "out on a 5-min close back inside the range", lambda: run5({"fail_exit_5m": True}))]
rows = []
for strat, ex, fn in TESTS:
    ts = fn()
    r, allt = {"strategy": strat, "exit": ex}, []
    for mth in MONTHS:
        tk = o.portfolio([t for t in ts if mth[0] <= t["day"] <= mth[1]], 5, False, news_required=False,
                         commission_pct="TTP", max_per_day=5)
        r[mth[0][:7]] = round(sum(t["pnl"] for t in tk)); allt += tk
    d = pd.DataFrame(allt); st = o.stats(allt, DAYS); ms = [r[m[0][:7]] for m in MONTHS]
    r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), win_rate=st["win_pct"],
             profit_factor=st["pf"], avg_win=round(d[d.pnl > 0].pnl.mean(), 1), avg_loss=round(d[d.pnl < 0].pnl.mean(), 1),
             avg_minutes_in_losers=round((d[d.pnl < 0].exit_m - d[d.pnl < 0].entry_m).mean()),
             positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"],
             max_dd_pct=round(st["max_dd"] / 250, 1))
    rows.append(r)
    print(strat, "|", ex, r["total"], flush=True)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/fast_exit_11months.csv", index=False)
pd.set_option("display.width", 250)
print(pd.DataFrame(rows).set_index(["strategy", "exit"]).T.to_string())
