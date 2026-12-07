"""Best runner versions: equity curves + trades that rode the trend (phone layout)."""
import textwrap, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
from ema_trend_model import bars, ema
from ema_runner import run
OUT = 'results/atr_band/ema_runner/'
INK, MUTE, GRID, UP, DN, VW = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#257de0'
# key, fast, slow, loc, pb, act, exit, cap, daylim, label, colour
PICKS = [('A', 5, 20, 'deep3', 'fast', 'r2+v', 'split:cross', 1.5, True, 'Half at 2R + runner until EMAs cross (steadiest)', '#1d7a3a'),
         ('B', 5, 20, 'deep3', 'fast', 'r2+v', 'run:slow', 3.0, True, 'Full runner until a close back through the slow EMA', '#8a5cf6'),
         ('C', 3, 9, 'above|deep3', 'fast', 'r2', 'run:ch3', 1.5, False, 'Full runner, 3-ATR trailing stop, more trades', '#e07b00')]
B2 = bars(2)
T = {p[0]: run(B2, *p[1:9]).sort_values('entry').reset_index(drop=True) for p in PICKS}
for k, t in T.items(): t.to_csv(OUT + f'trades_{k}.csv', index=False)
fig, ax = plt.subplots(figsize=(7.2, 7.5), dpi=200)
for p in PICKS:
    t = T[p[0]]; d = t.groupby('day').usd.sum().cumsum(); x = pd.to_datetime(d.index); e = t.usd.cumsum(); dd = (e.cummax().clip(lower=0) - e).max()
    ax.step(x, d.values, where='post', color=p[10], lw=2, label=f'{p[0]}  {p[9]}\n    {len(t)} trades, {(t.R > 0).mean():.0%} win, ${t.usd.sum():+,.0f}, max DD −${dd:,.0f}, best {t.R.max():.1f}R')
    ax.text(x[-1], d.values[-1], f' {p[0]}', color=p[10], fontweight='bold', va='center', fontsize=11)
ax.axhline(0, color='#999', lw=.8)
ax.set_title('EMA trend with runner exits, 2-min bars\nJun 8 – Dec 4 2026, $250 risk per trade', loc='left', fontsize=12.5, fontweight='bold', color=INK)
ax.legend(loc='upper left', frameon=False, fontsize=8)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'${v:,.0f}'))
for s in ('top', 'right'): ax.spines[s].set_visible(False)
ax.grid(axis='y', color=GRID); fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(OUT + 'equity_runner.png', facecolor='white'); plt.close(fig)


def candles(a, x, o, h, l, c):
    for xi, oo, hh, ll, cc in zip(x, o, h, l, c):
        col = UP if cc >= oo else DN
        a.plot([xi, xi], [ll, hh], color=col, lw=1, zorder=3)
        a.add_patch(plt.Rectangle((xi - .33, min(oo, cc)), .66, max(abs(cc - oo), (hh - ll) * .02 + 1e-6), color=col, zorder=4))


