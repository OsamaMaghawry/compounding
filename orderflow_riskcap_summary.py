"""Summarise the risk-cap test (results/orderflow/riskcap): per cap / version / candle / setup / exit."""
import pandas as pd, numpy as np, os
R = 'results/orderflow/riskcap'; BS = ['sep', 'nov3d', 'nov5_9', 'nov10_12', 'nov13_17', 'nov18_24']
VN = {'full': ('Full day', 'GLOBEX'), 'mh': ('A reset 9:30', 'GLOBEX'), 'pre': ('B carry', 'RTH')}
rows = []
for cap in (0, 25, 35, 50):
    for v, (name, hrs) in VN.items():
        for tf in (2, 5):
            T = []
            for b in BS:
                f = f'{R}/c{cap}_{v}{tf}_{b}_structure_strategy_trades.csv'
                if os.path.getsize(f) > 5:
                    t = pd.read_csv(f); t = t[t.hours == hrs]; t['b'] = b; T.append(t)
            T = pd.concat(T)
            E = pd.read_csv(f'{R}/c{cap}_{v}{tf}_21d_etf_copy_summary.csv')
            for (s, tp), g in T.groupby(['setup', 'tp']):
                g = g.sort_values('entry'); eq = g.pnl.cumsum()
                bb = g.groupby('b').pnl.sum()
                e = E[(E.setup == s) & (E.tp == tp)]
                rows.append(dict(cap='3xATR' if cap == 0 else cap, version=name, tf=tf, setup=s, tp=tp, trades=len(g),
                                 pts=round(g.pnl.sum()), usd_mnq=round(2 * g.pnl.sum()), win=round((g.pnl > 0).mean(), 2),
                                 worst=round(g.pnl.min()), maxDD=round((eq - eq.cummax().clip(lower=0)).min()),
                                 pos_batches=f'{(bb > 0).sum()}/{len(bb)}',
                                 qqq=e.QQQ_pct.iloc[0] if len(e) else np.nan, tqqq=e.TQQQ_pct.iloc[0] if len(e) else np.nan))
X = pd.DataFrame(rows); X.to_csv(f'{R}/riskcap_summary.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400)
if __name__ == '__main__':
    print(X[X.tp == '2R'].sort_values(['setup', 'version', 'tf', 'cap'], key=lambda c: c.astype(str)).to_string(index=False))
