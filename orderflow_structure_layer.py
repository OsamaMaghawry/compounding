"""Market-structure layer under the order-flow triggers - tested on every session we have (Aug + Sep unseen, Oct-Dec).
DAY STRUCTURE at each 2-min bar (known at that bar):
  trend DOWN : VWAP fell >= 0.25 ATR over the last 30 min AND >= 70% of the last 30 closes were below VWAP (UP = mirror)
  otherwise  : RANGE (balance)
LOCATION RULES for the failed-push (rejection) trades:
  trend day  : only WITH the trend (sell rallies in a down day, buy dips in an up day)
  range day  : only at the edges - the failed push must have reached the +-1 SD band or beyond (no trades in the middle by VWAP)
CAPITULATION (new setup, mirror for tops): a flush to the -2 SD band (or below) on heavy big selling (big sells >= 2x big buys
  and >= 2x the usual 3-bar big volume), then price stops making new lows and a bar closes above the previous bar's high with
  positive delta -> buy next open, stop under the flush low - 0.1 ATR (0.3-1.5 ATR), target VWAP (>= 1R).  Allowed in the first
  30 minutes (the open flush is exactly where it happens).
STRUCTURE EXITS: a trade WITH the trend has no fixed target and is held until the order flow weakens; every other trade keeps its
  target (the nearest line / VWAP) and the usual weakness exits.  Stops and sizes unchanged."""
import os
os.environ['FLOW_DATA'] = 'results/orderflow/nq_flow_1m_ext2.csv.gz'
AUG = ['2026-08-11', '2026-08-12', '2026-08-13', '2026-08-14', '2026-08-17', '2026-08-18', '2026-08-19', '2026-08-20', '2026-08-21',
       '2026-08-24', '2026-08-25', '2026-08-26', '2026-08-27', '2026-08-28', '2026-08-31']
SEP = ['2026-09-08', '2026-09-09', '2026-09-10', '2026-09-11', '2026-09-18', '2026-09-21', '2026-09-22', '2026-09-23', '2026-09-24',
       '2026-09-25', '2026-09-28', '2026-09-29', '2026-09-30', '2026-10-01']
import pandas as _pd
REST = [d for d in sorted(_pd.read_csv('results/orderflow/rejection/anatomy/signals_labelled.csv').session.unique()) if d >= '2026-10-05']
os.environ['OOS_DAYS'] = ','.join(AUG + SEP + REST)
exec(open('orderflow_exits2.py').read().split("\nif __name__ == '__main__'")[0])


def structure(P):
    b = P['b']; c, w, A, n = b.c.values, b.atr.values, P['A'], len(b)
    tr = np.zeros(n, int)
    for u in range(30, n):
        if not (np.isfinite(A[u]) and np.isfinite(A[u - 15]) and np.isfinite(w[u])): continue
        slope = (A[u] - A[u - 15]) / w[u]; below = np.mean(c[u - 29:u + 1] < A[u - 29:u + 1])
        tr[u] = -1 if (slope <= -.25 and below >= .7) else 1 if (slope >= .25 and below <= .3) else 0
    P['trend'] = tr


def capitulation_setups(P):
    b = P['b']; o, h, l, c, w, n = b.o.values, b.h.values, b.l.values, b.c.values, b.atr.values, len(b)
    A, SD, bb, bs = P['A'], P['SD'], P['bb'], P['bs']; dl = (b.cc - b.co).values
    big3 = pd.Series(bb + bs).rolling(3).sum(); usual = big3.shift(3).rolling(60, min_periods=20).mean().values
    out, used = [], set()
    for u in range(25, n - 1):
        if not (np.isfinite(A[u]) and np.isfinite(SD[u]) and np.isfinite(w[u]) and np.isfinite(usual[u])): continue
        for d in (1, -1):                                   # d=+1: sellers capitulate at the bottom -> buy
            seg = slice(u - 4, u)                           # the flush happened in the 4 bars before this one
            k = u - 4 + int(np.argmin(l[seg]) if d == 1 else np.argmax(h[seg])); ext = l[k] if d == 1 else h[k]
            if (k, d) in used: continue
            band = A[k] - 2 * SD[k] if d == 1 else A[k] + 2 * SD[k]
            if (ext - band) * d > .1 * w[u]: continue                          # did not reach the 2 SD band
            ks = slice(max(0, k - 1), k + 2)
            heavy, other = (bs[ks].sum(), bb[ks].sum()) if d == 1 else (bb[ks].sum(), bs[ks].sum())
            if not (heavy >= 2 * other and heavy >= 2 * usual[k]): continue    # heavy one-sided aggression into the extreme
            after = slice(k + 1, u + 1)
            if ((l[after].min() <= ext) if d == 1 else (h[after].max() >= ext)): continue   # made a new extreme -> not absorbed yet
            if not ((c[u] - (h[u - 1] if d == 1 else l[u - 1])) * d > 0 and dl[u] * d > 0): continue
            e = o[u + 1]; stop = ext - d * .1 * w[u]; risk = (e - stop) * d; tgt = A[u]
            if not (.3 * w[u] <= risk <= 1.5 * w[u]) or (tgt - e) * d < risk: continue
            out.append(dict(setup='CAPITULATION', i=u + 1, side=d, e=e, stop=stop, risk=risk, atr=w[u], tgt=tgt, conf='absorbed flush at 2 SD'))
            used.add((k, d))
    return out


