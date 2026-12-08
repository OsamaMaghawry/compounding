"""June 1, one-rule test (medium swings): one 5-second chart per 30 minutes with every turning point, VWAP, delta,
every test trade numbered (entry, stop, exits) and the user's own hand trades (DeltaMint replay) marked 'YOU'."""
import os, json, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_comp as S
import sys
SUF = sys.argv[1] if len(sys.argv) > 1 else 'medium'          # e.g. large_late = major trend, agreed item 10 entry
MAJ = SUF.startswith('large')
day = sys.argv[2] if len(sys.argv) > 2 else '2026-06-01'; D = S.all_days()[day]; YOU = '#c2185b'; BLU = '#1f6fd1'
L = pd.read_csv(f'results/structure_5s/one/trades_{day}_' + SUF + '.csv')
for c_ in ('entry', 'exit'): L[c_] = pd.to_datetime(L[c_], utc=True).dt.tz_convert('America/New_York')
T = L.groupby('entry').agg(side=('side', 'first'), entry_px=('entry_px', 'first'), stop=('stop', 'first'), risk=('risk_pts', 'first'), q=('contracts', 'first'),
                           usd=('usd', 'sum'), how=('why', lambda s: '/'.join(s))).reset_index(); T['n'] = np.arange(1, len(T) + 1)
