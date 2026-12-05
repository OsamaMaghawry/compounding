"""Structure exits (E1/E2/E3) and the N1 entry on all 21 sessions. env: MARKET_HOURS / RTH_TRADES, TF, MAX_RISK_PTS,
STRUCT_EXIT, ENTRY_N1, SETUP, TP, NAME.  Writes one summary row + the trades."""
import os, glob, numpy as np, pandas as pd
import orderflow_structure_strategy as S
SETUP = os.environ.get('SETUP', 'PULLBACK'); TP = os.environ.get('TP', '2R')
fl = [pd.read_csv('results/orderflow/nq_flow_1m_4days.csv')] + [pd.read_csv(f) for f in sorted(glob.glob('results/orderflow/nq_flow_1m_nov*.csv.gz'))]
df = pd.concat(fl).drop_duplicates('time').sort_values('time').reset_index(drop=True)
df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York'); S.df = df
BAT = {'sep': ['2026-09-28', '2026-09-29', '2026-09-30', '2026-10-01'], 'nov2-4': ['2026-11-02', '2026-11-03', '2026-11-04'],
       'nov5-9': ['2026-11-05', '2026-11-06', '2026-11-09'], 'nov10-12': ['2026-11-10', '2026-11-11', '2026-11-12'],
       'nov13-17': ['2026-11-13', '2026-11-16', '2026-11-17'], 'nov18-24': ['2026-11-18', '2026-11-19', '2026-11-20', '2026-11-23', '2026-11-24']}
T = []
for bn, ss in BAT.items():
    for s in ss:
        b = S.bars(s); st = S.state(b)
        for t in S.simulate(b, st, S.signals(b, st, SETUP), TP, rth_only=S.RTH_TRADES): t.update(batch=bn, session=s); T.append(t)
T = pd.DataFrame(T); usd = 2 * T.pnl
eq = usd.cumsum(); bb = T.groupby('batch').pnl.sum()
row = dict(name=os.environ.get('NAME'), exit=os.environ.get('STRUCT_EXIT') or 'none', N1=os.environ.get('ENTRY_N1') == '1',
           trades=len(T), win=round((usd > 0).mean(), 2), usd_mnq=round(usd.sum()), usd_nq=round(10 * usd.sum()),
           avg_trade=round(usd.mean(), 1), worst=round(usd.min()), max_dd=round((eq - eq.cummax().clip(lower=0)).min()),
           pos_batches=f'{(bb > 0).sum()}/6', **{b: round(2 * bb.get(b, 0)) for b in BAT})
os.makedirs('results/orderflow/exits', exist_ok=True)
pd.DataFrame([row]).to_csv(f"results/orderflow/exits/{row['name']}.csv", index=False)
T.to_csv(f"results/orderflow/exits/{row['name']}_trades.csv", index=False)
