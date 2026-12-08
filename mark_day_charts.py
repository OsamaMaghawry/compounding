"""Charts to mark: one 5-second chart per 30 minutes of a day, every turning point, VWAP, delta, and every trade of the
combined test numbered (entry, stop, exit). Usage: python mark_day_charts.py 2026-06-26"""
import os, sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL
day = sys.argv[1] if len(sys.argv) > 1 else '2026-06-26'
B = pd.read_csv('results/structure_5s/nq_5s_2026-06-24_30.csv.gz'); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str); D = B[B.gday == day].reset_index(drop=True)
T = pd.read_csv('results/structure_5s/next5b/combined_trades.csv'); T = T[T.day == day].reset_index(drop=True)
T['entry'] = pd.to_datetime(T.entry, utc=True).dt.tz_convert('America/New_York'); T['exit'] = pd.to_datetime(T.exit, utc=True).dt.tz_convert('America/New_York'); T['n'] = np.arange(1, len(T) + 1)
h, l, cv = D.h.values, D.l.values, D.cvd.values; LP = SL.levels(h, l, (D.c < D.o).values); LD = SL.levels(cv, cv)
OUT = f'results/structure_5s/next5b/mark_{day}/'; os.makedirs(OUT, exist_ok=True)
money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'; paths = []
for k in range(13):
    t0 = pd.Timestamp(f'{day} 09:30', tz='America/New_York') + pd.Timedelta(minutes=30 * k); t1 = t0 + pd.Timedelta(minutes=30)
    a0 = int(np.searchsorted(D.ts.values, t0.to_datetime64())); a1 = int(np.searchsorted(D.ts.values, t1.to_datetime64())) - 1
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda t: int(np.searchsorted(D.ts.values, t.to_datetime64())) - a0
    tr = T[(T.entry >= t0) & (T.entry < t1)]
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.6, 1.1], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.5, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4, label='VWAP'); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    SL.draw(a, LP, h, l, a0, a1, False); SL.draw(b, LD, cv, cv, a0, a1, False)
    ys = [W.l.min(), W.h.max()]
    for r in tr.itertuples():
        d = 1 if r.side == 'long' else -1; ie = X(r.entry); ix = min(X(r.exit), len(W) - 1)
        ep = D.o.values[a0 + ie] if 0 <= ie < len(W) else np.nan; stop = ep - d * r.risk
        xp = D.o.values[a0 + ix] if r.why == 'components turned' else (stop if r.why == 'stop' else D.c.values[a0 + ix])
        a.hlines(stop, ie, ix, color=SL.DN, lw=1.2, ls=(0, (3, 2)), zorder=12)
        a.scatter([ie], [ep], marker='^' if d == 1 else 'v', s=150, color=SL.INK, edgecolor='white', zorder=16)
        a.annotate(str(r.n), (ie, ep), xytext=(0, -20 if d == 1 else 13), textcoords='offset points', ha='center', fontsize=10, fontweight='bold', color='white', zorder=17,
                   bbox=dict(boxstyle='circle,pad=.25', fc='#1f6fd1', ec='none'))
        a.scatter([ix], [xp], marker='X', s=110, color=SL.UP if r.usd > 0 else SL.DN, edgecolor='white', zorder=16); ys += [stop]
        for ax_ in (a, b): ax_.axvline(ie, color='#1f6fd1', lw=.6, ls=':', zorder=1)
    pad = (max(ys) - min(ys)) * .05; a.set_ylim(min(ys) - pad, max(ys) + pad)
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 2)
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % 2 == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk], rotation=0)
    a.set_title(f'{pd.Timestamp(day):%b %-d}  {t0:%H:%M}-{t1:%H:%M}  ·  {len(tr)} trades {money(tr.usd.sum()) if len(tr) else ""}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    lines = ['#   time      side   stop pts  exit (why)                 result'] + [f'{r.n:<3} {r.entry:%H:%M:%S}  {r.side:<5}  {r.risk:>7.2f}  {r.exit:%H:%M:%S} {"(" + r.why + ")":<20} {money(r.usd):>6}' for r in tr.itertuples()]
    if not len(tr): lines.append('no trades in this window')
    lines.append('Triangle = entry, X = exit (green win / red loss), dashed red = stop. Yellow = VWAP.')
    fig.text(.03, .008, '\n'.join(lines), fontsize=7, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.96, top=.955, bottom=.03 + .0112 * len(lines))
    p = OUT + f'{k + 1:02d}_{t0:%H%M}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); paths.append(p)
print('\n'.join(paths)); print(T[['n', 'entry', 'side', 'risk', 'why', 'usd']].to_string(index=False))
