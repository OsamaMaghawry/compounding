"""Fair-price fade with a MARKET-STRUCTURE trigger (user, Dec 8: "we jump too early - wait till the market structure changes,
use the cumulative delta trend, not bars").
After the stretch (price >= K ATR from fair), for a SHORT (mirror for a long):
  PRICE  : after the push high X, price prints a swing LOWER HIGH (confirmed pivot, n bars each side) and then CLOSES BELOW the
           swing low between X and that lower high  (= the up-structure is broken).
  DELTA  : cumulative delta since the open must have turned too:
           'struct'    = cum delta made its own lower high and broke its own swing low (same pivot rule)
           'below_ext' = cum delta is below where it was at the price high X (weaker)
           'none'      = price structure only
  ENTRY  : next 1-min open.  STOP 'lh' = above the lower high + 0.1 ATR, 'ext' = above X + 0.25 ATR.
  TARGET : 1.5R fixed, taken only if fair is >= 1.5R away.  1 trade per window, time exit 60 min after the window.
Sessions are reported separately: TOKYO, LONDON, NY (first 90 min) and NEWS_INLINE (60 min after an in-line release)."""
import itertools, os, numpy as np, pandas as pd
os.environ.setdefault('CAL', '1')
import fair_price as FP
from fair_price_challenge import stats
OUT = 'results/fair_price/structure/'; os.makedirs(OUT, exist_ok=True)
o, h, l, c, dl, atr, ts, TPV, V = FP.o, FP.h, FP.l, FP.c, FP.dl, FP.atr, FP.ts, FP.TPV, FP.V
BAR = int(os.environ.get('BAR', 1)); HOUR = 60 // BAR                       # bar size in minutes (1 or 2)
if BAR > 1:                                                                  # rebuild every array on BAR-minute candles
    g = (FP.F.time // (60 * BAR)).values
    G = pd.DataFrame(dict(g=g, o=o, h=h, l=l, c=c, dl=dl, atr=atr, tpv=TPV, v=V, ts=ts)).groupby('g', sort=True).agg(
        o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'), dl=('dl', 'sum'), atr=('atr', 'first'), tpv=('tpv', 'sum'), v=('v', 'sum'), ts=('ts', 'first'))
    MAP = {k: j for j, k in enumerate(G.index)}; ONE2BAR = np.array([MAP[k] for k in g])
    o, h, l, c, dl, atr, TPV, V = (G[k].values for k in ('o', 'h', 'l', 'c', 'dl', 'atr', 'tpv', 'v')); ts = G.ts.reset_index(drop=True)
_cs = pd.Series(c); _d = _cs.diff(); _up = _d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); _dn = (-_d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
RSI = (100 - 100 / (1 + _up / _dn.replace(0, np.nan))).fillna(50).values
_m = _cs.ewm(span=12, adjust=False).mean() - _cs.ewm(span=26, adjust=False).mean(); MACDH = (_m - _m.ewm(span=9, adjust=False).mean()).values
VOLR = (pd.Series(V) / pd.Series(V).rolling(20).mean().shift()).values
OUT = OUT if BAR == 1 else OUT.rstrip('/') + f'_{BAR}m/'; os.makedirs(OUT, exist_ok=True)


def windows():
    W = [w for w in FP.windows() if w[0] != 'NEWS_SURPRISE']
    return W if BAR == 1 else [(nm, int(ONE2BAR[i]), L // BAR) for nm, i, L in W]


def last_lower_pivot(s, a, b, n, top, ref):
    """Latest confirmed pivot high (top=True) / low in s[a:b] (pivot needs n bars each side, all inside [a, b)), below/above ref."""
    for k in range(b - n - 1, a, -1):
        lo_, hi_ = k - n, k + n + 1
        if lo_ < a: break
        w = s[lo_:hi_]
        if top and s[k] == w.max() and s[k] < ref: return k
        if not top and s[k] == w.min() and s[k] > ref: return k
    return None


def run(W, fair, K, n, cdm, stop_m, rr=1.5):
    rows = []
    for name, i0, L in W:
        a = atr[i0]
        if not np.isfinite(a): continue
        fp = o[i0] if fair == 'open' else TPV[max(0, i0 - HOUR):i0].sum() / max(V[i0 - HOUR:i0].sum(), 1)
        end, tend = min(i0 + L, len(o) - 1), min(i0 + L + HOUR, len(o) - 1)
        cd = np.cumsum(dl[i0:tend + 1]); sig = None
        for u in range(i0 + 2, end):
            for d in (-1, 1):                                                  # d = trade side, -1 = short a push up
                if d == -1: kX = i0 + int(np.argmax(h[i0:u + 1])); X = h[kX]; ok = X >= fp + K * a
                else:       kX = i0 + int(np.argmin(l[i0:u + 1])); X = l[kX]; ok = X <= fp - K * a
                if not ok or u - kX < 2 * n + 2: continue
                src = h if d == -1 else l
                k2 = last_lower_pivot(src, kX, u + 1, n, d == -1, X)          # lower high (short) / higher low (long)
                if k2 is None or k2 - kX < 2: continue
                sw = l[kX + 1:k2].min() if d == -1 else h[kX + 1:k2].max()     # swing low between X and the lower high
                if not ((c[u] < sw) if d == -1 else (c[u] > sw)): continue
                if cdm == 'below_ext':
                    if not ((cd[u - i0] < cd[kX - i0]) if d == -1 else (cd[u - i0] > cd[kX - i0])): continue
                elif cdm == 'rsi_div':                                          # RSI lower at the lower high than at the extreme
                    if not ((RSI[k2] < RSI[kX] - 2) if d == -1 else (RSI[k2] > RSI[kX] + 2)): continue
                elif cdm == 'macd':                                             # MACD histogram already pointing the trade's way
                    if not (MACDH[u] * d > 0): continue
                elif cdm == 'volume':                                           # break candle on >= 1.5x normal volume
                    if not (VOLR[u] >= 1.5): continue
                elif cdm == 'struct':
                    seg = cd[:u - i0 + 1]; pk = int(np.argmax(seg) if d == -1 else np.argmin(seg))
                    kk = last_lower_pivot(seg, pk, len(seg), n, d == -1, seg[pk])
                    if kk is None or kk - pk < 2: continue
                    csw = seg[pk + 1:kk].min() if d == -1 else seg[pk + 1:kk].max()
                    if not ((seg[-1] < csw) if d == -1 else (seg[-1] > csw)): continue
                sig = (d, u, X, k2); break
            if sig: break
        if not sig or sig[1] + 1 > tend: continue
        d, u, X, k2 = sig; ei = u + 1; e = o[ei]
        st = (h[k2] + .1 * a) if (stop_m == 'lh' and d == -1) else (l[k2] - .1 * a) if stop_m == 'lh' else X - d * .25 * a
        risk = (e - st) * d; rew = (fp - e) * d
        if risk <= 0 or rew < rr * risk: continue
        tp = e + d * rr * risk; why, x, v = 'time', c[tend], tend
        for v in range(ei, tend + 1):
            if (h[v] >= st) if d == -1 else (l[v] <= st): x = st if (o[v] - st) * d > 0 or v == ei else o[v]; why = 'stop'; break
            if (l[v] <= tp) if d == -1 else (h[v] >= tp): x = tp if (o[v] - tp) * d < 0 or v == ei else o[v]; why = 'tp'; break
        if why == 'time': x = c[v]
        R = ((x - e) * d - FP.COST) / risk
        rows.append(dict(session=name, day=str(ts[i0].date()), entry=ts[ei], exit=ts[v], side=d, e=e, fair=fp, stop=st, risk=risk, X=X,
                         lower_high_bar=ts[k2], R=R, usd=R * FP.RISK, why=why, ei=ei, tend=tend))
    return pd.DataFrame(rows)


if __name__ == '__main__':
    tag = os.environ['TAG']; months = ('06', '07', '08', '09', '10') if tag == 'tune' else ('11', '12')
    W = windows(); res = []
    for fair, K, n, cdm, sm in itertools.product(('open', 'pre60'), (1.5, 2.0), tuple(int(x) for x in os.environ.get('PIVN', '2,3,5').split(',')), tuple(os.environ.get('DMODES', 'struct,below_ext,none').split(',')), ('lh', 'ext')):
        t = run(W, fair, K, n, cdm, sm)
        for s in ('TOKYO', 'LONDON', 'NY', 'NEWS_INLINE', 'ALL'):
            z = t if (s == 'ALL' or not len(t)) else t[t.session == s]
            r = dict(session=s, fair=fair, K=K, pivot_n=n, delta=cdm, stop=sm); r.update(stats(z, months) if len(z) else dict(trades=0)); res.append(r)
    R = pd.DataFrame(res).drop(columns=['TOKYO', 'LONDON', 'NY', 'NEWS_INLINE'], errors='ignore'); R.to_csv(OUT + f'grid_{tag}.csv', index=False)
    print(R.groupby(['session', 'delta']).agg(pos=('usd', lambda x: (x > 0).mean()), usd=('usd', 'median'), win=('win', 'median'), trades=('trades', 'median')).round(2))


def manage(t, init_frac=1.0, move_at=None, move_frac=.5):
    """Re-simulate the same trades with another stop, SAME position size and SAME target price as the base version.
    init_frac : initial stop at this fraction of the base stop distance (1.0 = base, 0.5 = halfway)
    move_at   : after price moved this many base-R in our favour, tighten the stop to move_frac of the base distance
    Returns R in BASE risk units (so $ = R x $250 at the base size)."""
    out = []
    for r in t.itertuples():
        d, e, risk, ei, tend = int(r.side), r.e, r.risk, int(r.ei), int(r.tend)
        tp = e + d * 1.5 * risk; st = e - d * init_frac * risk; best = 0.0; why, v = 'time', tend
        for v in range(ei, tend + 1):
            if (h[v] >= st) if d == -1 else (l[v] <= st): x = st if (o[v] - st) * d > 0 or v == ei else o[v]; why = 'stop'; break
            if (l[v] <= tp) if d == -1 else (h[v] >= tp): x = tp if (o[v] - tp) * d < 0 or v == ei else o[v]; why = 'tp'; break
            best = max(best, ((l[v] if d == -1 else h[v]) - e) * d / risk * (1 if d == 1 else -1) * (1 if d == 1 else -1))
            fav = ((e - l[v]) if d == -1 else (h[v] - e)) / risk
            if move_at is not None and fav >= move_at:
                ns = e - d * move_frac * risk
                if (ns - st) * d > 0: st = ns
        if why == 'time': x = c[v]
        out.append(((x - e) * d - FP.COST) / risk)
    return np.array(out)
