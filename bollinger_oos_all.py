"""Unseen-days test, all saved days after June: July 1 - Dec 4 2026 (NQ 1-minute, Supabase Spread Staging futures_bars NQ/1m).
Same rules as the 18 June days (bollinger_exits.run), nothing changed, no higher-timeframe filter.
Market holidays Sept 7 (Labor Day) and Nov 26 (Thanksgiving) are left out: no regular session. Nov 27 (half day) is kept."""
import pandas as pd, bollinger_exits as BE
OUT = 'results/bollinger/oos_july/'
D = pd.concat([pd.read_csv(OUT + 'nq_1m_july_1_2_6_7_8.csv.gz'), pd.read_csv(OUT + 'nq_1m_jul9_dec4.csv.gz')])
D.index = pd.to_datetime(D.time, unit='s', utc=True).dt.tz_convert('America/New_York'); D.index.name = 'ts'
D['seg'] = D.index.date.astype(str); D = D[~D.seg.isin(['2026-09-07', '2026-11-26'])]; R = D[['o', 'h', 'l', 'c', 'seg']]
days = sorted(R.seg.unique()); N = len(days); rows = []; allT = []; months = []
for BW in (2.0, 2.5, 3.0):
    for pat in ['any green', 'any pattern', 'any pattern + harami', 'any pattern+', 'close above prior high', 'harami']:
        for X in 'IDA':
            T = BE.run(R, None, X, BW, pat)
            if not len(T): continue
            T['bands'], T['pattern'], T['exit_rule'] = BW, pat, X; allT.append(T)
            g = T.groupby('entry').usd.sum(); dd = T.groupby('day').usd.sum().reindex(days, fill_value=0); a = g.sort_values(ascending=False).values
            # worst running drawdown (closed trades, 1 MNQ)
            eq = g.sort_index().cumsum(); mdd = (eq.cummax().clip(lower=0) - eq).max()
            rows.append(dict(bands=BW, pattern=pat, exit=X, trades=len(g), win=f'{(g > 0).mean():.0%}', usd=round(g.sum()), per_day=round(g.sum() / N),
                             no_top3=round(a[3:].sum()), green_days=f'{(dd > 0).sum()}/{N}', worst_day=round(dd.min()), max_drawdown=round(mdd),
                             buys=round(T[T.side == 'long'].usd.sum()), sells=round(T[T.side == 'short'].usd.sum())))
            mm = dd.groupby([d[:7] for d in dd.index]).sum().round(); mm.name = f'{BW} {pat} {X}'; months.append(mm)
S = pd.DataFrame(rows); S.to_csv(OUT + 'summary_jul1_dec4.csv', index=False); pd.concat(allT).to_csv(OUT + 'trades_jul1_dec4.csv.gz', index=False)
M = pd.concat(months, axis=1).T; M.to_csv(OUT + 'by_month_jul1_dec4.csv')
print(N, 'days'); print(S.sort_values('usd', ascending=False).to_string(index=False)); print(M.to_string())
