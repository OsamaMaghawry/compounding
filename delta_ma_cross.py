"""Delta vs moving-average cross (user, Dec 8). One month: June 2026 (first month with real order flow).
SIGNAL   delta line crosses its 9-period EMA or SMA on the 5 / 10 / 15 / 60-minute chart.
         'cvd' = cumulative delta (running sum of buy - sell)    'bar' = each bar's own delta (buy - sell)
         cross UP -> buy (close any short), cross DOWN -> sell short (close any long). Fill = next bar's open.
FILTER   new trades only when the market is ACTIVE:
         'hour' = the last finished 1-hour bar's range >= 2 x the average 1-hour range of the previous 5 days
         'day'  = today's range so far (Globex day, 18:00 ET start) >= 2 x the average daily range of the previous 10 days
         'either' = hour OR day;  'none' = no filter (reference).  An open trade is always closed on the opposite cross.
FLAT     every day at 16:55 ET (before the daily break / weekend).  The roll evening Jun 16 is skipped.
COST     0.75 pt per round trip.  Results in NQ points and $ for 1 MNQ ($2/pt)."""
import itertools, os, numpy as np, pandas as pd
OUT = 'results/delta_ma/'; os.makedirs(OUT, exist_ok=True)
COST = .75
F = pd.read_csv('results/orderflow/nq_flow_1m_ext4.csv.gz').drop_duplicates('time').sort_values('time')
F['ts'] = pd.to_datetime(F.time, unit='s', utc=True).dt.tz_convert('America/New_York')
M0, M1 = os.environ.get('M0', '2026-06-01'), os.environ.get('M1', '2026-07-01')
F = F[(F.ts >= str(pd.Timestamp(M0) - pd.Timedelta(days=31))[:10]) & (F.ts < M1)].reset_index(drop=True)
F['dl'] = F.buy - F.sell; F['gday'] = (F.ts + pd.Timedelta(hours=6)).dt.date


def bars(n):
    k = F.time // (60 * n) * (60 * n)
    B = F.groupby(k).agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'), dl=('dl', 'sum'), gday=('gday', 'first')).reset_index()
    B['ts'] = pd.to_datetime(B.time, unit='s', utc=True).dt.tz_convert('America/New_York'); B['end'] = B.time + 60 * n
    return B


# ---- activity filters (known at the bar's close) ----
H = bars(60); H['rng'] = H.h - H.l
H['avg5d'] = H.rng.rolling(5 * 23, min_periods=40).mean().shift()        # ~5 trading days of 1-hour bars
H['hot'] = H.rng >= 2 * H.avg5d
D = F.groupby('gday').agg(h=('h', 'max'), l=('l', 'min')); D['rng'] = D.h - D.l
D['avg10'] = D.rng.rolling(10, min_periods=5).mean().shift()
hot_hour_at = pd.Series(H.hot.values, index=H.end.values)                  # usable from the hour's end


def run(n, ma, sig, filt, L=9):
    B = bars(n)
    x = B.dl.cumsum() if sig == 'cvd' else B.dl
    m = x.ewm(span=L, adjust=False).mean() if ma == 'EMA' else x.rolling(L).mean()
    above = (x > m).values; up = above & ~np.roll(above, 1); dn = ~above & np.roll(above, 1); up[:L + 1] = dn[:L + 1] = False
    # hour filter value at each bar close = last finished hour
    hh = hot_hour_at.reindex(B.end.values, method='ffill').fillna(False).values.astype(bool)
    run_h = B.groupby('gday').h.cummax().values; run_l = B.groupby('gday').l.cummin().values
    dd_ = (run_h - run_l) >= 2 * B.gday.map(D.avg10).values
    k = float(filt[3:]) if filt.startswith('day') and len(filt) > 3 else 2.0
    dd_ = (run_h - run_l) >= k * B.gday.map(D.avg10).values
    act = {'none': np.ones(len(B), bool), 'hour': hh, 'either': hh | dd_}.get(filt, dd_)
    mins = (B.ts.dt.hour * 60 + B.ts.dt.minute).values; endm = mins + n
    o, ts = B.o.values, B.ts
    skip = np.zeros(len(B), bool)                                                    # roll evenings (Globex day of the roll)
    for rd in ('2026-06-16', '2026-09-15', '2026-12-15'): skip |= ((B.ts >= f'{rd} 18:00') & (B.ts < str(pd.Timestamp(rd) + pd.Timedelta(days=1))[:10] + ' 18:00')).values
    live = (B.ts >= M0).values
    pos, ent, rows = 0, None, []
    for i in range(len(B) - 1):
        j = i + 1                                                                  # fill on next bar open
        if pos and (endm[i] >= 16 * 60 + 55 and mins[i] < 17 * 60 or B.gday[j] != B.gday[i] or skip[j]):
            rows.append((ts[ent[0]], ts[i], pos, (B.c[i] - ent[1]) * pos - COST)); pos = 0; continue
        if not live[i] or skip[i] or (mins[i] >= 16 * 60 + 55 - n and mins[i] < 17 * 60): continue
        s = 1 if up[i] else -1 if dn[i] else 0
        if s and pos == -s:
            rows.append((ts[ent[0]], ts[j], pos, (o[j] - ent[1]) * pos - COST)); pos = 0
        if s and pos == 0 and act[i]:
            pos, ent = s, (j, o[j])
    T = pd.DataFrame(rows, columns=['entry', 'exit', 'side', 'pts'])
    return T


def stats(T):
    if not len(T): return dict(trades=0)
    e = T.pts.cumsum(); dd = (e.cummax().clip(lower=0) - e).max(); byday = T.groupby(T.entry.dt.date).pts.sum()
    return dict(trades=len(T), win=f'{(T.pts > 0).mean():.0%}', pts=round(T.pts.sum()), mnq_usd=round(T.pts.sum() * 2), avg_pts=round(T.pts.mean(), 1),
                max_dd_pts=round(dd), pf=round(T.pts[T.pts > 0].sum() / max(-T.pts[T.pts < 0].sum(), 1), 2),
                without_top3_pts=round(T.pts.sum() - T.pts.nlargest(3).sum()), win_days=f'{(byday > 0).mean():.0%}', days=len(byday))


if __name__ == '__main__':
    hj = H[H.ts >= M0]; print('hot hours:', int(hj.hot.sum()), 'of', len(hj))
    res = []; TAG = os.environ.get('TAG', M0[:7])
    for n, (ma, L), sig, filt in itertools.product((5, 10, 15, 60), (('EMA', 9), ('SMA', 9), ('EMA', 20)), ('cvd', 'bar'), tuple(os.environ.get('FILTS', 'hour,none').split(','))):
        T = run(n, ma, sig, filt, L); r = dict(month=TAG, tf=f'{n}m', ma=f'{ma}{L}', delta=sig, filter=filt); r.update(stats(T)); res.append(r)
        T.to_csv(OUT + f'trades_{TAG}_{n}m_{ma}{L}_{sig}_{filt}.csv', index=False)
    R = pd.DataFrame(res); R.to_csv(OUT + f'grid_{TAG}' + os.environ.get('SUFFIX', '') + '.csv', index=False); pd.set_option('display.width', 250)
    print(R.to_string(index=False))
