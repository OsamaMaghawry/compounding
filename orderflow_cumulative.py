"""Cumulative tables across all batches: full day (full{tf}_), market hours A (mh{tf}_, GLOBEX rows), B (pre{tf}_, RTH rows)."""
import pandas as pd, numpy as np, glob, os
B = ['sep', 'nov3d', 'nov5_9', 'nov10_12', 'nov13_17', 'nov18_24']
V = [('Full day', 'full', 'GLOBEX'), ('A reset 9:30', 'mh', 'GLOBEX'), ('B carry, RTH trades', 'pre', 'RTH')]
rows = []
for name, p, hrs in V:
    for tf in (2, 5):
        for b in B:
            f = f'results/orderflow/{p}{tf}_{b}_structure_strategy_trades.csv'
            if not os.path.exists(f): continue
            t = pd.read_csv(f); t = t[t.hours == hrs]
            g = t.groupby(['setup', 'tp']).pnl.agg(['size', 'sum'])
            for (s, tp), r in g.iterrows(): rows.append(dict(version=name, tf=tf, setup=s, tp=tp, b=b, n=r['size'], pts=r['sum']))
R = pd.DataFrame(rows)
P = R.pivot_table(index=['version', 'tf', 'setup', 'tp'], columns='b', values='pts', aggfunc='sum').reindex(columns=B)
P['total'] = P.sum(axis=1); P['pos_batches'] = (P[B] > 0).sum(axis=1)
P['trades'] = R.groupby(['version', 'tf', 'setup', 'tp']).n.sum()
P.round(0).to_csv('results/orderflow/cumulative_all_versions.csv')
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300)
print(P.round(0).sort_values('total', ascending=False).to_string())