CFG = dict(loc=False, cap=False, sexit=False, calm_night=True)
_pf0, _kn0 = pushfail_setups, knife_setups
def pushfail_setups(P, big):
    return _pf0(P, big) + (capitulation_setups(P) if CFG['cap'] else [])


def ok(ses, s):
    P = PP[ses]; k = s['i'] - 1; d = s['side']
    if CFG['calm_night'] and VIX[ses] < 18 and not P['ny'][s['i']]: return False
    if not CFG['loc'] or s['setup'] not in ('PUSHFAIL',): return True
    tr = P['trend'][k]
    if tr != 0: return d == tr
    H = s['stop'] + d * .1 * s['atr']                          # the failed push's extreme
    return (H - P['A'][k]) * -d >= P['SD'][k]                  # reached the +-1 SD band on its side


def with_runner(P, s, mode, pts, u, why):
    globals()['_OPP_INSIDE'] = False
    if CFG['sexit'] and P['trend'][s['i'] - 1] == s['side'] and s['setup'] != 'CAPITULATION':
        globals()['_OPP_INSIDE'] = True; return mgr(P, s, frac=0, rule='WEAK')
    return _old_runner(P, s, mode, pts, u, why)


def run_s(open_rule=True):
    # the first-30-min rule, but capitulation is allowed at the open
    def f(ses, s):
        if open_rule and s['setup'] != 'CAPITULATION' and 570 <= PP[ses]['b'].hm.values[s['i']] < 600: return False
        return ok(ses, s)
    return run3(PP, OPEN=False, FILTER=f)


if __name__ == '__main__':
    PP = {ses: prep(ses) for ses in DAYS}
    for P in PP.values(): add_bands(P); structure(P)
    res = []
    for name, cfg in (('recommended now (no open, calm: no overnight)', dict()),
                      ('+ structure: location rules', dict(loc=True)),
                      ('+ structure: location + structure exits', dict(loc=True, sexit=True)),
                      ('+ structure: location + exits + CAPITULATION', dict(loc=True, sexit=True, cap=True)),
                      ('structure full, NO VIX rule', dict(loc=True, sexit=True, cap=True, calm_night=False)),
                      ('CAPITULATION only added (no other change)', dict(cap=True))):
        CFG = dict(loc=False, cap=False, sexit=False, calm_night=True); CFG.update(cfg)
        t = run_s(); t['vix'] = t.session.map(VIX); t.to_csv(f'{OUT}struct_{len(res):02d}_trades.csv', index=False)
        x_ = t.assign(ent=pd.to_datetime(t.entry, utc=True)).sort_values('ent'); e = x_.usd.cumsum()
        g = lambda a, b_: round(x_.usd[(x_.session >= a) & (x_.session <= b_)].sum())
        r = dict(model=name, trades=len(x_), win=f'{(x_.usd > 0).mean():.0%}', usd=round(x_.usd.sum()), nq_usd=round(x_.usd.sum() * 10),
                 max_dd=round((e.cummax().clip(lower=0) - e).max()), aug_unseen=g('2026-08-01', '2026-08-31'), sep_unseen=g('2026-09-01', '2026-10-01'),
                 oct=g('2026-10-02', '2026-10-31'), nov=g('2026-11-01', '2026-11-30'), dec=g('2026-12-01', '2026-12-31'),
                 calm=round(x_.usd[x_.vix < 18].sum()), active=round(x_.usd[x_.vix >= 18].sum()))
        if (t.setup == 'CAPITULATION').any(): r['capit_n'] = int((t.setup == 'CAPITULATION').sum()); r['capit_usd'] = round(t.usd[t.setup == 'CAPITULATION'].sum())
        res.append(r); print(r, flush=True)
    r = pd.DataFrame(res); r.to_csv(OUT + 'structure_summary.csv', index=False)
    pd.set_option('display.width', 300); print(r.to_string(index=False)); print('sessions', len(DAYS))
