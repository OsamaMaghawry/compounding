"""Mechanical trend model (the user's rules, Dec 7) - price AND delta must agree:
  TREND    : fast EMA above slow EMA on PRICE and on the CUMULATIVE DELTA (5/20 or 3/9).  Short = mirror.
  LOCATION : 'above' = price above VWAP and session delta above 0 (both above);
             'deep3'/'deep4' = price went >= 3 / 4 ATR below VWAP in the last hour (hit hard) and is now curling up;
             'above|deep3' = either.
  PULLBACK : not right away - wait for a bar whose low touches the fast EMA ('fast') or the slow EMA ('slow') and closes back
             above it, trend still on -> buy the next bar's open.  Stop = lowest low of the last 3 bars - 0.1 ATR.
  ACTIVITY : 'off', or the last 60 minutes' range >= 1.5x / 2x the normal 60-min range at that time of day (median of the
             previous 10 sessions), or 2x range AND 60-min volume >= 1.5x normal.
  EXIT     : 'cross' = price fast EMA crosses back under the slow EMA (exit next open), or '2R' target; stop always.
  Bars 1 / 2 / 3 minutes.  ATR = 14-period ATR of 5-minute bars (same yardstick for every bar size).
  NY session 10:00-15:58 ET (no first 30 min), one trade at a time, $250 risk per trade (MNQ $2/pt, min 1), 0.75 pt cost.
  Jun 8 - Dec 4 2026 (Jun 1-5 = warm-up)."""
import itertools, numpy as np, pandas as pd
F = pd.read_csv('results/orderflow/nq_flow_1m_ext4.csv.gz', usecols=['day', 'time', 'o', 'h', 'l', 'c', 'v', 'buy', 'sell'])
F = F.drop_duplicates('time').sort_values('time').reset_index(drop=True)
F['ts'] = pd.to_datetime(F.time, unit='s', utc=True).dt.tz_convert('America/New_York')
# ATR of 5-minute bars, known at each minute from the last completed 5-min bar
k5 = F.time // 300 * 300
B5 = F.groupby(k5).agg(h=('h', 'max'), l=('l', 'min'), c=('c', 'last'))
tr = np.maximum(B5.h - B5.l, np.maximum((B5.h - B5.c.shift()).abs(), (B5.l - B5.c.shift()).abs()))
atr5 = tr.ewm(alpha=1 / 14, adjust=False).mean().shift()
F['atr'] = k5.map(atr5).values
DAYS = sorted(F.day.unique()); TEST = [d for d in DAYS if '2026-06-08' <= d <= '2026-12-04']
COST, RISK = .75, 250


def bars(m):
    g = F.time // (60 * m) * (60 * m)
    B = F.groupby([F.day, g]).agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'), v=('v', 'sum'), buy=('buy', 'sum'),
                                  sell=('sell', 'sum'), atr=('atr', 'first')).reset_index().rename(columns={'time': 't'})
    B['ts'] = pd.to_datetime(B.t, unit='s', utc=True).dt.tz_convert('America/New_York'); B['hm'] = B.ts.dt.hour * 60 + B.ts.dt.minute
    tp = (B.h + B.l + B.c) / 3
    B['vwap'] = (tp * B.v).groupby(B.day).cumsum() / B.v.groupby(B.day).cumsum()
    B['cd'] = (B.buy - B.sell).groupby(B.day).cumsum()
    n60 = 60 // m
    B['rng60'] = B.groupby('day').h.transform(lambda s: s.rolling(n60, min_periods=n60).max()) - B.groupby('day').l.transform(lambda s: s.rolling(n60, min_periods=n60).min())
    B['vol60'] = B.groupby('day').v.transform(lambda s: s.rolling(n60, min_periods=n60).sum())
    # normal = median of the previous 10 sessions at the same clock time
    for col in ('rng60', 'vol60'):
        P = B.pivot_table(index='day', columns='hm', values=col)
        N = P.shift(1).rolling(10, min_periods=5).median()
        B[col + '_n'] = [N.at[d, h] if h in N.columns else np.nan for d, h in zip(B.day, B.hm)]
    B['lo60'] = B.groupby('day').l.transform(lambda s: s.rolling(n60, min_periods=1).min())
    B['hi60'] = B.groupby('day').h.transform(lambda s: s.rolling(n60, min_periods=1).max())
    return B


def ema(s, n): return s.ewm(span=n, adjust=False).mean()


