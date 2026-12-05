"""Trader rules from the user (2-min bars, Globex VWAP from 18:00 = the line everyone watches):

ACCEPT  (buy above VWAP after a cross from below; mirror for sells):
  - price came from below: it was >= 1 ATR under VWAP in the last 60 min and 7 of the last 10 closes were under it
  - a bar closes above VWAP = the cross.  We do NOT buy it.
  - we wait for a CONSOLIDATION above VWAP: 3 bars in a row closing above VWAP, total range <= 0.8 ATR, lows holding
    the VWAP area (>= VWAP - 0.25 ATR)
  - then a SECOND push: a bar closes above the box high, with confirmation = delta trend up OR big buyers in the box +
    breakout (big aggressive buys >= 40 contracts more than big sells; big = one aggressive order of >= 20 contracts)
  - buy next open, stop under the box low - 0.1 ATR
REJECT  (the cross failed; mirror for sells):
  - after the cross and before any consolidation, a bar closes back under VWAP - 0.1 ATR
  - confirmation: delta trend down OR big sellers since the cross (net big sells >= 40)
  - sell next open, stop above the high made since the cross + 0.1 ATR
KNIFE   (buy the falling knife at support; mirror for sells):
  - price >= 1.5 ATR under VWAP, the last 3 bars' low within 0.3 ATR of a support level (200 MAs, MA cluster, volume
    profile, prior high/low/close, overnight high/low, opening range, round 100)
  - big aggressive BUYERS in those 3 bars (>= 50 contracts of big buys, more than big sells)
  - and either a consolidation (3 bars, range <= 0.8 ATR) or a reversal candle (lower wick >= half the bar, close in the
    upper 40%)
  - buy next open, stop under the 3-bar low - 0.1 ATR, risk <= 1 ATR, target VWAP (reward >= 2 x risk)
Exits ACCEPT/REJECT: 2R, or half at 1R + rest trails the last 2 bars (stop to breakeven).  KNIFE: VWAP, or half halfway.
$250 risk per trade, 0.75 pt cost, one trade at a time per book, 3 losses -> book done for the day, flat 16:55."""
import os, sys, inspect, numpy as np, pandas as pd
os.environ.update(MARKET_HOURS='0', REJ_VWAP='session', REJ_LEVELS='ma,ma200,vp,hl,dev,or,round,pc', DATA=os.environ.get('FLOW_DATA', 'results/orderflow/nq_flow_1m_all.csv.gz'),
                  REJ_ZONE='25', REJ_CONF='1')
import orderflow_rejection as R
S = R.S
OUT = 'results/orderflow/rejection/vwap_cross/'; os.makedirs(OUT, exist_ok=True)
DAYS = [d for d in sorted(pd.read_csv('results/orderflow/rejection/anatomy/signals_labelled.csv').session.unique()) if d >= '2026-10-05']
if os.environ.get('OOS_DAYS'): DAYS = os.environ['OOS_DAYS'].split(',')     # out-of-sample run
BIG = pd.read_csv('results/orderflow/nq_big_trades_10plus.csv.gz', usecols=['time', 'dir', 'size', 'px'])
BT, NETX, KN_BUY, KN_FAR = 20, 40, 50, 1.5
COST, RISK = .75, 250
src = inspect.getsource(R.simulate).split('    tests = []')[0] + '    return names, L, b, st\n'
ns = {}; exec(src.replace('def simulate', 'levels'.join(['def ', ''])), R.__dict__, ns); LEV = ns['levels']


def prep(ses):
    names, L, b, st = LEV(ses)
    tt = np.array([int(x.timestamp()) for x in b.ts])
    g = BIG[(BIG.time >= tt[0]) & (BIG.time < tt[-1] + 120) & (BIG['size'] >= BT)]
    k = np.searchsorted(tt, g.time.values, side='right') - 1
    bb = np.bincount(k[g.dir.values == 1], weights=g['size'].values[g.dir.values == 1], minlength=len(b))
    bs = np.bincount(k[g.dir.values == -1], weights=g['size'].values[g.dir.values == -1], minlength=len(b))
    A = np.r_[np.nan, b.vwap.values[:-1]]                         # Globex VWAP known at the previous close
    ny = ((b.hm >= 570) & (b.hm < 960)).values
    return dict(b=b, st=st, L=L, names=names, bb=bb, bs=bs, A=A, ny=ny, ses=ses, big=g)


