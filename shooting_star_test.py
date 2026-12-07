"""Shooting-star scalp short on NQ 5-min bars (user idea, Dec 7 2026).
Shooting star: upper wick >= 2 x body and upper wick > lower wick.  Sell at the next bar's open, buy back at that
bar's close (1-bar hold).  Stop = shooting-star high + BUF points (filled at the stop, or at the open if it opens above).
Filters: none / previous bar red / previous day red (CME session close < open) / both / star at a 1-hour high (after a
move up).  P&L per 1 MNQ ($2/pt) minus $1.50 round-trip fees."""
import pandas as pd, numpy as np
d = pd.read_csv(__import__('os').environ.get('NQ_1M', 'results/orderflow/nq_flow_1m_ext2.csv.gz')).sort_values('time')
d['ts'] = pd.to_datetime(d.time, unit='s', utc=True).dt.tz_convert('America/New_York')
d['ses'] = (d.ts + pd.Timedelta(hours=7)).dt.strftime('%Y-%m-%d')
d['b5'] = d.time // 300 * 300
B = d.groupby('b5').agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'), ses=('ses', 'first')).reset_index()
B['ts'] = pd.to_datetime(B.b5, unit='s', utc=True).dt.tz_convert('America/New_York')
B['hm'] = B.ts.dt.hour * 60 + B.ts.dt.minute
body = (B.c - B.o).abs(); uw = B.h - B[['o', 'c']].max(axis=1); lw = B[['o', 'c']].min(axis=1) - B.l
B['star'] = (uw >= 2 * body) & (uw > lw)
B['prev_red'] = B.c.shift() < B.o.shift()
D = d.groupby('ses').agg(o=('o', 'first'), c=('c', 'last'))
red_day = (D.c < D.o).shift(); B['day_red'] = B.ses.map(red_day).fillna(False).astype(bool)
B['hi1h'] = B.h >= B.h.rolling(12).max()
# next bar (must be the very next 5 minutes, same session)
for k in ('o', 'h', 'c', 'b5', 'ses'): B['n' + k] = B[k].shift(-1)
B['ok'] = (B.nb5 == B.b5 + 300) & (B.nses == B.ses)
B['ATR'] = pd.concat([B.h - B.l, (B.h - B.c.shift()).abs(), (B.l - B.c.shift()).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()


def run(filt, hours, buf=2.0, min_uw_atr=0.0):
    x = B[B.star & B.ok & (B.ses > B.ses.min())].copy()
    x = x[(x.h - x[['o', 'c']].max(axis=1)) >= min_uw_atr * x.ATR.shift(0)]
    if 'bar' in filt: x = x[x.prev_red]
    if 'day' in filt: x = x[x.day_red]
    if 'high' in filt: x = x[x.hi1h]
    lo, hi = hours; x = x[(x.hm + 5 >= lo) & (x.hm + 5 < hi)]           # entry time = next bar open
    stop = x.h + buf
    stopped = x.nh >= stop
    exitp = np.where(stopped, np.maximum(stop, x.no), x.nc)
    x['pts'] = x.no - exitp; x['usd'] = x.pts * 2 - 1.5; x['stopped'] = stopped
    return x


def st(x, n=1):
    if not len(x): return dict(trades=0)
    p = (x.pts * 2 * n - 1.5 * n).values; eq = np.cumsum(p); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    return dict(trades=len(x), win_pct=round(100 * (p > 0).mean()), usd=round(eq[-1]), avg=round(p.mean(), 1), maxDD=round(dd),
                worst=round(p.min()), stopped_pct=round(100 * x.stopped.mean()), ret_dd=round(eq[-1] / -dd, 2) if dd < 0 else None)


if __name__ == '__main__':
    rows = []
    for hl, hrs in (('all hours', (0, 1440)), ('9:30-16:00', (570, 960)), ('9:30-10:00', (570, 600)), ('10:00-16:00', (600, 960))):
        for f in ('none', 'prev bar red', 'prev day red', 'bar+day red', 'at 1h high', 'at 1h high + bar red'):
            x = run(f, hrs); s = st(x); x4 = x[x.ses >= '2026-12-01']
            rows.append(dict(hours=hl, filter=f, **s, dec1_4_trades=len(x4), dec1_4_usd=round(x4.usd.sum())))
    S = pd.DataFrame(rows); S.to_csv('results/atr_band/shooting_star_summary.csv', index=False); print(S.to_string(index=False))
