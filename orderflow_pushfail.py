"""PUSH-FAIL: a push that fails at a line, then the weakness signal (the user's 'rejection', any direction).
Short (long = mirror), 2-min bars, Globex VWAP from 18:00 with +-1 / +-2 SD bands:
  push    : the high of the last 8 bars is >= 1 ATR above the low before it (a real push up), made <= 5 bars ago
  failed  : that high (a) touched a line: VWAP or a band (within 0.25 ATR), or (b) is a lower high (price swing labels)
  trigger : 2 of the last 3 delta candles red + big sellers (net >= 100 contracts of >= 20-lot orders in 3 bars)
            + the bar closes under the previous bar's low
  entry   : next bar open; stop above the push high + 0.1 ATR (0.3-2 ATR)
  target  : the next line in the trade direction (VWAP / band) at least 1R away, else 2R (max 4R)
  exit    : active (BAND mode): after +1R, delta turns, weakness, or weakness at a band
One trade at a time per book (NY / overnight), 3 losses -> book done for the day.  Also run together with the knife set."""
import os
exec(open('orderflow_knife_manage.py').read().rsplit("if __name__", 1)[0])


STRETCH = True


def pushfail_setups(P, big=100):
    b, st, A, SD, bb, bs = P['b'], P['st'], P['A'], P['SD'], P['bb'], P['bs']
    o, h, l, c, co, cc, w, n = b.o.values, b.h.values, b.l.values, b.c.values, b.co.values, b.cc.values, b.atr.values, len(b)
    out = []
    for u in range(16, n - 1):
        if not (np.isfinite(A[u]) and np.isfinite(SD[u]) and np.isfinite(w[u])): continue
        lines = np.array([A[u] + k * SD[u] for k in (-2, -1, 0, 1, 2)])
        for d in (-1, 1):                                   # d = trade direction; the push went the other way (-d)
            seg = slice(u - 7, u + 1)
            if d == -1: k = u - 7 + int(np.argmax(h[seg])); H = h[k]; L0 = l[max(0, k - 8):k + 1].min(); push = H - L0
            else: k = u - 7 + int(np.argmin(l[seg])); H = l[k]; L0 = h[max(0, k - 8):k + 1].max(); push = L0 - H
            if push < w[u] or u - k > 5: continue
            atline = np.any(np.abs(lines - H) <= .25 * w[u])
            lower = bool(np.any(st['pnewLH'][k:u + 1])) if d == -1 else bool(np.any(st['pnewHL'][k:u + 1]))
            beyond = STRETCH and (H - (A[u] - d * SD[u])) * -d > 0                  # the push went past the +-1 SD band (stretched)
            if not (atline or lower or beyond): continue
            red2 = int(((cc[u - 2:u + 1] - co[u - 2:u + 1]) * d > 0).sum()) >= 2
            bub = (bb[u - 2:u + 1].sum() - bs[u - 2:u + 1].sum()) * d >= big
            brk = (c[u] - (h[u - 1] if d == 1 else l[u - 1])) * d > 0
            if not (red2 and bub and brk): continue
            e = o[u + 1]; stop = H - d * .1 * w[u]; risk = (stop - e) * -d
            if not (.3 * w[u] <= risk <= 2 * w[u]): continue
            ahead = sorted([(x - e) * d for x in lines if (x - e) * d >= risk])
            tg = min(ahead[0], 4 * risk) if ahead else 2 * risk
            out.append(dict(setup='PUSHFAIL', i=u + 1, side=d, e=e, stop=stop, risk=risk, atr=w[u], tgt=e + d * tg,
                            conf=('beyond 1 SD' if beyond and not (atline or lower) else 'at ' + ('VWAP/band' if atline else '') + (' + ' if atline and lower else '') + ('lower high' if lower and d == -1 else 'higher low' if lower else '')).strip()))
    return out


RUN = 'NONE'          # NONE | HALF (half always runs past the target) | FLOW (runs only when the target bar breaks with big flow)
RUN_BE = True


def flow_break(P, u, d):
    """the bar that hit the target closed strong: near its extreme, delta candle with us, big trades with us (>=100 in the bar)"""
    b = P['b']; h, l, c = b.h.values[u], b.l.values[u], b.c.values[u]; rng = max(h - l, 1e-9)
    nearx = ((c - l) / rng >= .75) if d == 1 else ((h - c) / rng >= .75)
    dc = (b.cc.values[u] - b.co.values[u]) * d > 0
    bg = (P['bb'][u] - P['bs'][u]) * d >= 100
    return nearx and dc and bg


