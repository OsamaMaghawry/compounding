#!/usr/bin/env python3
"""Same as orb_15_confirm.py, but the confirmation is a 1-min candle: opens inside the 15-min range, closes outside it,
with more volume than the 1-min candle before it; buy (short) at its close. Stop middle of the range, BE +0.5x range,
all out at 1x / 1.5x / 2x range, out 15:45. Up to 5 stocks x $5,000, TTP commission, 11 months."""
import sys
import numpy as np
import pandas as pd
sys.argv = ["x"]
exec(open("orb_15_confirm.py").read().split("VERSIONS = {")[0])
import orb_backtest as o


def entries_1m(cand, vol_mult):
    a = cand["bars"]
    m = a[:, 0]
    rng = a[m < 15]
    if len(rng) < 10 or rng[0, 0] > 2:
        return {}
    orh, orl = rng[:, 2].max(), rng[:, 3].min()
    out = {}
    for side, s, lvl in (("long", 1, orh), ("short", -1, orl)):
        for j in range(1, len(a)):
            mm, op, h, l, c, vol = a[j]
            if mm < 15:
                continue
            if mm + 1 > LAST:
                break
            if (op - lvl) * s <= 0 and (c - lvl) * s > 0 and a[j - 1, 0] == mm - 1 and vol > vol_mult * a[j - 1, 5]:
                out[side] = (mm + 1, c * (1 + s * SLIP), orh, orl, j + 1)
                break
    return out


entries = entries_1m          # run() uses entries()
VERS = {"no 'exploded' filter": lambda t: True,
        "not exploded (a): range <= 50% ADR": lambda t: t["range_adr"] <= 0.5,
        "not exploded (b): (a) + entry within 1 ADR of yesterday's close": lambda t: t["range_adr"] <= 0.5 and t["move_adr"] <= 1.0}
rows, keep_trades = [], []
for tgt in (1.0, 1.5, 2.0):
    ts_all = run(1.0, tgt)
    for fname, f in VERS.items():
        ts = [t for t in ts_all if f(t)]
        r, allt = {"target": f"{tgt}x range", "not exploded": fname}, []
        for mth in MONTHS:
            tk = o.portfolio([t for t in ts if mth[0] <= t["day"] <= mth[1]], 5, False, news_required=False,
                             commission_pct="TTP", max_per_day=5)
            r[mth[0][:7]] = round(sum(t["pnl"] for t in tk)); allt += tk
        d = pd.DataFrame(allt); st = o.stats(allt, DAYS); ms = [r[m[0][:7]] for m in MONTHS]
        r.update(total=st["total"], pct=round(st["total"] / 250, 1), trades=len(d), win_rate=st["win_pct"],
                 profit_factor=st["pf"], avg_win=round(d[d.pnl > 0].pnl.mean(), 1), avg_loss=round(d[d.pnl < 0].pnl.mean(), 1),
                 hit_target=round((d.r >= tgt * d.R / d.risk * 0.95).mean() * 100), full_stop=round((d.r <= -0.9).mean() * 100),
                 positive_months=sum(v > 0 for v in ms), worst_month=min(ms), worst_day=st["worst_day"],
                 max_dd_pct=round(st["max_dd"] / 250, 1))
        rows.append(r)
        keep_trades += [dict(t, target=tgt, version=fname) for t in allt]
pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/orb15_confirm1m_11months.csv", index=False)
cols = ["target", "version", "day", "ticker", "side", "entry_m", "entry", "risk", "R", "range_adr", "move_adr",
        "shares", "value", "exit_m", "r", "pnl"]
pd.DataFrame(keep_trades)[cols].to_csv(f"{o.OUT_DIR}/orb15_confirm1m_trades.csv", index=False)
pd.set_option("display.width", 250)
print(pd.DataFrame(rows).set_index(["target", "not exploded"]).T.to_string())
