#!/usr/bin/env python3
"""Charts of the old 10-day Alton signal (65%, calendar SH in SELL cycles) + mean-reversion add-on (RSI(2) < 10, exit above
the 5-day average) on SPY and QQQ: main-model switches, MR entries/exits, equity vs SPY. Also MR add-on 20% vs 30% (2020-2026)."""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
exec(open("alton_mr_exit_ma.py").read().split("cfg = {")[0])

sig = signals("old", 10)
ret, sw, expo = alton(sig, .65)
# main-model switch dates (same rule as alton())
direction, switches = None, []
for r in sig.itertuples():
    if direction is None:
        direction = r.sig
    elif r.sig != direction and r.conf >= .65:
        direction = r.sig; switches.append((r.d, r.sig))
(ms, ps, _), (mq, pq, _) = mr("SPY", 5), mr("QQQ", 5)
idx = ret.index
mrs, mrq = ms.reindex(idx).fillna(0), mq.reindex(idx).fillna(0)

rows = []
for size in (0.0, 0.20, 0.30, 0.40):
    st = stats(ret + size / 2 * mrs + size / 2 * mrq, f"Old 10d 65% + MR add-on {size:.0%} ({size/2:.0%} SPY + {size/2:.0%} QQQ)")
    mr_w = size / 2 * ps.reindex(idx).fillna(0) + size / 2 * pq.reindex(idx).fillna(0)
    sh_w = pd.Series([.995 * SH_M[d.month] for d in idx], index=idx) * (1 - expo / .995)
    tot = expo + sh_w + mr_w
    st["max_exposure_pct"] = round(tot.max() * 100)
    st["days_on_margin_pct"] = round((tot > 1.0001).mean() * 100)
    rows.append(st)
rows.append(stats(R.SPY.fillna(0), "SPY alone"))
out = pd.DataFrame(rows)
out.to_csv(f"results/alton/mr_size_{START[:4]}_{END[:4]}.csv", index=False)
pd.set_option("display.width", 300)
print(out[["strategy", "2020", "2021", "2022", "2023", "2024", "2025", "2026", "total_pct", "CAGR_pct", "vol_pct", "sharpe",
           "max_dd_pct", "calmar", "beta", "alpha_pct_yr", "max_exposure_pct", "days_on_margin_pct"]].to_string(index=False))


def chart(a, b, title, fname):
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(15, 13), dpi=140, gridspec_kw={"height_ratios": [1.6, 1, 1.3]}, sharex=True)
    for ax, tk, pos, col in ((ax1, "SPY", ps, "#1f3b57"), (ax2, "QQQ", pq, "#4a148c")):
        p = P[tk][(P.index >= a) & (P.index <= b)]
        ax.plot(p.index, p, color=col, lw=1.4, label=tk)
        pp = pos[(pos.index >= a) & (pos.index <= b)]
        ent = pp[(pp == 1) & (pp.shift(1).fillna(0) == 0)].index
        ext = pp[(pp == 0) & (pp.shift(1).fillna(0) == 1)].index
        ax.scatter(ent, p[ent], marker="^", s=45, color="#00897b", zorder=5, label=f"MR buy {tk} (RSI2 < 10)")
        ax.scatter(ext, p[ext], marker="v", s=45, color="#f9a825", zorder=5, label=f"MR sell {tk} (close > 5-day avg)")
        for s0, e0 in zip(list(ent), list(ext) + [p.index[-1]] * max(0, len(ent) - len(ext))):
            ax.axvspan(s0, e0, color="#00897b", alpha=0.10, lw=0)
        ax.grid(alpha=.3); ax.legend(loc="upper left", frameon=False, fontsize=8)
    p = P.SPY[(P.index >= a) & (P.index <= b)]
    lo, hi = p.min(), p.max()
    d0 = None
    for d, side in switches:
        if not (pd.Timestamp(a) <= d <= pd.Timestamp(b)):
            continue
        up = side == "BUY"; y = p[d]; off = (hi - lo) * 0.10
        ax1.annotate("", xy=(d, y), xytext=(d, y - off if up else y + off),
                     arrowprops=dict(arrowstyle="-|>", color="#2e7d32" if up else "#c62828", lw=2, mutation_scale=16))
        ax1.text(d, y - off if up else y + off, f"{'BUY' if up else 'SELL'}\n{d:%b %d}", ha="center", va="top" if up else "bottom",
                 fontsize=7, color="#2e7d32" if up else "#c62828", fontweight="bold")
    ax1.set_ylim(lo - (hi - lo) * 0.25, hi + (hi - lo) * 0.25)
    ax1.set_title(f"{title}: main model (old 10-day signal, 65%) BUY/SELL arrows on SPY, mean-reversion trades shaded", loc="left", fontsize=11)
    ax2.set_title("QQQ: mean-reversion trades", loc="left", fontsize=10)
    m = (idx >= a) & (idx <= b)
    for series, lab, col, ls in ((ret, "Main model alone", "#ef6c00", "-"),
                                 (ret + .10 * mrs + .10 * mrq, "Main + MR 20% (10% SPY + 10% QQQ)", "#2e7d32", "-"),
                                 (ret + .15 * mrs + .15 * mrq, "Main + MR 30% (15% SPY + 15% QQQ)", "#00695c", "--"),
                                 (R.SPY.reindex(idx).fillna(0), "SPY", "#1f3b57", ":")):
        e = (1 + series[m]).cumprod()
        dd = (e / e.cummax() - 1).min() * 100
        ax3.plot(e.index, (e - 1) * 100, color=col, ls=ls, lw=1.6, label=f"{lab}: {(e.iloc[-1]-1)*100:+.1f}% (max DD {dd:.1f}%)")
    ax3.axhline(0, color="gray", lw=.8); ax3.grid(alpha=.3); ax3.legend(loc="upper left", frameon=False, fontsize=9)
    ax3.set_ylabel("Return %"); ax3.set_title("Equity vs SPY", loc="left", fontsize=10)
    plt.tight_layout(); plt.savefig(f"results/alton/{fname}"); plt.close()


for spec in os.environ.get("CHARTS", "2020-01-02|2020-12-31|COVID year 2020|mr_chart_2020.png;2025-01-02|2025-12-31|2025|mr_chart_2025.png").split(";"):
    chart(*spec.split("|"))
print("charts saved")
