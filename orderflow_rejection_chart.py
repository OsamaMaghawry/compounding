"""Chart one session of the rejection model: price with the levels, delta candles with its trend, the trades.
usage: REJ_ZONE=25 REJ_CONF=2 python3 orderflow_rejection_chart.py 2026-11-02 [tag]"""
import os, sys
os.environ.setdefault('ONLY', sys.argv[1])
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import orderflow_rejection as R
ses = sys.argv[1]; tag = sys.argv[2] if len(sys.argv) > 2 else ''
trades, b = R.simulate(ses); st = R.S.state(b); x = np.arange(len(b)); idx = {t: i for i, t in enumerate(b.ts)}
fig, ax = plt.subplots(2, 1, figsize=(20, 11), sharex=True, gridspec_kw=dict(height_ratios=[3, 2], hspace=0.05))
def candles(a, o, h, l, c):
    col = np.where(c >= o, '#26a69a', '#ef5350'); a.vlines(x, l, h, color=col, lw=0.8)
    a.bar(x, np.abs(c - o) + 1e-9, bottom=np.minimum(o, c), color=col, width=0.7, lw=0)
candles(ax[0], b.o.values, b.h.values, b.l.values, b.c.values)
candles(ax[1], b.co.values, b.ch.values, b.cl.values, b.cc.values)
for v, colr in ((1, '#2e7d32'), (-1, '#c62828')):
    ax[1].fill_between(x, 0, 1, where=st['dtr'] == v, transform=ax[1].get_xaxis_transform(), color=colr, alpha=0.1, lw=0, step='mid')
ax[0].plot(x, b.vwap, color='#ff9800', lw=1.6, label='VWAP')
m = R._mas.reindex(np.array([int(t.timestamp()) for t in b.ts]) - 120)
ma = np.array([R.ma_cluster(r) for r in m.values])
ax[0].plot(x, ma, 'o', ms=2.5, color='#7b1fa2', label=f'MA cluster ({R.MA_N}+ MAs within {R.MA_W:.0f} pts)')
lo, hi = b.l.min() - 30, b.h.max() + 30
for k, v in R.day_levels(ses).items():
    if lo <= v <= hi:
        ax[0].axhline(v, color='#1565c0' if 'p' in k[:1] or k == 'onpoc' else '#555', ls='--', lw=1, alpha=0.7)
        ax[0].annotate(k.upper(), (len(b) + 1, v), fontsize=8, va='center', color='#1565c0')
rows = []
for k, t in enumerate(trades, 1):
    i, j = idx[pd.Timestamp(t['entry'])], idx.get(pd.Timestamp(t['exit']), len(b) - 1); d = t['side']
    ax[0].annotate(f"{'BUY' if d == 1 else 'SELL'} #{k}", (i, b.l[i] - 15 if d == 1 else b.h[i] + 15), ha='center',
                   color='#1b7f3b' if d == 1 else '#c62828', weight='bold', fontsize=10)
    ax[0].axhspan(t['lvl'] - R.ZONE_W, t['lvl'] + R.ZONE_W, xmin=(i - 8 + 2) / (len(b) + 10), xmax=(i + 2) / (len(b) + 10), color='#ffd54f', alpha=0.5)
    ax[0].hlines(t['e'] - d * t['risk'], i, j, colors='#c62828', linestyles='--')
    xp = t['e'] + d * (t['pnl'] + R.COST)
    ax[0].plot(j, xp, 'o', ms=9, mfc='#1b7f3b' if t['pnl'] > 0 else '#c62828', mec='white')
    rows.append(f"#{k} {'BUY ' if d == 1 else 'SELL'} {pd.Timestamp(t['entry']).strftime('%H:%M')} at {t['e']:.2f}, stop {t['e'] - d * t['risk']:.2f} "
                f"({t['risk']:.1f} pts), exit {pd.Timestamp(t['exit']).strftime('%H:%M')} {t['why']} = {t['pnl']:+.1f} pts / ${2 * t['pnl']:+.0f} MNQ   "
                f"[{t['kind']}: {t['reason']}]")
ax[0].legend(loc='upper left', fontsize=9)
tot = sum(t['pnl'] for t in trades)
ax[0].set_title(f"NQ {ses} | rejection at levels, delta confirms ({R.DELTA}), zone = {R.CONF}+ levels within {R.ZONE_W:.0f} pts, 2-min | "
                f"{len(trades)} trades {2 * tot:+.0f} $/MNQ", loc='left', fontsize=12)
ax[1].set_title('Cumulative delta (from 9:30). Background = delta trend (labels): green up / red down', loc='left', fontsize=10)
ticks = [i for i in x if b.hm[i] % 30 == 0]; ax[1].set_xticks(ticks); ax[1].set_xticklabels([f'{b.hm[i] // 60}:{b.hm[i] % 60:02d}' for i in ticks])
ax[1].set_xlim(-2, len(b) + 8)
for a in ax: a.grid(alpha=0.2)
fig.text(0.01, 0.005, '\n'.join(rows), fontsize=9, family='monospace', va='bottom')
fig.subplots_adjust(left=0.04, right=0.97, top=0.96, bottom=0.05 + 0.018 * len(rows))
out = f'results/orderflow/rejection/charts/rej_{ses}{tag}.png'; os.makedirs(os.path.dirname(out), exist_ok=True); fig.savefig(out, dpi=100); print(out); print('\n'.join(rows))
