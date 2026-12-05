"""Falling knife (big buyers >= 300 contracts at support, target VWAP) with ACTIVE management + the FLIP trade.
Management (once the trade is >= 1R in profit), exit at the bar's close when the evidence turns:
  NONE   : rigid, wait for VWAP or the stop (what we had)
  BE     : stop to breakeven at +1R
  DELTA  : delta trend turns against the trade
  DELTA0 : delta trend no longer WITH the trade (neutral or against)
  LH     : price prints a lower high (long) / higher low (short) on the 2-min swings
  TWO    : 2 of 3: lower high, delta trend against, big trades against (net >= 40 contracts in the last 3 bars)
  (only BE moves the stop; the others keep the original stop and exit on the evidence)
FLIP: after the knife trade is closed (target at VWAP, weakening exit or stop), within 40 bars: the move fails the
  other way: a lower high (for a short) + delta trend down or red bubbles (net big sells >= 40 in 3 bars); not if price
  has been accepted beyond VWAP (3 closes > 0.5 ATR past it)
  -> SELL next open, stop above that lower high + 0.1 ATR (0.3-2 ATR), target 2R, same management."""
import sys; sys.argv = ['x']
exec(open('orderflow_vwap_cross.py').read().split("if __name__")[0])
KN_BUY = 300


def manage(P, s, mode, tgt):
    b, st = P['b'], P['st']; o, h, l, c, n, d = b.o.values, b.h.values, b.l.values, b.c.values, len(b), s['side']
    e, stop, risk = s['e'], s['stop'], s['risk']; bb, bs = P['bb'], P['bs']; on = False
    for u in range(s['i'], n):
        if (l[u] <= stop) if d == 1 else (h[u] >= stop):
            px = stop if (o[u] - stop) * d > 0 else o[u]; return (px - e) * d, u, 'stop' if px != e else 'breakeven'
        if tgt is not None and ((h[u] >= tgt) if d == 1 else (l[u] <= tgt)):
            px = tgt if (tgt - o[u]) * d > 0 else o[u]; return (px - e) * d, u, 'target'
        if mode != 'NONE' and ((h[u] - e) * d >= risk if d == 1 else (e - l[u]) >= risk):
            on = True
            if mode == 'BE': stop = e if (stop - e) * d < 0 else stop
        if on and mode not in ('NONE', 'BE'):
            lh = st['pnewLH'][u] if d == 1 else st['pnewHL'][u]
            dl = st['dtr'][u] == -d
            bg = (bs[u - 2:u + 1].sum() - bb[u - 2:u + 1].sum()) * d >= NETX
            hit = {'DELTA': dl, 'DELTA0': st['dtr'][u] != d, 'LH': lh, 'TWO': int(lh) + int(dl) + int(bg) >= 2}[mode]
            if hit and (c[u] - e) * d > 0: return (c[u] - e) * d, u, 'weakening'
        if b.sm.values[u] >= 1375 or u == n - 1: return (c[u] - e) * d, u, 'session end'
    return (c[n - 1] - e) * d, n - 1, 'session end'


def reverse_setup(P, k, d0):
    """the knife was STOPPED (support broke) with sellers in control -> go the other way right away"""
    b, st = P['b'], P['st']; o, w, n = b.o.values, b.atr.values, len(b); d = -d0
    if k + 1 >= n: return None
    sell = (P['bs'][k - 2:k + 1].sum() - P['bb'][k - 2:k + 1].sum()) * -d
    if not (st['dtr'][k] == d or sell >= NETX): return None
    hh = (b.h.values[k - 3:k + 1].max() if d == -1 else b.l.values[k - 3:k + 1].min())
    e = o[k + 1]; stop = hh + .1 * w[k] * -d; risk = (stop - e) * -d
    if not (.3 * w[k] <= risk <= 2 * w[k]): return None
    return dict(setup='REVERSE', i=k + 1, side=d, e=e, stop=stop, risk=risk, atr=w[k], tgt=e + d * 2 * risk, conf='delta' if st['dtr'][k] == d else 'big trades')


