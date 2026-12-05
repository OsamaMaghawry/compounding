"""Cumulative delta (CVD) strategy concepts on NQ 1-minute order flow.

Data: results/orderflow/nq_flow_1m_4days.csv (4 Globex days saved by DeltaMint's
replay, Sep 28 - Oct 1 2026: price bars + buy/sell volume by aggressor side).

Strategies (entries at the NEXT bar's open, one position at a time):
  EMA   : CVD crosses its EMA(n) -> long / short.
  CVD   : CVD 1-minute swing structure turns bullish (higher high AND higher low)
          -> long; lower high AND lower low -> short. Unsmoothed, pivots of k bars.
  CVD+P : CVD structure flips AND price structure agrees (confirmation).
  CVD-P : CVD structure flips while price structure does NOT (divergence).
  PRICE : price structure alone (baseline: does delta add anything?).
  RAND  : random entries, same exits (baseline).

Exits (the user's plan): tight stop (below the last k-bar low, or 1 ATR),
1/2 off at +1 ATR, stop to breakeven, 1/4 off at +2 ATR, runner leaves when
CVD crosses back over its EMA(m) against the trade. Opposite signal closes all.
Cost: 1 tick slippage each side + $2.50 commission per side = 0.75 pt round trip.
Split: days 1-2 to design (choose), days 3-4 to check.
"""
import itertools, sys
import numpy as np, pandas as pd

TICK, COST_RT = 0.25, 0.75          # NQ points; 1 pt = $20 per NQ, $2 per MNQ
DAYS_A = ['2026-09-28', '2026-09-29']
DAYS_B = ['2026-09-30', '2026-10-01']

df = pd.read_csv('results/orderflow/nq_flow_1m_4days.csv')
df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York')
import os
TF = int(os.environ.get('TF', '1'))      # bar size in minutes (1 or 5)
if TF > 1:
    df['g'] = df.time // (60 * TF) * (60 * TF)
    df = df.groupby(['day', 'g'], as_index=False).agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'),
                                                      c=('c', 'last'), v=('v', 'sum'), buy=('buy', 'sum'),
                                                      sell=('sell', 'sum')).rename(columns={'g': 'time'})
    df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York')
OUT = 'results/orderflow/' + ('' if TF == 1 else f'tf{TF}m_')
df['delta'] = df.buy - df.sell
df['hm'] = df.ts.dt.hour * 60 + df.ts.dt.minute


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values


def pivots(hi, lo, k):
    """Swing highs/lows confirmed k bars later. Returns per-bar arrays of the
    last two confirmed swing highs/lows as known at that bar (no look-ahead)."""
    n = len(hi)
    sh = np.full((n, 2), np.nan); sl = np.full((n, 2), np.nan)
    shl = np.full(n, np.nan)         # bar index of last swing low (for stops)
    H, L, Li = [np.nan, np.nan], [np.nan, np.nan], np.nan
    for t in range(n):
        i = t - k
        if i >= k:
            w_hi, w_lo = hi[i - k:i + k + 1], lo[i - k:i + k + 1]
            if hi[i] == w_hi.max() and (w_hi == hi[i]).sum() == 1:
                H = [H[1], hi[i]]
            if lo[i] == w_lo.min() and (w_lo == lo[i]).sum() == 1:
                L = [L[1], lo[i]]; Li = i
        sh[t], sl[t], shl[t] = H, L, Li
    bull = (sh[:, 1] > sh[:, 0]) & (sl[:, 1] > sl[:, 0])
    bear = (sh[:, 1] < sh[:, 0]) & (sl[:, 1] < sl[:, 0])
    return bull, bear


def session(sub, mode):
    if mode == 'RTH':
        s = sub[(sub.hm >= 570) & (sub.hm < 960)].copy()
    else:
        s = sub.copy()
    return s.reset_index(drop=True)


