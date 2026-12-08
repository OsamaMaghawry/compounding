"""Explain ONE trade of the one-rule test (medium = intermediate swings) step by step: the exact highs/lows the test used,
when each became visible ('known at'), VWAP, the delta points it used, entry, stop and exits. Usage: python explain_bad.py 10:12:15"""
import sys, os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_comp as S, structure_turn as TU
day = '2026-06-01'; tm = sys.argv[1] if len(sys.argv) > 1 else '10:12:15'
D = S.all_days()[day]; h, l, c, vw, cv = D.h.values, D.l.values, D.c.values, D.vwap.values, D.cvd.values; ts = D.ts
L = pd.read_csv(f'results/structure_5s/one/trades_2026-06-01_medium{sys.argv[2] if len(sys.argv) > 2 else ""}.csv')
for k in ('entry', 'exit', 'swing_high_time', 'higher_low_time', 'signal_time'): L[k] = pd.to_datetime(L[k], utc=True).dt.tz_convert('America/New_York')
legs = L[L.entry.dt.strftime('%H:%M:%S') == tm]; r = legs.iloc[0]; d = 1 if r.side == 'long' else -1
PM, PI, PJ, DI = TU.prep(D); at = lambda t: int(np.nonzero((ts == t).values)[0][0])
t = at(r.signal_time); iB = at(r.swing_high_time); i1 = at(r.higher_low_time)
prev = [p for p in PI if p[1] == -d and p[2] <= t]; i0 = prev[-2][0]                       # the swing before the lower high / higher low
known = {p[0]: p[2] for p in PI}
dh = [p for p in DI if p[1] == -d and p[2] <= t][-2:]; dl = [p for p in DI if p[1] == d and p[2] <= t][-1]
LP = SL.levels(h, l, (D.c < D.o).values); LD = SL.levels(cv, cv)
a0 = max(min(i0, iB, dh[0][0]) - 60, 0); xs = [at(x) for x in legs.exit]; a1 = min(max(xs) + 60, len(D) - 1)
W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda i: i - a0
fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.5, 1.3], hspace=.05))
up = W.c >= W.o
a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.6, alpha=.6, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), alpha=.6, zorder=4)
a.plot(x, W.vwap, color=SL.VW, lw=2.2, zorder=5); b.plot(x, W.cvd, color=SL.PUR, lw=1, alpha=.6, zorder=4)
col = lambda lab: SL.UP if lab in ('HH', 'HL') else SL.DN if lab else SL.MUTE
for ax_, LV, hi, lo in ((a, LP, h, l), (b, LD, cv, cv)):                                      # intermediate trend only, as approved
    P, lab = LV[1]; V = [(i, hi[i] if k == 1 else lo[i], k) for i, k in P if a0 - 300 <= i <= a1 + 300]
    ax_.plot([v[0] - a0 for v in V], [v[1] for v in V], color=SL.INK, lw=1.6, zorder=6)
    for i, y, k in V:
        if a0 <= i <= a1:
            ax_.scatter([i - a0], [y], s=70, facecolor='white', edgecolor=col(lab[(i, k)]), lw=1.8, zorder=10)
            ax_.annotate(lab[(i, k)] or '', (i - a0, y), xytext=(0, 5 if k == 1 else -6), textcoords='offset points', ha='center', va='bottom' if k == 1 else 'top', fontsize=7, fontweight='bold', color=col(lab[(i, k)]), zorder=11)
BLU = '#1f6fd1'
def mark(ax_, i, y, txt, below, colr=BLU):
    ax_.scatter([X(i)], [y], s=380, facecolor='none', edgecolor=colr, lw=2.6, zorder=14)
    ax_.annotate(txt, (X(i), y), xytext=(0, -30 if below else 22), textcoords='offset points', ha='center', fontsize=8.5, fontweight='bold', color=colr, zorder=15, bbox=dict(boxstyle='round,pad=.15', fc='white', ec=colr, lw=.8))
