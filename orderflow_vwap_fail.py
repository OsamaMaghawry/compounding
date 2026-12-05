"""The user's rejection: price comes from the OTHER side of VWAP / 200 EMA, pushes into or through it, fails back -> trade
against the push, delta confirms.  Plus the 'catch the knife' reversal toward VWAP.  Compared with the current model.

FAIL (short; long = mirror), 2-min bars, full Globex session, anchor known at the previous bar's close:
  context : the last 10 closes (20 min) were all below the anchor          (price was under VWAP / 200 EMA)
  probe   : a bar's high reaches the anchor (>= anchor - 0.1 ATR) or goes through it
  fail    : within 6 bars a bar closes back below the anchor - 0.1 ATR; cancelled if any close is above anchor + 0.75 ATR
            (that is acceptance above = breakout, not a rejection)
  delta   : at the fail bar the delta trend is DOWN (DELTA=trend) or the delta made no new high during the probe (div)
  entry   : open of the next bar; stop = probe high + 0.1 ATR (risk 0.3-2 ATR, else skip)
  anchors : NY session -> session VWAP (from 9:30) and EMA 200 (2-min); overnight -> Globex VWAP and EMA 200
KNIFE (long; short = mirror): close >= 1.5 ATR below VWAP, low within 0.5 ATR of the last-60-min low, delta trend turns UP
            this bar -> buy next open, stop = 60-min low - 0.1 ATR, target = VWAP.
Exits for FAIL: 2R / back to the low of the 20-min context (min 1R, max 4R) / half at 1R + rest trails the 2-min swing.
$250 risk per trade (MNQ = floor(250 / (risk x $2)), min 1), 0.75 pt cost, one trade at a time, 3 losses -> day over,
flat 16:55; NY and overnight are separate books (each its own 3-loss count)."""
import os, sys, numpy as np, pandas as pd
os.environ.update(MARKET_HOURS='0', REJ_VWAP='session', REJ_LEVELS='vwap,ma,ma200', DATA='results/orderflow/nq_flow_1m_all.csv.gz')
import orderflow_rejection as R
S = R.S
OUT = 'results/orderflow/rejection/vwap_fail/' + ('globex_' if os.environ.get('FAIL_VWAP') == 'globex' else ''); os.makedirs(OUT, exist_ok=True)
DAYS = sorted(pd.read_csv('results/orderflow/rejection/anatomy/signals_labelled.csv').session.unique())
COST, RISK = 0.75, 250


def prep(ses):
    b = S.bars(ses); st = S.state(b)
    ny = ((b.hm >= 570) & (b.hm < 960)).values
    pv = b.pv.where(ny, 0).cumsum(); vv = b.vol.where(ny, 0).cumsum()
    svw = (pv / vv.replace(0, np.nan)).values
    gvw = b.vwap.values
    tt = np.array([int(x.timestamp()) for x in b.ts])
    ema = R._m200.reindex(tt - 120).ema200.values
    vw = gvw if os.environ.get('FAIL_VWAP') == 'globex' else np.where(ny, svw, gvw)
    prev = lambda a: np.r_[np.nan, a[:-1]]                       # value known at the previous bar's close
    return b, st, ny, prev(vw), prev(ema)


