"""Alton COMBO 1 (live model, unchanged) + the NQ rejection model as a second sleeve.
Account $100k: ALTON_SHARE in COMBO 1 (its daily returns), the rest is the NQ sleeve: cash earning T-bills (BIL) plus the
MNQ trades' $ P&L (rejection model, max risk 60 pts, stop +10, 1R target, 9:30 VWAP, zones of 3+ level kinds).
Contracts: K x (the drawdown rule '2 MNQ; 3 if DD < $150; 1 if DD > $300', or fixed), K scales with the sleeve.
Days: the NQ test sessions that have Alton data (Sep 28 - Dec 1 2026, Oct 16-30 missing in the NQ data)."""
import numpy as np, pandas as pd
import orderflow_dd_sizing as Z
ACC = 100_000
a = pd.read_csv('results/alton/combo1_daily_returns.csv', index_col=0, parse_dates=True)
d = Z.load('risk_c60_b10_1R'); d['day'] = d.t.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
days = sorted(set(d.session) | set(pd.read_csv('results/orderflow/rejection/summary_risk.csv').head(0).columns))
D34 = open('orderflow_run_rej.sh').read().split('D34=')[1].split('\n')[0].split(',') + ['2026-10-12', '2026-10-13', '2026-10-14', '2026-10-15']
days = sorted(x for x in D34 if pd.Timestamp(x) in a.index)
a = a.loc[pd.to_datetime(days)]


def stats(r, name):
    eq = (1 + r).cumprod(); dd = (eq / eq.cummax() - 1).min()
    return dict(portfolio=name, total_pct=round(100 * (eq.iloc[-1] - 1), 2), max_dd_pct=round(100 * dd, 2),
                worst_day_pct=round(100 * r.min(), 2), vol_ann_pct=round(100 * r.std() * np.sqrt(252), 1),
                sharpe=round(r.mean() / r.std() * np.sqrt(252), 2) if r.std() > 0 else np.nan,
                return_per_dd=round((eq.iloc[-1] - 1) / -dd, 2) if dd < 0 else np.nan)


rows, curves = [], {}
alton = a.combo1
rows.append(stats(alton, '100% Alton COMBO 1')); curves['100% Alton COMBO 1'] = alton
for rule_name, rule in (('DD rule', ('dd_step', 2, 150, 300, 3)), ('fixed 2', ('fixed', 2))):
    dd_, _ = Z.replay(d, rule)
    unit_pnl = dd_.groupby('session').usd.sum().reindex(days).fillna(0)      # $ per 1x the rule
    for share in (0.5,):
        sleeve = ACC * (1 - share)
        for K in (1, 2, 4, 6):
            nq = (K * unit_pnl.values / sleeve) + a.bil.values                 # sleeve daily return (P&L + T-bills on its cash)
            port = share * alton + (1 - share) * pd.Series(nq, index=a.index)
            name = f'{int(share*100)}% Alton + {int((1-share)*100)}% NQ sleeve ({rule_name} x{K}: ~{K * (1.6 if rule_name == "DD rule" else 2):.0f} MNQ avg)'
            rows.append(stats(port, name)); curves[name] = port
            if K == 1 and rule_name == 'DD rule':
                rows.append(stats(pd.Series(nq, index=a.index), f'NQ sleeve alone ({rule_name} x{K}, on $50k)'))
corr = np.corrcoef(alton.values, unit_pnl.values)[0, 1]
r = pd.DataFrame(rows); r.to_csv('results/orderflow/rejection/portfolio_alton_nq.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 80); print(r.to_string(index=False))
print(f'days: {len(days)} ({days[0]} .. {days[-1]});  correlation of daily returns Alton vs NQ sleeve: {corr:.2f}')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(13, 6))
for k, v in curves.items():
    if 'fixed' in k: continue
    ax.plot(range(len(v)), 100 * ((1 + v).cumprod() - 1), lw=2 if 'Alton COMBO 1' == k[5:] else 1.5, label=k)
ax.set_xticks(range(0, len(days), 3)); ax.set_xticklabels([x[5:] for x in days[::3]])
ax.axhline(0, color='#888', lw=.8); ax.set_ylabel('% return on $100k'); ax.grid(alpha=.2); ax.legend(fontsize=9)
ax.set_title(f'Alton COMBO 1 alone vs half Alton + half NQ rejection sleeve ({len(days)} trading days with NQ data, gap Oct 16-30 skipped)')
fig.tight_layout(); fig.savefig('results/orderflow/rejection/portfolio_alton_nq.png', dpi=110)
