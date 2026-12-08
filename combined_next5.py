"""Unseen check of the combined test (turn setup with extended + deep skip rules, no stop-size rule, + pause-continuation,
one position at a time) on June 24, 25, 26, 29, 30. All rules and cut-offs unchanged (set on June 1-10)."""
import os, numpy as np, pandas as pd, structure_5s as S5, structure_comp as S, structure_cont as C
P = 'results/structure_5s/nq_5s_2026-06-24_30.csv.gz'; OUT = 'results/structure_5s/next5b/'; os.makedirs(OUT, exist_ok=True)
if os.path.exists(P):
    B = pd.read_csv(P); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
else:
    B = S5.load(['2026-06-23', '2026-06-24', '2026-06-25', '2026-06-26', '2026-06-28', '2026-06-29', '2026-06-30']).drop(columns=['b']); B.to_csv(P, index=False)
B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str)
DAYS = ['2026-06-24', '2026-06-25', '2026-06-26', '2026-06-29', '2026-06-30']; EXT, DEEP = 1.71, 0.76
T = []
for d in DAYS:
    D = B[B.gday == d].reset_index(drop=True); ix = {t: i for i, t in enumerate(D.ts)}; atr = D.atr1m.fillna(D.atr1m.median()).values
    x = S.run(D, 'int', 'trail')
    if len(x):
        g = x.groupby('entry').agg(side=('side', 'first'), exit=('exit', 'max'), contracts=('contracts', 'first'), risk=('risk_pts', 'first'), usd=('usd', 'sum'),
                                   why=('why', 'last'), entry_px=('entry_px', 'first'), top=('top', 'first'), low=('low', 'first'), LH=('LH', 'first'), sig=('signal_time', 'first')).reset_index()
        ext = [abs(r.entry_px - r.top) / atr[ix[r.sig]] for r in g.itertuples()]
        dep = [abs(r.LH - r.low) / abs(r.low - r.top) if r.low != r.top else 1 for r in g.itertuples()]
        g = g[(np.array(ext) <= EXT) & (np.array(dep) <= DEEP)]; g['setup'] = 'turn'; g['day'] = d; T.append(g)
    y = C.run(D, 1.5, 36)
    if len(y): y = y.rename(columns={'risk_pts': 'risk'}); y['setup'] = 'pause-continue'; y['day'] = d; T.append(y)
T = pd.concat(T).sort_values('entry'); out, busy = [], None
for r in T.itertuples():
    if busy is not None and r.entry <= busy: continue
    out.append(r); busy = r.exit
T = pd.DataFrame(out)[['day', 'setup', 'entry', 'side', 'contracts', 'risk', 'exit', 'why', 'usd']]; T.to_csv(OUT + 'combined_trades.csv', index=False)
D = T.groupby('day').agg(trades=('usd', 'size'), wins=('usd', lambda s: int((s > 0).sum())), usd=('usd', 'sum')).reindex(DAYS, fill_value=0)
D['win'] = (D.wins / D.trades).map('{:.0%}'.format); D['cum'] = D.usd.cumsum(); print(D[['trades', 'win', 'usd', 'cum']].round(0).to_string())
a = sorted(T.usd, reverse=True); tot = T.usd.sum()
print(f"\ntrades {len(T)} ({len(T) / 5:.1f}/day)  win {(T.usd > 0).mean():.0%}  total {tot:+,.0f}  without top3 {sum(a[3:]):+,.0f}  avg win {T.usd[T.usd > 0].mean():,.0f}  avg loss {T.usd[T.usd < 0].mean():,.0f}")
print(f"green days {(D.usd > 0).sum()}/5  best day {D.usd.max():+,.0f}  worst day {D.usd.min():+,.0f}  lowest point {D.cum.min():+,.0f}")
print(T.groupby('setup').usd.agg(['size', 'sum']).to_string())
r = B[(B.ts.dt.hour * 60 + B.ts.dt.minute).between(570, 959) & B.gday.isin(DAYS)]
for d, g in r.groupby('gday'): print(d, 'move', round(g.c.iloc[-1] - g.o.iloc[0]), 'range', round(g.h.max() - g.l.min()))