def run(B, fast, slow, loc, pb, act, ex):
    rows = []
    for day, S in B[B.day.isin(TEST)].groupby('day'):
        S = S.reset_index(drop=True)
        o, h, l, c, A, w, cd, hm = S.o.values, S.h.values, S.l.values, S.c.values, S.vwap.values, S.atr.values, S.cd.values, S.hm.values
        pf, ps = ema(S.c, fast).values, ema(S.c, slow).values; df, ds = ema(S.cd, fast).values, ema(S.cd, slow).values
        if act == 'off': ok_act = np.ones(len(S), bool)
        else:
            f = 1.5 if act == 'r1.5' else 2.0
            ok_act = S.rng60.values >= f * S.rng60_n.values
            if act == 'r2+v': ok_act &= S.vol60.values >= 1.5 * S.vol60_n.values
        pe = pf if pb == 'fast' else ps
        n = len(S); u = 0
        while u < n - 1:
            if not (600 <= hm[u] < 958) or not np.isfinite(w[u]): u += 1; continue
            sig = 0
            for d in (1, -1):
                tr_ok = (pf[u] - ps[u]) * d > 0 and (df[u] - ds[u]) * d > 0
                if not (tr_ok and ok_act[u]): continue
                above = (c[u] - A[u]) * d > 0 and cd[u] * d > 0
                deep = lambda K: ((S.lo60.values[u] <= A[u] - K * w[u]) if d == 1 else (S.hi60.values[u] >= A[u] + K * w[u]))
                lok = {'above': above, 'deep3': deep(3), 'deep4': deep(4), 'above|deep3': above or deep(3)}[loc]
                touch = (l[u] <= pe[u] and c[u] > pe[u]) if d == 1 else (h[u] >= pe[u] and c[u] < pe[u])
                if lok and touch: sig = d; break
            if not sig: u += 1; continue
            d = sig; i = u + 1; e = o[i]
            stop = (l[max(0, u - 2):u + 1].min() - .1 * w[u]) if d == 1 else (h[max(0, u - 2):u + 1].max() + .1 * w[u])
            risk = (e - stop) * d
            if not (.3 * w[u] <= risk <= 3 * w[u]): u += 1; continue
            tgt = e + d * 2 * risk if ex == '2R' else None; why = 'session end'; x = c[n - 1]; v = n - 1
            for v in range(i, n):
                if (l[v] <= stop) if d == 1 else (h[v] >= stop): x = stop if (o[v] - stop) * d > 0 else o[v]; why = 'stop'; break
                if tgt is not None and ((h[v] >= tgt) if d == 1 else (l[v] <= tgt)): x = tgt if (tgt - o[v]) * d > 0 else o[v]; why = 'target'; break
                if hm[v] >= 958 or v == n - 1: x = c[v]; why = 'session end'; break
                if ex == 'cross' and (pf[v] - ps[v]) * d < 0 and v + 1 < n: v += 1; x = o[v]; why = 'EMA cross'; break
            pts = (x - e) * d - COST; q = max(1, int(RISK // (risk * 2)))
            rows.append(dict(day=day, entry=S.ts[i], exit=S.ts[v], side=d, e=e, stop=stop, risk=risk, mnq=q, pts=pts, usd=pts * 2 * q, why=why))
            u = v + 1
    return pd.DataFrame(rows)


def stats(t):
    if not len(t): return dict(trades=0, win='-', usd=0, max_dd=0)
    t = t.sort_values('entry'); e = t.usd.cumsum(); mo = t.day.str[:7]
    r = dict(trades=len(t), win=f'{(t.usd > 0).mean():.0%}', usd=round(t.usd.sum()), max_dd=round((e.cummax().clip(lower=0) - e).max()),
             months_up=f'{int((t.groupby(mo).usd.sum() > 0).sum())}/7')
    for m in ('06', '07', '08', '09', '10', '11', '12'): r[m] = round(t.usd[mo == f'2026-{m}'].sum())
    return r


if __name__ == '__main__':
    out = 'results/atr_band/ema_trend/'; import os; os.makedirs(out, exist_ok=True)
    res = []
    for m in (1, 2, 3):
        B = bars(m); print('bars', m, len(B), flush=True)
        for (fast, slow), loc, pb, act, ex in itertools.product(((5, 20), (3, 9)), ('above', 'deep3', 'deep4', 'above|deep3'), ('fast', 'slow'),
                                                               ('off', 'r1.5', 'r2', 'r2+v'), ('cross', '2R')):
            t = run(B, fast, slow, loc, pb, act, ex)
            r = dict(bar=f'{m}m', ema=f'{fast}/{slow}', loc=loc, pullback=pb, activity=act, exit=ex); r.update(stats(t)); res.append(r)
        pd.DataFrame(res).to_csv(out + 'grid.csv', index=False); print('done', m, flush=True)
    R_ = pd.DataFrame(res).sort_values('usd', ascending=False); R_.to_csv(out + 'grid.csv', index=False)
    pd.set_option('display.width', 300); print(R_.head(25).to_string(index=False)); print(R_.tail(5).to_string(index=False))
