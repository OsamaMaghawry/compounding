"""The three trends of the APPROVED turning points (structure_levels.py), drawn one at a time so the user can pick one.
Trend 1 = minor (every turning point), Trend 2 = intermediate, Trend 3 = major. Same points as approved; only one level per chart.
Usage: python three_trends.py 2026-06-01 09:30 10:00"""
import sys, os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_comp as S
day, a, b_ = (sys.argv[1:4] if len(sys.argv) > 3 else ('2026-06-01', '09:30', '10:00'))
D = S.all_days()[day]; h, l, cv = D.h.values, D.l.values, D.cvd.values
LP = SL.levels(h, l, (D.c < D.o).values); LD = SL.levels(cv, cv)
t0, t1 = pd.Timestamp(f'{day} {a}', tz='America/New_York'), pd.Timestamp(f'{day} {b_}', tz='America/New_York')
idx = np.nonzero(((D.ts >= t0) & (D.ts < t1)).values)[0]; a0, a1 = idx[0], idx[-1]; W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W))
OUT = 'results/structure_5s/three_trends/'; os.makedirs(OUT, exist_ok=True)
NAMES = ['TREND 1 · MINOR (every turning point)', 'TREND 2 · INTERMEDIATE', 'TREND 3 · MAJOR']
STY = [dict(lw=1.0, s=40, fs=6.5), dict(lw=1.8, s=90, fs=8), dict(lw=2.6, s=150, fs=9.5)]
col = lambda lab: SL.UP if lab in ('HH', 'HL') else SL.DN if lab else SL.MUTE
def one(ax, LV, hi, lo, lev):
    P, lab = LV[lev]; V = [(i, hi[i] if k == 1 else lo[i], k) for i, k in P if a0 - 400 <= i <= a1 + 400]
    ax.plot([v[0] - a0 for v in V], [v[1] for v in V], color=SL.INK, lw=STY[lev]['lw'], zorder=6)
    n = 0
    for i, y, k in V:
        if not (a0 <= i <= a1): continue
        L = lab[(i, k)]; n += 1
        ax.scatter([i - a0], [y], s=STY[lev]['s'], facecolor='white', edgecolor=col(L), lw=2, zorder=10)
        ax.annotate(L or '', (i - a0, y), xytext=(0, 6 if k == 1 else -7), textcoords='offset points', ha='center', va='bottom' if k == 1 else 'top',
                    fontsize=STY[lev]['fs'], fontweight='bold', color=col(L), zorder=11, bbox=dict(boxstyle='round,pad=.1', fc='white', ec='none', alpha=.8))
    return n
paths = []
for lev in range(3):
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.6, 1.3], hspace=.05))
    up = W.c >= W.o
    ax.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.6, alpha=.55, zorder=3); ax.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), alpha=.55, zorder=4)
    ax.plot(x, W.vwap, color=SL.VW, lw=2.2, zorder=5); bx.plot(x, W.cvd, color=SL.PUR, lw=1, alpha=.6, zorder=4)
    n = one(ax, LP, h, l, lev); nd = one(bx, LD, cv, cv, lev)
    for g in (ax, bx):
        g.grid(axis='y', color=SL.GRID, lw=.7); g.set_axisbelow(True); g.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): g.spines[s_].set_visible(False)
    bx.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); bx.set_xlim(-2, len(W) + 2)
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % 2 == 0]; bx.set_xticks(tk); bx.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    ax.set_title(f'{NAMES[lev]}\n{pd.Timestamp(day):%b %-d} {a}-{b_} · 5-second · {n} price points, {nd} delta points', loc='left', fontsize=11.5, fontweight='bold', color=SL.INK, pad=10)
    fig.text(.03, .012, 'Green = HH / HL, red = LH / LL. Yellow = VWAP. Bottom = delta with its own turning points (same trend).', fontsize=7.5, color=SL.MUTE)
    fig.subplots_adjust(left=.12, right=.96, top=.93, bottom=.05)
    p = OUT + f'{day}_{a.replace(":", "")}_trend{lev + 1}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); paths.append(p)
print('\n'.join(paths))
