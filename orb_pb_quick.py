#!/usr/bin/env python3
"""4 quick pullback versions (ORB_PB_I=0..3), full account 5 x $5,000, 11 months, exit by 15:45."""
import os
src = open("orb_pb_grid.py").read()
head = src.split("EMAS = [")[0].replace('ENTRY = os.environ["ORB_PB_ENTRY"]\nSTOP = float(os.environ["ORB_PB_STOP"])\n', "")
head = head.split("ENTRY_NAME = {")[0]
exec(head)
V = [("pb1", 0.5, "no EMA exit", [], 0.5, 2.0),
     ("pb1", 0.5, "close vs 9 EMA 1-min after +0.5 range", [{"type": "ema9", "start": "R0.5"}], 0.5, 2.5),
     ("pullhold", 0.5, "close vs 9 EMA 5-min after +0.5 range", [{"type": "ema9_5", "start": "R0.5"}], 0.5, 2.0),
     ("pb1", 0.67, "close vs 9 EMA 1-min from entry", [{"type": "ema9", "start": "entry"}], None, 3.0)]
ENTRY, STOP, ename, trail, be, tgt = V[int(os.environ["ORB_PB_I"])]
x = {"be": be, "targets": [(tgt, 1.0, "RISK")], "trail": trail, "exit_at_m": o.hm("15:45"), "force_stop_frac": STOP}
allt, r = [], {"version": f"{ENTRY} | stop {'middle' if STOP == 0.5 else '1/3 into'} of range | {ename} | "
                          f"BE {'+0.5 range' if be else 'none'} | all out {tgt:g}x risk"}
for m in MONTHS:
    o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
    ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = ENTRY
    for c in CANDS[m]:
        c.pop("gap_thru", None)
    ts = [dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(CANDS[m], x, ADR, datr_tab=DATR)]
    tk = o.portfolio([t for t in ts if tu.keep(t, FILT, {})], 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
    r[m[0][:7]] = round(sum(t["pnl"] for t in tk))
    allt += tk
d = pd.DataFrame(allt); st = o.stats(allt, DAYS)
ms = [r[m[0][:7]] for m in MONTHS]
win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), win_rate=st["win_pct"], profit_factor=st["pf"],
         avg_win=round(win.mean(), 1), avg_loss=round(loss.mean(), 1), win_loss=round(win.mean() / -loss.mean(), 2),
         positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"], max_dd_pct=round(st["max_dd"] / 250, 1))
pd.DataFrame([r]).to_csv(f"{o.OUT_DIR}/pb_quick_{os.environ['ORB_PB_I']}.csv", index=False)
print("ALL DONE", r, flush=True)