hi_or_lo = (lambda i: h[i]) if d == -1 else (lambda i: l[i])
mark(a, i0, hi_or_lo(i0), f'A {"high" if d == -1 else "low"} {hi_or_lo(i0):,.2f}', d == 1)
mark(a, i1, hi_or_lo(i1), f'B {"lower high" if d == -1 else "higher low"} {hi_or_lo(i1):,.2f}', d == 1)
lv = l[iB] if d == -1 else h[iB]
mark(a, iB, lv, f'C {"low" if d == -1 else "high"} {lv:,.2f}', d == -1, '#e07b00')
a.hlines(lv, X(iB), X(t) + 6, color='#e07b00', lw=2, ls='--', zorder=13)
a.scatter([X(t + 1)], [r.entry_px], marker='v' if d == -1 else '^', s=240, color=SL.INK, edgecolor='white', zorder=16)
a.annotate('D ENTRY', (X(t + 1), r.entry_px), xytext=(12, 0), textcoords='offset points', fontsize=8.5, fontweight='bold', va='center', zorder=16, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none'))
a.hlines(r.stop, X(t + 1), X(max(xs)), color=SL.DN, lw=1.6, ls=(0, (3, 2)), zorder=12); a.text(X(max(xs)) + 4, r.stop, f'STOP {r.stop:,.2f}', color=SL.DN, fontsize=8, fontweight='bold', va='center')
for q in legs.itertuples(): a.scatter([X(at(q.exit))], [q.exit_px], marker='X', s=160, color=SL.UP if q.usd > 0 else SL.DN, edgecolor='white', zorder=16)
mark(b, dh[0][0], cv[dh[0][0]], f'delta {"high" if d == -1 else "low"} {cv[dh[0][0]]:,.0f}', d == 1)
mark(b, dh[1][0], cv[dh[1][0]], f'delta {"lower high" if d == -1 else "higher low"} {cv[dh[1][0]]:,.0f}', d == 1)
mark(b, dl[0], cv[dl[0]], f'delta {"low" if d == -1 else "high"} {cv[dl[0]]:,.0f}', d == -1, '#e07b00')
for g in (a, b):
    g.axvline(X(t), color=BLU, lw=.8, ls=':'); g.grid(axis='y', color=SL.GRID, lw=.7); g.set_axisbelow(True); g.tick_params(colors=SL.MUTE, length=0, labelsize=8)
    for s_ in ('top', 'right', 'left'): g.spines[s_].set_visible(False)
b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 26)
tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % 2 == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
tot = legs.usd.sum(); a.set_title(f'WHY THE TEST TOOK THIS · {r.side.upper()} {tm} · {"+" if tot > 0 else "-"}${abs(tot):,.0f}\nJun 1 · 5-second · intermediate trend', loc='left', fontsize=11.5, fontweight='bold', color=SL.INK, pad=10)
s = 'short' if d == -1 else 'long'
txt = [f'A {"High" if d == -1 else "Low"} {hi_or_lo(i0):,.2f} at {ts[i0]:%H:%M:%S} (visible to the test at {ts[known[i0]]:%H:%M:%S}).',
       f'B {"Lower high" if d == -1 else "Higher low"} {hi_or_lo(i1):,.2f} at {ts[i1]:%H:%M:%S} (visible {ts[known[i1]]:%H:%M:%S}): {"not above" if d == -1 else "not below"} A (1-pt allowance).',
       f'C Last {"low" if d == -1 else "high"} {lv:,.2f} at {ts[iB]:%H:%M:%S} (visible {ts[known[iB]]:%H:%M:%S}).',
       f'  Candle {ts[t]:%H:%M:%S} closes {c[t]:,.2f}, {"below" if d == -1 else "above"} C -> the test reads "{"lower low = downtrend" if d == -1 else "higher high = uptrend"}".',
       f'  Price {"below" if c[t] < vw[t] else "above"} VWAP ({vw[t]:,.2f}). Delta: {"lower high" if d == -1 else "higher low"} {cv[dh[0][0]]:,.0f} -> {cv[dh[1][0]]:,.0f}, and now {cv[t]:,.0f}',
       f'  is {"below" if d == -1 else "above"} its last {"low" if d == -1 else "high"} {cv[dl[0]]:,.0f}. All checks pass.',
       f'D {"Sell" if d == -1 else "Buy"} next candle open {r.entry_px:,.2f}. Stop 1 tick past B = {r.stop:,.2f} ({r.risk_pts:.2f} pts, {int(r.contracts)} MNQ).']
for q in legs.itertuples(): txt.append(f'  contract {q.leg}: {q.why} {q.exit:%H:%M:%S} at {q.exit_px:,.2f} -> {"+" if q.usd > 0 else "-"}${abs(q.usd):,.0f}')
txt += ['What the test does NOT look at: anything before point A (the bigger picture),', '  whether the market is choppy, how far price already moved.']
fig.text(.03, .01, '\n'.join(txt), fontsize=6.9, family='monospace', color=SL.INK, va='bottom')
fig.subplots_adjust(left=.12, right=.95, top=.93, bottom=.03 + .0113 * len(txt))
OUT = 'results/structure_5s/one/explain/'; os.makedirs(OUT, exist_ok=True); p = OUT + f'{day}_{tm.replace(":", "")}.png'; fig.savefig(p, facecolor='white'); print(p)