H = pd.read_csv('results/structure_5s/hand/hand_vs_structure.csv'); H = H[H.session == 'RTH']
H['t'] = pd.to_datetime('2026-' + H.entry, format='%Y-%m-%d %H:%M').dt.tz_localize('America/New_York') - pd.Timedelta(seconds=1)  # fill at that 1-min candle close
h, l, cv = D.h.values, D.l.values, D.cvd.values; LP = SL.levels(h, l, (D.c < D.o).values); LD = SL.levels(cv, cv)
OUT = f'results/structure_5s/one/mark_{day}' + ('' if SUF == 'medium' else '_' + SUF) + '/'; os.makedirs(OUT, exist_ok=True)
money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'; paths = []
for k in range(13):
    t0 = pd.Timestamp(f'{day} 09:30', tz='America/New_York') + pd.Timedelta(minutes=30 * k); t1 = t0 + pd.Timedelta(minutes=30)
    a0 = int(np.searchsorted(D.ts.values, t0.to_datetime64())); a1 = int(np.searchsorted(D.ts.values, t1.to_datetime64())) - 1
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda t: int(np.searchsorted(D.ts.values, t.to_datetime64())) - a0
    tr = T[(T.entry >= t0) & (T.entry < t1)]; hy = H[(H.t >= t0) & (H.t < t1)]
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.6, 1.1], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.5, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    if not MAJ: SL.draw(a, LP, h, l, a0, a1, False); SL.draw(b, LD, cv, cv, a0, a1, False)
    else:                                                     # major trend only: its own points, bold, labelled
        col = lambda lab: SL.UP if lab in ('HH', 'HL') else SL.DN if lab else SL.MUTE
        for ax_, LV, hi, lo in ((a, LP, h, l), (b, LD, cv, cv)):
            P, lab = LV[2]; V = [(i, hi[i] if kk == 1 else lo[i], kk) for i, kk in P if a0 - 2000 <= i <= a1 + 2000]
            ax_.plot([v[0] - a0 for v in V], [v[1] for v in V], color=SL.INK, lw=2, zorder=6)
            for i, y, kk in V:
                if a0 <= i <= a1:
                    ax_.scatter([i - a0], [y], s=80, facecolor='white', edgecolor=col(lab[(i, kk)]), lw=2, zorder=10)
                    ax_.annotate(f"{lab[(i, kk)] or ''} {y:,.2f}" if ax_ is a else (lab[(i, kk)] or ''), (i - a0, y), xytext=(0, 6 if kk == 1 else -7), textcoords='offset points', ha='center',
                                 va='bottom' if kk == 1 else 'top', fontsize=7.5, fontweight='bold', color=col(lab[(i, kk)]), zorder=11, bbox=dict(boxstyle='round,pad=.1', fc='white', ec='none', alpha=.8))
    ys = [W.l.min(), W.h.max(), W.vwap.min(), W.vwap.max()]                       # VWAP always on the chart
    a.annotate(f'VWAP {W.vwap.iloc[-1]:,.2f}', (len(W) - 1, W.vwap.iloc[-1]), xytext=(-4, 5), textcoords='offset points', ha='right', fontsize=8.5, fontweight='bold', color=SL.VW, zorder=19, bbox=dict(boxstyle='round,pad=.12', fc='white', ec='none', alpha=.85))
    for r in tr.itertuples():
        d = 1 if r.side == 'long' else -1; ie = X(r.entry); legs = L[L.entry == r.entry]; ix = min(X(legs.exit.max()), len(W) - 1)
        a.hlines(r.stop, ie, max(ix, ie + 6), color=SL.DN, lw=1.3, ls=(0, (3, 2)), zorder=12); ys.append(r.stop)
        a.scatter([ie], [r.entry_px], marker='^' if d == 1 else 'v', s=150, color=SL.INK, edgecolor='white', zorder=16)
        a.annotate(str(r.n), (ie, r.entry_px), xytext=(0, -20 if d == 1 else 13), textcoords='offset points', ha='center', fontsize=10, fontweight='bold', color='white', zorder=17, bbox=dict(boxstyle='circle,pad=.25', fc=BLU, ec='none'))
        for q in legs.itertuples():
            j = X(q.exit)
            if j < len(W): a.scatter([j], [q.exit_px], marker='X', s=100, color=SL.UP if q.usd > 0 else SL.DN, edgecolor='white', zorder=16)
        for ax_ in (a, b): ax_.axvline(ie, color=BLU, lw=.6, ls=':', zorder=1)
    for r in hy.itertuples():
        d = 1 if r.side == 'long' else -1; ie = min(max(X(r.t), 0), len(W) - 1)
        a.scatter([ie], [r.entry_px], marker='*', s=420, color=YOU, edgecolor='white', lw=1, zorder=18)
        a.annotate(f'YOU {r.side}', (ie, r.entry_px), xytext=(0, 16 if d == 1 else -22), textcoords='offset points', ha='center', fontsize=9, fontweight='bold', color=YOU, zorder=18, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
        for ax_ in (a, b): ax_.axvline(ie, color=YOU, lw=1, ls='--', zorder=1)
        ys.append(r.entry_px)
    pad = (max(ys) - min(ys)) * .05; a.set_ylim(min(ys) - pad, max(ys) + pad)
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 2)
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % 2 == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    a.set_title(('MAJOR TREND · ' if MAJ else '') + f'{t0:%b %-d}  {t0:%H:%M}-{t1:%H:%M}  ·  test: {len(tr)} trades {money(tr.usd.sum()) if len(tr) else ""}  ·  you: {len(hy)}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    vat = lambda t: D.vwap.values[int(np.searchsorted(D.ts.values, t.to_datetime64()))]
    lines = ['#   time      side   stop pts  from VWAP  exits                  result'] + [f'{r.n:<3} {r.entry:%H:%M:%S}  {r.side:<5}  {r.risk:>7.2f}  {r.entry_px - vat(r.entry):>+8.1f}   {r.how:<22} {money(r.usd):>6}' for r in tr.itertuples()]
    lines += [f'YOU {r.t:%H:%M:%S}  {r.side:<5}  entry {r.entry_px:,.2f}  exit {r.exit} {r.exit_px:,.2f}  {money(r.usd)}' for r in hy.itertuples()]
    if not len(tr) and not len(hy): lines.append('no trades in this window')
    lines.append('Blue number = test entry, X = exit, dashed red = stop. Pink star = YOUR entry. Yellow = VWAP.')
    fig.text(.03, .008, '\n'.join(lines), fontsize=7, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.96, top=.955, bottom=.03 + .0112 * len(lines))
    p = OUT + f'{k + 1:02d}_{t0:%H%M}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); paths.append(p)
print('\n'.join(paths))
