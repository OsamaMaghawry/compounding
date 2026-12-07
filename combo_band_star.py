"""Combined system: ATR-band 2x LONG (entries 9:30-10:00) + shooting-star SHORT at a 1-hour high (entries 10:00-16:00,
3-bar hold).  One position at a time: a short whose entry falls while a long is still open is skipped.  1 MNQ,
$1.50 fees per round trip.  Equity curve -> results/atr_band/combo_equity.png"""
import sys, numpy as np, pandas as pd
sys.argv = ['x', '2.0']; exec(open('atr_band_test.py').read().split("if __name__")[0]); BL = B
allses = sorted(BL.ses.unique())[1:]
L = run(allses, 'long', True, start=570, end=600)
tz = 'America/New_York'
L['t_in'] = pd.to_datetime('2026-' + L.entry_time, format='%Y-%m-%d %H:%M').dt.tz_localize(tz)
L['t_out'] = pd.to_datetime('2026-' + L.exit_time, format='%Y-%m-%d %H:%M').dt.tz_localize(tz) + pd.Timedelta(minutes=1)
L = L.assign(strategy='ATR-band long', usd=L.mnq_usd)[['session', 't_in', 't_out', 'strategy', 'points', 'usd']]
exec(open('candle_scalp_test2.py').read().split('rows = []')[0])
S = hold(-1, 'hi1h', 'star', (600, 960), 3)
S['t_in'] = pd.to_datetime(S.b5, unit='s', utc=True).dt.tz_convert(tz); S['t_out'] = S.t_in + pd.Timedelta(minutes=15)
S = S.rename(columns={'ses': 'session', 'pts': 'points'}).assign(strategy='Shooting-star short')[['session', 't_in', 't_out', 'strategy', 'points', 'usd']]
A = pd.concat([L, S]).sort_values('t_in').reset_index(drop=True)
keep, busy = [], None
for i, r in A.iterrows():
    if busy is not None and r.t_in < busy: keep.append(False); continue
    keep.append(True); busy = r.t_out
C = A[keep].reset_index(drop=True); skipped = (~pd.Series(keep)).sum()
C.to_csv('results/atr_band/combo_trades.csv', index=False)


def stats(x, n=1):
    p = x.points.values * 2 * n - 1.5 * n; eq = np.cumsum(p); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    d = x.assign(u=p).groupby('session').u.sum()
    return dict(trades=len(x), win_pct=round(100 * (p > 0).mean()), usd=round(eq[-1]), maxDD=round(dd), ret_dd=round(eq[-1] / -dd, 2),
                worst_day=round(d.min()), best_day=round(d.max()), green_days_pct=round(100 * (d > 0).mean()), days_traded=len(d))


rows = [dict(system='ATR-band long 9:30-10', size=1, **stats(L)), dict(system='Shooting-star short 10-16', size=1, **stats(S))]
for n in (1, 2, 3, 4): rows.append(dict(system='Combined', size=n, **stats(C, n)))
R = pd.DataFrame(rows); R.to_csv('results/atr_band/combo_summary.csv', index=False); print(R.to_string(index=False)); print('shorts skipped (long still open):', skipped)
C['m'] = C.session.str[:7]; print(C.groupby(['m', 'strategy']).usd.sum().unstack().round().assign(total=lambda t: t.sum(axis=1)).to_string())

import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as mdates
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11})
fig, ax = plt.subplots(figsize=(11, 5.6), dpi=200)
INK, MUTE, GRID = '#1a1a1a', '#6b6b6b', '#e6e6e6'
col = {'Combined': '#257de0', 'ATR-band long': '#f47230', 'Shooting-star short': '#00a888'}
day = lambda x: x.assign(d=pd.to_datetime(x.session)).groupby('d').usd.sum().cumsum()
start = pd.to_datetime(min(allses)) - pd.Timedelta(days=1)
for name, x, lw in (('ATR-band long', C[C.strategy == 'ATR-band long'], 2), ('Shooting-star short', C[C.strategy == 'Shooting-star short'], 2), ('Combined', C, 2.6)):
    e = day(x); e = pd.concat([pd.Series([0.0], index=[start]), e])
    ax.plot(e.index, e.values, color=col[name], lw=lw, solid_capstyle='round', label=name, zorder=3 if name == 'Combined' else 2)
    ax.annotate(f'{name}  ${e.iloc[-1]:,.0f}', (e.index[-1], e.iloc[-1]), xytext=(8, 0), textcoords='offset points', va='center', color=INK, fontsize=10.5)
ax.axhline(0, color='#bdbdbd', lw=1, zorder=1)
ax.grid(axis='y', color=GRID, lw=0.8); ax.set_axisbelow(True)
for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
ax.spines['bottom'].set_color('#bdbdbd'); ax.tick_params(colors=MUTE, length=0)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'${v:,.0f}'))
ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d')); ax.xaxis.set_major_locator(mdates.MonthLocator())
ax.set_xlim(start, pd.Timestamp('2026-12-26'))
ax.set_title('Combined equity, 1 MNQ, after fees  (Aug 4 – Dec 4, 2026)', loc='left', color=INK, fontsize=14, fontweight='bold', pad=44)
ax.text(0, 1.015, 'ATR-band 2× long 9:30–10:00  +  shooting-star short at 1-hour high 10:00–16:00 (3-bar hold), one position at a time\nMax drawdown (trade by trade): combined −$669, long −$640, short −$414',
        transform=ax.transAxes, color=MUTE, fontsize=10)
ax.legend(loc='upper left', frameon=False, labelcolor=INK)
fig.subplots_adjust(left=0.07, right=0.86, top=0.82, bottom=0.08); fig.savefig('results/atr_band/combo_equity.png', facecolor='white')
