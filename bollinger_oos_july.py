"""Unseen-days test: July 1, 2, 6, 7, 8 2026 (NQ 1-minute bars from Supabase Spread Staging, futures_bars NQ/1m).
Rules are exactly the ones tested on the 18 June days (bollinger_exits.run), nothing changed. No higher-timeframe filter
(the 1-minute version did best with none). Bars start 8:50 ET so the bands and ATR are warmed up by 9:30."""
import numpy as np, pandas as pd, bollinger_exits as BE
OUT = 'results/bollinger/oos_july/'
D = pd.read_csv(OUT + 'nq_1m_july_1_2_6_7_8.csv.gz')
D.index = pd.to_datetime(D.time, unit='s', utc=True).dt.tz_convert('America/New_York'); D.index.name = 'ts'
D['seg'] = D.index.date.astype(str); R = D[['o', 'h', 'l', 'c', 'seg']]
days = sorted(R.seg.unique()); rows = []; allT = []
for BW in (2.0, 2.5, 3.0):
    for pat in ['any green', 'any pattern', 'any pattern + harami', 'any pattern+', 'close above prior high', 'harami']:
        for X in 'IDA':
            T = BE.run(R, None, X, BW, pat)
            if not len(T): rows.append(dict(bands=BW, pattern=pat, exit=X, trades=0)); continue
            T['bands'], T['pattern'], T['exit_rule'] = BW, pat, X; allT.append(T)
            g = T.groupby('entry').usd.sum(); dd = T.groupby('day').usd.sum().reindex(days, fill_value=0); a = g.sort_values(ascending=False).values
            r = dict(bands=BW, pattern=pat, exit=X, trades=len(g), win=f'{(g > 0).mean():.0%}', usd=round(g.sum()), no_top3=round(a[3:].sum()),
                     green_days=f'{(dd > 0).sum()}/5', buys=round(T[T.side == 'long'].usd.sum()), sells=round(T[T.side == 'short'].usd.sum()))
            r.update({d[5:]: round(v) for d, v in dd.items()}); rows.append(r)
S = pd.DataFrame(rows); S.to_csv(OUT + 'summary.csv', index=False); pd.concat(allT).to_csv(OUT + 'trades.csv.gz', index=False)
print(S.to_string(index=False))
