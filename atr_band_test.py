"""ATR-band touch strategy on NQ 5-min bars (user idea, Dec 7 2026).
Bands for bar t use bar t-1 only: lower = close[t-1] - 3.1*ATR14[t-1], upper = close[t-1] + 3.1*ATR14[t-1]
(ATR14 = Wilder ATR of 5-min bars).  Long: limit buy resting at the lower band for the whole bar; fills if the bar's low
touches it (at the open if the bar opens below it).  Target entry + 2*ATR, stop entry - 1.5*ATR (ATR of the bar before
entry).  Short = mirror at the upper band.  One position at a time.  Exits resolved on 1-min bars; if stop and target
fall in the same minute, the stop is assumed (conservative).  Positions are closed at 16:59 ET (daily CME break).
P&L in MNQ dollars per 1 contract ($2/point), minus $1.50 round-trip fees."""
import sys, pandas as pd, numpy as np
K = float(sys.argv[1]) if len(sys.argv) > 1 else 3.1
TP, SL, N = 2.0, 1.5, 14
TAG = "" if K == 3.1 else f"_k{K}"
d = pd.read_csv(__import__('os').environ.get('NQ_1M', 'results/orderflow/nq_flow_1m_ext2.csv.gz'))
d['ts'] = pd.to_datetime(d.time, unit='s', utc=True).dt.tz_convert('America/New_York')
d = d.sort_values('time').reset_index(drop=True)
d['ses'] = (d.ts + pd.Timedelta(hours=7)).dt.strftime('%Y-%m-%d')          # CME day: 18:00 ET -> next date
d['b5'] = d.time // 300 * 300
B = d.groupby('b5').agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'), ses=('ses', 'first')).reset_index()
pc = B.c.shift()
tr = pd.concat([B.h - B.l, (B.h - pc).abs(), (B.l - pc).abs()], axis=1).max(axis=1)
B['atr'] = tr.ewm(alpha=1 / N, adjust=False).mean()
B['ap'] = B.atr.shift(); B['lb'] = B.c.shift() - K * B.ap; B['ub'] = B.c.shift() + K * B.ap
B['ts'] = pd.to_datetime(B.b5, unit='s', utc=True).dt.tz_convert('America/New_York')
B['brk'] = (B.ses != B.ses.shift())                                          # first bar after the break: band from last session
m1 = d.set_index('time')


def run(sessions, mode, rth=False, start=570, end=955):
    out, busy_until = [], 0
    for i, r in B[B.ses.isin(sessions)].iterrows():
        if r.brk or np.isnan(r.ap) or r.b5 < busy_until: continue
        hm = r.ts.hour * 60 + r.ts.minute
        if rth and not (start <= hm < end): continue
        side = None
        if mode in ('long', 'both') and r.l <= r.lb: side, e = 1, min(r.o, r.lb)
        elif mode in ('short', 'both') and r.h >= r.ub: side, e = -1, max(r.o, r.ub)
        if side is None: continue
        tgt, stp = e + side * TP * r.ap, e - side * SL * r.ap
        mins = m1.loc[r.b5:r.b5 + 299]
        fill_t = next(t for t, x in mins.iterrows() if (x.l <= e if side == 1 else x.h >= e))
        end_t = int(pd.Timestamp(r.ts.strftime('%Y-%m-%d') + ' 16:59', tz='America/New_York').timestamp())
        if end_t < fill_t: end_t += 86400
        path = m1.loc[fill_t:end_t]
        res, xt, xp = 'close', None, None
        for t, x in path.iterrows():
            hit_s = x.l <= stp if side == 1 else x.h >= stp
            hit_t = (x.h >= tgt if side == 1 else x.l <= tgt) and t > fill_t
            if hit_s: res, xt, xp = 'stop', t, stp; break
            if hit_t: res, xt, xp = 'target', t, tgt; break
        if xt is None: xt, xp = path.index[-1], path.c.iloc[-1]
        pts = side * (xp - e)
        out.append(dict(session=r.ses, entry_time=pd.Timestamp(fill_t, unit='s', tz='UTC').tz_convert('America/New_York').strftime('%m-%d %H:%M'),
                        side='LONG' if side == 1 else 'SHORT', entry=round(e, 2), atr=round(r.ap, 2), target=round(tgt, 2), stop=round(stp, 2),
                        exit_time=pd.Timestamp(xt, unit='s', tz='UTC').tz_convert('America/New_York').strftime('%m-%d %H:%M'), exit=round(xp, 2),
                        result=res, points=round(pts, 2), mnq_usd=round(pts * 2 - 1.5, 2)))
        busy_until = xt // 300 * 300 + 300
    return pd.DataFrame(out)


def summ(T):
    if not len(T): return dict(trades=0)
    w = T.mnq_usd > 0
    return dict(trades=len(T), wins=int(w.sum()), win_pct=round(100 * w.mean()), points=round(T.points.sum(), 1),
                mnq_usd=round(T.mnq_usd.sum()), avg_usd=round(T.mnq_usd.mean(), 1), worst_usd=round(T.mnq_usd.min()))


if __name__ == '__main__':
    four = ['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04']
    allses = sorted(B.ses.unique())[1:]
    rows = []
    for label, ss in (('4 days Dec 1-4', four), ('all 4 months', allses)):
        for rth in (False, True):
            for mode in ('long', 'short', 'both'):
                T = run(ss, mode, rth)
                rows.append(dict(period=label, hours='9:30-16:00 only' if rth else 'all hours', mode=mode, **summ(T)))
                if label.startswith('4') : T.to_csv(f'results/atr_band/trades_4days{TAG}_{mode}_{"rth" if rth else "all"}.csv', index=False)
    S = pd.DataFrame(rows); S.to_csv('results/atr_band/summary{TAG}.csv', index=False); print(S.to_string(index=False))
