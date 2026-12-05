"""Alton COMBO 1 (unchanged) + a TQQQ sleeve that trades the NQ rejection signals (buy TQQQ on a BUY, short TQQQ on a SELL,
same entry and exit times). TQQQ trade return = 3 x the NQ trade's % move - 0.03% (spread/fees); checked against real
TQQQ 1-min prices on 117 trades: +12.0% vs +11.9% summed, median gap 0.09% per trade.
Sleeve size: SHARE of the account; position = the whole sleeve (full), or sized by the drawdown rule (1/3, 2/3 or all of
the sleeve for rule sizes 1/2/3). Idle sleeve cash earns T-bills. Daily rebalance to the target shares.
NQ model: rejection, max risk 60 pts, stop +10, 1R target, 9:30 VWAP, zones of 3+ level kinds, 3-loss day stop."""
import numpy as np, pandas as pd
import orderflow_dd_sizing as Z
from orderflow_portfolio import stats, days, a, ACC
d = Z.load('risk_c60_b10_1R')
x = d.e + d.side * (d.pnl + 0.75); d['tq'] = 3 * d.side * (x / d.e - 1) - 0.0003
dd_, _ = Z.replay(d, ('dd_step', 2, 150, 300, 3)); d['frac'] = dd_.m.values / 3
rows, curves = [stats(a.combo1, '100% Alton COMBO 1')], {'100% Alton COMBO 1': a.combo1}
for size in ('full', 'dd rule'):
    f = 1.0 if size == 'full' else d.frac
    # trades are one at a time -> the day's sleeve return compounds trade by trade
    day_r = (1 + f * d.tq).groupby(d.session).prod().reindex(days).fillna(1) - 1
    sleeve = pd.Series(day_r.values + a.bil.values * (1 - (day_r.values != 0) * 0), index=a.index)
    if size == 'full': rows.append(stats(sleeve, 'TQQQ sleeve alone (whole sleeve per trade)'))
    for share in (0.5, 0.3):
        port = (1 - share) * a.combo1 + share * sleeve
        nm = f'{int(100 - 100 * share)}% Alton + {int(100 * share)}% TQQQ sleeve ({"whole sleeve per trade" if size == "full" else "drawdown rule: 1/3 - all of sleeve"})'
        rows.append(stats(port, nm)); curves[nm] = port
r = pd.DataFrame(rows); r.to_csv('results/orderflow/rejection/portfolio_alton_tqqq.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 90); print(r.to_string(index=False))
print('TQQQ trades:', len(d[d.session.isin(days)]), '| avg TQQQ move per trade %', round(100 * d.tq.mean(), 3), '| win', round((d.tq > 0).mean(), 2),
      '| corr Alton vs sleeve', round(np.corrcoef(a.combo1, sleeve)[0, 1], 2))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(13, 6))
for k, v in curves.items():
    ax.plot(range(len(v)), 100 * ((1 + v).cumprod() - 1), lw=2.4 if k.startswith('100%') else 1.6, label=k, color='#333' if k.startswith('100%') else None)
ax.set_xticks(range(0, len(days), 3)); ax.set_xticklabels([x[5:] for x in days[::3]])
ax.axhline(0, color='#888', lw=.8); ax.set_ylabel('% return'); ax.grid(alpha=.2); ax.legend(fontsize=9)
ax.set_title(f'Alton COMBO 1 + TQQQ sleeve trading the NQ rejection signals ({len(days)} trading days, Sep 28 - Dec 1; Oct 16-30 not in the NQ data)')
fig.tight_layout(); fig.savefig('results/orderflow/rejection/portfolio_alton_tqqq.png', dpi=110)
