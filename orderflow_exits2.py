"""Exit variations on the recommended model (frozen model + no first 30 min + VIX<18: no overnight), all 63 sessions.
Entries, stops, sizes and the one-trade-at-a-time / reverse-on-opposite logic are unchanged; only the exit changes.
  part at target : the share closed at the target (100% = no runner)
  runner rule    : how the rest is closed -  WEAK  = the current weakness signals (delta turn, red candles + big sellers +
                   close through the previous bar, weakness at a band);  EMA20 = a 2-min close back through the 20 EMA;
                   SWING = stop trails under the lowest low of the last 3 bars (long; mirror for short);  NONE = held to stop/16:55
  arm            : profit (in R) before weakness / trailing exits are allowed
  runner stop    : once the target part is out, the runner's stop moves to entry (breakeven)"""
import os
exec(open('orderflow_context.py').read().split("\nif __name__ == '__main__'")[0])


def weak_hit(P, u, d, e):
    b, st, bb, bs = P['b'], P['st'], P['bb'], P['bs']; co, cc, c, l, h = b.co.values, b.cc.values, b.c.values, b.l.values, b.h.values
    dl = st['dtr'][u] == -d
    red2 = int(((cc[u - 2:u + 1] - co[u - 2:u + 1]) * d < 0).sum()) >= 2
    bub = (bs[u - 2:u + 1].sum() - bb[u - 2:u + 1].sum()) * d >= WEAK_BIG
    brk = (c[u] - (l[u - 1] if d == 1 else h[u - 1])) * d < 0
    A, SD, w = P['A'], P['SD'], b.atr.values
    atband = any((h[u] >= x - .25 * w[u]) and (l[u] <= x + .25 * w[u]) for x in [A[u] + k * SD[u] for k in (-2, -1, 0, 1, 2)] if (x - e) * d > 0)
    lite = (cc[u] - co[u]) * d < 0 and (bs[u - 1:u + 1].sum() - bb[u - 1:u + 1].sum()) * d >= BAND_BIG
    return dl or (red2 and bub and brk) or (atband and lite)


def mgr(P, s, frac=1.0, rule='WEAK', arm=1.0, be=True, arm_run=1.0):
    b = P['b']; o, h, l, c, n, d = b.o.values, b.h.values, b.l.values, b.c.values, len(b), s['side']
    e, risk, tgt = s['e'], s['risk'], s['tgt']; stop = s['stop']
    if 'ema' not in P: P['ema'] = pd.Series(c).ewm(span=20, adjust=False).mean().values
    ema = P['ema']; legs = {k: v for k, v in {'T': frac, 'R': 1 - frac}.items() if v > 1e-9}; got, why, best = 0.0, [], 0.0
    if frac == 0: tgt = None
    rstop = stop
    opp = {x['i'] for x in globals().get('_QUEUE', []) if x['side'] == -d and x['i'] > s['i']}
    for u in range(s['i'], n):
        if u in opp:                                           # an opposite signal enters at this bar's open: close what is left there
            for k in list(legs): got += legs.pop(k) * (o[u] - e) * d
            why.append('opposite signal'); return got, u - 1, '+'.join(why)
        for k in [k for k in list(legs) if legs[k] > 0]:
            st_ = stop if k == 'T' else rstop
            if (l[u] <= st_) if d == 1 else (h[u] >= st_):
                px = st_ if (o[u] - st_) * d > 0 else o[u]; got += legs.pop(k) * (px - e) * d; why.append('stop' if abs(px - e) > 1e-9 else 'breakeven')
        if not legs: return got, u, '+'.join(why)
        if 'T' in legs and tgt is not None and ((h[u] >= tgt) if d == 1 else (l[u] <= tgt)):
            px = tgt if (tgt - o[u]) * d > 0 else o[u]; got += legs.pop('T') * (px - e) * d; why.append('target')
            if be and 'R' in legs: rstop = e if (rstop - e) * d < 0 else rstop
            if not legs: return got, u, '+'.join(why)
        best = max(best, (h[u] - e) if d == 1 else (e - l[u]))
        if 'T' in legs and best >= arm * risk and weak_hit(P, u, d, e) and (c[u] - e) * d > 0:
            got += legs.pop('T') * (c[u] - e) * d; why.append('weakening')
        if 'R' in legs and best >= arm_run * risk:
            if rule == 'WEAK' and weak_hit(P, u, d, e) and (c[u] - e) * d > 0:
                got += legs.pop('R') * (c[u] - e) * d; why.append('runner weakening')
            elif rule == 'EMA20' and (c[u] - ema[u]) * d < 0:
                got += legs.pop('R') * (c[u] - e) * d; why.append('runner EMA20')
            elif rule == 'SWING':
                sw = l[u - 2:u + 1].min() if d == 1 else h[u - 2:u + 1].max()
                rstop = max(rstop, sw) if d == 1 else min(rstop, sw)
        if not legs: return got, u, '+'.join(why)
        if b.sm.values[u] >= 1375 or u == n - 1:
            for k in list(legs): got += legs.pop(k) * (c[u] - e) * d
            why.append('session end'); return got, u, '+'.join(why)
    return got, n - 1, '+'.join(why)


