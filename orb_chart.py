#!/usr/bin/env python3
"""Candle charts of real trades: opening range box, entry, stop, breakeven move, target, exit, VWAP.
Version: 5-min range, stop order, all out at 2x the range, breakeven at 0.5x, closed 15:55."""
import pickle
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import orb_backtest as o
import orb_exits as ox
import orb_frozen as fz
import orb_tune as tu

S, E = "2026-08-17", "2026-09-16"
o.CAPITAL = 25_000
ADR, DATR = ox.adr_table(), ox.atr_table()
FILT = fz.VERSIONS["A: long+short"][1]
X = {"be": 0.5, "targets": [(2, 1.0, "R")], "trail": [], "exit_at_m": o.hm("15:55")}
cands = pickle.load(open(f"/tmp/claude-0/orb_days_v3_{S}_{E}.pkl", "rb"))
by = {(c["ticker"], c["day"]): c for c in cands}
o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
ox.ENTRY = {"name": "stop", "or": 5, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
ts = [dict(t, news=None, t1_dist=t["R"]) for t in ox.trades(cands, X, ADR, datr_tab=DATR)]
taken = o.portfolio([t for t in ts if tu.keep(t, FILT, {})], 5, False, news_required=False, commission_pct="TTP", max_per_day=5)


def tm(m):
    return f"{9 + (30 + int(m)) // 60:02d}:{(30 + int(m)) % 60:02d}"


def chart(t, label, fname):
    a = by[(t["ticker"], t["day"])]["bars"]
    m, op, h, l, c, v = a.T
    s = 1 if t["side"] == "long" else -1
    orh, orl = a[m < 5][:, 2].max(), a[m < 5][:, 3].min()
    R = orh - orl
    entry, target = t["entry"], t["entry"] + s * 2 * R
    stop0, be_lvl = (orl if s == 1 else orh), t["entry"] + s * 0.5 * R
    tp = (h + l + c) / 3; vwap = np.cumsum(tp * v) / np.maximum(np.cumsum(v), 1)
    j_in = int(np.where(m == t["entry_m"])[0][0])
    j_out = int(np.where(m == t["exit_m"])[0][0])
    be_j = next((k for k in range(j_in + 1, j_out + 1) if (h[k] >= be_lvl if s == 1 else l[k] <= be_lvl)), None)
    end = min(len(a), j_out + 20)
    a = a[:end]; m, op, h, l, c, v = a.T; vwap = vwap[:end]
    fig, ax = plt.subplots(figsize=(13, 7.2), dpi=140)
    fig.patch.set_facecolor("#131722"); ax.set_facecolor("#131722")
    for i in range(len(a)):
        col = "#26a69a" if c[i] >= op[i] else "#ef5350"
        ax.vlines(m[i], l[i], h[i], color=col, linewidth=0.8)
        ax.add_patch(plt.Rectangle((m[i] - 0.35, min(op[i], c[i])), 0.7, max(abs(c[i] - op[i]), 1e-6), color=col))
    ax.add_patch(plt.Rectangle((-0.5, orl), 5, R, color="#2962ff", alpha=0.18))
    ax.hlines([orh, orl], -0.5, m[-1], colors="#2962ff", linestyles="dotted", linewidth=0.9)
    ax.plot(m, vwap, color="#ff9800", linewidth=1.1, label="VWAP")
    ax.hlines(target, m[j_in], m[j_out], colors="#26a69a", linestyles="dashed", linewidth=1.2, label=f"Target 2x range ({target:.2f})")
    stop_end = m[be_j] if be_j is not None else m[j_out]
    ax.hlines(stop0, m[j_in], stop_end, colors="#ef5350", linestyles="dashed", linewidth=1.2, label=f"Stop: other side of range ({stop0:.2f})")
    if be_j is not None:
        ax.hlines(entry, m[be_j], m[j_out], colors="#ffeb3b", linestyles="dashed", linewidth=1.2, label=f"Stop moved to breakeven at {tm(m[be_j])}")
        ax.scatter([m[be_j]], [be_lvl], marker="o", color="#ffeb3b", s=40, zorder=5)
    exit_px = t["entry"] + s * t["pnl_ps"]
    ax.scatter([m[j_in]], [entry], marker="^" if s == 1 else "v", color="#00e676", s=160, zorder=6, label=f"Entry {tm(m[j_in])} @ {entry:.2f}")
    ax.scatter([m[j_out]], [exit_px], marker="X", color="#ffffff", s=140, zorder=6, label=f"Exit {tm(m[j_out])} @ {exit_px:.2f}")
    ticks = [x for x in range(0, int(m[-1]) + 1, 10)]
    ax.set_xticks(ticks); ax.set_xticklabels([tm(x) for x in ticks], color="#b2b5be", fontsize=8)
    ax.tick_params(axis="y", colors="#b2b5be", labelsize=8)
    for sp in ax.spines.values():
        sp.set_color("#2a2e39")
    ax.grid(color="#2a2e39", linewidth=0.5)
    ax.text(0.2, orh, "  Opening range 9:30-9:35", color="#82b1ff", fontsize=8, va="bottom")
    ax.set_title(f"{label}: {t['ticker']} {t['day']} - {t['side'].upper()} | {t['shares']:.0f} shares (\\${t['value']:,.0f}) | "
                 f"P&L {'+' if t['pnl'] >= 0 else '-'}\\${abs(t['pnl']):,.0f} after commission", color="#d1d4dc", fontsize=11, loc="left")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=3, fontsize=8, facecolor="#1e222d", edgecolor="#2a2e39", labelcolor="#d1d4dc")
    plt.tight_layout()
    plt.savefig(f"{o.OUT_DIR}/charts/{fname}", facecolor=fig.get_facecolor())
    plt.close()
    print(fname, t["ticker"], t["day"], t["side"], round(t["pnl"], 2))


d = pd.DataFrame(taken)
d["kind"] = np.where(d.targets_hit >= 1, "winner", np.where(d.be_hit & (d.r > -0.2), "breakeven", np.where(d.r <= -0.9, "loser", "other")))
picks = [("Winner (target hit)", d[d.kind == "winner"].sort_values("pnl", ascending=False).iloc[2], "trade_winner.png"),
         ("Loser (stopped at the other side of the range)", d[d.kind == "loser"].iloc[3], "trade_loser.png"),
         ("Breakeven stop (moved up at 0.5x, then came back)", d[d.kind == "breakeven"].iloc[2], "trade_breakeven.png")]
for label, t, f in picks:
    chart(t.to_dict(), label, f)
