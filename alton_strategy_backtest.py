#!/usr/bin/env python3
"""Alton strategy over the last year with the live, walk-forward model signal (results/alton/signal_daily_live_vs_old.csv):
switch BUY/SELL when the new signal reaches the threshold (65% or 50%), 3-day execution (1/3 a day, as plan_cycle_step),
ETFs SPY 50% / QQQ 25% / IVV 15% / VOO 10% at 99.5% when fully in, monthly SH hedge = SH_MONTHLY_ALLOCATION[month] x
(1 - progress) during SELL cycles. Positions set at each day's close (the live run trades at ~12:40 ET), cash earns 0.
Writes results/alton/strategy_backtest.csv, switch tables and a chart."""
import gzip, json, os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT, START = "results/alton", os.environ.get("BT_START", "2025-12-01")
END = os.environ.get("BT_END", "2026-12-01")
SFX = os.environ.get("SFX", "")
W = {"SPY": .50, "QQQ": .25, "IVV": .15, "VOO": .10}
SH_M = {1: 0, 2: 0, 3: .10, 4: .10, 5: .25, 6: .25, 7: .20, 8: .25, 9: .30, 10: .15, 11: 0, 12: 0}


def px(t):
    d = pd.DataFrame(json.load(gzip.open(f"/home/user/market-data/eodhd_cache/json/eod_{t}.US_{os.environ.get('DATA', '2020-11-01')}_2026-12-02.json.gz")))
    return d.set_index(pd.to_datetime(d.date)).adjusted_close
P = pd.DataFrame({t: px(t) for t in list(W) + ["SH"]})
R = P.pct_change()
sig = pd.read_csv(f"{OUT}/signal_daily_live_vs_old{SFX}.csv"); sig["d"] = pd.to_datetime(sig.date)


def run(th, hedge=True, col="live", flat=None):
    direction, day, start, prog, rows, switches = None, 3, 0.0, 0.0, [], []
    for r in sig.itertuples():
        sg, cf = getattr(r, f"{col}_signal"), getattr(r, f"{col}_conf")
        if direction is None:
            direction, prog = sg, (100.0 if sg == "BUY" else 0.0)
        elif sg != direction and cf >= th:
            start, direction, day = prog, sg, 1
            switches.append((r.date, direction, cf))
        elif day < 3:
            day += 1
        end = 100.0 if direction == "BUY" else 0.0
        prog = start + (end - start) * min(day, 3) / 3
        w = {t: .995 * prog / 100 * x for t, x in W.items()}
        w["SH"] = .995 * (flat if flat is not None else SH_M[r.d.month]) * (1 - prog / 100) if hedge else 0.0
        rows.append(dict(date=r.d, direction=direction, progress=prog, **{f"w_{k}": v for k, v in w.items()}))
    df = pd.DataFrame(rows).set_index("date")
    wt = df[[f"w_{t}" for t in list(W) + ["SH"]]].shift(1).fillna(0)          # positions held into the next day
    wt.columns = list(W) + ["SH"]
    df["ret"] = (wt * R.reindex(df.index)[wt.columns].fillna(0)).sum(axis=1)
    y = df[df.index >= START].copy()
    y["equity"] = (1 + y.ret).cumprod()
    dd = (y.equity / y.equity.cummax() - 1).min()
    sw = [s for s in switches if s[0] >= START]
    return y, sw, dict(total=round((y.equity.iloc[-1] - 1) * 100, 1), max_dd=round(dd * 100, 1),
                        days_in_buy=round((y.direction == "BUY").mean() * 100), switches=len(sw))


res = {}
for th in (0.65, 0.50):
    for hedge in (False, True):
        y, sw, st = run(th, hedge)
        res[(th, hedge)] = (y, sw, st)
        print(f"switch at {th:.0%} | hedge {'ON ' if hedge else 'OFF'} | {st}")