def signals(s, strat, k, n_ema, seed=0):
    cvd = s.delta.cumsum().values
    # 1-minute CVD bar: open = previous close, close = cvd (hi/lo of CVD inside a
    # minute is not stored for all days, so pivots use the CVD close series)
    sig = np.zeros(len(s), int)
    if strat == 'EMA':
        e = ema(cvd, n_ema)
        up = cvd > e
        sig[1:][up[1:] & ~up[:-1]] = 1
        sig[1:][~up[1:] & up[:-1]] = -1
        return sig
    if strat == 'RAND':
        rng = np.random.default_rng(seed)
        idx = rng.choice(len(s) - 1, size=max(1, len(s) * TF // 60), replace=False)
        sig[idx] = rng.choice([-1, 1], size=len(idx))
        return sig
    cb, cs = pivots(cvd, cvd, k)
    pb, ps = pivots(s.h.values, s.l.values, k)
    def flips(b):
        f = np.zeros(len(b), bool); f[1:] = b[1:] & ~b[:-1]; return f
    if strat == 'CVD':
        L, S = flips(cb), flips(cs)
    elif strat == 'CVD+P':
        L, S = flips(cb) & pb, flips(cs) & ps
    elif strat == 'CVD-P':
        L, S = flips(cb) & ~pb, flips(cs) & ~ps
    elif strat == 'BOTH':                # either one flips while the other agrees
        L = (flips(cb) & pb) | (flips(pb) & cb)
        S = (flips(cs) & ps) | (flips(ps) & cs)
    elif strat == 'PRICE':
        L, S = flips(pb), flips(ps)
    sig[L] = 1; sig[S] = -1; sig[L & S] = 0
    return sig


def simulate(s, sig, stop_mode, k, m_run, scale=True, flat_min=955):
    o, h, l, c = s.o.values, s.h.values, s.l.values, s.c.values
    cvd = s.delta.cumsum().values
    e_run = ema(cvd, m_run)
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    atr = pd.Series(tr).rolling(14, min_periods=5).mean().values
    trades, pos = [], None
    n = len(s)
    for t in range(1, n):
        if pos is not None:
            d = pos['d']
            # 1) stop (checked first: worst case)
            if (d == 1 and l[t] <= pos['stop']) or (d == -1 and h[t] >= pos['stop']):
                px = pos['stop']
                if (d == 1 and o[t] < px) or (d == -1 and o[t] > px):
                    px = o[t]                       # gapped through
                pos['pnl'] += pos['q'] * d * (px - pos['e']); pos['q'] = 0
                pos['why'] = 'stop'
            else:
                # 2) scale-out targets
                for j, (mult, frac) in enumerate(pos['tg']):
                    if pos['hit'][j] or pos['q'] <= 0:
                        continue
                    tp = pos['e'] + d * mult * pos['atr']
                    if (d == 1 and h[t] >= tp) or (d == -1 and l[t] <= tp):
                        q = min(frac, pos['q'])
                        pos['pnl'] += q * d * (tp - pos['e']); pos['q'] -= q
                        pos['hit'][j] = True
                        pos['stop'] = pos['e'] if j == 0 else pos['e'] + d * pos['atr']
                # 3) runner: CVD crosses its EMA against us (at this bar's close)
                if pos['q'] > 0 and any(pos['hit']):
                    if (d == 1 and cvd[t] < e_run[t]) or (d == -1 and cvd[t] > e_run[t]):
                        pos['pnl'] += pos['q'] * d * (c[t] - pos['e']); pos['q'] = 0
                        pos['why'] = 'runner'
                # 4) opposite signal or end of session
                if pos['q'] > 0 and (sig[t - 1] == -d or t == n - 1 or s.hm.values[t] >= flat_min and flat_min):
                    pos['pnl'] += pos['q'] * d * (o[t] - pos['e']); pos['q'] = 0
                    pos['why'] = 'flip/eod'
            if pos['q'] <= 1e-9:
                pos['pnl'] -= COST_RT
                trades.append(dict(entry=s.ts[pos['i']], exit=s.ts[t], d=d, e=pos['e'],
                                   risk=pos['risk'], pnl=pos['pnl'], why=pos['why']))
                pos = None
        if pos is None and sig[t - 1] != 0 and t < n - 2 and not (flat_min and s.hm.values[t] >= flat_min - 5) \
                and not np.isnan(atr[t - 1]):
            d, e = sig[t - 1], o[t]
            if stop_mode == 'swing':
                lo_ = l[max(0, t - 2 * k - 1):t].min(); hi_ = h[max(0, t - 2 * k - 1):t].max()
                stop = lo_ - TICK if d == 1 else hi_ + TICK
                # keep it tight but not absurd: between 0.5 and 2 ATR
                dist = np.clip(abs(e - stop), 0.5 * atr[t - 1], 2 * atr[t - 1])
            else:
                dist = atr[t - 1]
            stop = e - d * dist
            tg = [(1.0, 0.5), (2.0, 0.25)] if scale else []
            pos = dict(i=t, d=d, e=e, stop=stop, q=1.0, pnl=0.0, atr=atr[t - 1], risk=dist,
                       tg=tg, hit=[False] * len(tg), why='')
            if not scale:          # no scaling: whole position rides CVD-EMA exit after +1 ATR
                pos['tg'] = [(1.0, 0.0)]; pos['hit'] = [False]
    return trades


def run(days, mode, strat, k, n_ema, stop_mode, m_run, seed=0):
    out = []
    for dday in days:
        s = session(df[df.day == dday], mode)
        sig = signals(s, strat, k, n_ema, seed)
        out += simulate(s, sig, stop_mode, k, m_run, flat_min=955 if mode == 'RTH' else 0)
    return out


def stats(tr):
    if not tr:
        return dict(n=0, pts=0.0, win=np.nan, avg=np.nan, pf=np.nan, avgR=np.nan)
    p = np.array([t['pnl'] for t in tr]); r = np.array([t['pnl'] / t['risk'] for t in tr])
    g, ls = p[p > 0].sum(), -p[p < 0].sum()
    return dict(n=len(p), pts=round(p.sum(), 1), win=round((p > 0).mean(), 2), avg=round(p.mean(), 2),
                pf=round(g / ls, 2) if ls > 0 else np.inf, avgR=round(r.mean(), 2))


if __name__ == '__main__' and len(sys.argv) == 1:
    rows = []
    grid = dict(mode=['RTH', 'GLOBEX'], strat=['EMA', 'CVD', 'CVD+P', 'CVD-P', 'BOTH', 'PRICE'],
                k=[2, 3, 5], n_ema=[10, 20, 50], stop=['swing', 'atr'], m_run=[10, 20])
    for mode, strat, k, n_ema, stop, m_run in itertools.product(*grid.values()):
        if strat == 'EMA' and k != 2: continue        # k unused
        if strat != 'EMA' and n_ema != 20: continue   # n_ema unused
        for part, days in (('A', DAYS_A), ('B', DAYS_B)):
            st = stats(run(days, mode, strat, k, n_ema, stop, m_run))
            rows.append(dict(mode=mode, strat=strat, k=k, n_ema=n_ema, stop=stop, m_run=m_run, part=part, **st))
    # random baseline: 200 seeds, same exits
    for mode in ['RTH', 'GLOBEX']:
        for stop in ['swing', 'atr']:
            for part, days in (('A', DAYS_A), ('B', DAYS_B)):
                pts = [stats(run(days, mode, 'RAND', 3, 20, stop, 20, seed))['pts'] for seed in range(200)]
                rows.append(dict(mode=mode, strat='RAND', k=3, n_ema=20, stop=stop, m_run=20, part=part,
                                 n=np.nan, pts=round(np.mean(pts), 1), win=np.nan, avg=np.nan,
                                 pf=np.nan, avgR=round(np.percentile(pts, 90), 1)))
    R = pd.DataFrame(rows)
    R.to_csv(OUT + 'cvd_grid.csv', index=False)
    W = R.pivot_table(index=['mode', 'strat', 'k', 'n_ema', 'stop', 'm_run'], columns='part',
                      values=['n', 'pts', 'pf', 'win']).reset_index()
    W.columns = ['_'.join(c).strip('_') for c in W.columns]
    W.to_csv(OUT + 'cvd_grid_wide.csv', index=False)
    pd.set_option('display.width', 220); pd.set_option('display.max_rows', 300)
    print(W.sort_values('pts_A', ascending=False).head(25).to_string(index=False))
    print('\nBest per strategy (chosen on days A, shown on days B):')
    best = W[W.strat != 'RAND'].sort_values('pts_A', ascending=False).groupby(['mode', 'strat']).head(1)
    print(best.sort_values(['mode', 'strat']).to_string(index=False))
    print('\nRandom entries (mean pts over 200 seeds; 90th pct in pf_ column=avgR):')
    print(R[R.strat == 'RAND'][['mode', 'stop', 'part', 'pts', 'avgR']].to_string(index=False))
    # median across all parameter sets per strategy (robustness, not the best pick)
    print('\nMedian pts over all parameter sets:')
    print(W[W.strat != 'RAND'].groupby(['mode', 'strat'])[['pts_A', 'pts_B', 'n_A', 'n_B']].median().to_string())


def check_ema(src='cvd'):
    """Per-day results of the EMA-cross rule (RTH, ATR stop), on CVD or on price."""
    rows = []
    global signals
    for n_ema in [10, 20, 50]:
        for m_run in [10, 20]:
            for dday in DAYS_A + DAYS_B:
                s = session(df[df.day == dday], 'RTH')
                x = s.delta.cumsum().values if src == 'cvd' else s.c.values
                e = ema(x, n_ema); up = x > e
                sig = np.zeros(len(s), int)
                sig[1:][up[1:] & ~up[:-1]] = 1; sig[1:][~up[1:] & up[:-1]] = -1
                for stop in ['atr', 'swing']:
                    tr = simulate(s, sig, stop, 2, m_run, flat_min=955)
                    rows.append(dict(src=src, n_ema=n_ema, m_run=m_run, stop=stop, day=dday, **stats(tr)))
    return pd.DataFrame(rows)


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'ema':
    E = pd.concat([check_ema('cvd'), check_ema('price')])
    E.to_csv(OUT + 'ema_cross_by_day.csv', index=False)
    P = E.pivot_table(index=['src', 'stop', 'n_ema', 'm_run'], columns='day', values='pts')
    P['total'] = P.sum(axis=1)
    print(P.round(1).to_string())
    print('\nNQ RTH move per day (pts, open->close):')
    for dday in DAYS_A + DAYS_B:
        s = session(df[df.day == dday], 'RTH'); print(dday, round(s.c.iloc[-1] - s.o.iloc[0], 1), 'range', round(s.h.max() - s.l.min(), 1))
