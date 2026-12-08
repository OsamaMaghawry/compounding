"""FAIR PRICE model (the user's idea, Dec 8): the first 90 minutes of each session open with a burst of activity that pushes
price away from where the previous session left it, mostly for no reason -> fade the push back to the fair price.
SESSIONS (June = US summer time, ET):  TOKYO 20:00-21:30 | LONDON 03:00-04:30 | NEW YORK 09:30-11:00
NEWS: release minutes found from the data (1-min volume >= 3x the minute before, at 08:30 / 10:00 / 14:00) - window 60 min.
FAIR PRICE  'open'  = price at the session open (= where the previous session left it)
            'pre60' = VWAP of the 60 minutes before the open (the previous session's area)
TRIGGER     price stretches >= K x ATR from fair (ATR = 14 x 15-min bars, known at the open), K = 1 / 1.5 / 2
ENTRY       'touch' = limit order at fair +- K ATR (fade right away)
            'turn'  = after the stretch, a 1-min candle closes back (red after a push up) AND its delta is negative -> next open
            'div'   = 'turn' + the push's last high was NOT confirmed by the cumulative delta since the open (delta lower high)
STOP        'struct1'   = beyond the push extreme + 0.25 ATR, trade only if reward >= 1.0 x risk
            'struct1.5' = same, reward >= 1.5 x risk
            'rr1.5'     = stop placed so that reward = 1.5 x risk exactly
TARGET      the fair price.  Time exit 60 min after the window ends.  1 or 2 trades per window.
$250 risk per trade (MNQ, fractional), 0.75 pt cost.  June 1 - 30 2026."""
import itertools, os, numpy as np, pandas as pd
OUT = 'results/fair_price/'; os.makedirs(OUT, exist_ok=True)
FP_FILE = os.environ.get('FP_FILE', 'results/orderflow/nq_flow_1m_ext4.csv.gz')     # other file = price only (no delta) e.g. the 2025 year
F = pd.read_csv(FP_FILE).drop_duplicates('time').sort_values('time').reset_index(drop=True)
if 'buy' not in F: F['buy'] = 0.0; F['sell'] = 0.0
ROLLS = F.time[F.instrument_id != F.instrument_id.shift()].values[1:] if 'instrument_id' in F else np.array([])
F['ts'] = pd.to_datetime(F.time, unit='s', utc=True).dt.tz_convert('America/New_York')
A0, A1 = os.environ.get('START', '2026-06-01'), os.environ.get('END', '2026-07-01')
F = F[(F.ts >= str(pd.Timestamp(A0) - pd.Timedelta(days=4))[:10]) & (F.ts < A1)].reset_index(drop=True)
F['m'] = F.ts.dt.hour * 60 + F.ts.dt.minute; F['dl'] = F.buy - F.sell
k15 = F.time // 900 * 900
B15 = F.groupby(k15).agg(h=('h', 'max'), l=('l', 'min'), c=('c', 'last'))
tr = np.maximum(B15.h - B15.l, np.maximum((B15.h - B15.c.shift()).abs(), (B15.l - B15.c.shift()).abs()))
F['atr'] = k15.map(tr.ewm(alpha=1 / 14, adjust=False).mean().shift()).values
TPV = ((F.h + F.l + F.c) / 3 * F.v).values; V = F.v.values
o, h, l, c, dl, atr, ts = F.o.values, F.h.values, F.l.values, F.c.values, F.dl.values, F.atr.values, F.ts
COST, RISK = .75, 250


def windows():
    W = []
    if os.environ.get('LOCAL'):                                               # session opens by local clock: Tokyo 09:00 JST, London 08:00 UK
        tk = ts.dt.tz_convert('Asia/Tokyo'); ld = ts.dt.tz_convert('Europe/London')
        starts = [('TOKYO', np.nonzero(((tk.dt.hour == 9) & (tk.dt.minute == 0)).values)[0]), ('LONDON', np.nonzero(((ld.dt.hour == 8) & (ld.dt.minute == 0)).values)[0]),
                  ('NY', np.nonzero((F.m.values == 570))[0])]
    else:
        starts = [(name, np.nonzero(F.m.values == mm)[0]) for name, mm in (('TOKYO', int(os.environ.get('TOKYO_M', 1200))), ('LONDON', int(os.environ.get('LONDON_M', 180))), ('NY', 570))]
    for name, idx_ in starts:
        for i in idx_:
            if ts[i] < pd.Timestamp(A0, tz='America/New_York'): continue
            t0 = F.time.values[i]
            if len(ROLLS) and np.any((ROLLS > t0 - 86400) & (ROLLS <= t0 + 150 * 60)): continue   # skip a day around a contract roll
            W.append((name, i, 90))
    for mm in (510, 600, 840):                                                 # news: volume spike at the release minute
        for i in np.nonzero(F.m.values == mm)[0]:
            if ts[i] < pd.Timestamp(A0, tz='America/New_York') or i == 0: continue
            if V[i] >= 3 * max(V[i - 1], 1) and (h[i:i + 5].max() - l[i:i + 5].min()) >= .5 * atr[i]: W.append(('NEWS', i, 60))
    if os.environ.get('CAL'):                                                 # use the dated calendar instead of volume detection
        W = [w for w in W if w[0] != 'NEWS']
        C = pd.read_csv(os.environ.get('CAL_FILE', 'results/fair_price/news_calendar.csv'))
        for r in C.itertuples():
            j = np.nonzero((ts.dt.strftime('%Y-%m-%d %H:%M') == f'{r.date} {r.time}').values)[0]
            if len(j): W.append(('NEWS_' + r.label.upper(), int(j[0]), 60))
    return W


