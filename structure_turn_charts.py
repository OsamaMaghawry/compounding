"""Charts of trades from structure_turn.py: every turning point, the top/bottom, the shelf, delta's shelf, entry, stop, exits."""
import sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_turn as S
OUT = S.OUT + 'charts/'; import os; os.makedirs(OUT, exist_ok=True); PURP, ORG = '#6d3fd8', '#e07b00'
B = S.load(); money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'


def chart(day, entry_hhmmss, tag=''):
    D = B[B.gday == day].reset_index(drop=True); h, l, cv = D.h.values, D.l.values, D.cvd.values
    T = pd.read_csv(S.OUT + f'trades_{day}.csv')
    for col in ('entry', 'exit', 'top_time', 'shelf_time', 'dshelf_time', 'signal_time'): T[col] = pd.to_datetime(T[col], utc=True).dt.tz_convert('America/New_York')
    legs = T[T.entry.dt.strftime('%H:%M:%S') == entry_hhmmss]; r = legs.iloc[0]; d = 1 if r.side == 'long' else -1
    at = lambda t: int(np.nonzero((D.ts == t).values)[0][0])
    ie, ik, ish, ids, isg = at(r.entry), at(r.top_time), at(r.shelf_time), at(r.dshelf_time), at(r.signal_time); xs = [at(x) for x in legs.exit]; ix = max(xs)
    a0 = max(min(ish, ids) - 30, 0); a1 = min(max(ix, ie + 60) + 30, len(D) - 1)
    if a1 - a0 > 420: a1 = a0 + 420
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda i: i - a0
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.5, 1.2], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.6, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    SL.draw(a, SL.levels(h, l, (D.c < D.o).values), h, l, a0, a1, False); SL.draw(b, SL.levels(cv, cv), cv, cv, a0, a1, False)
    a.scatter([X(ik)], [r.top_px], s=420, facecolor='none', edgecolor=PURP, lw=2.6, zorder=14)
    a.annotate(f'{"TOP" if d == -1 else "BOTTOM"} {r.top_px:,.2f}', (X(ik), r.top_px), xytext=(0, 20 if d == -1 else -26), textcoords='offset points', ha='center', fontsize=9, fontweight='bold', color=PURP, zorder=15,
               bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
    a.hlines(r.shelf_px, X(ish), X(isg) + 8, color=ORG, lw=2.2, zorder=13)
    a.annotate(f'SHELF {r.shelf_px:,.2f}', (X(ish), r.shelf_px), xytext=(-4, -14 if d == -1 else 8), textcoords='offset points', ha='right', fontsize=8.5, fontweight='bold', color=ORG, zorder=15,
               bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
    b.hlines(r.dshelf, X(ids), X(isg) + 8, color=ORG, lw=2.2, zorder=13); b.annotate(f'delta shelf {r.dshelf:,.0f}', (X(ids), r.dshelf), xytext=(-4, -12 if d == -1 else 6), textcoords='offset points', ha='right', fontsize=8, fontweight='bold', color=ORG,
               bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
    b.axvline(X(ie), color=SL.INK, lw=.8, ls=':'); a.axvline(X(ie), color=SL.INK, lw=.6, ls=':')
    a.scatter([X(ie)], [r.entry_px], marker='^' if d == 1 else 'v', s=220, color=SL.INK, edgecolor='white', zorder=16)
    tgt = r.entry_px + d * r.risk_pts
    a.hlines(r.stop, X(ie), X(ix), color=SL.DN, lw=1.8, ls=(0, (3, 2)), zorder=12); a.text(X(ix) + 2, r.stop, f'STOP {r.stop:,.2f}', color=SL.DN, fontsize=8, fontweight='bold', va='center')
    a.hlines(tgt, X(ie), X(ix), color=SL.UP, lw=1.6, ls=(0, (3, 2)), zorder=12); a.text(X(ix) + 2, tgt, f'1R {tgt:,.2f}', color=SL.UP, fontsize=8, fontweight='bold', va='center')
    for (_, q), j in zip(legs.iterrows(), xs):
        if j <= a1: a.scatter([X(j)], [q.exit_px], marker='X', s=140, color=SL.UP if q.usd > 0 else SL.DN, edgecolor='white', zorder=16)
    lo_, hi_ = min(W.l.min(), r.stop, tgt), max(W.h.max(), r.stop, tgt); pad = (hi_ - lo_) * .07; a.set_ylim(lo_ - pad, hi_ + pad)
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 22)
    every = 1 if len(W) <= 240 else 2
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % every == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    tot = legs.usd.sum(); a.set_title(f'{tag}{"WIN" if tot > 0 else "LOSS"} {money(tot)} · {r.side.upper()} {r.contracts} MNQ · {pd.Timestamp(day):%b %-d} {r.entry:%H:%M:%S}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    w = 'top' if d == -1 else 'bottom'
    txt = [f'1 {w.upper()} {r.top_px:,.2f} at {r.top_time:%H:%M:%S}: the {"highest" if d == -1 else "lowest"} point since the last major {"low" if d == -1 else "high"}.',
           f'2 SHELF {r.shelf_px:,.2f} = last intermediate {"low" if d == -1 else "high"} before the {w} ({r.shelf_time:%H:%M:%S}).',
           f'3 Candle {r.signal_time:%H:%M:%S} closes {"below" if d == -1 else "above"} the shelf, price {"below" if d == -1 else "above"} VWAP, and delta',
           f'  broke its own shelf {r.dshelf:,.0f} ({r.dshelf_time:%H:%M:%S}). {"Sell" if d == -1 else "Buy"} next open {r.entry_px:,.2f}.',
           f'4 STOP {r.stop:,.2f} (1 tick past the {w}): {r.risk_pts:.1f} pts x {r.contracts} MNQ = ${r.risk_pts * r.contracts * 2:,.0f} risk.',
           f'5 Contract 1 at 1R; contract 2 until a new MAJOR {"high" if d == -1 else "low"} forms and breaks.']
    for _, q in legs.iterrows(): txt.append(f'  c{q.leg}: {q.why} {q.exit:%H:%M:%S} at {q.exit_px:,.2f} -> {money(q.usd)}')
    fig.text(.03, .01, '\n'.join(txt), fontsize=7.2, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.95, top=.95, bottom=.03 + .0118 * len(txt)); p = OUT + f'{day}_{entry_hhmmss.replace(":", "")}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); return p


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        day, tm = arg.split('@'); print(chart(day, tm))