def chart(p, r, num):
    S = B2[B2.day == r.day].reset_index(drop=True)
    i = int(np.nonzero((S.ts == r.entry).values)[0][0]); v = int(np.nonzero((S.ts == r.exit).values)[0][0])
    lo, hi = max(0, i - 40), min(len(S) - 1, v + 15); sl = slice(lo, hi + 1); x = np.arange(lo, hi + 1)
    pf, ps = ema(S.c, p[1]).values, ema(S.c, p[2]).values; df, ds = ema(S.cd, p[1]).values, ema(S.cd, p[2]).values
    act = (S.rng60.values >= 2 * S.rng60_n.values) & ((S.vol60.values >= 1.5 * S.vol60_n.values) if p[5] == 'r2+v' else True)
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1.2], hspace=.05))
    for a in (ax, ax2): a.fill_between(x, 0, 1, where=act[sl], transform=a.get_xaxis_transform(), color='#f2a600', alpha=.10, lw=0, step='mid')
    candles(ax, x, S.o.values[sl], S.h.values[sl], S.l.values[sl], S.c.values[sl])
    ax.plot(x, S.vwap.values[sl], color=VW, lw=2, label='VWAP (from 18:00)')
    ax.plot(x, pf[sl], color='#e07b00', lw=1.4, label=f'price EMA {p[1]}'); ax.plot(x, ps[sl], color='#6d3fd8', lw=1.4, label=f'price EMA {p[2]}')
    d = int(r.side)
    ax.scatter([i], [r.e], marker='^' if d == 1 else 'v', s=200, color=INK, edgecolor='white', zorder=8, label=f'entry {"BUY" if d == 1 else "SELL"} {r.e:,.2f}')
    ax.scatter([v], [S.o.values[v] if 'trend over' in r.why else S.c.values[v]], marker='X', s=150, color=UP if r.R > 0 else DN, edgecolor='white', zorder=8, label=f'last exit ({r.why})')
    ax.hlines(r.stop, i - .5, v + 3, color=DN, lw=1.5, ls=(0, (4, 2)), zorder=6); ax.text(v + 3.3, r.stop, f'stop {r.stop:,.0f}', color=DN, va='center', fontsize=8.5, fontweight='bold')
    if p[6].startswith('split'):
        tg = r.e + d * 2 * r.risk; ax.hlines(tg, i - .5, v + 3, color=UP, lw=1.5, ls=(0, (4, 2)), zorder=6); ax.text(v + 3.3, tg, 'half out at 2R', color=UP, va='center', fontsize=8.5, fontweight='bold')
    ax.axvspan(i - .5, v + .5, color='#191919', alpha=.05)
    prev = np.r_[S.cd.values[lo - 1] if lo else 0, S.cd.values[lo:hi]]; cur = S.cd.values[sl]
    candles(ax2, x, prev, np.maximum(prev, cur), np.minimum(prev, cur), cur)
    ax2.plot(x, df[sl], color='#e07b00', lw=1.4, label=f'delta EMA {p[1]}'); ax2.plot(x, ds[sl], color='#6d3fd8', lw=1.4, label=f'delta EMA {p[2]}')
    ax2.axhline(0, color='#999', lw=.8); ax2.axvspan(i - .5, v + .5, color='#191919', alpha=.05)
    ax2.set_ylabel('Cumulative delta (2-min candles)', color=MUTE, fontsize=8.5); ax2.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=8)
    for a in (ax, ax2):
        a.grid(axis='y', color=GRID, lw=.8); a.set_axisbelow(True)
        for s in ('top', 'right', 'left'): a.spines[s].set_visible(False)
        a.tick_params(colors=MUTE, length=0); a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda q, _: f'{q:,.0f}'))
    tk = [j for j in x if S.ts[j].minute % 20 == 0]; ax2.set_xticks(tk); ax2.set_xticklabels([f'{S.ts[j]:%H:%M}' for j in tk]); ax2.set_xlim(lo - 1, hi + 12)
    ax.set_title(f'{"WIN" if r.R > 0 else "LOSS"} {r.R:+.1f}R (${r.usd:+,.0f}) · {"long" if d == 1 else "short"} · {r.entry:%a %b %-d, %H:%M} ET\nversion {p[0]}: {p[9]}',
                 loc='left', fontsize=11, fontweight='bold', color=INK, pad=58)
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=7.8)
    side = 'above' if d == 1 else 'below'
    txt = [f'ENTRY {r.entry:%H:%M}: price and delta EMA {p[1]} {side} EMA {p[2]}; pull-back to the {p[4]} EMA; ' +
           ('price hit hard (>= 3 ATR from VWAP) in the last hour and curled back; ' if 'deep' in p[3] else '') + 'shaded = high activity (last hour 2x normal range' + (' + 1.5x volume)' if p[5] == 'r2+v' else ')') + '.',
           f'EXIT: {r.why} at {r.exit:%H:%M}, held {r.mins:.0f} min.  Stop {r.risk:.0f} pts = 1R = $250.  Result {r.R:+.2f}R = ${r.usd:+,.0f}.']
    txt = sum((textwrap.wrap(z, 60, subsequent_indent='   ') for z in txt), [])
    fig.text(.03, .012, '\n'.join(txt), fontsize=8.3, family='monospace', va='bottom', color=INK)
    fig.subplots_adjust(left=.13, right=.83, top=.86, bottom=.03 + .0118 * len(txt))
    path = OUT + f'trade_{num}_{p[0]}_{"win" if r.R > 0 else "loss"}_{r.entry:%m%d_%H%M}.png'; fig.savefig(path, facecolor='white'); plt.close(fig); return path


n = 0
for p in PICKS:
    t = T[p[0]]
    for r in list(t.nlargest(2, 'R').itertuples()) + list(t.nsmallest(1, 'R').itertuples()):
        n += 1; print(chart(p, r, n), flush=True)
for k, t in T.items(): print(k, 'top-3 trades share of profit:', round(t.nlargest(3, 'usd').usd.sum() / t.usd.sum(), 2))
