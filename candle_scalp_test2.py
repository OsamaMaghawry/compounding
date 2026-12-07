"""Follow-up to shooting_star_test.py: (1) hold the shooting-star short 1/2/3 bars, (2) mirror long = hammer
(lower wick >= 2 x body and > upper wick) at a 1-hour low, sell after 1/2/3 bars, stop 2 pts below the hammer low."""
exec(open('shooting_star_test.py').read().split("if __name__")[0])
B['lo1h'] = B.l <= B.l.rolling(12).min()
B['hammer'] = (lw >= 2 * body) & (lw > uw)
B['nxt'] = B.b5.shift(-1)


def hold(side, filt_col, pat, hrs, nb, buf=2.0):
    out = []; arr = B.reset_index(drop=True)
    idx = arr.index[arr[pat] & arr[filt_col] & (arr.ses > arr.ses.min())]
    for i in idx:
        j = i + 1
        if j + nb - 1 >= len(arr): continue
        seg = arr.iloc[j:j + nb]
        if not ((seg.b5.diff().fillna(300) == 300).all() and seg.ses.nunique() == 1 and seg.ses.iloc[0] == arr.ses[i] and seg.b5.iloc[0] == arr.b5[i] + 300): continue
        hm = arr.hm[j]
        if not (hrs[0] <= hm < hrs[1]): continue
        e = seg.o.iloc[0]
        stop = arr.h[i] + buf if side == -1 else arr.l[i] - buf
        hit = (seg.h >= stop) if side == -1 else (seg.l <= stop)
        if hit.any():
            k = hit.values.argmax(); o_k = seg.o.iloc[k]
            xp = max(stop, o_k) if side == -1 else min(stop, o_k); s = True
        else: xp = seg.c.iloc[-1]; s = False
        out.append(dict(ses=arr.ses[i], b5=arr.b5[j], pts=side * (xp - e), stopped=s))
    x = pd.DataFrame(out); x['usd'] = x.pts * 2 - 1.5; return x


rows = []
for name, side, f, pat in (('SHORT shooting star @1h high', -1, 'hi1h', 'star'), ('LONG hammer @1h low', 1, 'lo1h', 'hammer')):
    for hl, hrs in (('all hours', (0, 1440)), ('10:00-16:00', (600, 960)), ('9:30-10:00', (570, 600))):
        for nb in (1, 2, 3):
            x = hold(side, f, pat, hrs, nb); s = st(x); s1 = st(x.assign(pts=x.pts - 0.5))
            x4 = x[x.ses >= '2026-12-01']
            rows.append(dict(strategy=name, hours=hl, bars_held=nb, **s, usd_after_1tick_slip=s1['usd'], dec1_4_usd=round(x4.usd.sum())))
S = pd.DataFrame(rows); S.to_csv('results/atr_band/candle_scalp_hold_and_hammer.csv', index=False); print(S.drop(columns=['stopped_pct']).to_string(index=False))