def fail_signals(b, st, ny, anchors, delta='trend'):
    o, h, l, c, atr = b.o.values, b.h.values, b.l.values, b.c.values, b.atr.values
    ch, cl, dtr, n = b.ch.values, b.cl.values, st['dtr'], len(b)
    out = []
    for name, A in anchors.items():
        for d in (-1, 1):                                         # -1: came from below, push up fails -> SHORT
            t = 11
            while t < n - 1:
                a, w = A[t], atr[t]
                if not (np.isfinite(a) and np.isfinite(w)): t += 1; continue
                ctx = c[t - 10:t]; actx = A[t - 10:t]
                below = np.all((ctx - actx) * -d > 0) if d == -1 else np.all((ctx - actx) * -d > 0)
                # d=-1: ctx < anchor ; d=1: ctx > anchor
                came = np.all(ctx < actx) if d == -1 else np.all(ctx > actx)
                probe = (h[t] >= a - .1 * w) if d == -1 else (l[t] <= a + .1 * w)
                if not (came and probe): t += 1; continue
                ext = h[t] if d == -1 else l[t]; dext = ch[t] if d == -1 else cl[t]; d0 = np.nanmax(ch[t - 10:t]) if d == -1 else np.nanmin(cl[t - 10:t])
                hit = None
                for u in range(t, min(n - 1, t + 6)):
                    au = A[u]
                    if (c[u] - au) * -d > .75 * w: break                       # accepted on the other side = breakout
                    ext = max(ext, h[u]) if d == -1 else min(ext, l[u]); dext = max(dext, ch[u]) if d == -1 else min(dext, cl[u])
                    if (au - c[u]) * -d >= .1 * w if d == -1 else (c[u] - au) >= .1 * w:
                        ok = dtr[u] == d if delta == 'trend' else (dtr[u] == d or ((dext < d0) if d == -1 else (dext > d0)))
                        if ok: hit = u
                        break
                if hit is None: t += 1; continue
                e = o[hit + 1]; stop = ext + d * -.1 * w if False else ext - d * .1 * w * -1
                stop = ext + .1 * w if d == -1 else ext - .1 * w
                risk = (stop - e) * -d if d == -1 else (e - stop)
                lo20 = (l[t - 10:t].min() if d == -1 else h[t - 10:t].max())
                if .3 * w <= risk <= 2 * w:
                    out.append(dict(i=hit + 1, side=d, e=e, stop=stop, risk=risk, atr=w, anchor=name, a=A[hit], swing=lo20,
                                    test=t, ny=bool(ny[hit + 1]), setup='FAIL'))
                t = hit + 1
    return out


def knife_signals(b, st, ny, vw):
    o, h, l, c, atr, dtr, n = b.o.values, b.h.values, b.l.values, b.c.values, b.atr.values, st['dtr'], len(b)
    out = []
    for t in range(31, n - 1):
        a, w = vw[t], atr[t]
        if not (np.isfinite(a) and np.isfinite(w)): continue
        for d in (1, -1):
            far = (a - c[t]) * d >= 1.5 * w
            ext = l[t - 30:t + 1].min() if d == 1 else h[t - 30:t + 1].max()
            near = (l[t] - ext <= .5 * w) if d == 1 else (ext - h[t] <= .5 * w)
            turn = dtr[t] == d and dtr[t - 1] != d
            if far and near and turn:
                e = o[t + 1]; stop = ext - .1 * w if d == 1 else ext + .1 * w; risk = (e - stop) * d
                if .3 * w <= risk <= 2.5 * w:
                    out.append(dict(i=t + 1, side=d, e=e, stop=stop, risk=risk, atr=w, anchor='vwap', a=a, swing=np.nan, test=t,
                                    ny=bool(ny[t + 1]), setup='KNIFE'))
    return out


def run_exit(b, st, s, how):
    o, h, l, c, n, d = b.o.values, b.h.values, b.l.values, b.c.values, len(b), s['side']
    e, stop, risk = s['e'], s['stop'], s['risk']
    if s['setup'] == 'KNIFE': tgt = s['a']
    elif how == '2R': tgt = e + d * 2 * risk
    elif how == 'SWING': tgt = e + d * min(max((s['swing'] - e) * d, risk), 4 * risk)
    else: tgt = None
    q, real, best = 1.0, 0.0, e
    flat = n - 1
    for u in range(s['i'], n):
        if (l[u] <= stop) if d == 1 else (h[u] >= stop):
            px = stop if (o[u] - stop) * d > 0 else o[u]; return real + q * (px - e) * d, u, 'stop'
        if tgt is not None and ((h[u] >= tgt) if d == 1 else (l[u] <= tgt)):
            px = tgt if (tgt - o[u]) * d > 0 else o[u]; return real + q * (px - e) * d, u, 'target'
        if how == 'HALF_TRAIL' and s['setup'] == 'FAIL':
            if q == 1 and ((h[u] - e) * d >= risk if d == 1 else (e - l[u]) >= risk):
                real, q, stop = .5 * risk, .5, e                       # half at 1R, stop to breakeven
            if q == .5 and u >= 2:                                    # trail behind the last 2 bars' extreme
                stop = max(stop, l[u - 1:u + 1].min()) if d == 1 else min(stop, h[u - 1:u + 1].max())
        if u == flat: return real + q * (c[u] - e) * d, u, 'session end'
    return real + q * (c[n - 1] - e) * d, n - 1, 'session end'