def cross_setups(P):
    b, st, A, bb, bs = P['b'], P['st'], P['A'], P['bb'], P['bs']
    o, h, l, c, w, dtr, n = b.o.values, b.h.values, b.l.values, b.c.values, b.atr.values, st['dtr'], len(b)
    out = []
    for d in (1, -1):                                   # d=+1: cross UP through VWAP (buy if accepted, sell if it fails)
        k = 31
        while k < n - 2:
            if not (np.isfinite(A[k]) and np.isfinite(w[k])): k += 1; continue
            x = (c[k] - A[k]) * d; xp = (c[k - 1] - A[k - 1]) * d
            far = np.nanmin((c[k - 30:k] - A[k - 30:k]) * d) <= -1.0 * w[k]
            side = np.mean((c[k - 10:k] - A[k - 10:k]) * d < 0) >= .7
            if not (x > 0 and xp <= 0 and far and side): k += 1; continue
            ext = h[k] if d == 1 else l[k]; nb = bb[k] - bs[k]; done = None
            for u in range(k + 1, min(n - 2, k + 16)):
                ext = max(ext, h[u]) if d == 1 else min(ext, l[u]); nb += bb[u] - bs[u]
                if (c[u] - A[u]) * d < -.1 * w[u]:                                  # back on the old side = FAILED
                    if dtr[u] == -d or -nb * d >= NETX:
                        e = o[u + 1]; stop = ext + .1 * w[u] * d; risk = (stop - e) * d
                        if .3 * w[u] <= risk <= 2 * w[u]:
                            out.append(dict(setup='REJECT', i=u + 1, side=-d, e=e, stop=stop, risk=risk, atr=w[u], tgt=None, conf='delta' if dtr[u] == -d else 'big trades'))
                    done = u; break
                if u >= k + 3:
                    box = slice(u - 2, u + 1)
                    rng = h[box].max() - l[box].min()
                    if np.all((c[box] - A[box]) * d > 0) and rng <= .8 * w[u] and ((l[box].min() - A[u]) if d == 1 else (A[u] - h[box].max())) >= -.25 * w[u]:
                        bh, bl = (h[box].max(), l[box].min()) if d == 1 else (l[box].min(), h[box].max())
                        nbox = (bb[box].sum() - bs[box].sum())
                        for v in range(u + 1, min(n - 2, u + 11)):
                            if (c[v] - bl) * d < 0: break                             # lost the box = no trade
                            if (c[v] - bh) * d > 0:
                                nb2 = (nbox + bb[v] - bs[v]) * d
                                if dtr[v] == d or nb2 >= NETX:
                                    e = o[v + 1]; stop = bl - .1 * w[v] * d; risk = (e - stop) * d
                                    if .3 * w[v] <= risk <= 2 * w[v]:
                                        out.append(dict(setup='ACCEPT', i=v + 1, side=d, e=e, stop=stop, risk=risk, atr=w[v], tgt=None, conf='delta' if dtr[v] == d else 'big trades'))
                                done = v; break
                        if done is None: done = u
                        break
            k = (done or k) + 1
    return out


def knife_setups(P):
    b, st, A, bb, bs, L = P['b'], P['st'], P['A'], P['bb'], P['bs'], P['L']
    o, h, l, c, w, n = b.o.values, b.h.values, b.l.values, b.c.values, b.atr.values, len(b)
    out = []
    for t in range(3, n - 1):
        if not (np.isfinite(A[t]) and np.isfinite(w[t])): continue
        for d in (1, -1):                                 # d=+1: price far BELOW VWAP, buy support
            if (A[t] - c[t]) * d < KN_FAR * w[t]: continue
            s3 = slice(t - 2, t + 1)
            ext = l[s3].min() if d == 1 else h[s3].max()
            lv = L[:, t]; lv = lv[np.isfinite(lv)]
            if not len(lv) or np.min(np.abs(lv - ext)) > .3 * w[t]: continue
            buy3, sell3 = (bb[s3].sum(), bs[s3].sum()) if d == 1 else (bs[s3].sum(), bb[s3].sum())
            if buy3 < KN_BUY or buy3 <= sell3: continue
            cons = h[s3].max() - l[s3].min() <= .8 * w[t]
            r = h[t] - l[t]
            if d == 1: rev = r > 0 and (min(o[t], c[t]) - l[t]) >= .5 * r and (c[t] - l[t]) >= .6 * r
            else: rev = r > 0 and (h[t] - max(o[t], c[t])) >= .5 * r and (h[t] - c[t]) >= .6 * r
            if not (cons or rev): continue
            e = o[t + 1]; stop = ext - .1 * w[t] * d; risk = (e - stop) * d; tgt = A[t]
            if 0 < risk <= 1.0 * w[t] and (tgt - e) * d >= 2 * risk:
                out.append(dict(setup='KNIFE', i=t + 1, side=d, e=e, stop=stop, risk=risk, atr=w[t], tgt=tgt, conf='cons' if cons else 'reversal candle'))
    return out


