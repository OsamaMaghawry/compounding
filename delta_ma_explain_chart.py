"""Phone chart: what 'bar delta' and 'cumulative delta' mean, and where each one crosses its 9 EMA (15-min bars, one day)."""
import os, numpy as np, pandas as pd, matplotlib
os.environ.update(M0='2026-07-01', M1='2026-08-01')
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import delta_ma_cross as DM
INK, MUTE, GRID, UP, DN, PUR, ORG = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#6d3fd8', '#e07b00'
B = DM.bars(15); B['cvd'] = B.dl.cumsum()
B['ema_bar'] = B.dl.ewm(span=9, adjust=False).mean(); B['ema_cvd'] = B.cvd.ewm(span=9, adjust=False).mean()
DAY = '2026-07-08'
Z = B[(B.ts >= f'{DAY} 08:00') & (B.ts < f'{DAY} 16:00')].reset_index(drop=True); x = np.arange(len(Z))
fig, (a1, a2, a3) = plt.subplots(3, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[1.5, 1, 1], hspace=.32))
for i, r in Z.iterrows():
    col = UP if r.c >= r.o else DN; a1.plot([i, i], [r.l, r.h], color=col, lw=.9)
    a1.add_patch(plt.Rectangle((i - .32, min(r.o, r.c)), .64, max(abs(r.c - r.o), .5), color=col))


def crosses(v, m):
    ab = v > m; return [(i, 1 if ab[i] else -1) for i in range(1, len(v)) if ab[i] != ab[i - 1]]


cb = crosses(Z.dl.values, Z.ema_bar.values); cc = crosses(Z.cvd.values, Z.ema_cvd.values)
# panel 2: bar delta
a2.bar(x, Z.dl, color=[UP if v >= 0 else DN for v in Z.dl], width=.65, alpha=.75)
a2.plot(x, Z.ema_bar, color=PUR, lw=2, label='9 EMA of bar delta'); a2.axhline(0, color='#999', lw=.7)
for i, s in cb: a2.scatter(i, Z.dl[i], marker='^' if s > 0 else 'v', s=90, color=UP if s > 0 else DN, edgecolor=INK, zorder=5)
# panel 3: cumulative delta
a3.plot(x, Z.cvd, color=INK, lw=2, label='cumulative delta'); a3.plot(x, Z.ema_cvd, color=ORG, lw=2, label='9 EMA of cumulative delta')
for i, s in cc: a3.scatter(i, Z.cvd[i], marker='^' if s > 0 else 'v', s=90, color=UP if s > 0 else DN, edgecolor=INK, zorder=5)
# price panel: arrows for both signals
lo, hi = Z.l.min(), Z.h.max(); pad = (hi - lo) * .06
for i, s in cb: a1.annotate('', (i, Z.l[i] - pad if s > 0 else Z.h[i] + pad), xytext=(i, Z.l[i] - 3 * pad if s > 0 else Z.h[i] + 3 * pad), arrowprops=dict(arrowstyle='-|>', color=PUR, lw=1.8))
for i, s in cc: a1.scatter(i, Z.l[i] - 3.8 * pad if s > 0 else Z.h[i] + 3.8 * pad, marker='o', s=40, color=ORG, edgecolor=INK, zorder=6)
a1.set_ylim(lo - 5 * pad, hi + 5 * pad)
a1.set_title('Price, 15-minute candles', loc='left', fontsize=10, fontweight='bold', pad=16)
a1.text(0, 1.01, 'purple arrow = BAR-delta signal    orange dot = CUMULATIVE-delta signal', transform=a1.transAxes, fontsize=7.8, color=MUTE, va='bottom')
a2.set_title('BAR delta: each candle on its own (buys - sells in that 15 min)', loc='left', fontsize=10, fontweight='bold')
a3.set_title('CUMULATIVE delta: running total since the start (a line)', loc='left', fontsize=10, fontweight='bold')
a2.legend(loc='upper left', frameon=False, fontsize=7.5); a3.legend(loc='lower left', frameon=False, fontsize=7.5)
for a in (a1, a2, a3):
    a.grid(axis='y', color=GRID); a.set_axisbelow(True); a.tick_params(colors=MUTE, labelsize=7.5)
    for s in ('top', 'right'): a.spines[s].set_visible(False)
a3.set_xticks(x[::2]); a3.set_xticklabels([f'{t:%H:%M}' for t in Z.ts[::2]])
fig.suptitle(f'Bar delta vs cumulative delta · {pd.Timestamp(DAY):%a %b %-d %Y}, ET', x=.03, ha='left', fontsize=12.5, fontweight='bold')
txt = ('BAR delta: every 15-min candle gets one number = contracts bought at the ask minus sold at the bid in that candle. '
       'It jumps up and down around zero. Signal: the bar crosses its 9 EMA (purple line) -> fast, many signals.\n'
       'CUMULATIVE delta: add every candle\'s delta to the running total. It moves like a price line and shows the trend of '
       'buying vs selling. Signal: the line crosses its 9 EMA (orange) -> slower, fewer signals.\n'
       'Green triangle = buy (crosses UP), red = sell (crosses DOWN). The test only takes them when the last hour was 2x the normal range.')
import textwrap
fig.text(.03, .01, '\n'.join(sum((textwrap.wrap(p, 88) for p in txt.split('\n')), [])), fontsize=7.6, va='bottom', color=INK)
fig.subplots_adjust(left=.13, right=.97, top=.93, bottom=.13)
p = 'results/delta_ma/bar_vs_cumulative_delta.png'; fig.savefig(p, facecolor='white'); print(p, len(cb), len(cc))
