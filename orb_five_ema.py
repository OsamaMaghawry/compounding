#!/usr/bin/env python3
"""5 stocks a day, $25,000: runner trailed by an EMA instead of the ADR trail, with full statistics per version."""
import pandas as pd
src = open("orb_five.py").read().split("base = trades(SIM_A, FILT_A)")[0]
exec(src)


def ema_trades(trail_type):
    out = []
    for m in MONTHS:
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
        for c in CANDS[m]:
            c.pop("gap_thru", None)
        x = {"be": 1.0, "targets": [(0.25, .5, "ADR"), (0.50, .25, "ADR")], "trail": [{"type": trail_type, "start": "t2"}],
             "exit_at_m": o.hm("12:00")}
        ts = [dict(t, news=None, t1_dist=0.25 * t["adr"]) for t in ox.trades(CANDS[m], x, ADR, datr_tab=DATR)]
        out += [t for t in ts if tu.keep(t, FILT_A, {})]
    return out


def full(name, ts):
    taken = o.portfolio(ts, 5, False, news_required=False, commission_pct="TTP", max_per_day=5)
    d = pd.DataFrame(taken)
    st = o.stats(taken, DAYS)
    win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
    dl = d.groupby("day").pnl.sum().reindex(DAYS, fill_value=0)
    r = {"version": name, "trades": len(d), "win_rate": st["win_pct"], "profit_factor": st["pf"],
         "avg_win": round(win.mean(), 1), "avg_loss": round(loss.mean(), 1), "win_loss_ratio": round(win.mean() / -loss.mean(), 2),
         "total": st["total"], "pct": round(st["total"] / o.CAPITAL * 100, 1), "best_trade": round(d.pnl.max()),
         "worst_trade": round(d.pnl.min()), "worst_day": st["worst_day"], "max_dd": st["max_dd"],
         "max_dd_pct": round(st["max_dd"] / o.CAPITAL * 100, 1), "days_up": st["days_up"], "days_down": st["days_down"],
         "months_positive": 0}
    for i, (s, e) in enumerate(MONTHS, 1):
        r[f"m{i}"] = round(d[(d.day >= s) & (d.day <= e)].pnl.sum())
        r["months_positive"] += r[f"m{i}"] > 0
    print(r, flush=True)
    return r


rows = [full("Base: trail 10% ADR", trades(SIM_A, FILT_A)),
        full("Current: trail 25% ADR", trades(dict(SIM_A, exit=("ADR targets 25%/50%, trail 25%", (0.25, 0.50, 0.25))), FILT_A)),
        full("Runner trails 9 EMA (1-min close)", ema_trades("ema9")),
        full("Runner trails 20 EMA (1-min close)", ema_trades("ema20")),
        full("Runner trails 9 EMA (5-min close)", ema_trades("ema9_5"))]
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/five_stocks_25k_ema_trail.csv", index=False)
print("ALL DONE")
