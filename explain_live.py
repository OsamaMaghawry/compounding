"""Mark exactly what structure_live.py used for one trade: price top / first low / lower high / break and the delta
points it read (sell; buy mirrors). Usage: python explain_live.py 10:10:35"""
import sys, os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_comp as S, structure_turn as TU, structure_live as LV
day = '2026-06-01'; tm = sys.argv[1]; D = S.all_days()[day]; h, l, c, cv, ts = D.h.values, D.l.values, D.c.values, D.cvd.values, D.ts
L = pd.read_csv('results/structure_5s/one/trades_2026-06-01_large_live.csv')
for k in ('entry', 'exit', 'signal_time'): L[k] = pd.to_datetime(L[k], utc=True).dt.tz_convert('America/New_York')
legs = L[L.entry.dt.strftime('%H:%M:%S') == tm]; r = legs.iloc[0]; d = 1 if r.side == 'long' else -1
at = lambda x: int(np.searchsorted(ts.values, x.to_datetime64())); t = at(r.signal_time)
PM, PI, PJ, DI = TU.prep(D); a = [p for p in PJ if p[1] == -d and p[2] <= t][-1][0]
fh, pl = LV.pattern(h, l, a, t, d, 1 / 3); prev = [p for p in PJ if p[1] == d and p[0] < a]; a0 = prev[-1][0]
da = a0 + (int(np.argmin(cv[a0:fh + 1])) if d == 1 else int(np.argmax(cv[a0:fh + 1]))); dfh, dpl = LV.pattern(cv, cv, da, t, d, 1 / 3)
s0 = max(min(a, da) - 60, 0); s1 = min(max(at(legs.exit.max()), t) + 40, t + 150, len(D) - 1); W = D.iloc[s0:s1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda i: i - s0
fig, (A, B) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1.5], hspace=.05))
up = W.c >= W.o
A.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.6, alpha=.6, zorder=3); A.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), alpha=.6, zorder=4)
B.plot(x, W.cvd, color=SL.PUR, lw=1.2, zorder=4)
LP = SL.levels(h, l, (D.c < D.o).values); LD = SL.levels(cv, cv); col = lambda lab: SL.UP if lab in ('HH', 'HL') else SL.DN if lab else SL.MUTE
for ax_, LVv, hi, lo in ((A, LP, h, l), (B, LD, cv, cv)):                       # the MAJOR trend line, price and delta
    P, lab = LVv[2]; V = [(i, hi[i] if k == 1 else lo[i], k) for i, k in P if s0 - 2000 <= i <= s1 + 2000]
    ax_.plot([v[0] - s0 for v in V], [v[1] for v in V], color=SL.INK, lw=2, zorder=6)
    for i, y, k in V:
        if s0 <= i <= s1:
            ax_.scatter([X(i)], [y], s=70, facecolor='white', edgecolor=col(lab[(i, k)]), lw=2, zorder=10)
            ax_.annotate(f'major {lab[(i, k)] or ""}', (X(i), y), xytext=(0, 6 if k == 1 else -7), textcoords='offset points', ha='center', va='bottom' if k == 1 else 'top', fontsize=7, fontweight='bold', color=col(lab[(i, k)]), zorder=11)
BLU, ORG = '#1f6fd1', '#e07b00'
def mark(ax_, i, y, txt, below, cl=BLU):
    ax_.scatter([X(i)], [y], s=330, facecolor='none', edgecolor=cl, lw=2.4, zorder=14)
    ax_.annotate(txt, (X(i), y), xytext=(28 if not below else -28, -28 if below else 24), textcoords='offset points', ha='center', fontsize=8, fontweight='bold', color=cl, zorder=15,
                 bbox=dict(boxstyle='round,pad=.15', fc='white', ec=cl, lw=.8), arrowprops=dict(arrowstyle='-', color=cl, lw=.8))