def run(W, fair, K, entry, stop, maxn):
    rows = []
    for name, i0, L in W:
        a = atr[i0]
        if not np.isfinite(a): continue
        fp = o[i0] if fair == 'open' else TPV[max(0, i0 - 60):i0].sum() / max(V[i0 - 60:i0].sum(), 1)
        end, tend = min(i0 + L, len(F) - 1), min(i0 + L + 60, len(F) - 1)
        u = i0; n = 0; cd = np.cumsum(dl[i0:tend + 1])
        while u < end and n < maxn:
            sig = None
            for d in (-1, 1):                                                  # d = trade side: -1 = sell a push up
                ext = fp - d * K * a                                           # stretch level
                hit = (h[u] >= ext) if d == -1 else (l[u] <= ext)
                if not hit: continue
                if entry == 'touch':
                    e = ext if (ext - o[u]) * d >= 0 else o[u]; ei = u; sig = (d, e, ei); break
                X = h[i0:u + 1].max() if d == -1 else l[i0:u + 1].min()
                turn = ((c[u] < o[u]) if d == -1 else (c[u] > o[u])) and dl[u] * d > 0
                if entry == 'div' and turn:
                    k_ = i0 + int(np.argmax(h[i0:u + 1]) if d == -1 else np.argmin(l[i0:u + 1]))
                    cdx = cd[k_ - i0]; cdmax = (cd[:k_ - i0].max() if d == -1 else cd[:k_ - i0].min()) if k_ > i0 else cdx
                    turn = (cdx < cdmax) if d == -1 else (cdx > cdmax)
                if turn and u + 1 < tend: sig = (d, o[u + 1], u + 1); break
            if sig is None: u += 1; continue
            d, e, ei = sig
            X = h[i0:ei + 1].max() if d == -1 else l[i0:ei + 1].min()
            rew = (fp - e) * d
            if rew <= .2 * a: u = ei + 1; continue
            if stop == 'rr1.5': st = e - d * rew / 1.5
            else: st = X - d * .25 * a
            risk = (e - st) * d
            if risk <= 0 or (stop == 'struct1' and rew < risk) or (stop == 'struct1.5' and rew < 1.5 * risk): u = ei + 1; continue
            why, x = 'time', c[tend]; v = tend
            for v in range(ei, tend + 1):
                if (h[v] >= st) if d == -1 else (l[v] <= st):
                    if v == ei and entry == 'touch' and ((c[v] - st) * d > 0): pass  # same bar: assume touched entry first, stop only if close beyond
                    else: x = st if (o[v] - st) * d > 0 or v == ei else o[v]; why = 'stop'; break
                if (l[v] <= fp) if d == -1 else (h[v] >= fp): x = fp if (o[v] - fp) * d < 0 or v == ei else o[v]; why = 'target'; break
                if v == tend: x = c[v]
            R = ((x - e) * d - COST) / risk
            rows.append(dict(session=name, day=str(ts[i0].date()), entry=ts[ei], exit=ts[v], side=d, fair=fp, e=e, stop=st, risk=risk, risk_atr=risk / a,
                             reward=rew, R=R, usd=R * RISK, why=why))
            n += 1; u = v + 1
    return pd.DataFrame(rows)


def stats(t):
    if not len(t): return dict(trades=0)
    t = t.sort_values('entry'); e = t.usd.cumsum(); dd = (e.cummax().clip(lower=0) - e).max(); tot = t.usd.sum()
    byday = t.groupby(t.entry.dt.date).usd.sum()
    r = dict(trades=len(t), win=f'{(t.R > 0).mean():.0%}', usd=round(tot), max_dd=round(dd), ret_dd=round(tot / max(dd, 1), 2),
             best_day_share=f'{byday.max() / tot:.0%}' if tot > 0 else '-', without_top3=round(tot - t.nlargest(3, 'usd').usd.sum()))
    for s in ('TOKYO', 'LONDON', 'NY', 'NEWS', 'NEWS_INLINE', 'NEWS_SURPRISE'):
        z = t[t.session == s]; r[s] = f'{len(z)}/{round(z.usd.sum()):+}' if len(z) else '-'
    return r


if __name__ == '__main__':
    W = windows()
    print('windows', pd.Series([w[0] for w in W]).value_counts().to_dict())
    print('news minutes', [str(ts[i]) for nm, i, _ in W if nm == 'NEWS'])
    res = []; TAG = os.environ.get('TAG', 'june')
    for fair, K, entry, stop, maxn in itertools.product(('open', 'pre60'), (1.0, 1.5, 2.0), ('touch', 'turn', 'div'), ('struct1', 'struct1.5', 'rr1.5'), (1, 2)):
        t = run(W, fair, K, entry, stop, maxn)
        r = dict(fair=fair, K=K, entry=entry, stop=stop, max_per_window=maxn); r.update(stats(t)); res.append(r)
    R_ = pd.DataFrame(res); R_.to_csv(OUT + f'grid_{TAG}.csv', index=False)
    pd.set_option('display.width', 250)
    print(R_.sort_values('usd', ascending=False).head(20).to_string(index=False))
    print('\nshare of versions profitable:', f"{(R_.usd > 0).mean():.0%}", ' median $', R_.usd.median())
    for col in ('fair', 'K', 'entry', 'stop', 'max_per_window'): print(R_.groupby(col).usd.median().round(0).to_dict())