def with_runner(P, s, mode, pts, u, why):
    if RUN == 'NONE' or why != 'target' or s['setup'] != 'PUSHFAIL': return pts, u, why
    if RUN == 'FLOW' and not flow_break(P, u, s['side']): return pts, u, why
    if u + 1 >= len(P['b']): return pts, u, why
    s2 = dict(s, i=u + 1, stop=s['e'] if RUN_BE else s['stop'])
    p2, u2, w2 = manage(P, s2, mode, None)
    return .5 * pts + .5 * p2, u2, 'target + runner ' + w2


def run2(PP, mode, use_knife, use_push, big=100, rev_opp=True):
    rows = []
    for ses, P in PP.items():
        b = P['b']; base = (knife_setups(P) if use_knife else []) + (pushfail_setups(P, big) if use_push else [])
        for book in (True, False):
            busy, nloss = -1, 0
            queue = sorted([x for x in base if P['ny'][x['i']] == book], key=lambda x: x['i']); pend = []
            while queue or pend:
                s = min(queue + pend, key=lambda x: x['i']); (queue if s in queue else pend).remove(s)
                if nloss >= 3: break
                if s['i'] <= busy: continue
                pts, u, why = manage(P, s, mode, s['tgt']); pts, u, why = with_runner(P, s, mode, pts, u, why)
                if rev_opp:                                                       # an opposite signal while in the trade -> close and reverse
                    opp = [x for x in queue if x['side'] == -s['side'] and s['i'] < x['i'] <= u]
                    if opp:
                        x0 = min(opp, key=lambda x: x['i']); u = x0['i'] - 1; why = 'opposite signal'
                        pts = (b.o.values[x0['i']] - s['e']) * s['side']
                pts -= COST
                q = max(1, int(RISK // (s['risk'] * 2)))
                rows.append(dict(session=ses, entry=b.ts[s['i']], exit=b.ts[u], book='NY' if book else 'overnight', setup=s['setup'], conf=s['conf'],
                                 side=s['side'], e=s['e'], stop=round(s['stop'], 2), tgt=s['tgt'], risk=round(s['risk'], 1), mnq=q,
                                 pts=round(pts, 2), usd=round(pts * 2 * q, 2), R=round(pts / s['risk'], 3), why=why))
                busy = u - 1 if why == 'opposite signal' else u; nloss += pts < 0
                if use_knife and s['setup'] == 'KNIFE':
                    if why == 'weakening': f = weak_reverse(P, u, s['side'], s['i']) or flip_setup(P, u, s['i'], s['side'])
                    elif why == 'stop': f = reverse_setup(P, u, s['side'])
                    else: f = flip_setup(P, u, s['i'], s['side'])
                    if f and P['ny'][f['i']] == book: pend.append(f)
    return pd.DataFrame(rows)


if __name__ == '__main__':
    PP = {ses: prep(ses) for ses in DAYS}
    for P in PP.values(): add_bands(P)
    res = []
    for name, uk, run, be in (('PUSH-FAIL + reverse', False, 'NONE', True), ('PUSH-FAIL + reverse + half runner', False, 'HALF', True),
                              ('PUSH-FAIL + reverse + half runner, orig stop', False, 'HALF', False), ('PUSH-FAIL + reverse + runner on flow break', False, 'FLOW', True),
                              ('KNIFE set + PUSH-FAIL + reverse', True, 'NONE', True), ('KNIFE set + PUSH-FAIL + reverse + half runner', True, 'HALF', True),
                              ('KNIFE set + PUSH-FAIL + reverse + runner on flow break', True, 'FLOW', True)):
        STRETCH = False; RUN = run; RUN_BE = be
        t = run2(PP, 'BAND', uk, True, 100, True); t.to_csv(f'{OUT}{name.replace(" ", "_").replace(",", "")}_trades.csv', index=False)
        for bk in ('NY', 'overnight'):
            x = t[t.book == bk]; r = summ(x, f'{name} | {bk}')
            if len(x): r['pushfail trades'] = int((x.setup == 'PUSHFAIL').sum()); r['pushfail $'] = round(x.usd[x.setup == 'PUSHFAIL'].sum())
            res.append(r)
    r = pd.DataFrame(res); r.to_csv(OUT + 'pushfail_runner_summary.csv', index=False)
    pd.set_option('display.width', 300); print(r.to_string(index=False))
