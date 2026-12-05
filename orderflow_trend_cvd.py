"""Trend-only cumulative delta setup (NQ, regular hours), fewer, structured trades.

TREND (from 5-minute bars, only swings already confirmed):
  swing high = a 5-min high with k lower highs on each side; swing low likewise.
  UPTREND   = last swing high > the one before (higher high) AND
              last swing low  > the one before (higher low)  AND
              price has not closed below that last higher low.
  DOWNTREND = mirror (lower high + lower low, no close above the last lower high).
  SRC decides what must trend: 'price', 'cvd' (cumulative delta 5-min bars), or 'both'.

ENTRY (1-minute, only in trend direction):
  pullback = CVD drops below its 20-EMA; entry = CVD crosses back above it (long),
  filled at the next 1-min open. One entry per pullback leg: after a trade, a new
  swing low (uptrend) must be confirmed before the next entry. Max MAXT trades/day.
  No entries before 9:45 or after 15:30.

STOP: 1 tick beyond the last confirmed swing low (high for shorts); skipped if that is
  further than 2 x ATR(5-min) away (too much risk).
EXITS: 1/2 at +1 ATR(5m), stop to breakeven; 1/4 at +2 ATR(5m);
  runner trails at each new confirmed higher low, and leaves when the trend ends
  (price closes below the last higher low) or at 15:55.
Cost 0.75 pt per round trip.
"""
import itertools, os
import numpy as np, pandas as pd

TICK, COST_RT = 0.25, 0.75
DAYS = ['2026-09-28', '2026-09-29', '2026-09-30', '2026-10-01']
df = pd.read_csv('results/orderflow/nq_flow_1m_4days.csv')
df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York')
df['hm'] = df.ts.dt.hour * 60 + df.ts.dt.minute
df['delta'] = df.buy - df.sell


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values


def swings(hi, lo, k):
    """Confirmed swings: list of (confirm_bar, price, kind) known at confirm_bar = i + k."""
    out = []
    for i in range(k, len(hi) - k):
        wh, wl = hi[i - k:i + k + 1], lo[i - k:i + k + 1]
        if hi[i] == wh.max() and (wh == hi[i]).sum() == 1:
            out.append((i + k, hi[i], 'H'))
        if lo[i] == wl.min() and (wl == lo[i]).sum() == 1:
            out.append((i + k, lo[i], 'L'))
    return out


def trend_state(b5, k, src):
    """Per 5-min bar (after its close): trend +1/-1/0, last swing low, last swing high."""
    n = len(b5)
    res = {}
    series = {'price': (b5.h.values, b5.l.values, b5.c.values),
              'cvd': (b5.ch.values, b5.cl.values, b5.cc.values)}
    for name, (h, l, c) in series.items():
        sw = swings(h, l, k)
        tr = np.zeros(n, int); SL = np.full(n, np.nan); SH = np.full(n, np.nan)
        H, L = [np.nan, np.nan], [np.nan, np.nan]; j = 0
        for t in range(n):
            while j < len(sw) and sw[j][0] <= t:
                if sw[j][2] == 'H': H = [H[1], sw[j][1]]
                else: L = [L[1], sw[j][1]]
                j += 1
            up = H[1] > H[0] and L[1] > L[0] and c[t] > L[1]
            dn = H[1] < H[0] and L[1] < L[0] and c[t] < H[1]
            tr[t] = 1 if up else -1 if dn else 0
            SL[t], SH[t] = L[1], H[1]
        res[name] = (tr, SL, SH)
    if src == 'both':
        t = np.where(res['price'][0] == res['cvd'][0], res['price'][0], 0)
    else:
        t = res[src][0]
    return t, res['price'][1], res['price'][2]   # stops always on price swings


