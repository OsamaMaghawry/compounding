#!/usr/bin/env python3
"""TQQQ only, every day, the whole $25,000 on one trade a day. 15-min opening range (9:30-9:45), entries until 11:30:
 A) stop order at the range edge (first break), stop at the other side of the range
 B) a 1-min candle that opens inside the range and closes outside it with more volume than the 1-min candle before it,
    stop at the middle of the range
Breakeven at +0.5x range, all out at 1x or 2x range, out 15:45. Loss exits until breakeven: half range / half range or
VWAP (closer to the entry) / upper quarter of the range, as a stop (crossing) or on a 1-min close. TTP commission, 11 months."""
import sys
import pandas as pd
sys.argv = ["x"]
exec(open("orb_15_confirm_1m.py").read().split("entries = entries_1m")[0])
import orb_backtest as o
import orb_variants as v
import orb_exits as ox

o.TEST_START, o.TEST_END, o.MIN_PRICE, o.MIN_RVOL = MONTHS[0][0], MONTHS[-1][1], 0.0, 0.0
CANDS = v.candidate_days("TQQQ")
RULES = [("none (base stop only)", {}),
         ("half range: crossing", {"loss_rule": {"mode": "cross", "levels": ["mid"]}}),
         ("half range: 1-min close", {"loss_rule": {"mode": "close", "levels": ["mid"]}}),
         ("half range or VWAP (closer): crossing", {"loss_rule": {"mode": "cross", "levels": ["mid", "vwap"]}}),
         ("half range or VWAP (closer): 1-min close", {"loss_rule": {"mode": "close", "levels": ["mid", "vwap"]}}),
         ("upper quarter of range: crossing", {"loss_rule": {"mode": "cross", "levels": ["q"]}}),
         ("upper quarter of range: 1-min close", {"loss_rule": {"mode": "close", "levels": ["q"]}})]


def trades_A(X):
    ox.ENTRY = {"name": "stop", "or": 15, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
    for c in CANDS:
        c.pop("gap_thru", None)
    return [dict(t, news=None) for t in ox.trades(CANDS, X, ADR) if t["entry_m"] <= LAST]


def trades_B(X):
    ts = []
    for cand in CANDS:
        adr = ADR.get((cand["ticker"], cand["day"]))
        bars = cand["bars"]; ser = ox.series(bars)
        for side, (em, entry, orh, orl, nxt) in entries_1m(cand, 1.0).items():
            if nxt >= len(bars):
                continue
            s = 1 if side == "long" else -1
            R = orh - orl; stop = (orh + orl) / 2; risk = (entry - stop) * s
            if risk <= 0:
                continue
            pnl, exit_m, fills = ox.manage(s, entry, R, adr, bars, nxt, ser,
                                           dict(X, stop=stop, risk_abs=risk, edge=orh if s == 1 else orl))
            ts.append({"ticker": "TQQQ", "day": cand["day"], "side": side, "entry_m": int(em), "entry": entry, "risk": risk,
                       "pnl_ps": pnl, "r": pnl / risk, "exit_m": int(exit_m), "rvol": cand["rvol_n"][15], "gap": cand["gap"],
                       "fills": fills, "R": R, "adr": adr, "news": None})
    return ts


rows, keep = [], []
for ename, fn in (("A: stop order at the edge", trades_A), ("B: 1-min close + volume", trades_B)):
    for tgt in (1.0, 2.0):
        for rname, extra in RULES:
            X = dict({"be": 0.5, "targets": [(tgt, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:45")}, **extra)
            taken = o.portfolio(fn(X), 1, False, news_required=False, commission_pct="TTP", max_per_day=1)
            d = pd.DataFrame(taken); st = o.stats(taken, DAYS)
            r = {"entry": ename, "target": f"{tgt:g}x range", "loss exit": rname}
            for mth in MONTHS:
                r[mth[0][:7]] = round(d[(d.day >= mth[0]) & (d.day <= mth[1])].pnl.sum())
            ms = [r[m[0][:7]] for m in MONTHS]
            r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), win_rate=st["win_pct"],
                     profit_factor=st["pf"], avg_win=round(d[d.pnl > 0].pnl.mean(), 1), avg_loss=round(d[d.pnl < 0].pnl.mean(), 1),
                     positive_months=sum(x_ > 0 for x_ in ms), worst_month=min(ms), worst_day=st["worst_day"],
                     max_dd_pct=round(st["max_dd"] / 250, 1))
            rows.append(r)
            keep += [dict(t, entry_rule=ename, target=tgt, loss_exit=rname) for t in taken]
df = pd.DataFrame(rows)
df.to_csv(f"{o.OUT_DIR}/tqqq15_every_day_11months.csv", index=False)
pd.DataFrame(keep)[["entry_rule", "target", "loss_exit", "day", "side", "entry_m", "entry", "shares", "value", "exit_m",
                    "r", "pnl"]].to_csv(f"{o.OUT_DIR}/tqqq15_every_day_trades.csv", index=False)
pd.set_option("display.width", 250)
print(df[["entry", "target", "loss exit", "total", "pct", "trades", "win_rate", "profit_factor", "avg_win", "avg_loss",
          "positive_months", "worst_month", "max_dd_pct"]].to_string())
