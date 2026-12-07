"""Same entries (3/9 EMAs, hit hard 3 ATR, 2x range + 1.5x volume, 2 losses/day, hold to 16:58) - trailing stop compared."""
import pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import ema_runner as M
M.END = 1018; B = M.bars(2)
fig, ax = plt.subplots(figsize=(7.2, 7.5), dpi=200)
for ex, col, lab in (('run:ch0.5', '#e24d8b', 'trail 0.5 ATR'), ('run:ch1.0', '#e07b00', 'trail 1.0 ATR'), ('run:ch1.5', '#1d7a3a', 'trail 1.5 ATR'),
                     ('run:tight', '#257de0', 'trail 1.5 → 1.0 → 0.6 ATR as it matures'), ('run:ch3', '#999999', 'trail 3 ATR (old)')):
    t = M.run(B, 3, 9, 'deep3', 'fast', 'r2+v', ex, 1.5, True).sort_values('entry'); t.to_csv(M.OUT + f'trail_trades_{ex.replace(":", "_")}.csv', index=False)
    d = t.groupby('day').usd.sum().cumsum(); e = t.usd.cumsum(); dd = (e.cummax().clip(lower=0) - e).max()
    w3 = t.usd.sum() - t.nlargest(3, 'usd').usd.sum()
    ax.step(pd.to_datetime(d.index), d.values, where='post', color=col, lw=2.2 if ex == 'run:ch1.5' else 1.6,
            label=f'{lab}: ${t.usd.sum():+,.0f}, DD −${dd:,.0f}\n    without the 3 best trades ${w3:+,.0f}')
ax.axhline(0, color='#999', lw=.8)
ax.set_title('Trailing stop compared - same entries\n3/9 EMAs, hit hard, 2x range + 1.5x volume, 2-min bars\nJun 8 – Dec 4 2026, $250 risk per trade', loc='left', fontsize=11.5, fontweight='bold')
ax.legend(loc='upper left', frameon=False, fontsize=7.8)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'${v:,.0f}'))
for s in ('top', 'right'): ax.spines[s].set_visible(False)
ax.grid(axis='y', color='#e6e6e6'); fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(M.OUT + 'equity_trails.png', facecolor='white')