def run_day(day, k, src, maxt, n_ema=20):
    s = df[(df.day == day) & (df.hm >= 570) & (df.hm < 960)].reset_index(drop=True)
    s['cvd'] = s.delta.cumsum()
    s['g'] = s.hm // 5
    b5 = s.groupby('g').agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'),
                            ch=('cvd', 'max'), cl=('cvd', 'min'), cc=('cvd', 'last')).reset_index()
    pc = b5.c.shift().fillna(b5.o)
    b5['atr'] = pd.concat([b5.h - b5.l, (b5.h - pc).abs(), (b5.l - pc).abs()], axis=1).max(axis=1) \
        .rolling(6, min_periods=3).mean()
    tr5, SL5, SH5 = trend_state(b5, k, src)
    # map each 1-min bar to the state of the LAST COMPLETED 5-min bar
    gi = {g: i for i, g in enumerate(b5.g)}
    prev = np.array([gi[g] - 1 for g in s.g])
    ok = prev >= 0
    trend = np.where(ok, tr5[np.clip(prev, 0, None)], 0)
    sl = np.where(ok, SL5[np.clip(prev, 0, None)], np.nan)
    sh = np.where(ok, SH5[np.clip(prev, 0, None)], np.nan)
    atr = np.where(ok, b5.atr.values[np.clip(prev, 0, None)], np.nan)
    cvd = s.cvd.values; e = ema(cvd, n_ema)
    o, h, l, c, hm = s.o.values, s.h.values, s.l.values, s.c.values, s.hm.values
    trades, pos, last_swing_used, ntr = [], None, None, 0
    for t in range(1, len(s)):
        if pos:
            d = pos['d']
            # trail runner/stop to newest confirmed swing (only tightens)
            if pos['hit'][0]:
                ns = sl[t] - TICK if d == 1 else sh[t] + TICK
                if not np.isnan(ns) and (ns - pos['stop']) * d > 0: pos['stop'] = ns
            if (d == 1 and l[t] <= pos['stop']) or (d == -1 and h[t] >= pos['stop']):
                px = pos['stop'] if (o[t] - pos['stop']) * d > 0 else o[t]
                pos['pnl'] += pos['q'] * d * (px - pos['e']); pos['q'] = 0; pos['why'] = 'stop'
            else:
                for j, m in enumerate((1.0, 2.0)):
                    tp = pos['e'] + d * m * pos['atr']
                    if not pos['hit'][j] and pos['q'] > 0 and (h[t] >= tp if d == 1 else l[t] <= tp):
                        q = 0.5 if j == 0 else 0.25
                        pos['pnl'] += q * d * (tp - pos['e']); pos['q'] -= q; pos['hit'][j] = True
                        if j == 0 and (pos['e'] - pos['stop']) * d > 0: pos['stop'] = pos['e']
                if pos['q'] > 0 and (trend[t] != d and pos['hit'][0] or hm[t] >= 955):
                    pos['pnl'] += pos['q'] * d * (c[t] - pos['e']); pos['q'] = 0
                    pos['why'] = 'trend end' if hm[t] < 955 else '15:55'
            if pos['q'] <= 1e-9:
                pos['pnl'] -= COST_RT
                trades.append(dict(day=day, entry=s.ts[pos['i']], exit=s.ts[t], side='long' if d == 1 else 'short',
                                   e=pos['e'], risk=round(pos['risk'], 2), pnl=round(pos['pnl'], 2),
                                   R=round(pos['pnl'] / pos['risk'], 2), why=pos['why'],
                                   mins=int((s.ts[t] - s.ts[pos['i']]).total_seconds() // 60)))
                pos = None
            continue
        if ntr >= maxt or hm[t] < 585 or hm[t] > 930 or np.isnan(atr[t]):
            continue
        d = trend[t]
        if d == 0: continue
        cross = (cvd[t - 1] > e[t - 1] and cvd[t - 2] <= e[t - 2]) if d == 1 else \
                (cvd[t - 1] < e[t - 1] and cvd[t - 2] >= e[t - 2])
        if t < 2 or not cross: continue
        swing = sl[t] if d == 1 else sh[t]
        if last_swing_used is not None and swing == last_swing_used: continue   # same pullback leg
        stop = swing - TICK if d == 1 else swing + TICK
        risk = (o[t] - stop) * d
        if risk <= 0 or risk > 2 * atr[t]: continue
        pos = dict(i=t, d=d, e=o[t], stop=stop, risk=risk, atr=atr[t], q=1.0, pnl=0.0, hit=[False, False], why='')
        last_swing_used = swing; ntr += 1
    return trades


if __name__ == '__main__':
    rows, allT = [], []
    for k, src, maxt in itertools.product([2, 3], ['price', 'cvd', 'both'], [3, 5]):
        T = sum((run_day(d, k, src, maxt) for d in DAYS), [])
        p = pd.Series([t['pnl'] for t in T], dtype=float)
        byday = {d: round(sum(t['pnl'] for t in T if t['day'] == d), 1) for d in DAYS}
        rows.append(dict(k=k, src=src, maxt=maxt, trades=len(T), pts=round(p.sum(), 1),
                         win=round((p > 0).mean(), 2) if len(p) else np.nan,
                         avgR=round(np.mean([t['R'] for t in T]), 2) if T else np.nan, **byday))
        for t in T: t.update(k=k, src=src, maxt=maxt)
        allT += T
    R = pd.DataFrame(rows)
    pd.set_option('display.width', 200)
    print(R.to_string(index=False))
    R.to_csv('results/orderflow/trend_cvd_summary.csv', index=False)
    pd.DataFrame(allT).to_csv('results/orderflow/trend_cvd_trades.csv', index=False)
