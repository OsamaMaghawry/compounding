"""Build 1-minute NQ bars with order flow from Databento trades (GLBX.MDP3, NQ.v.0).

Per minute: o,h,l,c (trade prices), v, buy (aggressor = buyer, side 'A'... see below),
sell, and hi/lo = the highest / lowest running delta inside the minute, measured from the
minute's start (same meaning as DeltaMint's futures_flow 'hi'/'lo').
Databento trade 'side' = side of the AGGRESSOR: 'B' buy (lifted the ask), 'A' sell (hit the
bid), 'N' none (not counted in buy/sell).
Roll: NQ.v.0 is the front contract by volume; instrument_id changes on roll days, the bars
just follow the series (a roll day is flagged in column 'iid').
Output: results/orderflow/nq_flow_1m_<month>.csv (and a copy in market-data).
Columns match results/orderflow/nq_flow_1m_4days.csv: day,time,o,h,l,c,v,buy,sell,ts,hi,lo
('day' = UTC date like the DeltaMint rows).
"""
import glob, os, sys
import numpy as np, pandas as pd
import databento as db

SRC = sys.argv[1] if len(sys.argv) > 1 else '/home/user/market-data/databento/GLBX_NQ_trades/2026-11'
TAG = os.path.basename(SRC.rstrip('/'))
out = []
for f in sorted(glob.glob(f'{SRC}/*.dbn.zst')):
    t = db.DBNStore.from_file(f).to_df(price_type='float', pretty_ts=True, map_symbols=False)
    if t.empty:
        continue
    t = t.reset_index()
    t['sgn'] = np.where(t.side == 'B', 1, np.where(t.side == 'A', -1, 0)) * t['size']
    t['min'] = t.ts_event.dt.floor('min')
    t['run'] = t.groupby('min').sgn.cumsum()
    g = t.groupby('min')
    b = pd.DataFrame({'o': g.price.first(), 'h': g.price.max(), 'l': g.price.min(), 'c': g.price.last(),
                      'v': g['size'].sum(),
                      'buy': t[t.side == 'B'].groupby('min')['size'].sum(),
                      'sell': t[t.side == 'A'].groupby('min')['size'].sum(),
                      'hi': g.run.max().clip(lower=0), 'lo': g.run.min().clip(upper=0),
                      'iid': g.instrument_id.last(), 'n': g.size.size() if False else g['size'].count()})
    b[['buy', 'sell']] = b[['buy', 'sell']].fillna(0).astype(int)
    b = b.reset_index().rename(columns={'min': 'tsu'})
    out.append(b)
    print(os.path.basename(f), len(t), 'trades', len(b), 'minutes', 'iid', sorted(t.instrument_id.unique()))
B = pd.concat(out, ignore_index=True).sort_values('tsu')
B['time'] = (B.tsu.astype('int64') // 10**9).astype(int)
B['day'] = B.tsu.dt.strftime('%Y-%m-%d')
B['ts'] = B.tsu.dt.tz_convert('America/New_York')
B = B[['day', 'time', 'o', 'h', 'l', 'c', 'v', 'buy', 'sell', 'ts', 'hi', 'lo', 'iid', 'n']]
p = f'results/orderflow/nq_flow_1m_{TAG}.csv.gz'
B.to_csv(p, index=False)
B.to_csv(f'/home/user/market-data/databento/GLBX_NQ_trades/nq_flow_1m_{TAG}.csv.gz', index=False)
print(p, len(B), 'minutes', B.ts.min(), B.ts.max())