bh = (1 + (pd.DataFrame(R)[list(W)] * pd.Series(W)).sum(axis=1)[lambda s: (s.index > START) & (s.index <= END)] * .995).cumprod()
print(f"Buy and hold Alton ETFs: total {(bh.iloc[-1]-1)*100:+.1f}%, max_dd {((bh/bh.cummax()-1).min())*100:.1f}%")
summary = [dict(threshold=f"{th:.0%}", hedge=h, **st) for (th, h), (_, _, st) in res.items()]
summary.append(dict(threshold="buy & hold", hedge=False, total=round((bh.iloc[-1]-1)*100, 1),
                    max_dd=round(((bh/bh.cummax()-1).min())*100, 1), days_in_buy=100, switches=0))
pd.DataFrame(summary).to_csv(f"{OUT}/strategy_backtest_summary{SFX}.csv", index=False)
y50, sw50, _ = res[(0.50, True)]
spy = P.SPY
tab = pd.DataFrame(sw50, columns=["date", "signal", "confidence"])
tab["spy"] = [round(spy[pd.Timestamp(d)], 2) for d in tab.date]
tab.to_csv(f"{OUT}/signal_switches_live_50pct{SFX}.csv", index=False)
print(tab.to_string(index=False))

# chart: SPY with the 50% switches, shading, and the equity curves below
fig, (ax, ax2) = plt.subplots(2, 1, figsize=(15, 10), dpi=140, gridspec_kw={"height_ratios": [2.2, 1]}, sharex=True)
s = spy[(spy.index >= START) & (spy.index <= END)]
ax.plot(s.index, s, color="#1f3b57", lw=1.4, label="SPY (S&P 500 ETF)")
lo, hi = s.min(), s.max()
d0 = y50.direction
for i, (d, st) in enumerate(d0.items()):
    nxt = d0.index[i + 1] if i + 1 < len(d0) else d
    ax.axvspan(d, nxt, color="#2e7d32" if st == "BUY" else "#c62828", alpha=0.07, lw=0)
for k, (d, side, c) in enumerate(sw50):
    t = pd.Timestamp(d); p = spy[t]; off = (hi - lo) * (0.08 + 0.05 * (k % 2))
    up = side == "BUY"
    ax.annotate("", xy=(t, p), xytext=(t, p - off if up else p + off),
                arrowprops=dict(arrowstyle="-|>", color="#2e7d32" if up else "#c62828", lw=1.8, mutation_scale=14))
    ax.text(t, p - off if up else p + off, f"{'BUY' if up else 'SELL'}\n{t:%b %d}", ha="center", va="top" if up else "bottom",
            fontsize=7, color="#2e7d32" if up else "#c62828", fontweight="bold")
ax.set_ylim(lo - (hi - lo) * 0.3, hi + (hi - lo) * 0.3)
ax.set_title(f"Alton - live walk-forward signal, switch on any flip (50%), {len(sw50)} switches. Green = BUY cycle, red = SELL cycle",
             loc="left", fontsize=11)
ax.grid(alpha=.3); ax.legend(loc="upper left", frameon=False)
for (th, h), col, lab in (((0.50, True), "#2e7d32", "Switch at 50% + SH hedge"), ((0.65, True), "#ef6c00", "Switch at 65% + SH hedge")):
    yy = res[(th, h)][0]
    ax2.plot(yy.index, (yy.equity - 1) * 100, color=col, lw=1.5, label=f"{lab}: {res[(th, h)][2]['total']:+.1f}%")
ax2.plot(bh.index, (bh - 1) * 100, color="#1f3b57", lw=1.2, ls="--", label=f"Buy & hold Alton ETFs: {(bh.iloc[-1]-1)*100:+.1f}%")
ax2.axhline(0, color="gray", lw=.8); ax2.grid(alpha=.3); ax2.legend(loc="upper left", frameon=False, fontsize=9)
ax2.set_ylabel("Return %")
plt.tight_layout(); plt.savefig(f"{OUT}/alton_strategy_50pct_hedge{SFX}.png"); print("chart saved")


# ---- old (10-day delayed) model and the flat 25% hedge ----
extra = {}
for name, kw in (("old model, 65% + monthly hedge", dict(th=0.65, col="old")),
                 ("old model, any flip (50%) + monthly hedge", dict(th=0.50, col="old")),
                 ("live model, any flip (50%) + SH 25% all year", dict(th=0.50, flat=0.25)),
                 ("live model, 65% + SH 25% all year", dict(th=0.65, flat=0.25))):
    extra[name] = run(**kw)
    print(name, extra[name][2])
