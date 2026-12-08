"""EMA 3/9 crossover at VWAP (user task, Dec 8). NQ 5-second bars, traded as MNQ ($2/pt, $1.50 per contract round trip).
BUY (sell mirrors):
  1 EMA3 crosses above EMA9 on a 5-second close.
  2 Price is around VWAP: close within 1 ATR of VWAP (above it, or a little below, never more than 1 ATR away).
  3 Price came to VWAP from above: in the previous LOOK minutes (15 / 30 / 60 tested) price was at least 2 ATR above VWAP.
  4 Delta confirms: delta's EMA3 is above its EMA9 on that candle (user: 'delta has to confirm, 3 and 9 as well').
  5 Buy the next candle's open, 2 MNQ.
  STOP    1 tick below the lowest low of the pullback (lowest low since the last opposite crossover).
  EXIT    contract 1: target T1 (1R = one risk, or 1 ATR - both shown); contract 2: runner, target 2 ATR.
          Both: out at the stop, or when EMA3 crosses back below EMA9 (out next open), whichever comes first.
ATR = 1-minute ATR(14) at the signal. Entries 9:30-15:50, flat 15:59, one position at a time."""
import os, sys, numpy as np, pandas as pd, structure_classic as C
FEE, TICK = 1.5, .25


def ema(x, n): return pd.Series(x).ewm(span=n, adjust=False).mean().values


def run(D, look=30, t1='1R', dconf=True):
    h, l, o, c, vw = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values
    atr = D.atr1m.ffill().bfill().values; n = len(D); mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values
    e3, e9 = ema(c, 3), ema(c, 9); x = np.sign(e3 - e9); cv = D.cvd.values; dx = np.sign(ema(cv, 3) - ema(cv, 9))
    above = pd.Series(h - vw).rolling(look * 12, min_periods=1).max().shift(1).values      # how far above VWAP, previous LOOK min
    below = pd.Series(vw - l).rolling(look * 12, min_periods=1).max().shift(1).values
    T = []; last_cross = {1: 0, -1: 0}
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    for i in range(1, t):
        if x[i] != x[i - 1] and x[i] != 0: last_cross[int(x[i])] = i
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        if x[t] == x[t - 1] or x[t] == 0: t += 1; continue
        d = int(x[t]); start = last_cross[-d]; last_cross[d] = t
        A = atr[t]; near = abs(c[t] - vw[t]) <= A
        came = (above[t] >= 2 * A) if d == 1 else (below[t] >= 2 * A)
        if not (near and came) or (dconf and dx[t] != d): t += 1; continue
        stop = (l[start:t + 1].min() - TICK) if d == 1 else (h[start:t + 1].max() + TICK)
        e = o[t + 1]; risk = (e - stop) * d
        if risk <= 0: t += 1; continue
        tg = {1: e + d * (risk if t1 == '1R' else A), 2: e + d * 2 * A}; legs = {1: None, 2: None}; j = t + 1
        while j < n and any(v is None for v in legs.values()):
            lastbar = mins[j] >= 15 * 60 + 59 or j == n - 1
            for k in legs:
                if legs[k] is not None: continue
                if (l[j] <= stop) if d == 1 else (h[j] >= stop): legs[k] = (j, stop, 'stop')
                elif (h[j] >= tg[k]) if d == 1 else (l[j] <= tg[k]): legs[k] = (j, tg[k], 'target')
                elif lastbar: legs[k] = (j, c[j], 'end of day')
            if j + 1 < n and x[j] == -d and x[j - 1] != -d:                         # EMA3 crosses back the other way
                for k in legs:
                    if legs[k] is None: legs[k] = (j + 1, o[j + 1], 'cross back')
            j += 1
        for k, (xj, px, why) in legs.items():
            T.append(dict(day=D.gday[0], look=look, t1=t1, entry=D.ts[t + 1], side='long' if d == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2),
                          atr=round(A, 2), target=round(tg[k], 2), leg=k, exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * d * 2 - FEE, 2),
                          from_vwap=round(c[t] - vw[t], 2), signal_time=D.ts[t], pullback_start=D.ts[start]))
        for i in range(t + 1, max(v[0] for v in legs.values()) + 1):              # keep track of crosses while in the trade
            if x[i] != x[i - 1] and x[i] != 0: last_cross[int(x[i])] = i
        t = max(t + 1, max(v[0] for v in legs.values()) + 1)
    return pd.DataFrame(T)


if __name__ == '__main__':
    DAYS = sys.argv[1:] or C.DAYS
    OUT = 'results/structure_5s/ema_vwap/'; os.makedirs(OUT, exist_ok=True); A = C.all_days()
    T = pd.concat([run(A[d], lk, t1) for d in DAYS for lk in (15, 30, 60) for t1 in ('1R', '1ATR')], ignore_index=True); T.to_csv(OUT + 'trades.csv', index=False)
    g = T.groupby(['look', 't1', 'day', 'entry']).agg(usd=('usd', 'sum')).reset_index()
    dd = g.groupby(['look', 't1', 'day']).usd.sum().reset_index()
    tot = g.groupby(['look', 't1']).agg(trades=('usd', 'size'), win=('usd', lambda v: f'{(v > 0).mean():.0%}'), usd=('usd', 'sum'),
                                       no_top3=('usd', lambda v: v.sort_values(ascending=False).values[3:].sum()))
    tot['green_days'] = dd.groupby(['look', 't1']).usd.apply(lambda v: f'{(v > 0).sum()}/{len(DAYS)}')
    print(tot.round(0).to_string()); tot.to_csv(OUT + 'summary.csv'); dd.to_csv(OUT + 'by_day.csv', index=False)
