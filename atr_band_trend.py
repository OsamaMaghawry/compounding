"""ATR band long + higher-timeframe trend filter (user request Dec 7).  A long is allowed only if, at the signal bar:
  1h  : the last COMPLETED 1-hour close > 50-period SMA of 1-hour closes (the '50-hour MA')
  4h  : the last completed 4-hour close > 50-period SMA of 4-hour closes
  1d  : yesterday's Nasdaq-100 close > its 50-day SMA (NDX from EODHD; NQ tracks it)
  1h+4h, 1h+1d : both
Entry rules / stops / exits exactly as atr_band_v2.py.  Jul-Dec, 1 MNQ, after fees.
  VIX < 18 : previous day's VIX close under 18 (no ATR trades on VIX >= 18 days)"""
import numpy as np, pandas as pd
from multiprocessing import Pool
exec(open('atr_band_v2.py').read().split("if __name__ == '__main__':")[0])


def htf(sec):
    g = d.assign(k=d.time // sec * sec).groupby('k').c.last()
    ma = g.rolling(50).mean(); up = (g > ma)
    # value usable from the END of that bar: key + sec
    s = pd.Series(up.values, index=g.index + sec)
    return s.reindex(B.b5.values, method='ffill').fillna(False).values.astype(bool)   # B.b5 = start of the signal bar
                                                                                         # (reclaim: signal bar i, entry at i+1)
U1, U4 = htf(3600), htf(4 * 3600)
import os
nd = pd.read_csv(os.environ.get('NDX', 'results/atr_band/v2/ndx_daily.csv')); nd['ma'] = nd.close.rolling(50).mean(); nd['up'] = nd.close > nd.ma
prev_up = {}
for s_ in sorted(B.ses.unique()):
    p = nd[nd.date < s_]; prev_up[s_] = bool(p.up.iloc[-1]) if len(p) and not np.isnan(p.ma.iloc[-1]) else False
UD = B.ses.map(prev_up).values.astype(bool)
vx = pd.read_csv(os.environ.get('VIXF', 'results/orderflow/rejection/vix_2026.csv'))
VXP = {s_: float(vx[vx.date < s_].close.iloc[-1]) for s_ in sorted(B.ses.unique()) if (vx.date < s_).any()}
UV = B.ses.map(lambda s_: VXP.get(s_, 99) < 18).values.astype(bool)
FILT = {'none': None, '1h > MA50': U1, '4h > MA50': U4, 'daily > MA50': UD, '1h + 4h': U1 & U4, '1h + daily': U1 & UD, 'VIX < 18': UV, 'VIX < 18 + daily': UV & UD}
CASES = [(2.0, 'touch', 1.5, (570, 600), '9:30-10:00'), (2.0, 'touch', 1.5, (570, 960), '9:30-16:00'),
         (2.5, 'touch', 1.5, (570, 960), '9:30-16:00'), (2.5, 'reclaim', 1.5, (570, 960), '9:30-16:00')]


def job(a):
    (K, mode, sa, hrs, hl), fn = a
    T = run(K, mode, sa, 2.0, hrs, FILT[fn]); T.to_csv(f'results/atr_band/v2/trend_k{K}_{mode}_{hl.replace(":", "").replace("-", "to")}_{fn.replace(" ", "").replace(">", "gt").replace("+", "_")}.csv', index=False)
    return dict(band=K, entry=mode, hours=hl, filter=fn, **st(T))


if __name__ == '__main__':
    print('share of RTH bars allowed: 1h', U1[B.hm.between(570, 959)].mean().round(2), '4h', U4[B.hm.between(570, 959)].mean().round(2), 'daily', UD[B.hm.between(570, 959)].mean().round(2))
    import sys
    ONLY = sys.argv[1:] or list(FILT)
    with Pool(4) as p: rows = p.map(job, [(c, f) for c in CASES for f in ONLY])
    R = pd.DataFrame(rows); R.to_csv('results/atr_band/v2/trend_filter_summary.csv' if len(ONLY) == len(FILT) else 'results/atr_band/v2/vix_filter_summary.csv', index=False)
    pd.set_option('display.width', 250); print(R.drop(columns=['avg']).to_string(index=False))
