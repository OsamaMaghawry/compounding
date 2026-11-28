#!/usr/bin/env python3
"""Top-5 RVOL stocks only ($5,000 each). Attempt 1 on the 5-min range: a candle (1-min or 5-min) CLOSES beyond the range
with higher volume than the candle before it -> enter at that close. Stop: middle of the range, or just past the breakout
candle (5 cents). Exit: ADR targets 25%/50%, trail 25% ADR, breakeven at 1x the range, out at 12:00.
Attempt 2 (optional): if attempt 1 is stopped out, expand to the 10-min range (9:30-9:40), wait 5 minutes after the
stop-out, same confirmation on the 10-min range, re-enter once (until 11:30). ORB_RE_I = 0..7. 11 months, TTP commission."""
import os, pickle
import numpy as np
import pandas as pd
import orb_backtest as o
import orb_exits as ox

MONTHS = [("2025-11-17", "2025-12-16"), ("2025-12-17", "2026-01-16"), ("2026-01-17", "2026-02-16"),
          ("2026-02-17", "2026-03-16"), ("2026-03-17", "2026-04-16"), ("2026-04-17", "2026-05-16"),
          ("2026-05-17", "2026-06-16"), ("2026-06-17", "2026-07-16"), ("2026-07-17", "2026-08-16"),
          ("2026-08-17", "2026-09-16"), ("2026-09-17", "2026-10-16")]
CAP, SIZE = 25_000, 5_000
SLIP = o.SLIPPAGE_PCT / 100
ADR, DATR = ox.adr_table(), ox.atr_table()
DAYS = [d for d in o.trading_days() if MONTHS[0][0] <= d <= MONTHS[-1][1]]
EXIT = {"be": 1.0, "targets": [(.25, .5, "ADR"), (.5, .25, "ADR")], "trail": [{"type": "ADR", "k": .25, "start": "t2"}],
        "exit_at_m": o.hm("12:00")}
LAST = o.hm("11:30")
fee = lambda n: max(0.75, 0.005 * n)
V = [(k, stp, re) for k in (1, 5) for stp in ("mid", "candle") for re in (False, True)]
BAR, STOP, REENTRY = V[int(os.environ["ORB_RE_I"])]
NAME = (f"{BAR}-min candle close beyond range + higher volume | stop "
        f"{'middle of range' if STOP == 'mid' else 'past breakout candle -5c'} | {'with' if REENTRY else 'no'} 10-min re-entry")


