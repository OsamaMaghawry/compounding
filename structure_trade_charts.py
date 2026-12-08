"""Charts of trades from structure_trade.run2 (major setup, intermediate entry, contract 2 trails intermediate points)."""
import sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL
OUT = 'results/structure_5s/trades/'
B = pd.read_csv('results/structure_5s/nq_5s_2026-06-01_02.csv.gz'); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str)


def chart(day, T, n_fig):
    D = B[B.gday == day].reset_index(drop=True); LVp = SL.levels(D.h.values, D.l.values, (D.c < D.o).values); cv = D.cvd.values; LVd = SL.levels(cv, cv)
    r = T.iloc[0]; d = 1 if r.side == 'long' else -1
    ie = int(np.nonzero((D.ts == r.entry).values)[0][0]); isw = int(np.nonzero((D.ts == r.swing_time).values)[0][0]); ix = max(int(np.nonzero((D.ts == x).values)[0][0]) for x in T.exit)
    a0 = max(min(isw, ie) - 36, 0); a1 = min(max(ix, ie + 24) + 12, len(D) - 1)
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); o, h, l, c = W.o.values, W.h.values, W.l.values, W.c.values
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.6, 1.4], hspace=.05))
    up = c >= o
    a.vlines(x, l, h, color=np.where(up, SL.UP, SL.DN), lw=.8, zorder=3); a.bar(x, np.maximum(abs(c - o), .25), bottom=np.minimum(o, c), width=.6, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2.2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.2, zorder=4)
    SL.draw(a, LVp, D.h.values, D.l.values, a0, a1, False); SL.draw(b, LVd, cv, cv, a0, a1, False)
    e = r.entry_px; risk = r.risk_pts; X = lambda i: i - a0
    a.hlines(r.stop, X(ie), X(ix), color=SL.DN, lw=1.6, ls=(0, (3, 2)), zorder=12); a.text(len(W) + 1, r.stop, f'stop\n{r.stop:,.2f}', color=SL.DN, fontsize=7.5, va='center', fontweight='bold')
    for m, lab in ((1, '1R'), (1.5, '1.5R')):
        a.hlines(e + d * m * risk, X(ie), X(ix), color=SL.UP, lw=1.2, ls=(0, (3, 2)), zorder=12); a.text(len(W) + 1, e + d * m * risk, lab, color=SL.UP, fontsize=7.5, va='center', fontweight='bold')
    a.scatter([X(ie)], [e], marker='^' if d == 1 else 'v', s=170, color=SL.INK, edgecolor='white', zorder=13)
    tot = T.usd.sum(); lines = []
    for _, q in T.iterrows():
        j = int(np.nonzero((D.ts == q.exit).values)[0][0]); a.scatter([X(j)], [q.exit_px], marker='X', s=110, color=SL.UP if q.usd > 0 else SL.DN, edgecolor='white', zorder=13)
        lines.append(f'contract {q.leg}: {q.why} at {q.exit:%H:%M:%S} {q.exit_px:,.2f} -> {"+" if q.usd > 0 else "-"}${abs(q.usd):,.0f}')
    sw = D.h.values[isw] if d == -1 else D.l.values[isw]; a.scatter([X(isw)], [sw], s=320, facecolor='none', edgecolor=SL.PUR, lw=2.2, zorder=12)
    a.annotate('setup swing', (X(isw), sw), xytext=(0, 18 if d == -1 else -22), textcoords='offset points', ha='center', color=SL.PUR, fontsize=8, fontweight='bold')
    for ax_, lo_, hi_ in ((a, min(l.min(), r.stop), max(h.max(), r.stop)), (b, W.cvd.min(), W.cvd.max())):
        pad = (hi_ - lo_) * .1; ax_.set_ylim(lo_ - pad, hi_ + pad)
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s in ('top', 'right', 'left'): ax_.spines[s].set_visible(False)
    b.set_xlim(-2, len(W) + 9); b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8)
    every = 1 if len(W) <= 150 else 2 if len(W) <= 300 else 5
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % every == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    a.set_title(f'{"WIN" if tot > 0 else "LOSS"} {"+" if tot > 0 else "-"}${abs(tot):,.0f} · {r.side.upper()} {r.contracts} MNQ · {r.entry:%a %b %-d %H:%M:%S}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=12)
    txt = [f'{r.side.upper()} {"below" if d == -1 else "above"} VWAP. Setup swing (purple ring) = major {"lower high" if d == -1 else "higher low"};',
           f'delta\'s intermediate {"highs" if d == -1 else "lows"} also {"falling" if d == -1 else "rising"}. Entry on the intermediate break at {e:,.2f}.',
           f'Risk {risk:.1f} pts x {r.contracts} MNQ = ${risk * r.contracts * 2:,.0f}. Contract 1 target 1R; contract 2 trails the intermediate points.'] + lines
    fig.text(.03, .012, '\n'.join(txt), fontsize=7.6, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.13, right=.9, top=.95, bottom=.04 + .0125 * len(txt)); p = OUT + f'trade_{n_fig:02d}_{day}_{r.entry:%H%M%S}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); return p


if __name__ == '__main__':
    n = 0
    for day in ('2026-06-01', '2026-06-02'):
        T = pd.read_csv(OUT + f'major_trades_{day}_minor.csv')
        for col in ('entry', 'exit', 'swing_time'): T[col] = pd.to_datetime(T[col], utc=True).dt.tz_convert('America/New_York')
        T = T[T.entry.dt.strftime('%H:%M') < '12:00']; groups = [g for _, g in T.groupby('entry')]
        for g in groups[:4]: n += 1; print(chart(day, g.reset_index(drop=True), n))
