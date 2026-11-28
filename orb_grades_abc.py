#!/usr/bin/env python3
"""A/B trade grades. At 09:35 the stocks in play are ranked by relative volume (first 5 minutes): the top 5 are the
A-list. A trade = A-list stock that confirms (+10 cents beyond its range) -> full size. B trade = stock ranked 6-10 that
confirms while one of the 5 daily slots is still free -> reduced size. Below #10: not traded. At most 5 trades a day.
Exit: all out at 2x the range, breakeven at 0.5x, 15:55. 11 months, $25,000, TTP commission, saved data."""
import pickle
import numpy as np
import pandas as pd
import orb_backtest as o
import orb_exits as ox
import orb_frozen as fz
import orb_tune as tu

MONTHS = [("2025-11-17", "2025-12-16"), ("2025-12-17", "2026-01-16"), ("2026-01-17", "2026-02-16"),
          ("2026-02-17", "2026-03-16"), ("2026-03-17", "2026-04-16"), ("2026-04-17", "2026-05-16"),
          ("2026-05-17", "2026-06-16"), ("2026-06-17", "2026-07-16"), ("2026-07-17", "2026-08-16"),
          ("2026-08-17", "2026-09-16"), ("2026-09-17", "2026-10-16")]
CAP, SLOT = 25_000, 5_000
ADR, DATR = ox.adr_table(), ox.atr_table()
FILT = fz.VERSIONS["A: long+short"][1]
X = {"be": 0.5, "targets": [(2, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:55")}
fee = lambda n: max(0.75, 0.005 * n)


def run_month(s, e):
    cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{s}_{e}.pkl", "rb"))
    # ranking at 09:35: relative volume of the first 5 minutes, among stocks that pass price (>= $20) and RVOL (>= 2)
    rank = {}
    for day in sorted({c["day"] for c in cands}):
        lst = [c for c in cands if c["day"] == day and c["rvol_n"][5] >= 2 and c["price_n"][5] >= 20]
        for i, c in enumerate(sorted(lst, key=lambda c: -c["rvol_n"][5]), 1):
            rank[(c["ticker"], day)] = i
    out = {}
    for name, buf, mode in (("touch", {}, "breakout"), ("10c", {"buffer_cents": 10}, "breakout"),
                            ("hold3", {}, "hold3"), ("strong", {}, "strong"), ("pullhold", {}, "pullhold")):
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order", **buf}; ox.ENTRY_MODE = mode
        for c in cands:
            c.pop("gap_thru", None)
        ts = [dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(cands, X, ADR, datr_tab=DATR)]
        ts = [t for t in ts if tu.keep(t, FILT, {})]
        first = {}
        for t in ts:                                  # long+short: the first side that triggers per stock and day
            k = (t["ticker"], t["day"])
            if k not in first or t["entry_m"] < first[k]["entry_m"]:
                first[k] = t
        for t in first.values():
            t["rank"] = rank.get((t["ticker"], t["day"]), 999)
        out[name] = list(first.values())
    # when each A-list stock fails: touched its range edge and closed back inside without confirming, or no
    # confirmation by 10:00 (minute 30)
    fails = {}
    for c in cands:
        k = (c["ticker"], c["day"])
        if rank.get(k, 999) > 5:
            continue
        a = c["bars"]; m = a[:, 0]
        rng = a[m < 5]
        if not len(rng):
            continue
        orh, orl = rng[:, 2].max(), rng[:, 3].min()
        f = 30
        touched = False
        for j in np.where((m >= 5) & (m < 30))[0]:
            if a[j, 2] > orh or a[j, 3] < orl:
                touched = True
            if touched and orl <= a[j, 4] <= orh:
                f = int(m[j]); break
        fails[k] = f
    for name in ("10c", "hold3", "strong", "pullhold"):
        conf = {(t["ticker"], t["day"]): t["entry_m"] for t in out[name]}
        ev = {}
        for k, f in fails.items():
            cm = conf.get(k)
            ev[k] = (cm, None) if (cm is not None and cm <= f) else (None, f)
        out["alist_" + name] = ev
    return out


def portfolio(ts, a_size, b_size, a_only_top5=True, alist=None, c_size=0):
    taken = []
    by_day = {}
    for t in ts:
        by_day.setdefault(t["day"], []).append(t)
    for day, lst in by_day.items():
        n = 0
        events = {k: v for k, v in (alist or {}).items() if k[1] == day}
        for t in sorted(lst, key=lambda t: (t["entry_m"], t["rank"])):
            if n >= 5:
                break
            if t["rank"] <= 5:
                if alist is not None and events.get((t["ticker"], day), (None, None))[0] is None:
                    continue                          # this A-list stock failed before confirming: no A trade
                size, grade = a_size, "A"
            elif t["rank"] <= (20 if c_size else 10) and b_size:
                # slots still reserved for A-list stocks that have neither confirmed nor failed yet
                pending = sum(1 for (cm, fm) in events.values()
                              if (cm is not None and cm > t["entry_m"]) or (fm is not None and fm >= t["entry_m"]))
                if n + pending >= 5:
                    continue
                size, grade = (b_size, "B") if t["rank"] <= 10 else (c_size, "C")
            elif not a_only_top5:
                size, grade = a_size, "any"
            else:
                continue
            sh = size / t["entry"]
            if t["side"] == "short":
                sh = np.floor(sh)
            if sh <= 0:
                continue
            pnl = sh * t["pnl_ps"] - fee(sh) - sum(fee(sh * f) for f in t["fills"])
            taken.append(dict(day=day, grade=grade, value=sh * t["entry"], pnl=pnl))
            n += 1
    return pd.DataFrame(taken)


data = {m: run_month(*m) for m in MONTHS}
days = [d for d in o.trading_days() if MONTHS[0][0] <= d <= MONTHS[-1][1]]
CONF = {"10c": "+10 cents", "hold3": "3-min hold", "strong": "strong breakout bar", "pullhold": "pullback that holds"}
VERS = [("Current: any stock that touches its range, $5,000 each", "touch", 5000, 0, 0, False)]
for k, nm in CONF.items():
    VERS += [(f"{nm}: A only ($5,000)", k, 5000, 0, 0, True),
             (f"{nm}: A $5,000 + B $2,500", k, 5000, 2500, 0, True),
             (f"{nm}: A $5,000 + B $2,500 + C $1,250", k, 5000, 2500, 1250, True)]
rows = []
for name, kind, a_sz, b_sz, c_sz, top5 in VERS:
    r = {"version": name}
    parts = []
    for m in MONTHS:
        d = portfolio(data[m][kind], a_sz, b_sz, top5, data[m]["alist_" + kind] if top5 else None, c_sz)
        r[m[0][:7]] = round(d.pnl.sum()) if len(d) else 0
        parts.append(d)
    d = pd.concat(parts)
    dl = d.groupby("day").pnl.sum().reindex(days, fill_value=0); eq = dl.cumsum()
    ms = [r[m[0][:7]] for m in MONTHS]
    win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
    r.update(total=round(d.pnl.sum()), pct=round(d.pnl.sum() / CAP * 100, 1), trades=len(d),
             a_trades=int(d.grade.isin(["A", "any"]).sum()), b_trades=int((d.grade == "B").sum()), c_trades=int((d.grade == "C").sum()),
             avg_capital_per_day=round(d.groupby("day").value.sum().reindex(days, fill_value=0).mean()),
             win_rate=round((d.pnl > 0).mean() * 100, 1), profit_factor=round(win.sum() / -loss.sum(), 2),
             avg_win=round(win.mean(), 1), avg_loss=round(loss.mean(), 1), positive_months=sum(v > 0 for v in ms),
             worst_month=min(ms), worst_day=round(dl.min()), max_dd_pct=round((eq - eq.cummax().clip(lower=0)).min() / CAP * 100, 1))
    r["A_pnl"], r["B_pnl"], r["C_pnl"] = (round(d[d.grade == g].pnl.sum()) for g in ("A", "B", "C"))
    rows.append(r)
    print(r, flush=True)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/grades_abc_confirmations_11months.csv", index=False)
print("ALL DONE")