pd.DataFrame(summary + [dict(threshold=n, hedge=True, **v[2]) for n, v in extra.items()]).to_csv(
    f"{OUT}/strategy_backtest_summary{SFX}.csv", index=False)
yo, swo, _ = extra["old model, any flip (50%) + monthly hedge"]
tab = pd.DataFrame(swo, columns=["date", "signal", "confidence"])
tab["spy"] = [round(spy[pd.Timestamp(d)], 2) for d in tab.date]
tab.to_csv(f"{OUT}/signal_switches_old_50pct{SFX}.csv", index=False)
y65o, sw65o, _ = extra["old model, 65% + monthly hedge"]
tab = pd.DataFrame(sw65o, columns=["date", "signal", "confidence"])
tab["spy"] = [round(spy[pd.Timestamp(d)], 2) for d in tab.date]
tab.to_csv(f"{OUT}/signal_switches_old_65pct{SFX}.csv", index=False)

fig, (ax, ax2) = plt.subplots(2, 1, figsize=(15, 10), dpi=140, gridspec_kw={"height_ratios": [2.2, 1]}, sharex=True)
ax.plot(s.index, s, color="#1f3b57", lw=1.4, label="SPY (S&P 500 ETF)")
d0 = yo.direction
for i, (d, st) in enumerate(d0.items()):
    nxt = d0.index[i + 1] if i + 1 < len(d0) else d
    ax.axvspan(d, nxt, color="#2e7d32" if st == "BUY" else "#c62828", alpha=0.07, lw=0)
for k, (d, side, c) in enumerate(swo):
    t = pd.Timestamp(d); p = spy[t]; off = (hi - lo) * (0.08 + 0.05 * (k % 2)); up = side == "BUY"
    ax.annotate("", xy=(t, p), xytext=(t, p - off if up else p + off),
                arrowprops=dict(arrowstyle="-|>", color="#2e7d32" if up else "#c62828", lw=1.8, mutation_scale=14))
    ax.text(t, p - off if up else p + off, f"{'BUY' if up else 'SELL'}\n{t:%b %d}", ha="center", va="top" if up else "bottom",
            fontsize=7, color="#2e7d32" if up else "#c62828", fontweight="bold")
ax.set_ylim(lo - (hi - lo) * 0.3, hi + (hi - lo) * 0.3)
ax.set_title(f"OLD model (features ~10 trading days late), switch on any flip (50%): {len(swo)} switches. "
             "Green = BUY cycle, red = SELL cycle", loc="left", fontsize=11)
ax.grid(alpha=.3); ax.legend(loc="upper left", frameon=False)
curves = [(res[(0.50, True)], "#2e7d32", "LIVE, any flip + monthly hedge"),
          (extra["live model, any flip (50%) + SH 25% all year"], "#6a1b9a", "LIVE, any flip + SH 25% all year"),
          (extra["old model, any flip (50%) + monthly hedge"], "#c62828", "OLD, any flip + monthly hedge"),
          (extra["old model, 65% + monthly hedge"], "#ef6c00", "OLD, 65% + monthly hedge")]
for (yy, _, st), col_, lab in curves:
    ax2.plot(yy.index, (yy.equity - 1) * 100, color=col_, lw=1.4, label=f"{lab}: {st['total']:+.1f}% (max DD {st['max_dd']}%)")
ax2.plot(bh.index, (bh - 1) * 100, color="#1f3b57", lw=1.2, ls="--", label=f"Buy & hold Alton ETFs: {(bh.iloc[-1]-1)*100:+.1f}%")
ax2.axhline(0, color="gray", lw=.8); ax2.grid(alpha=.3); ax2.legend(loc="upper left", frameon=False, fontsize=8.5)
ax2.set_ylabel("Return %")
plt.tight_layout(); plt.savefig(f"{OUT}/alton_strategy_old_model{SFX}.png"); print("old chart saved")
