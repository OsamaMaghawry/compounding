#!/usr/bin/env python3
"""Loss exits until breakeven: middle of the range, middle or VWAP (whichever is closer to the entry), upper quarter of the
range; each as a stop (price crosses it) or on a 1-min close beyond it. On the higher version (5-min range, stop order,
stop other side, BE +0.5x, all out 2x, out 15:45) and on the 15-min range with 1-min confirmation (stop mid, BE +0.5x,
all out 1x). Up to 5 stocks x $5,000, TTP commission, 11 months."""
import sys
import pandas as pd
sys.argv = ["x"]
exec(open("orb_fast_exit.py").read().split("TESTS = [")[0])
import orb_backtest as o

_old15 = run15


def run15(extra, candle_stop=False):          # add the range edge for the loss rule
    import orb_exits as ox_
    orig = ox_.manage
    def mg(s, entry, R, adr, bars, j0, ser, x, datr=None):
        return orig(s, entry, R, adr, bars, j0, ser, dict(x, edge=x["fail_level"]), datr)
    ox_.manage = mg
    try:
        return _old15(extra, candle_stop)
    finally:
        ox_.manage = orig


RULES = [("current", {}),
         ("half range: crossing", {"loss_rule": {"mode": "cross", "levels": ["mid"]}}),
         ("half range: 1-min close", {"loss_rule": {"mode": "close", "levels": ["mid"]}}),
         ("half range or VWAP (closer): crossing", {"loss_rule": {"mode": "cross", "levels": ["mid", "vwap"]}}),
         ("half range or VWAP (closer): 1-min close", {"loss_rule": {"mode": "close", "levels": ["mid", "vwap"]}}),
         ("upper quarter of range: crossing", {"loss_rule": {"mode": "cross", "levels": ["q"]}}),
         ("upper quarter of range: 1-min close", {"loss_rule": {"mode": "close", "levels": ["q"]}})]
rows = []
for strat, fn in (("Higher version (5-min, stop order)", run5), ("15-min, 1-min confirm", run15)):
    for ex, extra in RULES:
        ts = fn(extra)
        r, allt = {"strategy": strat, "loss exit": ex}, []
        for mth in MONTHS:
            tk = o.portfolio([t for t in ts if mth[0] <= t["day"] <= mth[1]], 5, False, news_required=False,
                             commission_pct="TTP", max_per_day=5)
            r[mth[0][:7]] = round(sum(t["pnl"] for t in tk)); allt += tk
        d = pd.DataFrame(allt); st = o.stats(allt, DAYS); ms = [r[m[0][:7]] for m in MONTHS]
        r.update(total=st["total"], pct=round(st["total"] / 250, 1), win_rate=st["win_pct"], profit_factor=st["pf"],
                 avg_win=round(d[d.pnl > 0].pnl.mean(), 1), avg_loss=round(d[d.pnl < 0].pnl.mean(), 1),
                 min_in_losers=round((d[d.pnl < 0].exit_m - d[d.pnl < 0].entry_m).mean()),
                 positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"],
                 max_dd_pct=round(st["max_dd"] / 250, 1))
        rows.append(r)
        print(strat, "|", ex, r["total"], flush=True)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/loss_levels_11months.csv", index=False)
pd.set_option("display.width", 300)
print(pd.DataFrame(rows).set_index(["strategy", "loss exit"]).T.to_string())
