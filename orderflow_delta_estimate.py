"""Can cumulative delta be ESTIMATED from plain 1-min OHLCV bars (no buy/sell data)?
Builds proxy buy/sell columns from the 28 days where we have the real ones (Databento / DeltaMint),
so the strategy code can be run unchanged on 'real' vs each 'proxy' file.
Proxies (x = estimated buy share mapped to -1..+1; buy = v(1+x)/2, sell = v(1-x)/2, intrabar hi/lo unknown):
  sign  : x = sign(close - open)                      (candle colour)
  clv   : x = ((c-l) - (h-c)) / (h-l)                 (where the bar closed inside its range)
  tick  : x = sign(close - previous close)            (tick rule on 1-min closes)
"""
import numpy as np, pandas as pd
fs = ['results/orderflow/nq_flow_1m_4days.csv'] + [f'results/orderflow/nq_flow_1m_{k}.csv.gz' for k in
      ['nov3d', 'nov5_9', 'nov10_12', 'nov13_17', 'nov18_24', 'nov25_30', 'dec1_4']]
cols = ['day', 'time', 'o', 'h', 'l', 'c', 'v', 'buy', 'sell', 'hi', 'lo']
df = pd.concat([pd.read_csv(f, usecols=lambda x: x in cols) for f in fs]).drop_duplicates('time').sort_values('time')
df.to_csv('results/orderflow/est/flow_real.csv.gz', index=False)
rng = (df.h - df.l).replace(0, np.nan)
X = {'sign': np.sign(df.c - df.o),
     'clv': (((df.c - df.l) - (df.h - df.c)) / rng).fillna(0),
     'tick': np.sign(df.c - df.c.shift()).fillna(0)}
for k, x in X.items():
    p = df.copy(); p['buy'] = (p.v * (1 + x) / 2).round().astype(int); p['sell'] = p.v - p.buy
    p['hi'] = np.nan; p['lo'] = np.nan
    p.to_csv(f'results/orderflow/est/flow_{k}.csv.gz', index=False)
    real = (df.buy - df.sell); est = (p.buy - p.sell)
    print(k, '1-min delta correlation with real:', round(np.corrcoef(real, est)[0, 1], 3))
