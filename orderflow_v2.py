"""Model v2 = the frozen model + four trader rules, each switchable, all tested on the same 49 sessions.
  OPEN   : no new NY trade in the first 30 minutes (9:30-10:00) - the open is price discovery, flow is noise
  KLONG  : the falling knife is long only (buy the flush below VWAP; never sell a stretched rally)
  LBASE  : a failed-push LONG needs a base: the push low is >= 3 bars old and the 3 bars before the trigger
           stayed above it inside a tight range (<= 0.8 ATR) - buyers have to build, sellers don't
  RELVOL : every big-trade threshold (knife 300, trigger 100, weakness 100, band 40, follow-on 40 contracts)
           is scaled by this session's activity: (big-order volume of the previous 10 sessions) / (its median)
Everything else is unchanged: entries, stops, targets, exits, reverse on opposite, runner on a flow break."""
import os
exec(open('orderflow_pushfail.py').read().rsplit("if __name__", 1)[0])
RUN, RUN_BE, STRETCH = 'FLOW', True, False
BASE = dict(KN_BUY=300, WEAK_BIG=100, BAND_BIG=40, NETX=40, PF_BIG=100)

g = pd.read_csv('results/orderflow/nq_big_trades_10plus.csv.gz', usecols=['ts_event', 'size'])
g = g[g['size'] >= BT]; ts = pd.to_datetime(g.ts_event, utc=True).dt.tz_convert('America/New_York')
g['ses'] = (ts + pd.Timedelta(hours=6)).dt.strftime('%Y-%m-%d')
dv = g.groupby('ses')['size'].sum(); dv = dv[pd.to_datetime(dv.index).dayofweek < 5]
prior = dv.shift(1).rolling(10, min_periods=1).mean()            # previous sessions only (no look-ahead)
SCALE = (prior / prior.loc[DAYS].median()).to_dict()


def lbase_ok(P, s):
    """long failed push: the low it failed at is >= 3 bars old and the last 3 bars held above it in a tight range"""
    b = P['b']; i = s['i'] - 1; h, l, w = b.h.values, b.l.values, b.atr.values
    low = s['stop'] + .1 * w[i]                                    # stop = push low - 0.1 ATR
    k = i - 7 + int(np.argmin(l[i - 7:i + 1]))
    seg = slice(i - 3, i)
    return i - k >= 3 and l[seg].min() >= low and h[seg].max() - l[seg].min() <= .8 * w[i]


def run3(PP, OPEN=False, KLONG=False, LBASE=False, RELVOL=False, FILTER=None):
    rows = []
    for ses, P in PP.items():
        sc = SCALE.get(ses, 1.0) if RELVOL else 1.0
        globals().update({k: v * sc for k, v in BASE.items() if k != 'PF_BIG'})
        b = P['b']; hm = b.hm.values
        base = knife_setups(P) + pushfail_setups(P, BASE['PF_BIG'] * sc)
        if KLONG: base = [x for x in base if not (x['setup'] == 'KNIFE' and x['side'] == -1)]
        if LBASE: base = [x for x in base if not (x['setup'] == 'PUSHFAIL' and x['side'] == 1) or lbase_ok(P, x)]
        opn = lambda x: OPEN and 570 <= hm[x['i']] < 600
        base = [x for x in base if not opn(x) and (FILTER is None or FILTER(ses, x))]
        for book in (True, False):
            busy, nloss = -1, 0
            queue = sorted([x for x in base if P['ny'][x['i']] == book], key=lambda x: x['i']); pend = []
            while queue or pend:
                s = min(queue + pend, key=lambda x: x['i']); (queue if s in queue else pend).remove(s)
                if nloss >= 3: break
                if s['i'] <= busy: continue
                globals()['_QUEUE'] = queue
                pts, u, why = manage(P, s, 'BAND', s['tgt']); pts, u, why = with_runner(P, s, 'BAND', pts, u, why)
                opp = [x for x in queue if x['side'] == -s['side'] and s['i'] < x['i'] <= u]
                if opp and not globals().get('_OPP_INSIDE'):
                    x0 = min(opp, key=lambda x: x['i']); u = x0['i'] - 1; why = 'opposite signal'
                    pts = (b.o.values[x0['i']] - s['e']) * s['side']
                pts -= COST
                q = max(1, int(RISK // (s['risk'] * 2)))
                rows.append(dict(session=ses, entry=b.ts[s['i']], exit=b.ts[u], book='NY' if book else 'overnight', setup=s['setup'], conf=s['conf'],
                                 side=s['side'], e=s['e'], stop=round(s['stop'], 2), tgt=s['tgt'], risk=round(s['risk'], 1), mnq=q,
                                 pts=round(pts, 2), usd=round(pts * 2 * q, 2), R=round(pts / s['risk'], 3), why=why, scale=round(sc, 2)))
                busy = u - 1 if 'opposite signal' in why else u; nloss += pts < 0
                if s['setup'] == 'KNIFE':
                    if why == 'weakening': f = weak_reverse(P, u, s['side'], s['i']) or flip_setup(P, u, s['i'], s['side'])
                    elif why == 'stop': f = reverse_setup(P, u, s['side'])
                    else: f = flip_setup(P, u, s['i'], s['side'])
                    if f and P['ny'][f['i']] == book and not opn(f) and (FILTER is None or FILTER(ses, f)): pend.append(f)
    return pd.DataFrame(rows)


def report(t, name):
    out = []
    for bk in ('NY', 'overnight', 'both'):
        x = t if bk == 'both' else t[t.book == bk]
        x = x.assign(ent=pd.to_datetime(x.entry, utc=True)).sort_values('ent'); e = x.usd.cumsum()
        nov = x.session.str.startswith('2026-11'); day = x.groupby('session').usd.sum()
        out.append(dict(model=name, book=bk, trades=len(x), win=f'{(x.usd > 0).mean():.0%}', usd=round(x.usd.sum()), nq_usd=round(x.usd.sum() * 10),
                        max_dd=round((e.cummax().clip(lower=0) - e).max()), green_days=f'{(day > 0).mean():.0%}',
                        normal_trades=int((~nov).sum()), normal_win=f'{(x.usd[~nov] > 0).mean():.0%}', normal_usd=round(x.usd[~nov].sum()),
                        oct_usd=round(x.usd[x.session.str.startswith('2026-10')].sum()), nov_usd=round(x.usd[nov].sum()),
                        dec_usd=round(x.usd[x.session.str.startswith('2026-12')].sum())))
    return out


if __name__ == '__main__':
    PP = {ses: prep(ses) for ses in DAYS}
    for P in PP.values(): add_bands(P)
    print('session scale (prior 10 sessions big volume / median):', {k: round(SCALE[k], 2) for k in DAYS[::6]})
    runs = [('frozen model', {}), ('+ no first 30 min', dict(OPEN=True)), ('+ knife long only', dict(KLONG=True)),
            ('+ longs need a base', dict(LBASE=True)), ('+ relative big trades', dict(RELVOL=True)),
            ('v2 = all four', dict(OPEN=True, KLONG=True, LBASE=True, RELVOL=True)),
            ('v2 without relative big trades', dict(OPEN=True, KLONG=True, LBASE=True))]
    res = []
    for name, kw in runs:
        t = run3(PP, **kw); t.to_csv(f'{OUT}v2_{name.replace(" ", "_").replace("+", "plus").replace("=", "")}_trades.csv', index=False)
        res += report(t, name)
    r = pd.DataFrame(res); r.to_csv(OUT + 'v2_summary.csv', index=False)
    pd.set_option('display.width', 300); print(r.to_string(index=False))
