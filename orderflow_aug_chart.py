"""August 2026 overview: NQ + the trades (FINAL model), VIX with the 18 line, daily P&L of the three models."""
import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
O = 'results/orderflow/rejection/vwap_cross/'
x = pd.read_csv('results/orderflow/nq_flow_1m_ext2.csv.gz'); t = pd.to_datetime(x.ts, utc=True).dt.tz_convert('America/New_York')
x['t'] = t.dt.tz_localize(None); x = x[(x.t >= '2026-08-09 18:00') & (x.t <= '2026-08-31 17:00')]
p = x.set_index('t').c.resample('30min').last().dropna()
v = pd.read_csv('results/orderflow/rejection/vix_2026.csv'); v['date'] = pd.to_datetime(v.date); v = v[(v.date >= '2026-08-10') & (v.date <= '2026-08-31')]
M = {'frozen model': 'oos_aug_frozen_model_old_trades.csv', 'recommended (old exits)': 'oos_aug_recommended_old_trades.csv', 'FINAL (new exits)': 'oos_aug_FINAL_new_trades.csv'}
T = {k: pd.read_csv(O + f) for k, f in M.items()}
tr = T['FINAL (new exits)'].copy(); tr['t'] = pd.to_datetime(tr.entry, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
days = pd.to_datetime(sorted(set().union(*[set(d.session) for d in T.values()])))
BLUE, ORANGE, GRAY = '#2a6fdb', '#e07a1f', '#8a8f98'
fig, ax = plt.subplots(3, 1, figsize=(15, 11), sharex=True, gridspec_kw=dict(height_ratios=[3, 1.2, 1.6]))
ax[0].plot(p.index, p.values, color='#222', lw=1.2)
for side, col, mk in ((1, BLUE, '^'), (-1, ORANGE, 'v')):
    s = tr[tr.side == side]
    ax[0].scatter(s.t, s.e, marker=mk, s=70, color=col, edgecolor='white', lw=1, zorder=5, label='BUY (FINAL model)' if side == 1 else 'SELL (FINAL model)')
    for _, r in s.iterrows(): ax[0].annotate(f"{r.usd:+.0f}", (r.t, r.e), textcoords='offset points', xytext=(0, 9 if side == 1 else -14), ha='center', fontsize=7, color='#333')
ax[0].set_ylabel('NQ (30-min close)'); ax[0].legend(loc='upper left', fontsize=9, frameon=False)
ax[0].set_title('August 2026 (unseen) - NQ and every trade of the FINAL model ($ per trade, MNQ)', loc='left', fontsize=12)
ax[1].plot(v.date + pd.Timedelta(hours=16), v.close, color='#6b4fbb', lw=2, marker='o', ms=4)
ax[1].axhline(18, color=GRAY, ls='--', lw=1); ax[1].text(v.date.iloc[0], 18.1, 'VIX 18 (calm below)', fontsize=8, color=GRAY)
ax[1].set_ylabel('VIX close'); ax[1].set_ylim(13, 19)
w = pd.Timedelta(hours=4); cols = [GRAY, '#9bb7e8', BLUE]
for j, (k, d) in enumerate(T.items()):
    s = d.groupby('session').usd.sum().reindex([x_.strftime('%Y-%m-%d') for x_ in days]).fillna(0)
    ax[2].bar(days + pd.Timedelta(hours=10) + (j - 1) * w, s.values, width=w, color=cols[j], label=f'{k}: {s.sum():+,.0f} \\$')
ax[2].axhline(0, color='#333', lw=.8); ax[2].set_ylabel('day P&L, MNQ $'); ax[2].legend(loc='upper left', fontsize=9, frameon=False)
ax[2].set_title('daily P&L of the three models', loc='left', fontsize=10)
for k in ax: k.grid(alpha=.25); k.spines[['top', 'right']].set_visible(False)
fig.tight_layout(); fig.savefig(O + 'aug_overview.png', dpi=110); print('ok')
