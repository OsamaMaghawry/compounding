"""September 2026 deep-dive chart: NQ price + model trades, VIX with the 18 line, daily model P&L."""
import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
O = 'results/orderflow/rejection/vwap_cross/'
x = pd.read_csv('results/orderflow/nq_flow_1m_ext.csv.gz'); t = pd.to_datetime(x.ts, utc=True).dt.tz_convert('America/New_York')
x['t'] = t.dt.tz_localize(None); x = x[(x.t >= '2026-08-31 18:00') & (x.t <= '2026-10-01 17:00')]
p = x.set_index('t').c.resample('30min').last().dropna()
roll = (x.set_index('t').c.resample('30min').last().dropna())
v = pd.read_csv('results/orderflow/rejection/vix_2026.csv'); v['date'] = pd.to_datetime(v.date); v = v[(v.date >= '2026-08-31') & (v.date <= '2026-10-01')]
a = pd.read_csv('results/orderflow/rejection/alton_regime_2026.csv'); a['dir'] = np.where(a.conf >= .65, a.sig, np.nan); a['dir'] = a.dir.ffill()
dd = pd.read_csv(O + 'sep_deep_days.csv'); dd['ses'] = pd.to_datetime(dd.ses)
tr = pd.read_csv(O + 'regime_NONE_1_trades.csv'); tr = tr[tr.session <= '2026-10-01']
tr['t'] = pd.to_datetime(tr.entry, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
tr['px'] = tr.e
BLUE, ORANGE, GRAY = '#2a6fdb', '#e07a1f', '#8a8f98'
fig, ax = plt.subplots(3, 1, figsize=(15, 11), sharex=True, gridspec_kw=dict(height_ratios=[3, 1.3, 1.6]))
for s in dd.ses:                                                                   # Alton regime background per session
    reg = a[a.d < s.strftime('%Y-%m-%d')].dir.iloc[-1]
    for k in range(3): ax[k].axvspan(s - pd.Timedelta(hours=6), s + pd.Timedelta(hours=17), color='#d9f0dc' if reg == 'BUY' else '#f6dede', alpha=.45, lw=0)
skip = (p.index >= '2026-09-13 18:00') & (p.index < '2026-09-17 17:00')
ax[0].plot(p.index, p.where(~skip), color='#222', lw=1.2)
ax[0].plot(p.index, p.where(skip), color=GRAY, lw=1.2, ls=':')
ax[0].axvspan(pd.Timestamp('2026-09-13 18:00'), pd.Timestamp('2026-09-17 17:00'), color='white', alpha=.6, lw=0)
ax[0].text(pd.Timestamp('2026-09-15 12:00'), p.max(), 'contract roll\n(not tested)', ha='center', va='top', fontsize=9, color=GRAY)
for side, col, mk in ((1, BLUE, '^'), (-1, ORANGE, 'v')):
    s = tr[tr.side == side]
    ax[0].scatter(s.t, s.px, marker=mk, s=70, color=col, edgecolor='white', lw=1, zorder=5, label='model BUY' if side == 1 else 'model SELL')
    for _, r in s.iterrows(): ax[0].annotate(f"{r.usd:+.0f}", (r.t, r.px), textcoords='offset points', xytext=(0, 9 if side == 1 else -14), ha='center', fontsize=7, color='#333')
ax[0].set_ylabel('NQ (30-min close)'); ax[0].legend(loc='upper left', fontsize=9, frameon=False)
ax[0].set_title('September 2026 - NQ, the order-flow model\'s trades ($ per MNQ trade), background = Alton regime (green BUY / red SELL)', loc='left', fontsize=12)
ax[0].text(.995, .02, 'Note: the price line jumps at the Sep 15 roll (Sep -> Dec contract, +297 pts)', transform=ax[0].transAxes, ha='right', fontsize=8, color=GRAY)
ax[1].plot(v.date + pd.Timedelta(hours=16), v.close, color='#6b4fbb', lw=2, marker='o', ms=4)
ax[1].axhline(18, color=GRAY, ls='--', lw=1); ax[1].text(v.date.iloc[0], 18.15, 'VIX 18', fontsize=8, color=GRAY)
ax[1].set_ylabel('VIX close'); ax[1].set_ylim(13, 19.5)
w = pd.Timedelta(hours=5)
ax[2].bar(dd.ses + pd.Timedelta(hours=10) - w / 2, dd.base_usd, width=w, color=GRAY, label='model (no VIX rule)')
ax[2].bar(dd.ses + pd.Timedelta(hours=10) + w / 2, dd.vix18_usd, width=w, color=BLUE, label='model + VIX<18: only with Alton')
ax[2].axhline(0, color='#333', lw=.8); ax[2].set_ylabel('day P&L, MNQ $'); ax[2].legend(loc='upper left', fontsize=9, frameon=False)
tot = (dd.base_usd.sum(), dd.vix18_usd.sum())
ax[2].set_title(f'daily P&L - September total: {tot[0]:+,.0f} \$ (no VIX rule) / {tot[1]:+,.0f} \$ (VIX<18 rule)', loc='left', fontsize=10)
for k in ax: k.grid(alpha=.25); k.spines[['top', 'right']].set_visible(False)
fig.tight_layout(); fig.savefig(O + 'sep_deep_dive.png', dpi=110); print('ok', tot)