_old_runner = with_runner
VAR = None
def with_runner(P, s, mode, pts, u, why):                # replaces the old exit for every trade
    globals()['_OPP_INSIDE'] = False
    if VAR is None: return _old_runner(P, s, mode, pts, u, why)
    kw = dict(VAR)
    if 'calm' in kw:                                           # different exit for calm (VIX<18) and active days
        kw = dict(kw['calm'] if VIX[P['ses']] < 18 else kw['active'])
        if kw.get('old'): return _old_runner(P, s, mode, pts, u, why)
    if kw.pop('vol_only', False) and VIX[P['ses']] < 18: return _old_runner(P, s, mode, pts, u, why)
    globals()['_OPP_INSIDE'] = True
    return mgr(P, s, **kw)


if __name__ == '__main__':
    PP = {ses: prep(ses) for ses in DAYS}
    for P in PP.values(): add_bands(P)
    variants = [('current (target, runner only on a flow break)', None),
                ('no runner: target or weakness', dict(frac=1.0)),
                ('half at target, runner WEAK', dict(frac=.5, rule='WEAK')),
                ('half at target, runner EMA20', dict(frac=.5, rule='EMA20')),
                ('half at target, runner SWING', dict(frac=.5, rule='SWING')),
                ('third at target, runner EMA20', dict(frac=1 / 3, rule='EMA20')),
                ('no target, all on WEAK', dict(frac=0, rule='WEAK')),
                ('no target, all on EMA20 after 1R', dict(frac=0, rule='EMA20')),
                ('no target, all on SWING after 1R', dict(frac=0, rule='SWING')),
                ('target + weakness only after 2R', dict(frac=1.0, arm=2.0)),
                ('half at target, runner EMA20, weakness after 2R', dict(frac=.5, rule='EMA20', arm=2.0)),
                ('VIX>=18 only: half at target, runner EMA20', dict(frac=.5, rule='EMA20', vol_only=True)),
                ('VIX>=18 only: no target, all on EMA20', dict(frac=0, rule='EMA20', vol_only=True)),
                ('active: no target, all on WEAK | calm: current', dict(active=dict(frac=0, rule='WEAK'), calm=dict(old=True))),
                ('active: no target, all on WEAK | calm: target, weakness after 2R', dict(active=dict(frac=0, rule='WEAK'), calm=dict(frac=1.0, arm=2.0))),
                ('active: current | calm: target, weakness after 2R', dict(active=dict(old=True), calm=dict(frac=1.0, arm=2.0)))]
    res = []
    for name, var in variants:
        VAR = var; t = run_ctx(PP, calm='NO_NIGHT'); t.to_csv(f'{OUT}exit2_{len(res):02d}_trades.csv', index=False)
        x_ = t.assign(ent=pd.to_datetime(t.entry, utc=True)).sort_values('ent'); e = x_.usd.cumsum()
        hold = (pd.to_datetime(x_.exit, utc=True) - x_.ent).dt.total_seconds().median() / 60
        g = lambda a, b_: round(x_.usd[(x_.session >= a) & (x_.session <= b_)].sum())
        res.append(dict(exit=name, trades=len(x_), win=f'{(x_.usd > 0).mean():.0%}', avg_R=round(x_.R.mean(), 2), usd=round(x_.usd.sum()), nq_usd=round(x_.usd.sum() * 10),
                        max_dd=round((e.cummax().clip(lower=0) - e).max()), median_hold_min=round(hold), best_trade=round(x_.usd.max()),
                        calm=round(x_.usd[x_.vix < 18].sum()), active=round(x_.usd[x_.vix >= 18].sum()),
                        sep=g('2026-09-01', '2026-10-01'), oct=g('2026-10-02', '2026-10-31'), nov=g('2026-11-01', '2026-11-30'), dec=g('2026-12-01', '2026-12-31')))
        print(res[-1], flush=True)
    r = pd.DataFrame(res); r.to_csv(OUT + 'exit2_summary.csv', index=False)
    pd.set_option('display.width', 300); print(r.to_string(index=False))