ex = (lambda i: h[i]) if d == -1 else (lambda i: l[i]); ix = (lambda i: l[i]) if d == -1 else (lambda i: h[i])
mark(A, a, ex(a), f'1 top {ex(a):,.2f}  {ts[a]:%H:%M:%S}', d == 1)
mark(A, fh, ix(fh), f'2 first low {ix(fh):,.2f}  {ts[fh]:%H:%M:%S}', d == -1, ORG)
mark(A, pl, ex(pl), f'3 lower high {ex(pl):,.2f}  {ts[pl]:%H:%M:%S}', d == 1)
A.hlines(ix(fh), X(fh), X(t) + 4, color=ORG, lw=1.6, ls='--', zorder=12)
A.scatter([X(t + 1)], [r.entry_px], marker='v' if d == -1 else '^', s=220, color=SL.INK, edgecolor='white', zorder=16)
A.annotate(f'4 ENTRY {r.entry_px:,.2f}', (X(t + 1), r.entry_px), xytext=(10, -4), textcoords='offset points', fontsize=8.5, fontweight='bold', zorder=16)
A.hlines(r.stop, X(t + 1), X(at(legs.exit.max())), color=SL.DN, lw=1.4, ls=(0, (3, 2)), zorder=12)
mark(B, da, cv[da], f'delta top {cv[da]:,.0f}  {ts[da]:%H:%M:%S}', d == 1)
mark(B, dfh, cv[dfh], f'delta first low {cv[dfh]:,.0f}  {ts[dfh]:%H:%M:%S}', d == -1, ORG)
mark(B, dpl, cv[dpl], f'delta lower high {cv[dpl]:,.0f}  {ts[dpl]:%H:%M:%S}', d == 1)
B.hlines(cv[dfh], X(dfh), X(t) + 4, color=ORG, lw=1.6, ls='--', zorder=12)
for g in (A, B):
    g.axvline(X(t), color=BLU, lw=.8, ls=':'); g.grid(axis='y', color=SL.GRID, lw=.7); g.set_axisbelow(True); g.tick_params(colors=SL.MUTE, length=0, labelsize=8)
    for s_ in ('top', 'right', 'left'): g.spines[s_].set_visible(False)
A.set_xlim(-2, len(W) + 2); B.set_xlim(-2, len(W) + 2)
pa = (W.h.max() - W.l.min()) * .08; A.set_ylim(min(W.l.min(), r.stop) - pa, max(W.h.max(), r.stop) + pa)
pb = (W.cvd.max() - W.cvd.min()) * .12; B.set_ylim(W.cvd.min() - pb, W.cvd.max() + pb)
B.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8)
tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].second == 0]; B.set_xticks(tk); B.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
tot = legs.usd.sum(); A.set_title(f'WHAT THE TEST USED · {r.side.upper()} {tm} · {"+" if tot > 0 else "-"}${abs(tot):,.0f}\nJun 1 · 5-second · black = MAJOR trend (price and delta)', loc='left', fontsize=11.5, fontweight='bold', color=SL.INK, pad=10)
txt = [f'Price: top {ex(a):,.2f} is a MAJOR point. First low {ix(fh):,.2f} and lower high {ex(pl):,.2f} are NOT major',
       f'  points: they are {(pl - fh) * 5} s apart (any small wiggle after the top).',
       f'Delta: top {cv[da]:,.0f}, first low {cv[dfh]:,.0f}, lower high {cv[dpl]:,.0f} are read from the raw delta line,',
       f'  NOT from delta\'s major points. Delta now {cv[t]:,.0f} below {cv[dfh]:,.0f} -> the test called that "confirmed".',
       'On delta\'s MAJOR line there is no lower high here: no confirmation on the major trend.']
fig.text(.03, .01, '\n'.join(txt), fontsize=7, family='monospace', color=SL.INK, va='bottom')
fig.subplots_adjust(left=.12, right=.95, top=.93, bottom=.03 + .0115 * len(txt))
OUT = 'results/structure_5s/one/explain/'; os.makedirs(OUT, exist_ok=True); p = OUT + f'live_{day}_{tm.replace(":", "")}.png'; fig.savefig(p, facecolor='white'); print(p)