def flip_setup(P, k, ent, d0):
    """after a knife trade in direction d0 closed at bar k: VWAP rejection the other way"""
    b, st, A = P['b'], P['st'], P['A']; o, h, l, c, w, n = b.o.values, b.h.values, b.l.values, b.c.values, b.atr.values, len(b)
    bb, bs = P['bb'], P['bs']; d = -d0; acc = 0
    for u in range(ent, min(n - 2, k + 40)):
        if not np.isfinite(A[u]): continue
        if u <= k: continue
        acc = acc + 1 if (c[u] - A[u]) * d < -.5 * w[u] else 0
        if acc >= 3: return None                                               # 3 closes well beyond VWAP = accepted, no rejection
        lh = st['pnewLH'][u] if d == -1 else st['pnewHL'][u]
        conf = st['dtr'][u] == d or (bs[u - 2:u + 1].sum() - bb[u - 2:u + 1].sum()) * -d >= NETX
        if lh and conf:
            sw = st['pH'][u] if d == -1 else st['pL'][u]                      # the lower high (short) / higher low (long)
            e = o[u + 1]; stop = sw + .1 * w[u] * -d; risk = (stop - e) * -d
            if .3 * w[u] <= risk <= 2 * w[u]:
                return dict(setup='FLIP', i=u + 1, side=d, e=e, stop=stop, risk=risk, atr=w[u], tgt=e + d * 2 * risk, conf='delta' if st['dtr'][u] == d else 'big trades')
    return None


def run(PP, mode, flip):
    rows = []
    for ses, P in PP.items():
        b = P['b']; sk = knife_setups(P)
        for book in (True, False):
            busy, nloss, queue = -1, 0, sorted([x for x in sk if P['ny'][x['i']] == book], key=lambda x: x['i'])
            pend = []
            while queue or pend:
                s = min(queue + pend, key=lambda x: x['i'])
                (queue if s in queue else pend).remove(s)
                if nloss >= 3: break
                if s['i'] <= busy: continue
                pts, u, why = manage(P, s, mode, s['tgt']); pts -= COST
                q = max(1, int(RISK // (s['risk'] * 2)))
                rows.append(dict(session=ses, entry=b.ts[s['i']], exit=b.ts[u], book='NY' if book else 'overnight', setup=s['setup'], conf=s['conf'],
                                 side=s['side'], e=s['e'], stop=round(s['stop'], 2), tgt=s['tgt'], risk=round(s['risk'], 1), mnq=q,
                                 pts=round(pts, 2), usd=round(pts * 2 * q, 2), R=round(pts / s['risk'], 3), why=why))
                busy = u; nloss += pts < 0
                if flip and s['setup'] == 'KNIFE':
                    f = reverse_setup(P, u, s['side']) if why == 'stop' and flip == 'REV' else flip_setup(P, u, s['i'], s['side'])
                    if f and P['ny'][f['i']] == book: pend.append(f)
    return pd.DataFrame(rows)


if __name__ == '__main__':
    PP = {ses: prep(ses) for ses in DAYS}
    res = []
    for mode in ('NONE', 'DELTA', 'DELTA0', 'LH', 'TWO'):
        for flip in (False, True, 'REV'):
            t = run(PP, mode, flip); t.to_csv(f'{OUT}KNIFE_manage_{mode}_{"flip+reverse" if flip == "REV" else "flip" if flip else "noflip"}_trades.csv', index=False)
            for bk in ('NY', 'overnight'):
                x = t[t.book == bk]
                r = summ(x, f'KNIFE manage={mode} {"+ FLIP + REVERSE" if flip == "REV" else "+ FLIP" if flip else ""} | {bk}')
                if flip and len(x): r['flip trades'] = int((x.setup != 'KNIFE').sum()); r['flip $'] = round(x.usd[x.setup != 'KNIFE'].sum())
                res.append(r)
    r = pd.DataFrame(res); r.to_csv(OUT + 'knife_manage_summary.csv', index=False)
    pd.set_option('display.width', 300); print(r.to_string(index=False))
