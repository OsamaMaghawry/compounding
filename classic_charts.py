"""Half-hour 5-second charts of the CLASSIC test for one day: the swings the test sees (price and delta), VWAP, every
test trade (entry, stop, exits) and the user's own trades if any. Usage: python classic_charts.py 2026-06-02"""
import os, sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_classic as C
day = sys.argv[1]; D = C.all_days()[day]; h, l, cv = D.h.values, D.l.values, D.cvd.values
tp, td = C.thresholds(D); P = C.zigzag(h, l, tp); Q = C.zigzag(cv, cv, td)
L = pd.read_csv('results/structure_5s/classic/trades_all.csv'); L = L[L.day == day]
for k in ('entry', 'exit'): L[k] = pd.to_datetime(L[k], utc=True).dt.tz_convert('America/New_York')
T = L.groupby('entry').agg(side=('side', 'first'), entry_px=('entry_px', 'first'), stop=('stop', 'first'), risk=('risk_pts', 'first'), vw=('from_vwap', 'first'),
                           usd=('usd', 'sum'), how=('why', lambda s: '/'.join(s))).reset_index(); T['n'] = np.arange(1, len(T) + 1)
H = pd.read_csv('results/structure_5s/hand/hand_vs_structure.csv'); H = H[H.session == 'RTH']
H['t'] = pd.to_datetime('2026-' + H.entry, format='%Y-%m-%d %H:%M').dt.tz_localize('America/New_York') - pd.Timedelta(seconds=1)
OUT = f'results/structure_5s/classic/charts_{day}/'; os.makedirs(OUT, exist_ok=True); YOU, BLU = '#c2185b', '#1f6fd1'
money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'

def labels(S, hi, lo):
    out, last = {}, {1: None, -1: None}
    for i, k, _ in S:
        y = hi[i] if k == 1 else lo[i]; p = last[k]
        out[i, k] = '' if p is None else (('HH' if y > p else 'LH') if k == 1 else ('HL' if y > p else 'LL')); last[k] = y
    return out

LBp, LBd = labels(P, h, l), labels(Q, cv, cv); col = lambda lab: SL.UP if lab in ('HH', 'HL') else SL.DN if lab else SL.MUTE
for k in range(13):
    t0 = pd.Timestamp(f'{day} 09:30', tz='America/New_York') + pd.Timedelta(minutes=30 * k); t1 = t0 + pd.Timedelta(minutes=30)
    a0 = int(np.searchsorted(D.ts.values, t0.to_datetime64())); a1 = int(np.searchsorted(D.ts.values, t1.to_datetime64())) - 1
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda t: int(np.searchsorted(D.ts.values, t.to_datetime64())) - a0
    tr = T[(T.entry >= t0) & (T.entry < t1)]; hy = H[(H.t >= t0) & (H.t < t1)]
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.6, 1.1], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.5, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    a.annotate(f'VWAP {W.vwap.iloc[-1]:,.2f}', (len(W) - 1, W.vwap.iloc[-1]), xytext=(-4, 5), textcoords='offset points', ha='right', fontsize=8.5, fontweight='bold', color=SL.VW, zorder=19, bbox=dict(boxstyle='round,pad=.12', fc='white', ec='none', alpha=.85))
    for ax_, S_, hi, lo, LB, big in ((a, P, h, l, LBp, True), (b, Q, cv, cv, LBd, False)):
        V = [(i, hi[i] if kk == 1 else lo[i], kk) for i, kk, _ in S_ if a0 - 3000 <= i <= a1 + 3000]
        ax_.plot([v[0] - a0 for v in V], [v[1] for v in V], color=SL.INK, lw=1.8, zorder=6)
        for i, y, kk in V:
            if a0 <= i <= a1:
                lab = LB[i, kk]; ax_.scatter([i - a0], [y], s=60 if big else 30, facecolor='white', edgecolor=col(lab), lw=1.8, zorder=10)
                ax_.annotate(f'{lab} {y:,.2f}' if big else lab, (i - a0, y), xytext=(0, 6 if kk == 1 else -7), textcoords='offset points', ha='center', va='bottom' if kk == 1 else 'top',
                             fontsize=7 if big else 5.5, fontweight='bold', color=col(lab), zorder=11, bbox=dict(boxstyle='round,pad=.1', fc='white', ec='none', alpha=.8) if big else None)
    ys = [W.l.min(), W.h.max(), W.vwap.min(), W.vwap.max()]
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
        ie = min(max(X(r.t), 0), len(W) - 1); a.scatter([ie], [r.entry_px], marker='*', s=420, color=YOU, edgecolor='white', lw=1, zorder=18)
        a.annotate(f'YOU {r.side}', (ie, r.entry_px), xytext=(0, 16), textcoords='offset points', ha='center', fontsize=9, fontweight='bold', color=YOU, zorder=18)
        ys.append(r.entry_px)
    pad = (max(ys) - min(ys)) * .05; a.set_ylim(min(ys) - pad, max(ys) + pad); a.set_xlim(-2, len(W) + 2)
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8)
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % 2 == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    a.set_title(f'CLASSIC TEST · {t0:%b %-d}  {t0:%H:%M}-{t1:%H:%M}  ·  {len(tr)} trades {money(tr.usd.sum()) if len(tr) else ""}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    lines = ['#   time      side   stop pts  from VWAP  exits                            result'] + [f'{r.n:<3} {r.entry:%H:%M:%S}  {r.side:<5}  {r.risk:>7.2f}  {r.vw:>+8.1f}   {r.how:<32} {money(r.usd):>6}' for r in tr.itertuples()]
    if not len(tr): lines.append('no trades in this window')
    lines.append('Black line = the swings the test sees (each move >= 1 x 1-min ATR). Blue = test entry, X = exit,')
    lines.append('dashed red = stop. Yellow = VWAP. Delta panel: delta swings the test sees.')
    fig.text(.03, .008, '\n'.join(lines), fontsize=6.8, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.96, top=.955, bottom=.03 + .0112 * len(lines))
    fig.savefig(OUT + f'{k + 1:02d}_{t0:%H%M}.png', facecolor='white'); plt.close(fig)
print(OUT)
