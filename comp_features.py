"""Measure the user's 'don't enter' traits on every components-test trade (intermediate components, exit on components):
choppy (efficiency ratio, VWAP crossings over 10 min), wide (stop / ATR), extended (entry distance from the end of the black
move, in stops and ATRs; break candle size), not clean (depth of the pullback to point 3)."""
import numpy as np, pandas as pd, structure_comp as S
A = S.all_days(); R = []
for d in S.DAYS:
    D = A[d]; T = S.run(D, 'int', 'trail')
    if not len(T): continue
    ix = {t: i for i, t in enumerate(D.ts)}; c, vw, h, l = D.c.values, D.vwap.values, D.h.values, D.l.values
    atr = D.atr1m.fillna(D.atr1m.median()).values
    for e, g in T.groupby('entry'):
        r = g.iloc[0]; t = ix[r.signal_time]; s = 1 if r.side == 'long' else -1; w = slice(max(t - 120, 0), t + 1)
        path = np.abs(np.diff(c[w])).sum(); er = abs(c[t] - c[max(t - 120, 0)]) / path if path else 0
        crosses = int((np.diff(np.sign(c[w] - vw[w])) != 0).sum())
        leg = abs(r.low - r.top); depth = abs(r.LH - r.low) / leg if leg else np.nan
        R.append(dict(day=d, entry=e, side=r.side, usd=g.usd.sum(), risk_atr=r.risk_pts / atr[t], ext_R=abs(r.entry_px - r.top) / r.risk_pts,
                      ext_atr=abs(r.entry_px - r.top) / atr[t], vwap_atr=s * (r.entry_px - vw[t]) / atr[t], er10=er, vwap_cross10=crosses,
                      pullback_depth=depth, break_candle_atr=(h[t] - l[t]) / atr[t], last1m_atr=s * (c[t] - c[max(t - 12, 0)]) / atr[t]))
F = pd.DataFrame(R); F.to_csv('results/structure_5s/comp/trade_features.csv', index=False)
print(len(F), 'trades'); pd.set_option('display.width', 250)
for col in ['risk_atr', 'ext_R', 'ext_atr', 'vwap_atr', 'er10', 'vwap_cross10', 'pullback_depth', 'break_candle_atr', 'last1m_atr']:
    q = pd.qcut(F[col].rank(method='first'), 4, labels=['Q1 low', 'Q2', 'Q3', 'Q4 high'])
    t = F.groupby(q, observed=True).agg(n=('usd', 'size'), lo=(col, 'min'), hi=(col, 'max'), win=('usd', lambda x: (x > 0).mean()), usd=('usd', 'sum'), avg=('usd', 'mean'))
    print('\n' + col); print(t.round(2).to_string())
