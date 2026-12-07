"""Swing character: NIGHT vs NEW YORK (NQ).  How clean / choppy are the moves?
Samples: A = Sep 16 - Dec 4 2026, B = Sep 18 - Dec 12 2025 (same windows as overnight_study.py).
Sessions (ET): NY 09:30-16:00 | POST 16-17 | ASIA 18-02 | LONDON 02-08 | PRE 08-09:30.
SWINGS = zigzag on highs/lows: a swing ends when price comes back K x ATR from its extreme (ATR = 14 x 5-min bars, so the
threshold adapts to how fast the market is at that hour).  K = 2 ('swings') and K = 4 ('big moves').
For every swing (assigned to the session where it starts):
  size (points and ATR), duration, speed (ATR per hour),
  EFFICIENCY  = net move / total distance travelled by the closes (1 = straight line, 0.2 = very choppy),
  EMA TOUCH % = share of the swing's bars whose range touches the 20 EMA (1-min and 5-min charts),
  WRONG SIDE % = share of bars that CLOSE on the wrong side of the 20 EMA (against the move),
  GIVE-BACK   = size of the next swing / this swing (>100% = the move was fully erased = V reversal)."""
import os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
from overnight_study import load
OUT = 'results/swing_study/'; os.makedirs(OUT, exist_ok=True)
SES = ['NY', 'POST', 'ASIA', 'LONDON', 'PRE']


def session(m):
    return np.select([(m >= 570) & (m < 960), (m >= 960) & (m < 1020), (m >= 1080) | (m < 120), (m >= 120) & (m < 480), (m >= 480) & (m < 570)],
                     SES, 'CLOSED')


def resample(F, n):
    if n == 1: return F[['time', 'ts', 'o', 'h', 'l', 'c']].reset_index(drop=True)
    g = F.time // (60 * n) * (60 * n)
    B = F.groupby(g).agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last')).reset_index()
    B['ts'] = pd.to_datetime(B.time, unit='s', utc=True).dt.tz_convert('America/New_York'); return B


