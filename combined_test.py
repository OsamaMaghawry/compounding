"""Combined test, 13 days: components turn setup (intermediate components, exit when components turn) with the user's
skip rules (wide stop, extended entry, deep pullback; cut-offs set on June 1-10 only) + trend-pause-continuation setup.
One position at a time. MNQ. Challenge check: MFFU 100K Pro ($6K target, $3K EOD trailing drawdown, 50% consistency)."""
import pandas as pd, numpy as np, structure_comp as S
C = 'results/structure_5s/comp/'; K = 'results/structure_5s/cont/'
F = pd.read_csv(C + 'trade_features.csv'); first = F.day <= '2026-06-10'
cut = dict(risk=F[first].risk_atr.quantile(.25), ext=F[first].ext_atr.quantile(.75), deep=F[first].pullback_depth.quantile(.75))
keep = F[(F.risk_atr <= cut['risk']) & (F.ext_atr <= cut['ext']) & (F.pullback_depth <= cut['deep'])]
T = []
for d in S.DAYS:
    x = pd.read_csv(C + f'trades_int_trail_{d}.csv')
    if len(x):
        g = x.groupby('entry').agg(side=('side', 'first'), exit=('exit', 'max'), contracts=('contracts', 'first'), risk=('risk_pts', 'first'), usd=('usd', 'sum'), why=('why', 'last')).reset_index()
        g = g[g.entry.isin(keep[keep.day == d].entry)]; g['setup'] = 'turn'; g['day'] = d; T.append(g)
    y = pd.read_csv(K + f'trades_K1.5_W36_{d}.csv')
    if len(y):
        y = y.rename(columns={'risk_pts': 'risk'})[['entry', 'side', 'exit', 'contracts', 'risk', 'usd', 'why']]; y['setup'] = 'pause-continue'; y['day'] = d; T.append(y)
T = pd.concat(T); T['entry'] = pd.to_datetime(T.entry, utc=True); T['exit'] = pd.to_datetime(T.exit, utc=True); T = T.sort_values('entry')
out, busy = [], None
for r in T.itertuples():                               # one position at a time
    if busy is not None and r.entry <= busy: continue
    out.append(r); busy = r.exit
T = pd.DataFrame(out).drop(columns='Index'); T['entry'] = T.entry.dt.tz_convert('America/New_York'); T['exit'] = T.exit.dt.tz_convert('America/New_York')
T.to_csv('results/structure_5s/combined_trades.csv', index=False)
D = T.groupby('day').agg(trades=('usd', 'size'), wins=('usd', lambda s: int((s > 0).sum())), usd=('usd', 'sum')).reindex(S.DAYS, fill_value=0)
D['win'] = (D.wins / D.trades.replace(0, np.nan)).fillna(0).map('{:.0%}'.format); D['cum'] = D.usd.cumsum()
bal = 100000 + D.cum; floor = (bal.cummax() - 3000).clip(upper=100000); D['dd_room'] = (bal - floor).round()
print(D[['trades', 'win', 'usd', 'cum', 'dd_room']].round(0).to_string())
a = sorted(T.usd, reverse=True); tot = T.usd.sum(); best = D.usd.max()
print(f"\ntrades {len(T)} ({len(T) / 13:.1f}/day)  win {(T.usd > 0).mean():.0%}  total {tot:+,.0f}  without top3 {sum(a[3:]):+,.0f}")
print(f"avg win {T.usd[T.usd > 0].mean():,.0f}  avg loss {T.usd[T.usd < 0].mean():,.0f}  green days {(D.usd > 0).sum()}/13  best day {best:+,.0f} = {best / tot:.0%} of profit")
print(f"lowest point {D.cum.min():+,.0f}  worst day {D.usd.min():+,.0f}")
print(T.groupby('setup').agg(n=('usd', 'size'), win=('usd', lambda s: (s > 0).mean()), usd=('usd', 'sum')).round(2).to_string())
print('cut-offs', {k: round(v, 2) for k, v in cut.items()})
