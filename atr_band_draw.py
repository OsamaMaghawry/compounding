"""Draw the ATR band on one real session so the user can check the construction."""
import sys, pandas as pd, numpy as np
exec(open('atr_band_v2.py').read().split("def run(")[0])
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
DAY = sys.argv[1] if len(sys.argv) > 1 else '2026-12-04'; K = 2.5
lb, ub = bands(K); B['lb'], B['ub'] = lb, ub
x = B[(B.ses == DAY) & (B.hm >= 570) & (B.hm < 960)].reset_index(drop=True)
INK, MUTE, GRID, UP, DN, BAND = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#257de0'
fig, ax = plt.subplots(figsize=(12, 6.2), dpi=200)
for i, r in x.iterrows():
    c = UP if r.c >= r.o else DN
    ax.plot([i, i], [r.l, r.h], color=c, lw=1, zorder=2)
    ax.add_patch(plt.Rectangle((i - .32, min(r.o, r.c)), .64, max(abs(r.c - r.o), .5), color=c, zorder=3))
xs = np.r_[np.arange(len(x)) - .5, len(x) - .5]
ax.step(xs, np.r_[x.lb, x.lb.iloc[-1]], where='post', color=BAND, lw=1.8, zorder=4, label=f'Lower band = previous close − {K} × previous ATR(14)')
ax.step(xs, np.r_[x.ub, x.ub.iloc[-1]], where='post', color=BAND, lw=1.8, ls=(0, (4, 3)), zorder=4, label=f'Upper band = previous close + {K} × previous ATR(14)')
t = x[x.l <= x.lb]; ax.scatter(t.index, t.lb, marker='^', s=90, color=INK, zorder=6, label='Low touched the lower band (touch entry)')
rc = x[(x.l < x.lb) & (x.c > x.lb)]; ax.scatter(rc.index, rc.l - 8, marker='o', s=60, facecolor='white', edgecolor=INK, lw=1.5, zorder=6, label='Dipped below and closed back above (reclaim)')
ticks = [i for i, r in x.iterrows() if r.hm % 60 == 0 or r.hm == 570]
ax.set_xticks(ticks); ax.set_xticklabels([x.ts[i].strftime('%H:%M') for i in ticks])
ax.grid(axis='y', color=GRID, lw=.8); ax.set_axisbelow(True)
for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
ax.spines['bottom'].set_color('#bdbdbd'); ax.tick_params(colors=MUTE, length=0)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:,.0f}'))
ax.set_xlim(-1, len(x)); ax.set_ylim(min(x.l.min(), x.lb.min()) - 25, max(x.h.max(), x.ub.max()) + 15)
ax.set_title(f'NQ 5-minute, {pd.Timestamp(DAY).strftime("%a %b %-d, %Y")}, 9:30–16:00 ET, with the {K}× ATR band', loc='left', color=INK, fontsize=14, fontweight='bold', pad=30)
ax.text(0, 1.015, 'Each 5-minute bar gets its own band level, computed only from the bar before it, so the band steps every bar and follows price.',
        transform=ax.transAxes, color=MUTE, fontsize=10)
ax.legend(loc='upper right', frameon=True, facecolor='white', edgecolor='none', framealpha=.95, labelcolor=INK, fontsize=9.5)
fig.subplots_adjust(left=0.06, right=0.98, top=0.86, bottom=0.07); fig.savefig(f'results/atr_band/v2/band_drawing_{DAY}.png', facecolor='white')
print(len(t), 'touches', len(rc), 'reclaims'); print(x[['ts', 'o', 'h', 'l', 'c', 'ap', 'lb']].head(4).round(2).to_string())
