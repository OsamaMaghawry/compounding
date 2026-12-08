"""1-minute, 2.0 SD Bollinger mean reversion + candle patterns on the trigger candle (user, Dec 8).
Same entries as before, but the reversing candle must also be the named pattern (see bollinger_exits.pattern).
Exits tested: I (stop past the setup extreme, target 1R - best so far), A (2/2 ATR), D (1.5/1.5 ATR). Filters: none, 15 min, 1 h."""
import sys, pandas as pd, bollinger_test as BT, bollinger_exits as BX, structure_classic as C
B = BT.load(); R = BT.bars(B, '1min'); F = {'none': None, '15min': BT.htf_filter(B, R, '15min'), '1h': BT.htf_filter(B, R, '1h')}; rows = []
PL = sys.argv[1].split(',') if len(sys.argv) > 1 else BX.PATTERNS
for pat in PL:
    for fn, flt in F.items():
        for X in 'IAD':
            T = BX.run(R, flt, X, 2.0, pat)
            if not len(T): continue
            g = T.groupby('entry').usd.sum(); dd = T.groupby('day').usd.sum(); a = g.sort_values(ascending=False).values
            gs = T.groupby(['entry', 'side']).usd.sum().reset_index()
            for side, G in (('both', gs), ('buys', gs[gs.side == 'long']), ('sells', gs[gs.side == 'short'])):
                if not len(G): continue
                a = G.usd.sort_values(ascending=False).values
                rows.append(dict(pattern=pat, side=side, filter=fn, exit=X, trades=len(G), win=f'{(G.usd > 0).mean():.0%}', usd=round(G.usd.sum()),
                                 per_trade=round(G.usd.mean(), 1), no_top3=round(a[3:].sum()), green_days=f'{(dd > 0).sum()}/{len(C.DAYS)}' if side == 'both' else ''))
S = pd.DataFrame(rows); S.to_csv('results/bollinger/patterns_1min_2sd.csv', index=False)
print(S[(S['filter'] == 'none') & (S.exit == 'I')].to_string(index=False))