def candles(a, start_j, size):
    """Candles of `size` minutes from index start_j: list of (last index, high, low, close, volume, previous volume)."""
    out, prev_vol = [], None
    j = start_j
    while j < len(a):
        b = int(a[j, 0] // size)
        k = j
        while k + 1 < len(a) and int(a[k + 1, 0] // size) == b:
            k += 1
        seg = a[j:k + 1]
        vol = seg[:, 5].sum()
        out.append((k, seg[:, 2].max(), seg[:, 3].min(), seg[-1, 4], vol, prev_vol))
        prev_vol = vol
        j = k + 1
    return out


def attempt(a, hi, lo, from_m, adr, ser, d_atr):
    """First confirmed breakout of [lo, hi] after minute from_m; returns trade dict or None."""
    R = hi - lo
    if R <= 0:
        return None
    start = int(np.searchsorted(a[:, 0], from_m))
    if BAR == 5:                                    # start at a 5-min boundary
        while start < len(a) and a[start, 0] % 5:
            start += 1
    prev_vol = a[start - 1, 5] if (BAR == 1 and start > 0) else None
    for k, h, l, c, vol, pv in candles(a, start, BAR):
        if a[k, 0] > LAST:
            return None
        pv = pv if pv is not None else prev_vol
        for s in (1, -1):
            if (c - (hi if s == 1 else lo)) * s > 0 and pv is not None and vol > pv:
                entry = c * (1 + s * SLIP)
                stop = (lo + 0.5 * R if s == 1 else hi - 0.5 * R) if STOP == "mid" else (l - 0.05 if s == 1 else h + 0.05)
                risk = (entry - stop) * s
                if risk <= 0 or k + 1 >= len(a):
                    return None
                pnl, exit_m, fills = ox.manage(s, entry, R, adr, a, k + 1, ser, dict(EXIT, stop=stop, risk_abs=risk), d_atr)
                stopped = ox.LAST_INFO["targets_hit"] == 0 and exit_m < EXIT["exit_at_m"] and pnl < 0
                return dict(side=s, entry=entry, risk=risk, pnl_ps=pnl, fills=fills, exit_m=int(exit_m),
                            entry_m=int(a[k, 0]), stopped=stopped)
    return None


rows_t = []
for s_, e_ in MONTHS:
    cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{s_}_{e_}.pkl", "rb"))
    by_day = {}
    for c in cands:
        if c["rvol_n"][5] >= 2 and c["price_n"][5] >= 20:
            by_day.setdefault(c["day"], []).append(c)
    for day, lst in by_day.items():
        for c in sorted(lst, key=lambda c: -c["rvol_n"][5])[:5]:          # the A-list: top 5 by relative volume
            adr = ADR.get((c["ticker"], day))
            if not adr:
                continue
            a = c["bars"]; m = a[:, 0]
            ser = ox.series(a)
            d_atr = DATR.get((c["ticker"], day))
            r5 = a[m < 5]
            if len(r5) < 3:
                continue
            t1 = attempt(a, r5[:, 2].max(), r5[:, 3].min(), 5, adr, ser, d_atr)
            if not t1:
                continue
            trades = [dict(t1, attempt=1)]
            if REENTRY and t1["stopped"]:
                r10 = a[m < 10]
                t2 = attempt(a, r10[:, 2].max(), r10[:, 3].min(), max(10, t1["exit_m"] + 5), adr, ser, d_atr)
                if t2:
                    trades.append(dict(t2, attempt=2))
            for t in trades:
                sh = SIZE / t["entry"]
                if t["side"] == -1:
                    sh = np.floor(sh)
                pnl = sh * t["pnl_ps"] - fee(sh) - sum(fee(sh * f) for f in t["fills"])
                rows_t.append(dict(month=s_[:7], day=day, ticker=c["ticker"], attempt=t["attempt"], pnl=pnl,
                                   stopped=t["stopped"], entry_m=t["entry_m"]))
d = pd.DataFrame(rows_t)
dl = d.groupby("day").pnl.sum().reindex(DAYS, fill_value=0); eq = dl.cumsum()
r = {"version": NAME}
for mth in MONTHS:
    r[mth[0][:7]] = round(d[d.month == mth[0][:7]].pnl.sum())
win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
ms = [r[mth[0][:7]] for mth in MONTHS]
r.update(total=round(d.pnl.sum()), pct=round(d.pnl.sum() / CAP * 100, 1), trades=len(d),
         trades_per_day=round(len(d) / len(DAYS), 1), reentries=int((d.attempt == 2).sum()),
         reentry_pnl=round(d[d.attempt == 2].pnl.sum()), win_rate=round((d.pnl > 0).mean() * 100, 1),
         profit_factor=round(win.sum() / -loss.sum(), 2), avg_win=round(win.mean(), 1), avg_loss=round(loss.mean(), 1),
         win_loss=round(win.mean() / -loss.mean(), 2), stopped_pct=round(d.stopped.mean() * 100, 1),
         positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=round(dl.min()),
         max_dd_pct=round((eq - eq.cummax().clip(lower=0)).min() / CAP * 100, 1))
pd.DataFrame([r]).to_csv(f"{o.OUT_DIR}/reentry_{os.environ['ORB_RE_I']}.csv", index=False)
print("ALL DONE", flush=True)
