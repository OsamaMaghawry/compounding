"""Bollinger Band mean reversion (user task, Dec 8). NQ, traded as 1 MNQ ($2/pt, $1.50 round trip). 18 days.
Timeframes: 5 s, 10 s, 15 s, 1 min (built from the 5-second bars). Bands: 20-bar SMA +/- 2 standard deviations.
BUY: a candle CLOSES below the lower band; the next GREEN candle (close > open) -> buy the following candle's open.
SELL mirrors: close above the upper band, next RED candle -> sell.
STOP 2 ATR (14-bar ATR of that timeframe at entry). TARGET either 2 ATR, or the middle band (20 SMA).
If stop and target are both touched in the same candle, the stop is counted (conservative).
FILTERS (each tested alone): none, or the last COMPLETED 10 min / 15 min / 30 min / 1 hour candle closed above its
200 EMA for buys (below for sells).
Entries 9:30-15:50 ET, flat 15:59, one position at a time. The 200 EMAs are computed separately for the June contract
(June 1-11) and the September contract (June 17-30), because the contracts trade at different prices."""
import os, numpy as np, pandas as pd, structure_classic as C
FEE = 1.5; OUT = 'results/bollinger/'; os.makedirs(OUT, exist_ok=True)
TFS = {'5s': '5s', '10s': '10s', '15s': '15s', '1min': '1min'}; HTF = {'10min': '10min', '15min': '15min', '30min': '30min', '1h': '1h'}


def load():
    A = C.all_days(); B = pd.concat([A[d][['ts', 'o', 'h', 'l', 'c']] for d in C.DAYS if d in A]).drop_duplicates('ts').sort_values('ts').reset_index(drop=True)
    B['seg'] = np.where(B.ts < pd.Timestamp('2026-06-14', tz='America/New_York'), 0, 1); return B.set_index('ts')


def bars(B, rule):
    out = []
    for s, X in B.groupby('seg'):
        R = X.resample(rule, label='left', closed='left').agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last')).dropna(); R['seg'] = s; out.append(R)
    return pd.concat(out)


def htf_filter(B, R, rule):
    """For each trading bar: +1 if the last completed HTF candle closed above its 200 EMA, -1 if below."""
    H = bars(B, rule); H['ema'] = H.groupby('seg').c.transform(lambda v: v.ewm(span=200, adjust=True).mean())
    H['side'] = np.sign(H.c - H.ema); H['avail'] = H.index + pd.Timedelta(rule)          # known when the HTF candle closes
    x = pd.DataFrame({'t': R.index + (R.index.to_series().diff().median())}).reset_index(drop=True)
    m = pd.merge_asof(x.sort_values('t'), H[['avail', 'side', 'seg']].sort_values('avail'), left_on='t', right_on='avail', direction='backward')
    return m.side.fillna(0).values


def run(R, flt=None, target='2ATR'):
    o, h, l, c = R.o.values, R.h.values, R.l.values, R.c.values; n = len(R); ts = R.index
    mid = R.groupby('seg').c.transform(lambda v: v.rolling(20).mean()).values; sd = R.groupby('seg').c.transform(lambda v: v.rolling(20).std()).values
    lo, up = mid - 2 * sd, mid + 2 * sd
    pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.c_[h - l, abs(h - pc), abs(l - pc)], axis=1); atr = pd.Series(tr).rolling(14).mean().values
    mins = (ts.hour * 60 + ts.minute).values; day = ts.date
    T = []; arm = 0; i = 20
    while i < n - 1:
        if mins[i] < 9 * 60 + 30 or mins[i] >= 15 * 60 + 50: arm = 0; i += 1; continue
        if c[i] < lo[i]: arm = 1
        elif c[i] > up[i]: arm = -1
        elif arm and ((arm == 1 and c[i] > o[i]) or (arm == -1 and c[i] < o[i])):
            d = arm; arm = 0
            if flt is not None and flt[i] != d: i += 1; continue
            e = o[i + 1]; A = atr[i]
            if not A > 0: i += 1; continue
            stop = e - d * 2 * A; tp = e + d * 2 * A; j = i + 1; ex = None
            while j < n:
                if day[j] != day[i] or mins[j] >= 15 * 60 + 59: ex = (j, c[j - 1] if day[j] != day[i] else c[j], 'end of day'); break
                if (l[j] <= stop) if d == 1 else (h[j] >= stop): ex = (j, stop, 'stop'); break
                tgt = tp if target == '2ATR' else mid[j - 1]
                if (h[j] >= tgt) if d == 1 else (l[j] <= tgt): ex = (j, max(tgt, o[j]) if d == 1 else min(tgt, o[j]), 'target'); break
                j += 1
            if ex is None: break
            T.append(dict(day=str(day[i]), entry=ts[i + 1], side='long' if d == 1 else 'short', entry_px=e, atr=round(A, 2), exit=ts[ex[0]], exit_px=ex[1], why=ex[2],
                          pts=round((ex[1] - e) * d, 2), usd=round((ex[1] - e) * d * 2 - FEE, 2)))
            i = ex[0] + 1; continue
        i += 1
    return pd.DataFrame(T)


if __name__ == '__main__':
    B = load(); rows = []; ALL = []
    for tf, rule in TFS.items():
        R = bars(B, rule); flts = {'none': None} | {k: htf_filter(B, R, v) for k, v in HTF.items()}
        for fn, F in flts.items():
            for tg in ('2ATR', 'mid band'):
                T = run(R, F, tg)
                if not len(T): continue
                T['tf'], T['filter'], T['target'] = tf, fn, tg; ALL.append(T)
                dd = T.groupby('day').usd.sum(); a = T.usd.sort_values(ascending=False).values
                rows.append(dict(timeframe=tf, filter=fn, target=tg, trades=len(T), per_day=round(len(T) / len(C.DAYS), 1), win=f'{(T.usd > 0).mean():.0%}',
                                 usd=round(T.usd.sum()), no_top3=round(a[3:].sum()), avg_pts=round(T.pts.mean(), 2), green_days=f'{(dd > 0).sum()}/{len(C.DAYS)}'))
                print(rows[-1], flush=True)
    S = pd.DataFrame(rows); S.to_csv(OUT + 'summary.csv', index=False); pd.concat(ALL).to_csv(OUT + 'trades.csv.gz', index=False)
    print(S.to_string(index=False))
