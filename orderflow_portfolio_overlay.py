"""Alton COMBO 1 stays 100% invested (unchanged). ON TOP, on margin, a TQQQ overlay trades the NQ rejection signals
intraday (buy TQQQ on BUY, short TQQQ on SELL, flat by 15:55 -> no overnight margin interest).
Overlay size = SHARE of the account's equity (30% / 50% / 100%), whole size per trade or the drawdown rule (1/3 - all).
TQQQ trade return = 3 x the NQ trade's % move - 0.03% (checked vs real TQQQ minutes: +12.0% vs +11.9% over 117 trades)."""
import numpy as np, pandas as pd
import orderflow_dd_sizing as Z
from orderflow_portfolio import stats, days, a
d = Z.load('risk_c60_b10_1R')
x = d.e + d.side * (d.pnl + 0.75); d['tq'] = 3 * d.side * (x / d.e - 1) - 0.0003
dd_, _ = Z.replay(d, ('dd_step', 2, 150, 300, 3)); d['frac'] = dd_.m.values / 3
rows, curves = [stats(a.combo1, '100% Alton COMBO 1 (no overlay)')], {'100% Alton COMBO 1 (no overlay)': a.combo1}
for size in ('full', 'dd rule'):
    f = 1.0 if size == 'full' else d.frac
    for share in (0.3, 0.5, 1.0):
        ov = ((1 + share * f * d.tq).groupby(d.session).prod().reindex(days).fillna(1) - 1).values
        port = pd.Series((1 + a.combo1.values) * (1 + ov) - 1, index=a.index)       # same day: Alton's day x the overlay's intraday P&L
        nm = f'100% Alton + TQQQ overlay {int(100 * share)}% of equity ({"every trade full size" if size == "full" else "drawdown rule 1/3 - full"})'
        rows.append(stats(port, nm)); curves[nm] = port
r = pd.DataFrame(rows); r.to_csv('results/orderflow/rejection/portfolio_alton_tqqq_overlay.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 90); print(r.to_string(index=False))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(13, 6))
for k, v in curves.items():
    if 'drawdown rule' in k: continue
    ax.plot(range(len(v)), 100 * ((1 + v).cumprod() - 1), lw=2.4 if 'no overlay' in k else 1.6, label=k, color='#333' if 'no overlay' in k else None)
ax.set_xticks(range(0, len(days), 3)); ax.set_xticklabels([x[5:] for x in days[::3]])
ax.axhline(0, color='#888', lw=.8); ax.set_ylabel('% return'); ax.grid(alpha=.2); ax.legend(fontsize=9)
ax.set_title(f'Alton COMBO 1 at 100% + intraday TQQQ overlay on margin ({len(days)} trading days, Sep 28 - Dec 1)')
fig.tight_layout(); fig.savefig('results/orderflow/rejection/portfolio_alton_tqqq_overlay.png', dpi=110)
