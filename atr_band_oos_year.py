"""Unseen year for the ATR-band long (Jul 2025 - Jun 2026, Databento 1-min bars bought Dec 7, never used before).
Exactly the rules picked on Jul-Dec 2026 (atr_band_v2.py / atr_band_trend.py), nothing re-tuned.  1 MNQ, after fees."""
import os, numpy as np, pandas as pd
os.environ.update(NQ_1M='results/atr_band/oos_year/nq_1m_2025-07_2026-06.csv.gz', START='2025-07-08',
                  NDX='results/atr_band/oos_year/ndx_daily.csv', VIXF='results/atr_band/oos_year/vix_daily.csv')
from multiprocessing import Pool
exec(open('atr_band_trend.py').read().rsplit("if __name__ == '__main__':", 1)[0])
CASES = [(2.0, 'touch', 1.5, (570, 600), '9:30-10:00'), (2.0, 'touch', 1.5, (570, 960), '9:30-16:00'),
         (2.5, 'touch', 1.5, (570, 960), '9:30-16:00'), (2.5, 'reclaim', 1.5, (570, 960), '9:30-16:00')]
FL = ['none', 'VIX < 18', 'daily > MA50']


def job2(a):
    (K, mode, sa, hrs, hl), fn = a
    T = run(K, mode, sa, 2.0, hrs, FILT[fn])
    T.to_csv(f'results/atr_band/oos_year/trades_k{K}_{mode}_{hl.replace(":", "").replace("-", "to")}_{fn.replace(" ", "").replace(">", "gt").replace("<", "lt")}.csv', index=False)
    p = T.usd.values if len(T) else np.array([0.])
    eq = np.cumsum(p); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    m = T.assign(m=T.session.str[:7]).groupby('m').usd.sum() if len(T) else pd.Series(dtype=float)
    q = T.assign(q=pd.PeriodIndex(T.session, freq='Q').astype(str)).groupby('q').usd.sum().round().astype(int).to_dict() if len(T) else {}
    return dict(band=K, entry=mode, hours=hl, filter=fn, trades=len(T), win_pct=round(100 * (T.usd > 0).mean()) if len(T) else 0,
                usd=round(eq[-1]), maxDD=round(dd), green_months=int((m > 0).sum()), red_months=int((m < 0).sum()), **q)


if __name__ == '__main__':
    print('VIX<18 share of sessions:', round(np.mean([VXP.get(s, 99) < 18 for s in B.ses.unique() if s >= '2025-07-08']), 2))
    with Pool(4) as p: rows = p.map(job2, [(c, f) for c in CASES for f in FL])
    R = pd.DataFrame(rows).fillna(0); R.to_csv('results/atr_band/oos_year/summary.csv', index=False)
    pd.set_option('display.width', 250); print(R.to_string(index=False))