def prep(F):
    B1 = resample(F, 1); B5 = resample(F, 5)
    tr = np.maximum(B5.h - B5.l, np.maximum((B5.h - B5.c.shift()).abs(), (B5.l - B5.c.shift()).abs()))
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean().shift()                   # known from the last finished 5-min bar
    for B in (B1, B5):
        B['atr'] = (B.time // 300 * 300).map(dict(zip(B5.time, atr))).values
        B['ema'] = B.c.ewm(span=20, adjust=False).mean()
        B['m'] = B.ts.dt.hour * 60 + B.ts.dt.minute; B['ses'] = session(B.m.values)
        B['gap'] = B.time.diff().fillna(60) > 3600                             # daily 17-18 break / weekend
    return B1, B5


def zigzag(B, K):
    h, l, th, gap = B.h.values, B.l.values, K * B.atr.values, B.gap.values
    piv = []; d = 0; hi, lo, hi_i, lo_i = h[0], l[0], 0, 0
    for i in range(1, len(B)):
        if gap[i] or not np.isfinite(th[i]):                                   # restart after the daily break
            d = 0; hi, lo, hi_i, lo_i = h[i], l[i], i, i; piv.append((None, None)); continue
        if h[i] > hi: hi, hi_i = h[i], i
        if l[i] < lo: lo, lo_i = l[i], i
        if d >= 0 and hi - l[i] >= th[i] and (d == 1 or hi_i < i):           # top confirmed
            if d == 0: piv.append((lo_i, -1))
            piv.append((hi_i, 1)); d = -1; lo, lo_i = l[i], i
        elif d <= 0 and h[i] - lo >= th[i] and (d == -1 or lo_i < i):          # bottom confirmed
            if d == 0: piv.append((hi_i, 1))
            piv.append((lo_i, -1)); d = 1; hi, hi_i = h[i], i
    return piv


def swings(B1, B5, K):
    """Zigzag on 1-min bars; for each swing measure efficiency and the 20-EMA behaviour on the 1-min and 5-min charts."""
    piv = zigzag(B1, K); rows = []
    c1, e1, h1, l1, t1 = B1.c.values, B1.ema.values, B1.h.values, B1.l.values, B1.time.values
    t5 = B5.time.values
    for (a, sa), (b, sb) in zip(piv[:-1], piv[1:]):
        if a is None or b is None or b - a < 3: continue
        d = 1 if sb == 1 else -1                                               # swing ends at a top -> up swing
        p0, p1 = (l1[a], h1[b]) if d == 1 else (h1[a], l1[b])
        seg = slice(a + 1, b + 1); cc = c1[a:b + 1]
        path = np.abs(np.diff(cc)).sum()
        r = dict(start=B1.ts[a], ses=B1.ses[a], side=d, pts=abs(p1 - p0), atr=B1.atr[a], bars=b - a,
                 eff=abs(cc[-1] - cc[0]) / path if path else np.nan,
                 touch1=np.mean((l1[seg] <= e1[seg]) & (h1[seg] >= e1[seg])),
                 wrong1=np.mean((c1[seg] - e1[seg]) * d < 0))
        j = (t5 >= t1[a] // 300 * 300) & (t5 <= t1[b] // 300 * 300); S5 = B5[j].iloc[1:]
        if len(S5) >= 2:
            r['touch5'] = np.mean((S5.l <= S5.ema) & (S5.h >= S5.ema)); r['wrong5'] = np.mean((S5.c - S5.ema) * d < 0)
            cc5 = S5.c.values; p5 = np.abs(np.diff(cc5)).sum(); r['eff5'] = abs(cc5[-1] - cc5[0]) / p5 if p5 else np.nan
        rows.append(r)
    T = pd.DataFrame(rows); T['size_atr'] = T.pts / T.atr; T['mins'] = T.bars
    T['speed'] = T.size_atr / (T.mins / 60)
    T['giveback'] = (T.pts.shift(-1) / T.pts).where(T.start.shift(-1) - T.start < pd.Timedelta(hours=8))
    return T


def bar_stats(B, label):
    """Whole-session (not only swings): 20-EMA touch rate, EMA crosses per hour, 20-bar efficiency ratio."""
    out = {}
    er = (B.c - B.c.shift(20)).abs() / B.c.diff().abs().rolling(20).sum()
    touch = (B.l <= B.ema) & (B.h >= B.ema); cross = np.sign(B.c - B.ema).diff().abs() > 0
    hours = B.groupby('ses').size() * (5 if label == '5m' else 1) / 60
    for s in SES:
        z = B.ses == s
        out[s] = {f'{label} bars touching EMA20': f'{touch[z].mean():.0%}', f'{label} EMA20 crosses / hour': round(cross[z].sum() / hours[s], 1),
                  f'{label} efficiency (20 bars)': round(er[z].median(), 2), f'{label} ATR (pts, median)': round(B.atr[z].median(), 1)}
    return pd.DataFrame(out)


def summarize(T):
    g = T.groupby('ses'); hrs = {'NY': 6.5, 'POST': 1, 'ASIA': 8, 'LONDON': 6, 'PRE': 1.5}
    ndays = T.start.dt.date.nunique()
    S = pd.DataFrame({'swings': g.size(), 'swings / hour': (g.size() / pd.Series(hrs) / ndays).round(2),
                      'size pts (median)': g.pts.median().round(0), 'size ATR (median)': g.size_atr.median().round(1),
                      'minutes (median)': g.mins.median().round(0), 'speed ATR/hour': g.speed.median().round(1),
                      'efficiency 1m': g.eff.median().round(2), 'efficiency 5m': g.eff5.median().round(2),
                      'EMA20 touched 1m': g.touch1.median().map('{:.0%}'.format), 'EMA20 touched 5m': g.touch5.median().map('{:.0%}'.format),
                      'closes wrong side 1m': g.wrong1.median().map('{:.0%}'.format), 'closes wrong side 5m': g.wrong5.median().map('{:.0%}'.format),
                      'give-back (median)': g.giveback.median().map('{:.0%}'.format), 'fully erased (>100%)': g.giveback.apply(lambda x: (x > 1).mean()).map('{:.0%}'.format),
                      'clean swings (eff >= .5)': g.eff.apply(lambda x: (x >= .5).mean()).map('{:.0%}'.format)})
    return S.reindex(SES).T


if __name__ == '__main__':
    A = load('results/orderflow/nq_flow_1m_ext4.csv.gz', '2026-09-16', '2026-12-04')
    B = load('results/atr_band/oos_year/nq_1m_2025-07_2026-06.csv.gz', '2025-09-18', '2025-12-12')
    pd.set_option('display.width', 250); RES = {}
    for label, F in (('2026', A), ('2025', B)):
        B1, B5 = prep(F)
        bs = pd.concat([bar_stats(B1, '1m'), bar_stats(B5, '5m')]); bs.to_csv(OUT + f'bars_{label}.csv')
        print('=' * 30, label, 'whole session'); print(bs.to_string())
        for K in (2, 4):
            T = swings(B1, B5, K); T.to_csv(OUT + f'swings_{label}_K{K}.csv.gz', index=False)
            S = summarize(T); S.to_csv(OUT + f'summary_{label}_K{K}.csv'); RES[(label, K)] = (T, S)
            print('=' * 30, label, f'swings K={K} ATR'); print(S.to_string())
    pd.to_pickle(RES, OUT + 'res.pkl')
