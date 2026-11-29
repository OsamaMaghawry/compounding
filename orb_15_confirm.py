#!/usr/bin/env python3
"""15-min opening range (9:30-9:45), 5-min candle confirmation:
- a 5-min candle (9:45-9:50, 9:50-9:55, ...) that opens inside the range and CLOSES outside it, with more volume than
  the 5-min candle before it; buy (short) at that candle's close, until 11:30; first such candle per side, no re-entry
- stop: middle of the range; breakeven once price moves +0.5x the range from the entry; all out at +2x range; out 15:45
- 'not exploded': (a) range <= 50% of ADR, (b) same + entry price within 1x ADR of yesterday's close
Stocks: price at 9:45 >= $20, RVOL first 15 min >= 2, ADV >= 500k. Up to 5 stocks x $5,000 ($25k), TTP commission, 11 months."""
import pickle
import numpy as np
import pandas as pd
import orb_backtest as o
import orb_exits as ox

MONTHS = [("2025-11-17", "2025-12-16"), ("2025-12-17", "2026-01-16"), ("2026-01-17", "2026-02-16"),
          ("2026-02-17", "2026-03-16"), ("2026-03-17", "2026-04-16"), ("2026-04-17", "2026-05-16"),
          ("2026-05-17", "2026-06-16"), ("2026-06-17", "2026-07-16"), ("2026-07-17", "2026-08-16"),
          ("2026-08-17", "2026-09-16"), ("2026-09-17", "2026-10-16")]
o.CAPITAL = 25_000
ADR = ox.adr_table()
DAYS = [d for d in o.trading_days() if MONTHS[0][0] <= d <= MONTHS[-1][1]]
LAST = o.hm("11:30")
SLIP = ox.SLIP


def entries(cand, vol_mult):
    a = cand["bars"]
    m = a[:, 0]
    rng = a[m < 15]
    if len(rng) < 10 or rng[0, 0] > 2:
        return {}
    orh, orl = rng[:, 2].max(), rng[:, 3].min()
    blocks = []                                   # 5-min candles from 9:30: (start_m, open, high, low, close, vol, last_idx)
    for b in range(0, int(m.max()) // 5 + 1):
        idx = np.where((m >= 5 * b) & (m < 5 * b + 5))[0]
        if len(idx):
            blocks.append((5 * b, a[idx[0], 1], a[idx, 2].max(), a[idx, 3].min(), a[idx[-1], 4], a[idx, 5].sum(), idx[-1]))
    out = {}
    for side, s, lvl in (("long", 1, orh), ("short", -1, orl)):
        for k in range(1, len(blocks)):
            st, op, h, l, c, vol, last = blocks[k]
            if st < 15:
                continue
            if st + 5 > LAST:
                break
            if (op - lvl) * s <= 0 and (c - lvl) * s > 0 and blocks[k - 1][0] == st - 5 and vol > vol_mult * blocks[k - 1][5]:
                out[side] = (st + 5, c * (1 + s * SLIP), orh, orl, last + 1)
                break
    return out


def run(vol_mult, target):
    X = {"be": 0.5, "targets": [(target, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:45")}
    ts = []
    for mth in MONTHS:
        for cand in pickle.load(open(f"/tmp/claude-0/orb_days_v3_{mth[0]}_{mth[1]}.pkl", "rb")):
            adr = ADR.get((cand["ticker"], cand["day"]))
            if not adr or cand["rvol_n"][15] < 2.0 or cand["price_n"][15] < 20.0:
                continue
            bars = cand["bars"]
            ser = ox.series(bars)
            prev_close = bars[0, 1] / (1 + cand["gap"] / 100)
            for side, (em, entry, orh, orl, nxt) in entries(cand, vol_mult).items():
                if nxt >= len(bars):
                    continue
                s = 1 if side == "long" else -1
                R = orh - orl
                stop = (orh + orl) / 2
                risk = (entry - stop) * s
                pnl, exit_m, fills = ox.manage(s, entry, R, adr, bars, nxt, ser, dict(X, stop=stop, risk_abs=risk))
                ts.append({"ticker": cand["ticker"], "day": cand["day"], "side": side, "entry_m": int(em), "entry": entry,
                           "risk": risk, "pnl_ps": pnl, "r": pnl / risk, "exit_m": int(exit_m), "rvol": cand["rvol_n"][15],
                           "gap": cand["gap"], "fills": fills, "R": R, "adr": adr, "news": None,
                           "range_adr": R / adr, "move_adr": abs(entry - prev_close) / adr, "be_hit": ox.LAST_INFO["be"]})
    return ts


VERSIONS = {"no 'exploded' filter": lambda t: True,
            "not exploded (a): range <= 50% ADR": lambda t: t["range_adr"] <= 0.5,
            "not exploded (b): (a) + entry within 1 ADR of yesterday's close": lambda t: t["range_adr"] <= 0.5 and t["move_adr"] <= 1.0}
rows, keep_trades = [], []
for vol_mult, vname in ((1.0, "volume > previous 5-min"), (1.5, "volume >= 1.5x previous 5-min")):
    ts_all = run(vol_mult, 2.0)
    for fname, f in VERSIONS.items():
        ts = [t for t in ts_all if f(t)]
        r, allt = {"volume rule": vname, "not exploded": fname}, []
        for mth in MONTHS:
            tk = o.portfolio([t for t in ts if mth[0] <= t["day"] <= mth[1]], 5, False, news_required=False,
                             commission_pct="TTP", max_per_day=5)
            r[mth[0][:7]] = round(sum(t["pnl"] for t in tk))
            allt += tk
        d = pd.DataFrame(allt); st = o.stats(allt, DAYS)
        ms = [r[m[0][:7]] for m in MONTHS]
        win, loss = d[d.pnl > 0].pnl, d[d.pnl < 0].pnl
        r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), win_rate=st["win_pct"],
                 profit_factor=st["pf"], avg_win=round(win.mean(), 1), avg_loss=round(loss.mean(), 1),
                 hit_target=round((d.r >= 1.9).mean() * 100), full_stop=round((d.r <= -0.9).mean() * 100),
                 breakeven=round((d.r.abs() < 0.05).mean() * 100),
                 positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"],
                 max_dd_pct=round(st["max_dd"] / 250, 1))
        rows.append(r)
        keep_trades += [dict(t, volume_rule=vname, version=fname) for t in allt]
        print(vname, "|", fname, r["total"], flush=True)
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/orb15_confirm_11months.csv", index=False)
cols = ["volume_rule", "version", "day", "ticker", "side", "entry_m", "entry", "risk", "R", "range_adr", "move_adr",
        "shares", "value", "exit_m", "r", "pnl"]
pd.DataFrame(keep_trades)[cols].to_csv(f"{o.OUT_DIR}/orb15_confirm_trades.csv", index=False)
print(pd.DataFrame(rows).T.to_string())
