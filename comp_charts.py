"""Step-by-step charts for the components test (intermediate components, exit when the components turn)."""
import os, sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_comp as S
OUT = 'results/structure_5s/comp/charts/'; os.makedirs(OUT, exist_ok=True); PURP, ORG, BLU = '#6d3fd8', '#e07b00', '#1f6fd1'
money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'


def chart(D, day, hhmmss, tag='', lv='int'):
    T = S.run(D, lv, 'trail'); h, l, cv = D.h.values, D.l.values, D.cvd.values
    legs = T[T.entry.dt.strftime('%H:%M:%S') == hhmmss]; r = legs.iloc[0]; d = 1 if r.side == 'long' else -1
    at = lambda t: int(np.nonzero((D.ts == t).values)[0][0])
    ie, ik, ilh, isw, isg = at(r.entry), at(r.top_time), at(r.LH_time), at(r.low_time), at(r.signal_time); xs = [at(x) for x in legs.exit]; ix = max(xs)
    a0 = max(ik - 60, 0); a1 = min(ix + 30, len(D) - 1)
    if a1 - a0 > 520: a1 = a0 + 520
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda i: i - a0
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.5, 1.2], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.6, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    SL.draw(a, SL.levels(h, l, (D.c < D.o).values), h, l, a0, a1, False); SL.draw(b, SL.levels(cv, cv), cv, cv, a0, a1, False)
    def tagpt(i, y, txt, col, below):
        a.scatter([X(i)], [y], s=430, facecolor='none', edgecolor=col, lw=2.6, zorder=14)
        a.annotate(txt, (X(i), y), xytext=(0, -26 if below else 20), textcoords='offset points', ha='center', fontsize=8.5, fontweight='bold', color=col, zorder=15,
                   bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
    tagpt(ik, r.top, f'1 END OF BLACK MOVE {r.top:,.2f}', PURP, d == 1)
    tagpt(isw, r.low, f'2 {"LOW" if d == -1 else "HIGH"} {r.low:,.2f}', ORG, d == -1)
    tagpt(ilh, r.LH, f'3 {"LOWER HIGH" if d == -1 else "HIGHER LOW"}', PURP, d == 1)
    a.hlines(r.low, X(isw), X(isg) + 6, color=ORG, lw=2, ls='--', zorder=13)
    b.scatter([X(isw)], [cv[isw]], s=200, facecolor='none', edgecolor=ORG, lw=2.2, zorder=14); b.hlines(cv[isw], X(isw), X(isg) + 6, color=ORG, lw=1.8, ls='--', zorder=13)
    for ax_ in (a, b): ax_.axvline(X(ie), color=SL.INK, lw=.7, ls=':'); ax_.axvline(X(ix), color=SL.MUTE, lw=.7, ls=':')
    a.scatter([X(ie)], [r.entry_px], marker='^' if d == 1 else 'v', s=240, color=SL.INK, edgecolor='white', zorder=16)
    a.annotate('4 ENTRY', (X(ie), r.entry_px), xytext=(12, 0), textcoords='offset points', fontsize=8.5, fontweight='bold', color=SL.INK, va='center', zorder=16, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
    a.hlines(r.stop, X(ie), X(ix), color=SL.DN, lw=1.6, ls=(0, (3, 2)), zorder=12); a.text(X(ix) + 4, r.stop, f'STOP {r.stop:,.2f}', color=SL.DN, fontsize=8, fontweight='bold', va='center')
    for (_, q), j in zip(legs.iterrows(), xs):
        a.scatter([X(j)], [q.exit_px], marker='X', s=170, color=SL.UP if q.usd > 0 else SL.DN, edgecolor='white', zorder=16)
    a.annotate('5 EXIT', (X(ix), legs.exit_px.iloc[-1]), xytext=(10, -14 if d == -1 else 10), textcoords='offset points', fontsize=8.5, fontweight='bold', color=SL.INK, zorder=16, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
    lo_, hi_ = min(W.l.min(), r.stop), max(W.h.max(), r.stop); pad = (hi_ - lo_) * .06; a.set_ylim(lo_ - pad, hi_ + pad)
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 26)
    every = 1 if len(W) <= 240 else 2
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % every == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    tot = legs.usd.sum(); a.set_title(f'{tag}{"WIN" if tot > 0 else "LOSS"} {money(tot)} · {r.side.upper()} {r.contracts} MNQ · {pd.Timestamp(day):%b %-d} {r.entry:%H:%M:%S}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    hi, lo = ('high', 'low') if d == -1 else ('low', 'high')
    txt = [f'1 The black move ends at {r.top:,.2f} ({r.top_time:%H:%M:%S}): its {"highest" if d == -1 else "lowest"} point.',
           f'2 The components turn: {lo} {r.low:,.2f} ({r.low_time:%H:%M:%S}), then',
           f'3 a {"lower high" if d == -1 else "higher low"} {r.LH:,.2f} ({r.LH_time:%H:%M:%S}).',
           f'4 Candle {r.signal_time:%H:%M:%S} closes {"below" if d == -1 else "above"} {r.low:,.2f}, price {"below" if d == -1 else "above"} VWAP, delta past its',
           f'  value at point 2. {"Sell" if d == -1 else "Buy"} next open {r.entry_px:,.2f}. STOP {r.stop:,.2f} (past point 3):',
           f'  {r.risk_pts:.2f} pts x {r.contracts} MNQ = ${r.risk_pts * r.contracts * 2:,.0f} risk.',
           f'5 Stay in while the components keep making {"lower highs" if d == -1 else "higher lows"}; exit on the first close',
           f'  {"above the newest component high" if d == -1 else "below the newest component low"} (components turned).']
    for _, q in legs.iterrows(): txt.append(f'  c{q.leg}: {q.why} {q.exit:%H:%M:%S} at {q.exit_px:,.2f} -> {money(q.usd)}')
    fig.text(.03, .01, '\n'.join(txt), fontsize=7.2, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.95, top=.95, bottom=.03 + .0118 * len(txt)); p = OUT + f'{tag.strip(" ·") or "t"}_{day}_{hhmmss.replace(":", "")}.png'
    fig.savefig(p, facecolor='white'); plt.close(fig); return p