def trades(setups, how):
    rows = []
    for ses, (b, st, ny, sigs) in setups.items():
        for book in (True, False):
            busy, nloss = -1, 0
            for s in sorted([x for x in sigs if x['ny'] == book], key=lambda x: x['i']):
                if nloss >= 3: break
                if s['i'] <= busy: continue
                pts, u, why = run_exit(b, st, s, how); pts -= COST
                q = max(1, int(RISK // (s['risk'] * 2)))
                rows.append(dict(session=ses, entry=b.ts[s['i']], exit=b.ts[u], book='NY' if book else 'overnight', setup=s['setup'],
                                 anchor=s['anchor'], side=s['side'], e=s['e'], stop=round(s['stop'], 2), risk=round(s['risk'], 1),
                                 atr=round(s['atr'], 1), mnq=q, pts=round(pts, 2), usd=round(pts * 2 * q, 2), R=round(pts / s['risk'], 3), why=why))
                busy = u; nloss += pts < 0
    return pd.DataFrame(rows)


PER = pd.to_datetime(['2026-09-01', '2026-10-10', '2026-10-16', '2026-11-01', '2026-12-01', '2027-01-01'])
PL = ['Sep 28-Oct 9', 'Oct 12-15', 'Oct 16-30', 'Nov', 'Dec 1-4']


def summ(t, label):
    g = t.groupby('session').usd.sum(); c = g.sort_index().cumsum()
    r = dict(model=label, trades=len(t), win=f'{(t.usd > 0).mean():.0%}' if len(t) else '-', avg_R=round(t.R.mean(), 3) if len(t) else 0,
             usd=round(t.usd.sum()), max_dd=round((c.cummax().clip(lower=0) - c).max()) if len(t) else 0)
    p = pd.cut(pd.to_datetime(t.session), PER, labels=PL, right=False)
    for k in PL: r[k] = round(t.usd[p == k].sum())
    return r


if __name__ == '__main__':
    data = {}
    for ses in DAYS:
        b, st, ny, vw, ema = prep(ses)
        data[ses] = (b, st, ny, vw, ema)
    res = []
    for delta in ('trend', 'div'):
        for anc in ('vwap', 'vwap+ema200'):
            setups = {}
            for ses, (b, st, ny, vw, ema) in data.items():
                A = {'vwap': vw} if anc == 'vwap' else {'vwap': vw, 'ema200': ema}
                setups[ses] = (b, st, ny, fail_signals(b, st, ny, A, delta))
            for how in ('2R', 'SWING', 'HALF_TRAIL'):
                t = trades(setups, how); t.to_csv(f'{OUT}fail_{anc}_{delta}_{how}_trades.csv', index=False)
                for bk in ('NY', 'overnight'):
                    res.append(summ(t[t.book == bk], f'FAIL {anc} delta={delta} exit={how} | {bk}'))
    setups = {ses: (b, st, ny, knife_signals(b, st, ny, vw)) for ses, (b, st, ny, vw, ema) in data.items()}
    t = trades(setups, 'VWAP'); t.to_csv(f'{OUT}knife_trades.csv', index=False)
    for bk in ('NY', 'overnight'): res.append(summ(t[t.book == bk], f'KNIFE to VWAP | {bk}'))
    D = 'results/orderflow/rejection/anatomy/'
    for f, bk in (('runner_NEXT_trades.csv', 'NY'), ('overnight_NEXT_trades.csv', 'overnight')):
        res.append(summ(pd.read_csv(D + f), f'CURRENT model (zone rejection, next level) | {bk}'))
    r = pd.DataFrame(res); r.to_csv(OUT + 'compare_summary.csv', index=False)
    pd.set_option('display.width', 300); print(r.to_string(index=False))