def run_exit(P, s, how):
    b = P['b']; o, h, l, c, n, d = b.o.values, b.h.values, b.l.values, b.c.values, len(b), s['side']
    e, stop, risk = s['e'], s['stop'], s['risk']
    tgt = s['tgt'] if s['setup'] == 'KNIFE' else (e + d * 2 * risk if how == 'FIXED' else None)
    half = (e + tgt) / 2 if s['setup'] == 'KNIFE' else e + d * risk
    q, real = 1.0, 0.0
    for u in range(s['i'], n):
        if (l[u] <= stop) if d == 1 else (h[u] >= stop):
            px = stop if (o[u] - stop) * d > 0 else o[u]; return real + q * (px - e) * d, u, 'stop'
        if tgt is not None and ((h[u] >= tgt) if d == 1 else (l[u] <= tgt)):
            px = tgt if (tgt - o[u]) * d > 0 else o[u]; return real + q * (px - e) * d, u, 'target'
        if how == 'HALF' and q == 1 and ((h[u] >= half) if d == 1 else (l[u] <= half)):
            real, q, stop = .5 * (half - e) * d, .5, e
        if how == 'HALF' and q == .5 and s['setup'] != 'KNIFE':
            stop = max(stop, l[u - 1:u + 1].min()) if d == 1 else min(stop, h[u - 1:u + 1].max())
        if b.sm.values[u] >= 1375 or u == n - 1: return real + q * (c[u] - e) * d, u, 'session end'
    return real + q * (c[n - 1] - e) * d, n - 1, 'session end'


def trades(PP, setups, how):
    rows = []
    for ses, P in PP.items():
        b = P['b']
        for book in (True, False):
            busy, nloss = -1, 0
            for s in sorted([x for x in setups[ses] if P['ny'][x['i']] == book], key=lambda x: x['i']):
                if nloss >= 3: break
                if s['i'] <= busy: continue
                pts, u, why = run_exit(P, s, how); pts -= COST
                q = max(1, int(RISK // (s['risk'] * 2)))
                rows.append(dict(session=ses, entry=b.ts[s['i']], exit=b.ts[u], book='NY' if book else 'overnight', setup=s['setup'], conf=s['conf'],
                                 side=s['side'], e=s['e'], stop=round(s['stop'], 2), tgt=s['tgt'], risk=round(s['risk'], 1), atr=round(s['atr'], 1),
                                 mnq=q, pts=round(pts, 2), usd=round(pts * 2 * q, 2), R=round(pts / s['risk'], 3), why=why))
                busy = u; nloss += pts < 0
    return pd.DataFrame(rows)


PER = pd.to_datetime(['2026-09-01', '2026-10-16', '2026-11-01', '2026-12-01', '2027-01-01']); PL = ['Oct 5-15', 'Oct 16-30', 'Nov', 'Dec 1-4']


def summ(t, label):
    if not len(t): return dict(model=label, trades=0)
    g = t.groupby('session').usd.sum(); cc = g.sort_index().cumsum()
    r = dict(model=label, trades=len(t), win=f'{(t.usd > 0).mean():.0%}', avg_R=round(t.R.mean(), 3), usd=round(t.usd.sum()),
             nq_usd=round(t.usd.sum() * 10), max_dd=round((cc.cummax().clip(lower=0) - cc).max()))
    p = pd.cut(pd.to_datetime(t.session), PER, labels=PL, right=False)
    for k in PL: r[k] = round(t.usd[p == k].sum())
    return r


if __name__ == '__main__':
    PP = {}
    for ses in DAYS: PP[ses] = prep(ses)
    import pickle; pickle.dump({k: (v['bb'], v['bs']) for k, v in PP.items()}, open('/tmp/claude-0/-home-user/a6daeb83-9561-50fc-9e73-d08f3cf375ea/scratchpad/bigbars.pkl', 'wb'))
    sx = {ses: cross_setups(P) for ses, P in PP.items()}; sk = {ses: knife_setups(P) for ses, P in PP.items()}
    res = []
    for nm, setups, hows in (('ACCEPT', {k: [x for x in v if x['setup'] == 'ACCEPT'] for k, v in sx.items()}, ('FIXED', 'HALF')),
                             ('REJECT', {k: [x for x in v if x['setup'] == 'REJECT'] for k, v in sx.items()}, ('FIXED', 'HALF')),
                             ('ACCEPT+REJECT', sx, ('FIXED', 'HALF')), ('KNIFE', sk, ('FIXED', 'HALF'))):
        for how in hows:
            t = trades(PP, setups, how); t.to_csv(f'{OUT}{nm}_{how}_trades.csv', index=False)
            for bk in ('NY', 'overnight'): res.append(summ(t[t.book == bk] if len(t) else t, f'{nm} exit={how} | {bk}'))
    D = 'results/orderflow/rejection/anatomy/'
    for f, bk in (('runner_NEXT_trades.csv', 'NY'), ('overnight_NEXT_trades.csv', 'overnight')):
        t = pd.read_csv(D + f); res.append(summ(t[t.session >= '2026-10-05'], f'CURRENT model (zone fade / zone rejection) | {bk}'))
    r = pd.DataFrame(res); r.to_csv(OUT + 'summary.csv', index=False)
    pd.set_option('display.width', 300); print(r.to_string(index=False))
