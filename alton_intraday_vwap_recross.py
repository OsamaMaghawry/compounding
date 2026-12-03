#!/usr/bin/env python3
"""TQQQ intraday VWAP bands (VWAP and the volume-weighted SD of prices since the open), 2025 and 2026 (to Nov 27).
Entry 'first close': a 1-min close beyond VWAP -/+ k SD. Entry 'cross back': after a close beyond the band, the first close
back inside it (long: back above VWAP - k SD; short: back below VWAP + k SD). Fill at the next minute's open.
Exit: all at VWAP, or half at k/2 SD and the rest at VWAP; 2% stop; 15:55. Entries 10:00-15:00, one position at a time,
0.02% per side. Sleeve 20% next to the main strategy (COMBO 1), each year."""
import os
import numpy as np
import pandas as pd
os.environ["RS_START"] = "2025-01-02"; os.environ["RS_END"] = "2026-12-01"
exec(open("alton_intraday_vwap_half.py").read().split("\nret_main, _ = package(")[0])


def run_day_x(b, k, sides, half, recross):
    o, h, l, c, v, m = (b[x].values for x in ("open", "high", "low", "close", "volume", "m"))
    tp = (h + l + c) / 3
    cv = np.maximum(np.cumsum(v), 1)
    vwap = np.cumsum(tp * v) / cv
    band = np.sqrt(np.maximum(np.cumsum(v * tp ** 2) / cv - vwap ** 2, 0))
    trades, pos, armed = [], None, {"long": False, "short": False}
    for i in range(len(b) - 1):
        lo_b, hi_b = vwap[i] - k * band[i], vwap[i] + k * band[i]
        if pos:
            s, entry, frac, got, stop = pos["s"], pos["entry"], pos["frac"], pos["got"], pos["stop"]
            ret = lambda px: (px / entry * (1 - COST) / (1 + COST) - 1) if s == 1 else (entry * (1 - COST) / (px * (1 + COST)) - 1)
            if ((l[i] if s == 1 else h[i]) - stop) * s <= 0:
                trades.append((pos["side"], got + frac * ret(stop))); pos = None; continue
            fav = h[i] if s == 1 else l[i]
            if m[i] >= 384 or (fav - vwap[i]) * s >= 0:
                trades.append((pos["side"], got + frac * ret(o[i + 1]))); pos = None; continue
            if half and frac == 1.0 and (fav - (vwap[i] - s * k / 2 * band[i])) * s >= 0:
                pos["got"], pos["frac"] = 0.5 * ret(o[i + 1]), 0.5
            continue
        if band[i] <= 0 or m[i] < 15:
            continue
        in_window = 30 <= m[i] <= 330
        for side, s in (("long", 1), ("short", -1)):
            if side not in sides:
                continue
            beyond = c[i] < lo_b if s == 1 else c[i] > hi_b
            if not recross:
                go = beyond
            else:
                back = (c[i] > lo_b) if s == 1 else (c[i] < hi_b)
                go = armed[side] and back
                armed[side] = beyond or (armed[side] and not back)
            if go and in_window and pos is None:
                pos = dict(side=side, s=s, entry=o[i + 1], frac=1.0, got=0.0, stop=o[i + 1] * (1 - s * 0.02))
                armed = {"long": False, "short": False}
    if pos:
        s, entry = pos["s"], pos["entry"]
        r = (c[-1] / entry * (1 - COST) / (1 + COST) - 1) if s == 1 else (entry * (1 - COST) / (c[-1] * (1 + COST)) - 1)
        trades.append((pos["side"], pos["got"] + pos["frac"] * r))
    return trades


ret_all, _ = package(mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}, mr_size=.50)
raw_all = pd.concat([pd.read_csv(f"{M}/{w}/TQQQ.csv.gz") for w in ("2025-01-01_2025-11-02", "2025-11-03_2026-02-25", "2026-02-26_2026-06-20",
                                                                    "2026-06-21_2026-10-13", "2026-10-14_2026-11-27")])
raw_all = raw_all.drop_duplicates("timestamp").sort_values("timestamp")
raw_all["t"] = pd.to_datetime(raw_all.timestamp, unit="s", utc=True).dt.tz_convert("America/New_York")
raw_all["day"] = raw_all.t.dt.date; raw_all["m"] = raw_all.t.dt.hour * 60 + raw_all.t.dt.minute - 570
G = {y: [(d, b.reset_index(drop=True)) for d, b in raw_all[raw_all.t.dt.year == y].groupby("day")] for y in (2025, 2026)}
END = {2025: "2025-12-31", 2026: "2026-11-27"}
MAIN = {y: ret_all[(ret_all.index >= f"{y}-01-02") & (ret_all.index <= END[y])] for y in (2025, 2026)}


def ystats(r):
    eq = (1 + r).cumprod()
    return round((eq.iloc[-1] - 1) * 100, 1), round((eq / eq.cummax() - 1).min() * 100, 1), round(r.mean() / r.std() * np.sqrt(252), 2)


rows = []
for recross in (False, True):
    for k in (2, 3):
        for sides, sname in ((("long",), "long"), (("short",), "short"), (("long", "short"), "long+short")):
            for half in (False, True):
                row = dict(entry="cross back inside" if recross else "first close beyond", rule=f"{k} SD {sname}",
                           exit=f"half at {k / 2:g} SD + VWAP" if half else "all at VWAP")
                for y in (2025, 2026):
                    tr, dr = [], {}
                    for d, b in G[y]:
                        x = run_day_x(b, k, sides, half, recross)
                        tr += x
                        dr[pd.Timestamp(d)] = float(np.prod([1 + z for _, z in x]) - 1) if x else 0.0
                    r = np.array([z for _, z in tr]) if tr else np.array([0.0])
                    dr = pd.Series(dr).reindex(MAIN[y].index).fillna(0)
                    tot, dd, sh = ystats(MAIN[y] + .20 * dr)
                    base = ystats(MAIN[y])
                    row.update({f"{y}_trades": len(tr), f"{y}_win": round((r > 0).mean() * 100), f"{y}_PF": round(r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9), 2),
                                f"{y}_vs_main": round(tot - base[0], 1), f"{y}_dd": dd})
                row["both_years_vs_main"] = round(row["2025_vs_main"] + row["2026_vs_main"], 1)
                rows.append(row)
    print("done recross", recross, flush=True)
out = pd.DataFrame(rows).sort_values("both_years_vs_main", ascending=False)
out.to_csv("results/alton/intraday_tqqq_vwap_recross_2025_2026.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_rows", 100)
b25, b26 = ystats(MAIN[2025]), ystats(MAIN[2026])
print(f"MAIN alone: 2025 {b25[0]}% (DD {b25[1]}%) | 2026 to Nov 27 {b26[0]}% (DD {b26[1]}%)")
print(out.to_string(index=False))
