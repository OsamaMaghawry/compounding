"""$10,000 account trading QQQ or TQQQ on the NQ order-flow signals ($100-per-MNQ risk cap = 50 NQ pts).
Each trade uses the full account (no margin); P&L compounds trade to trade. Per-trade % comes from
orderflow_copy_to_etf.py (ETF prices minute by minute, costs: 1/1.5 bp per side in regular hours, 4/6 bp outside).
Modes: ALL = every signal (a margin account: the $25k pattern-day-trader rule was removed by FINRA,
             effective June 4, 2026; brokers have until Oct 2027 to switch over);
       1/DAY = only the first trade each day (a cash account: settled cash once a day).
Shorts: a short signal is taken as a short sale of the ETF (needs margin); 'long only' skips shorts."""
import pandas as pd, numpy as np
R = 'results/orderflow/riskcap'; CAP = 50; START = 10_000
VN = {'mh': 'A reset 9:30 (market hours)', 'pre': 'B carry (market hours)', 'full': 'Full day'}
rows, curves = [], {}
for v, name in VN.items():
    for tf in (2, 5):
        T = pd.read_csv(f'{R}/c{CAP}_{v}{tf}_21d_etf_copy_trades.csv')
        T['date'] = T.entry.str[:10]; T = T.sort_values('entry')
        for (setup, tp), g in T.groupby(['setup', 'tp']):
            for mode in ('ALL', '1/DAY'):
                for side in ('long+short', 'long only'):
                    x = g if side == 'long+short' else g[g.side == 1]
                    if mode == '1/DAY': x = x.groupby('date').head(1)
                    for sym, col in (('QQQ', 'qqq_pct'), ('TQQQ', 'tqqq_pct')):
                        if not len(x): continue
                        eq = START * np.cumprod(1 + x[col].values); pnl = np.diff(np.r_[START, eq])
                        dd = (eq - np.maximum.accumulate(np.r_[START, eq])[1:]).min()
                        days = x.groupby('date')[col].apply(lambda r: np.prod(1 + r) - 1)
                        rows.append(dict(version=name, tf=tf, setup=setup, tp=tp, mode=mode, side=side, etf=sym,
                                         trades=len(x), win=round((pnl > 0).mean(), 2), profit=round(eq[-1] - START),
                                         ret_pct=round(100 * (eq[-1] / START - 1), 1), worst_trade=round(pnl.min()),
                                         best_trade=round(pnl.max()), max_dd=round(dd),
                                         red_days=f'{(days < 0).sum()}/{len(days)}'))
                        curves[(name, tf, setup, tp, mode, side, sym)] = pd.Series(eq, index=x.entry.values)
X = pd.DataFrame(rows); X.to_csv(f'{R}/etf_10k_summary.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400)
if __name__ == '__main__':
    for mode in ('ALL', '1/DAY'):
        s = X[(X['mode'] == mode) & (X.etf == 'TQQQ')].sort_values('profit', ascending=False).head(12)
        print(f'\n=== TQQQ, {mode}'); print(s.drop(columns=['mode']).to_string(index=False))
        s = X[(X['mode'] == mode) & (X.etf == 'QQQ')].sort_values('profit', ascending=False).head(6)
        print(f'\n=== QQQ, {mode}'); print(s.drop(columns=['mode']).to_string(index=False))
