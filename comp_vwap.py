"""User rule (Dec 8): best trades are prepared NEAR VWAP. A trade far from VWAP must be very clear: low risk AND a continuation
of a clear trend (major structure: last two major highs AND lows both falling for a short, both rising for a long).
setup_vwap_atr = closest distance to VWAP of the setup points (end of black move, component low, LH), in 1-min ATRs."""
import numpy as np, pandas as pd, itertools, structure_comp as S, structure_turn as TU
A = S.all_days(); F = pd.read_csv('results/structure_5s/comp/trade_features.csv'); F['entry'] = pd.to_datetime(F.entry, utc=True).dt.tz_convert('America/New_York')
add = []
for d in S.DAYS:
    D = A[d]; T = S.run(D, 'int', 'trail')
    if not len(T): continue
    ix = {t: i for i, t in enumerate(D.ts)}; vw = D.vwap.values; h, l = D.h.values, D.l.values; atr = D.atr1m.fillna(D.atr1m.median()).values
    PJ = TU.prep(D)[2]
    for e, g in T.groupby('entry'):
        r = g.iloc[0]; t = ix[r.signal_time]; s = 1 if r.side == 'long' else -1
        pts = [(ix[r.top_time], r.top), (ix[r.low_time], r.low), (ix[r.LH_time], r.LH)]
        sv = min(abs(p - vw[i]) for i, p in pts) / atr[t]
        H = [h[p[0]] for p in PJ if p[1] == 1 and p[2] <= t][-2:]; L = [l[p[0]] for p in PJ if p[1] == -1 and p[2] <= t][-2:]
        trend = len(H) == 2 and len(L) == 2 and (((H[1] < H[0]) and (L[1] < L[0])) if s == -1 else ((H[1] > H[0]) and (L[1] > L[0])))
        add.append(dict(entry=e, setup_vwap_atr=sv, trend_cont=trend))
F = F.merge(pd.DataFrame(add), on='entry'); F.to_csv('results/structure_5s/comp/trade_features.csv', index=False)
q = pd.qcut(F.setup_vwap_atr.rank(method='first'), 4, labels=['Q1 nearest', 'Q2', 'Q3', 'Q4 farthest'])
print(F.groupby(q, observed=True).agg(n=('usd', 'size'), lo=('setup_vwap_atr', 'min'), hi=('setup_vwap_atr', 'max'), win=('usd', lambda x: (x > 0).mean()), usd=('usd', 'sum')).round(2).to_string())
print(F.groupby('trend_cont').agg(n=('usd', 'size'), win=('usd', lambda x: (x > 0).mean()), usd=('usd', 'sum')).round(2).to_string())
first = F.day <= '2026-06-10'; A8, B5 = F[first], F[~first]
rc = A8.risk_atr.quantile(.25); ec = A8.ext_atr.quantile(.75); dc = A8.pullback_depth.quantile(.75)
rows = []
for near in (0.5, 1.0, 1.5, 2.0, 3.0):
    for base in ('VWAP rule only', 'VWAP rule + not extended + not deep'):
        def keep(X):
            m = (X.setup_vwap_atr <= near) | ((X.risk_atr <= rc) & X.trend_cont)
            if base != 'VWAP rule only': m &= (X.ext_atr <= ec) & (X.pullback_depth <= dc)
            return X[m]
        r = {'near VWAP = within (ATR)': near, 'rules': base}
        for name, X in (('first 8 days', A8), ('last 5 days (unseen)', B5)):
            Y = keep(X); g = Y.groupby('day').usd.sum().reindex(X.day.unique(), fill_value=0); a = sorted(Y.usd, reverse=True)
            r[name] = f"{len(Y) / X.day.nunique():.1f}/day {(Y.usd > 0).mean():.0%} {Y.usd.sum():+,.0f} (no top3 {sum(a[3:]):+,.0f}) green {int((g > 0).sum())}/{X.day.nunique()} best day {g.max():+,.0f}"
        rows.append(r)
R = pd.DataFrame(rows); R.to_csv('results/structure_5s/comp/vwap_rule_split_test.csv', index=False)
pd.set_option('display.width', 300); pd.set_option('display.max_colwidth', 90); print(R.to_string(index=False))
