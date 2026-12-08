"""Charts for the trend -> pause -> continuation test: all turning points, the pause box, entry, stop, exit."""
import os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_comp as S, structure_cont as C
OUT = 'results/structure_5s/cont/charts/'; os.makedirs(OUT, exist_ok=True); ORG = '#e07b00'
money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'

def chart(D, day, r, tag):
    h, l, cv = D.h.values, D.l.values, D.cvd.values; d = 1 if r.side == 'long' else -1
    at = lambda t: int(np.nonzero((D.ts == t).values)[0][0]); ie, iw, isg, ix = at(r.entry), at(r.range_start), at(r.signal_time), at(r.exit)
    a0 = max(iw - 150, 0); a1 = min(ix + 30, len(D) - 1)
    if a1 - a0 > 560: a1 = a0 + 560
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda i: i - a0
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.5, 1.2], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.6, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    SL.draw(a, SL.levels(h, l, (D.c < D.o).values), h, l, a0, a1, False); SL.draw(b, SL.levels(cv, cv), cv, cv, a0, a1, False)
    a.add_patch(Rectangle((X(iw), r.range_lo), isg - iw, r.range_hi - r.range_lo, fc=ORG, alpha=.13, ec=ORG, lw=1.6, zorder=2))
    a.annotate(f'PAUSE {r.range_min:g} min', (X(iw), r.range_hi), xytext=(0, 8), textcoords='offset points', fontsize=8.5, fontweight='bold', color=ORG, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
    for ax_ in (a, b): ax_.axvline(X(ie), color=SL.INK, lw=.7, ls=':'); ax_.axvline(X(ix), color=SL.MUTE, lw=.7, ls=':')
    a.scatter([X(ie)], [r.entry_px], marker='^' if d == 1 else 'v', s=240, color=SL.INK, edgecolor='white', zorder=16)
    a.annotate('ENTRY', (X(ie), r.entry_px), xytext=(12, 0), textcoords='offset points', fontsize=8.5, fontweight='bold', va='center', bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
    a.hlines(r.stop, X(iw), X(ix), color=SL.DN, lw=1.6, ls=(0, (3, 2)), zorder=12); a.text(X(ix) + 4, r.stop, f'STOP {r.stop:,.2f}', color=SL.DN, fontsize=8, fontweight='bold', va='center')
    a.scatter([X(ix)], [r.exit_px], marker='X', s=170, color=SL.UP if r.usd > 0 else SL.DN, edgecolor='white', zorder=16)
    a.annotate('EXIT', (X(ix), r.exit_px), xytext=(10, 10 * d), textcoords='offset points', fontsize=8.5, fontweight='bold', bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 26)
    every = 2 if len(W) <= 360 else 3
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % every == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    a.set_title(f'{tag} · {"WIN" if r.usd > 0 else "LOSS"} {money(r.usd)} · {r.side.upper()} {int(r.contracts)} MNQ · {pd.Timestamp(day):%b %-d} {r.entry:%H:%M:%S}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    u = d == 1
    txt = [f'1 Major trend {"up (higher highs + higher lows)" if u else "down (lower highs + lower lows)"}, price {"above" if u else "below"} VWAP.',
           f'2 Pause {r.range_start:%H:%M:%S}-{r.signal_time:%H:%M:%S}: range {r.range_lo:,.2f}-{r.range_hi:,.2f}, price trended into it.',
           f'3 Candle {r.signal_time:%H:%M:%S} closes {"above" if u else "below"} the range; delta in its own {"HH/HL" if u else "LH/LL"} trend.',
           f'  {"Buy" if u else "Sell"} next open {r.entry_px:,.2f}. STOP {r.stop:,.2f} (other side of the range): {r.risk_pts:.2f} pts x {int(r.contracts)} MNQ.',
           f'4 Exit: {r.why} {r.exit:%H:%M:%S} at {r.exit_px:,.2f} -> {money(r.usd)}.']
    fig.text(.03, .01, '\n'.join(txt), fontsize=7.2, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.95, top=.95, bottom=.03 + .0118 * len(txt)); p = OUT + f'{tag}_{day}_{r.entry:%H%M%S}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); return p

if __name__ == '__main__':
    A = S.all_days(); T = []
    for d in S.DAYS:
        x = C.run(A[d], 2.5, 36); x['day'] = d; T.append(x)
    T = pd.concat(T); T.to_csv('results/structure_5s/cont/trades_K2.5_W36_all.csv', index=False)
    print(T[['day', 'entry', 'side', 'risk_pts', 'range_min', 'why', 'usd']].to_string())
    w = T.sort_values('usd').iloc[-1]; lo = T.sort_values('usd').iloc[0]
    print(chart(A[w.day], w.day, w, 'A')); print(chart(A[lo.day], lo.day, lo, 'B'))
