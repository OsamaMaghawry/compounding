"""Charts for the best EMA-trend versions: equity curves, and single trades (price + 3/9 EMAs + VWAP, delta candles + delta EMAs,
shaded where the activity filter is on).  Phone (portrait) layout."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
from ema_trend_model import bars, run, ema
OUT = 'results/atr_band/ema_trend/'
INK, MUTE, GRID, UP, DN, VW = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#257de0'
PICKS = [('A', 2, 3, 9, 'above|deep3', 'fast', 'off', '2R', 'Most profit (no activity filter)', '#8a5cf6'),
         ('B', 2, 3, 9, 'above|deep3', 'fast', 'r2', '2R', 'Steadiest (last hour 2x normal range)', '#1d7a3a'),
         ('C', 2, 3, 9, 'above', 'slow', 'r2+v', '2R', 'Smallest drawdown (2x range + 1.5x volume)', '#e07b00')]
B2 = bars(2)
T = {p[0]: run(B2, p[2], p[3], p[4], p[5], p[6], p[7]).sort_values('entry').reset_index(drop=True) for p in PICKS}
for k, t in T.items(): t.to_csv(OUT + f'trades_{k}.csv', index=False)

# ---- equity curves ----
fig, ax = plt.subplots(figsize=(7.2, 7.5), dpi=200)
for p in PICKS:
    t = T[p[0]]; d = t.groupby('day').usd.sum().cumsum(); x = pd.to_datetime(d.index)
    e = t.usd.cumsum(); dd = (e.cummax().clip(lower=0) - e).max()
    ax.plot(x, d.values, color=p[9], lw=2, label=f'{p[0]}  {p[8]}\n    {len(t)} trades, {(t.usd > 0).mean():.0%} win, ${t.usd.sum():+,.0f}, max DD −${dd:,.0f}')
    ax.text(x[-1], d.values[-1], f' {p[0]}', color=p[9], fontweight='bold', va='center', fontsize=11)
ax.axhline(0, color='#999', lw=.8)
ax.set_title('EMA trend (price + delta 3/9), 2-min bars\nJun 8 – Dec 4 2026, $250 risk per trade (MNQ $)', loc='left', fontsize=12.5, fontweight='bold', color=INK)
ax.legend(loc='upper left', frameon=False, fontsize=8.3)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'${v:,.0f}'))
for s in ('top', 'right'): ax.spines[s].set_visible(False)
ax.grid(axis='y', color=GRID); fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(OUT + 'equity_best.png', facecolor='white'); plt.close(fig)


def candles(a, x, o, h, l, c):
    for xi, oo, hh, ll, cc in zip(x, o, h, l, c):
        col = UP if cc >= oo else DN
        a.plot([xi, xi], [ll, hh], color=col, lw=1, zorder=3)
        a.add_patch(plt.Rectangle((xi - .33, min(oo, cc)), .66, max(abs(cc - oo), (hh - ll) * .02 + 1e-6), color=col, zorder=4))


def trade_chart(p, r, num):
    S = B2[B2.day == r.day].reset_index(drop=True)
    i = int(np.nonzero((S.ts == r.entry).values)[0][0]); v = int(np.nonzero((S.ts == r.exit).values)[0][0])
    lo, hi = max(0, i - 45), min(len(S) - 1, v + 20); sl = slice(lo, hi + 1); x = np.arange(lo, hi + 1)
    pf, ps = ema(S.c, p[2]).values, ema(S.c, p[3]).values; df, ds = ema(S.cd, p[2]).values, ema(S.cd, p[3]).values
    act = S.rng60.values >= 2 * S.rng60_n.values
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1.2], hspace=.05))
    for a in (ax, ax2):
        a.fill_between(x, 0, 1, where=act[sl], transform=a.get_xaxis_transform(), color='#f2a600', alpha=.10, lw=0, step='mid')
    candles(ax, x, S.o.values[sl], S.h.values[sl], S.l.values[sl], S.c.values[sl])
    ax.plot(x, S.vwap.values[sl], color=VW, lw=2, label='VWAP (from 18:00)')
    ax.plot(x, pf[sl], color='#e07b00', lw=1.4, label=f'price EMA {p[2]}'); ax.plot(x, ps[sl], color='#6d3fd8', lw=1.4, label=f'price EMA {p[3]}')
    d = int(r.side); xp = r.e + d * (r.pts + .75)
    ax.scatter([i], [r.e], marker='^' if d == 1 else 'v', s=200, color=INK, edgecolor='white', zorder=8, label=f'entry {"BUY" if d == 1 else "SELL"} {r.e:,.2f}')
    ax.scatter([v], [xp], marker='X', s=150, color=UP if r.usd > 0 else DN, edgecolor='white', zorder=8, label=f'exit {xp:,.2f} ({r.why})')
    ax.hlines(r.stop, i - .5, v + 3, color=DN, lw=1.5, ls=(0, (4, 2)), zorder=6); ax.text(v + 3.3, r.stop, f'stop {r.stop:,.0f}', color=DN, va='center', fontsize=8.5, fontweight='bold')
    tg = r.e + d * 2 * r.risk
    ax.hlines(tg, i - .5, v + 3, color=UP, lw=1.5, ls=(0, (4, 2)), zorder=6); ax.text(v + 3.3, tg, f'target {tg:,.0f}', color=UP, va='center', fontsize=8.5, fontweight='bold')
    ax.axvspan(i - .5, v + .5, color='#191919', alpha=.05)
    candles(ax2, x, np.r_[S.cd.values[lo - 1] if lo else 0, S.cd.values[lo:hi]], np.maximum(S.cd.values[sl], np.r_[S.cd.values[lo - 1] if lo else 0, S.cd.values[lo:hi]]),
            np.minimum(S.cd.values[sl], np.r_[S.cd.values[lo - 1] if lo else 0, S.cd.values[lo:hi]]), S.cd.values[sl])
    ax2.plot(x, df[sl], color='#e07b00', lw=1.4, label=f'delta EMA {p[2]}'); ax2.plot(x, ds[sl], color='#6d3fd8', lw=1.4, label=f'delta EMA {p[3]}')
    ax2.axhline(0, color='#999', lw=.8); ax2.axvspan(i - .5, v + .5, color='#191919', alpha=.05)
    ax2.set_ylabel('Cumulative delta (2-min candles)', color=MUTE, fontsize=8.5); ax2.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=8)
    for a in (ax, ax2):
        a.grid(axis='y', color=GRID, lw=.8); a.set_axisbelow(True)
        for s in ('top', 'right', 'left'): a.spines[s].set_visible(False)
        a.tick_params(colors=MUTE, length=0); a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda q, _: f'{q:,.0f}'))
    tk = [j for j in x if S.ts[j].minute % 20 == 0]; ax2.set_xticks(tk); ax2.set_xticklabels([f'{S.ts[j]:%H:%M}' for j in tk]); ax2.set_xlim(lo - 1, hi + 12)
    res = f'{"+" if r.usd > 0 else "−"}${abs(r.usd):,.0f}'
    ax.set_title(f'{"WIN" if r.usd > 0 else "LOSS"} {res} · {"long" if d == 1 else "short"} · {r.entry:%a %b %-d, %H:%M} ET\nversion {p[0]}: {p[8]}',
                 loc='left', fontsize=11.5, fontweight='bold', color=INK, pad=58)
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=7.8)
    side = 'above' if d == 1 else 'below'
    loc = r.e > S.vwap.values[i - 1] if d == 1 else r.e < S.vwap.values[i - 1]
    txt = [f'THE SIGNAL (bar {S.ts[i - 1]:%H:%M})',
           f'1 Price EMA {p[2]} {side} EMA {p[3]}, and delta EMA {p[2]} {side} delta EMA {p[3]}: price and delta agree.',
           f'2 Location: ' + (f'price {side} VWAP, session delta {"above" if d == 1 else "below"} 0.' if loc else f'price hit hard {"below" if d == 1 else "above"} VWAP (>= 3 ATR) in the last hour, now curling back.'),
           f'3 Pull-back: the bar touched the {"fast" if p[5] == "fast" else "slow"} EMA and closed back {side} it.',
           f'4 Activity: ' + ('filter off.' if p[6] == 'off' else f'last hour range {S.rng60.values[i - 1]:.0f} pts vs normal {S.rng60_n.values[i - 1]:.0f} (shaded = 2x normal).'),
           f'EXIT {r.exit:%H:%M}: {r.why}.  {r.pts:+.1f} pts x {r.mnq} MNQ = ${r.usd:+,.0f}.  Stop {r.risk:.0f} pts, target 2R.']
    import textwrap
    txt = sum((textwrap.wrap(z, 60, subsequent_indent='   ') for z in txt), [])
    fig.text(.03, .012, '\n'.join(txt), fontsize=8.3, family='monospace', va='bottom', color=INK)
    fig.subplots_adjust(left=.13, right=.83, top=.86, bottom=.03 + .0118 * len(txt))
    path = OUT + f'trade_{num}_{p[0]}_{"win" if r.usd > 0 else "loss"}_{r.entry:%m%d_%H%M}.png'; fig.savefig(path, facecolor='white'); plt.close(fig); return path


n = 0
for p in PICKS[1:]:
    t = T[p[0]]
    for r in list(t.nlargest(2, 'usd').itertuples()) + list(t.nsmallest(1, 'usd').itertuples()):
        n += 1; print(trade_chart(p, r, n), flush=True)
print(OUT + 'equity_best.png')
