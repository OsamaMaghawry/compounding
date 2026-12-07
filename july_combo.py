"""Unseen-month test (July 1 - Aug 3, 2026): the three strategies with the exact rules chosen on Aug-Dec, nothing re-tuned.
  order-flow model ($250 risk; needs ~6 sessions of history so it trades from Jul 9), ATR-band 2x long 9:30-10:00,
  shooting-star short at a 1-hour high 10:00-16:00 (3-bar hold).  One position at a time, first signal wins."""
import os, numpy as np, pandas as pd
os.environ['NQ_1M'] = 'results/orderflow/nq_flow_1m_ext3.csv.gz'
os.environ['MAIN_TRADES'] = 'results/atr_band/july/orderflow_july_trades.csv'
exec(open('combo3.py').read().split("if __name__ == '__main__':")[0])
JUL = lambda x: x[(x.session >= '2026-07-01') & (x.session <= '2026-08-03')]
OLD = lambda x: x[(x.session >= '2026-08-04')]
rows = []
for Q in (1, 2, 3):
    for name, flags in (('Order-flow model alone', (True, False, False)), ('ATR-band long alone', (False, True, False)),
                        ('Shooting-star short alone', (False, False, True)), ('All three, 1 position', (True, True, True))):
        if Q > 1 and name == 'Order-flow model alone': continue
        X, _ = combine(Q, *flags); x = JUL(X)
        if not len(x): rows.append(dict(system=name, Q=Q, trades=0)); continue
        rows.append(dict(system=name, Q=Q, **stats(x)))
R = pd.DataFrame(rows); R.to_csv('results/atr_band/july/july_summary.csv', index=False); print(R.to_string(index=False))
X, _ = combine(2); x = JUL(X); x.to_csv('results/atr_band/july/july_trades_all3_Q2.csv', index=False)
x = x.assign(w=pd.to_datetime(x.session).dt.to_period('W-FRI').astype(str))
print(x.pivot_table(index='w', columns='strategy', values='usd_q', aggfunc='sum').round().assign(total=lambda t: t.sum(axis=1)).to_string())
# Aug-Dec monthly average for comparison (same code path, same Q)
o = OLD(X); print('Aug-Dec per month avg (Q=2):', round(o.usd_q.sum() / 4.03), ' July:', round(x.usd_q.sum()))
for s in ('Order-flow model', 'ATR-band long', 'Shooting-star short'):
    print(s, 'Aug-Dec/month', round(o[o.strategy == s].usd_q.sum() / 4.03), 'July', round(x[x.strategy == s].usd_q.sum()), 'win', round(100 * (x[x.strategy == s].usd_q > 0).mean()))

import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as mdates
X, _ = combine(2); X = JUL(X); s = stats(X)
INK, MUTE, GRID = '#1a1a1a', '#6b6b6b', '#e6e6e6'
col = {'All three': '#257de0', 'Order-flow model': '#f47230', 'ATR-band long': '#00a888', 'Shooting-star short': '#d28e05'}
start = pd.Timestamp('2026-06-30')
fig, ax = plt.subplots(figsize=(11, 5.6), dpi=200)
for name, x, lw in (('Order-flow model', X[X.strategy == 'Order-flow model'], 2), ('ATR-band long', X[X.strategy == 'ATR-band long'], 2),
                    ('Shooting-star short', X[X.strategy == 'Shooting-star short'], 2), ('All three', X, 2.6)):
    e = x.assign(d=pd.to_datetime(x.session)).groupby('d').usd_q.sum().cumsum(); e = pd.concat([pd.Series([0.0], index=[start]), e])
    ax.plot(e.index, e.values, color=col[name], lw=lw, solid_capstyle='round', label=name, zorder=3 if name == 'All three' else 2)
    v = e.iloc[-1]; ax.annotate(f'{name}  {"+" if v >= 0 else "−"}${abs(v):,.0f}', (e.index[-1], v), xytext=(8, 0), textcoords='offset points', va='center', color=INK, fontsize=10.5)
ax.axhline(0, color='#bdbdbd', lw=1, zorder=1); ax.grid(axis='y', color=GRID, lw=0.8); ax.set_axisbelow(True)
for sp in ('top', 'right', 'left'): ax.spines[sp].set_visible(False)
ax.spines['bottom'].set_color('#bdbdbd'); ax.tick_params(colors=MUTE, length=0)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'−${-v:,.0f}' if v < 0 else f'${v:,.0f}'))
ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d')); ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0))
ax.set_xlim(start, pd.Timestamp('2026-08-12'))
ax.set_title('Unseen month: July 1 – Aug 3, 2026  (rules frozen from Aug–Dec, after fees)', loc='left', color=INK, fontsize=14, fontweight='bold', pad=44)
ax.text(0, 1.015, 'Order-flow model at \\$250 risk (trades from Jul 9), ATR-band long and shooting-star short at 2 MNQ, one position at a time.\n'
        f'All three: {s["trades"]} trades, {s["win_pct"]}% winners, max drawdown −\\${-s["maxDD"]:,}, worst day −\\${-s["worst_day"]:,}.  VIX 15–17 all month.',
        transform=ax.transAxes, color=MUTE, fontsize=10)
ax.legend(loc='lower left', frameon=False, labelcolor=INK)
fig.subplots_adjust(left=0.07, right=0.82, top=0.82, bottom=0.08); fig.savefig('results/atr_band/july/july_equity.png', facecolor='white')
