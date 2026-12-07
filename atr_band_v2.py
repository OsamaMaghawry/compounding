"""ATR band v2 (user request Dec 7): band 2.5 x ATR14 on 5-min NQ, smaller stop, and a 'reclaim' entry.
Band for bar t uses bar t-1 only: lower = close[t-1] - K*ATR14[t-1]  (upper = mirror, for the drawing).
Entries (long only):
  touch   : buy limit resting on the lower band; filled when the bar's low touches it (at the open if it opens below)
  reclaim : a bar trades below its lower band and CLOSES back above it -> buy the next bar's open,
            stop = that bar's low - 1 point (capped at STOP_ATR x ATR)
Stop / target in ATR of the signal bar.  Exits on 1-min bars, stop first if both in one minute, flat at 16:59 ET.
1 MNQ ($2/pt), $1.50 fees.  Data: Jul 1 - Dec 4, 2026 (July = unseen month)."""
import sys, numpy as np, pandas as pd
d = pd.read_csv(__import__('os').environ.get('NQ_1M', 'results/orderflow/nq_flow_1m_ext3.csv.gz')).sort_values('time').drop_duplicates('time').reset_index(drop=True)
d['ts'] = pd.to_datetime(d.time, unit='s', utc=True).dt.tz_convert('America/New_York')
d['ses'] = (d.ts + pd.Timedelta(hours=7)).dt.strftime('%Y-%m-%d'); d['b5'] = d.time // 300 * 300
B = d.groupby('b5').agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'), ses=('ses', 'first')).reset_index()
pc = B.c.shift(); tr = pd.concat([B.h - B.l, (B.h - pc).abs(), (B.l - pc).abs()], axis=1).max(axis=1)
B['atr'] = tr.ewm(alpha=1 / 14, adjust=False).mean(); B['ap'] = B.atr.shift()
B['ts'] = pd.to_datetime(B.b5, unit='s', utc=True).dt.tz_convert('America/New_York'); B['hm'] = B.ts.dt.hour * 60 + B.ts.dt.minute
B['brk'] = B.ses != B.ses.shift()
m1 = d.set_index('time')[['o', 'h', 'l', 'c']]


def bands(K):
    return B.c.shift() - K * B.ap, B.c.shift() + K * B.ap


def run(K, mode, stop_atr, tgt_atr, hours=(570, 960), allow=None):
    lb, _ = bands(K); out, busy = [], 0
    for i in range(1, len(B) - 1):
        r = B.iloc[i]
        if r.brk or np.isnan(r.ap) or r.b5 < busy or r.ses < __import__('os').environ.get('START', '2026-07-01'): continue
        if allow is not None and not allow[i]: continue
        if mode == 'touch':
            if not (hours[0] <= r.hm < hours[1]) or r.l > lb[i]: continue
            e = min(r.o, lb[i]); atr = r.ap; t0 = r.b5; stp = e - stop_atr * atr
            fill = next(t for t, x in m1.loc[t0:t0 + 299].iterrows() if x.l <= e)
        else:
            nx = B.iloc[i + 1]
            if not (r.l < lb[i] and r.c > lb[i]) or nx.ses != r.ses or nx.b5 != r.b5 + 300 or not (hours[0] <= nx.hm < hours[1]): continue
            e = nx.o; atr = B.atr[i]; fill = nx.b5; stp = max(r.l - 1, e - stop_atr * atr)
        tgt = e + tgt_atr * atr
        end = int(pd.Timestamp(pd.Timestamp(fill, unit='s', tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d') + ' 16:59', tz='America/New_York').timestamp())
        if end < fill: end += 86400
        res, xt, xp = 'close', None, None
        for t, x in m1.loc[fill:end].iterrows():
            if x.l <= stp: res, xt, xp = 'stop', t, min(stp, x.o) if t > fill else stp; break
            if x.h >= tgt and (t > fill or mode == 'reclaim'): res, xt, xp = 'target', t, tgt; break
        if xt is None: seg = m1.loc[fill:end]; xt, xp = seg.index[-1], seg.c.iloc[-1]
        out.append(dict(session=r.ses, t_in=fill, entry=round(e, 2), atr=round(atr, 2), stop=round(stp, 2), target=round(tgt, 2),
                        t_out=xt, exit=round(xp, 2), result=res, points=round(xp - e, 2), usd=round((xp - e) * 2 - 1.5, 2)))
        busy = xt // 300 * 300 + 300
    return pd.DataFrame(out)


def st(T):
    if not len(T): return dict(trades=0)
    p = T.usd.values; eq = np.cumsum(p); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    m = T.assign(m=T.session.str[:7]).groupby('m').usd.sum().round().astype(int)
    return dict(trades=len(T), win_pct=round(100 * (p > 0).mean()), usd=round(eq[-1]), maxDD=round(dd), avg=round(p.mean(), 1),
                jul_unseen=m.get('2026-07', 0), aug=m.get('2026-08', 0), sep=m.get('2026-09', 0), oct=m.get('2026-10', 0), nov=m.get('2026-11', 0), dec=m.get('2026-12', 0),
                green_months=int((m > 0).sum()))


if __name__ == '__main__':
    rows = []
    for K in (2.0, 2.5):
        for mode in ('touch', 'reclaim'):
            for sa in (1.5, 1.0, 0.75):
                for hl, hrs in (('9:30-16:00', (570, 960)), ('9:30-10:00', (570, 600))):
                    T = run(K, mode, sa, 2.0, hrs); s = st(T)
                    rows.append(dict(band=K, entry=mode, stop_atr=sa, hours=hl, **s)); print(rows[-1], flush=True)
                    T.to_csv(f'results/atr_band/v2/trades_k{K}_{mode}_s{sa}_{hl.replace(":", "").replace("-", "to")}.csv', index=False)
    pd.DataFrame(rows).to_csv('results/atr_band/v2/summary.csv', index=False)
