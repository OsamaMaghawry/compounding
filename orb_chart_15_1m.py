#!/usr/bin/env python3
"""A winning and a losing trade of the 15-min range, 1-min close + volume confirmation version (stop mid-range, BE +0.5x,
all out at 1x range, out 15:45), with SPY on the same day and the day's VIX."""
import gzip, json, pickle
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import orb_backtest as o
import orb_exits as ox
import orb_frozen as fz
import orb_tune as tu

MONTHS = [("2025-11-17", "2025-12-16"), ("2025-12-17", "2026-01-16")]
o.CAPITAL = 25_000
ADR, DATR = ox.adr_table(), ox.atr_table()
FILT = fz.VERSIONS["A: long+short"][1]
X = {"be": 0.5, "targets": [(2, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:45")}
o.TEST_START, o.TEST_END = MONTHS[0][0], MONTHS[-1][1]
SPYM = o.load_minutes("SPY")
VIX = pd.DataFrame(json.load(gzip.open("/home/user/market-data/eodhd_cache/json/eod_VIX.INDX_2025-10-01_2026-11-27.json.gz")))
VIX = VIX.sort_values("date").set_index("date")
VIX["chg"] = VIX.close.diff()


def tm(m):
    return f"{9 + (30 + int(m)) // 60:02d}:{(30 + int(m)) % 60:02d}"


def candles(ax, a, w=0.7):
    m, op, h, l, c = a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4]
    for i in range(len(a)):
        col = "#26a69a" if c[i] >= op[i] else "#ef5350"
        ax.vlines(m[i], l[i], h[i], color=col, linewidth=0.8)
        ax.add_patch(plt.Rectangle((m[i] - w / 2, min(op[i], c[i])), w, max(abs(c[i] - op[i]), 1e-6), color=col))


def style(ax):
    ax.set_facecolor("#131722")
    ax.tick_params(colors="#b2b5be", labelsize=8)
    for sp in ax.spines.values():
        sp.set_color("#2a2e39")
    ax.grid(color="#2a2e39", linewidth=0.5)


PICK = [("2026-01-13", "V", "short", "WINNER"), ("2025-11-17", "GOOG", "long", "LOSER")]
TR = pd.read_csv(f"{o.OUT_DIR}/orb15_confirm1m_trades.csv")
TR = TR[(TR.target == 1.0) & (TR.version == "no 'exploded' filter")]
BY = {}
for s_, e_ in MONTHS:
    for c in pickle.load(open(f"/tmp/claude-0/orb_days_v3_{s_}_{e_}.pkl", "rb")):
        BY[(c["ticker"], c["day"])] = c
picked = []
for day, tk_, side, lab in PICK:
    r_ = TR[(TR.day == day) & (TR.ticker == tk_) & (TR.side == side)].iloc[0].to_dict()
    r_["pnl_ps"] = r_["r"] * r_["risk"]
    picked.append((dict(r_, label=lab), BY))

for n, (t, by) in enumerate(picked, 1):
    a = by[(t["ticker"], t["day"])]["bars"]
    m, op, h, l, c, v = a.T
    s = 1 if t["side"] == "long" else -1
    orh, orl = a[m < 15][:, 2].max(), a[m < 15][:, 3].min(); R = orh - orl
    entry = t["entry"]; target = entry + s * 1 * R; stop0 = (orh + orl) / 2; be_lvl = entry + s * 0.5 * R
    tp = (h + l + c) / 3; vwap = np.cumsum(tp * v) / np.maximum(np.cumsum(v), 1)
    j_in = int(np.where(m == t["entry_m"] - 1)[0][0]); j_out = int(np.where(m == t["exit_m"])[0][0])
    end = min(len(a), j_out + 25)
    sp = SPYM[SPYM.day == t["day"]]
    sa = sp[["m", "open", "high", "low", "close", "volume"]].to_numpy(float)
    sa = sa[(sa[:, 0] >= 0) & (sa[:, 0] <= m[end - 1])]
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(13, 9), dpi=140, gridspec_kw={"height_ratios": [2.2, 1]}, sharex=True)
    fig.patch.set_facecolor("#131722")
    for x_ in (ax, ax2):
        style(x_)
    aa = a[:end]
    candles(ax, aa)
    ax.add_patch(plt.Rectangle((-0.5, orl), 15, R, color="#2962ff", alpha=0.18))
    ax.hlines([orh, orl], -0.5, aa[-1, 0], colors="#2962ff", linestyles="dotted", linewidth=0.9)
    ax.plot(aa[:, 0], vwap[:end], color="#ff9800", linewidth=1.1, label="VWAP")
    ax.hlines(target, m[j_in], m[j_out], colors="#26a69a", linestyles="dashed", linewidth=1.1, label=f"Target 1x range ({target:.2f})")
    ax.hlines(stop0, m[j_in], m[j_out], colors="#ef5350", linestyles="dashed", linewidth=1.1, label=f"Stop: middle of range ({stop0:.2f})")
    ax.hlines(be_lvl, m[j_in], m[j_out], colors="#ffeb3b", linestyles="dotted", linewidth=1.0, label=f"Breakeven trigger +0.5x ({be_lvl:.2f})")
    exit_px = entry + s * t["pnl_ps"]
    why = "Time exit" if t["exit_m"] >= o.hm("15:45") else ("Target hit" if t["r"] > 0.5 else ("Breakeven stop" if t["r"] > -0.2 else "Stopped"))
    ax.scatter([m[j_in]], [entry], marker="^" if s == 1 else "v", color="#00e676", s=150, zorder=6, label=f"Entry (1-min close) {tm(m[j_in])} @ {entry:.2f}")
    ax.scatter([m[j_out]], [exit_px], marker="X", color="#ffffff", s=130, zorder=6, label=f"{why} {tm(m[j_out])} @ {exit_px:.2f}")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, fontsize=8, facecolor="#1e222d", edgecolor="#2a2e39", labelcolor="#d1d4dc")
    vx = VIX.loc[t["day"]] if t["day"] in VIX.index else None
    vix_txt = f"VIX {vx.close:.1f} ({vx.chg:+.1f} vs prior day)" if vx is not None else "VIX n/a"
    ax.set_title(f"{t['label']}: {t['ticker']} {t['day']} - {t['side'].upper()} | {t['shares']:.0f} shares (\\${t['value']:,.0f}) | "
                 f"P&L {'+' if t['pnl'] > 0 else '-'}\\${abs(t['pnl']):,.0f} | {vix_txt}", color="#d1d4dc", fontsize=11, loc="left")
    candles(ax2, sa, 0.6)
    s_orh, s_orl = sa[sa[:, 0] < 15][:, 2].max(), sa[sa[:, 0] < 5][:, 3].min()
    ax2.add_patch(plt.Rectangle((-0.5, s_orl), 15, s_orh - s_orl, color="#2962ff", alpha=0.18))
    stp = (sa[:, 2] + sa[:, 3] + sa[:, 4]) / 3
    ax2.plot(sa[:, 0], np.cumsum(stp * sa[:, 5]) / np.maximum(np.cumsum(sa[:, 5]), 1), color="#ff9800", linewidth=1.0)
    ax2.axvline(m[j_in], color="#00e676", linewidth=0.8, linestyle="--"); ax2.axvline(m[j_out], color="#ffffff", linewidth=0.8, linestyle="--")
    chg = (sa[-1, 4] / sa[0, 1] - 1) * 100
    ax2.set_title(f"SPY same day (1-min, opening range shaded, VWAP orange): {chg:+.2f}% from the open to {tm(sa[-1, 0])}",
                  color="#d1d4dc", fontsize=9, loc="left")
    ticks = list(range(0, int(aa[-1, 0]) + 1, 10 if aa[-1, 0] < 150 else 30))
    ax2.set_xticks(ticks); ax2.set_xticklabels([tm(x_) for x_ in ticks], color="#b2b5be", fontsize=8)
    plt.tight_layout()
    f = f"{o.OUT_DIR}/charts/orb15_1m_{t['label'].lower()}.png"
    plt.savefig(f, facecolor=fig.get_facecolor()); plt.close()
    print(f, t["ticker"], t["day"], t["side"], round(t["pnl"], 1), vix_txt, f"SPY {chg:+.2f}%")
