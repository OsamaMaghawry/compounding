"""Level TOUCH entries (limit order at the level), only when the delta trend already points away from it.
BUY at support (price above the level, delta trend UP at the previous close): limit at level + TOL.
SELL at resistance mirror.  Stop: level -/+ STOP pts (hard).  Target: entry +/- TGT pts.  Flat 15:55, last entry 15:45.
Same bar reaching stop and target -> counted as a stop.  One trade at a time, a level is used again only 16 min later.
Control: RANDOM lines in the day's range get the same rules (any edge must beat them).
usage: TL_LEVELS=vwap TL_STOP=10 TL_TGT=20 python3 orderflow_level_touch.py   -> results/orderflow/rejection/touch_<tag>_trades.csv"""
import os
import numpy as np, pandas as pd
os.environ.setdefault('REJ_LEVELS', 'vwap,ma,ma200,vp,hl,dev,or,band,round,pc,gex')
import orderflow_rejection as R
S = R.S
CSTOP = float(os.environ.get('TL_CSTOP', '0'))         # >0: exit at the close of a 2-min candle that closes this many pts through the level
TOL, STOP, TGT = (float(os.environ.get(k, v)) for k, v in (('TL_TOL', '3'), ('TL_STOP', '10'), ('TL_TGT', '20')))
FAMS = os.environ.get('TL_LEVELS', 'vwap').split(',')
NEED = os.environ.get('TL_DELTA', 'confirm')            # confirm: delta trend points away; none: no delta condition; against
DAY_N = int(os.environ.get('DSB_DAYSTOP', '3'))
R.VWAP_FROM = os.environ.get('REJ_VWAP', 'session')


def run(ses):
    b = S.bars(ses); st = S.state(b); n = len(b)
    if n < 30: return []
    if R.VWAP_FROM == 'globex': b = R.add_globex_vwap(ses, b)
    lv = {'vwap': np.r_[np.nan, b.vwap.values[:-1]]}
    m = R._mas.reindex(np.array([int(x.timestamp()) for x in b.ts]) - 120)
    lv['ma'] = np.array([R.ma_cluster(r) for r in m.values])
    for k, v in R.day_levels(ses).items(): lv[k] = np.full(n, float(v))
    lv.update(R.intraday_levels(ses, b))
    o, h, l, c, dtr, hm = b.o.values, b.h.values, b.l.values, b.c.values, st['dtr'], b.hm.values
    if 'random' in FAMS:
        rng = np.random.default_rng(int(pd.Timestamp(ses).value // 10**9) % 2**32)
        for k, v in enumerate(rng.uniform(l.min(), h.max(), 8)): lv[f'rand{k}'] = np.full(n, v)
    use = {k: v for k, v in lv.items() if ('random' if k.startswith('rand') else R.family(k)) in FAMS
           or k in FAMS}
    trades, pos, nloss, used = [], None, 0, {}
    for t in range(1, n):
        if pos:
            d = pos['d']; hit_s = (l[t] <= pos['stop']) if d == 1 else (h[t] >= pos['stop'])
            hit_t = (h[t] >= pos['tgt']) if d == 1 else (l[t] <= pos['tgt'])
            if pos['i'] == t and hit_t and not hit_s:      # entry bar: target only counts if price went there after the fill
                hit_t = (c[t] - pos['tgt']) * d >= 0
            px = why = None
            if hit_s: px, why = (pos['stop'] if (o[t] - pos['stop']) * d > 0 or pos['i'] == t else o[t]), 'stop'
            elif hit_t: px, why = pos['tgt'], 'target'
            elif CSTOP and (c[t] - pos['lvl']) * d <= -CSTOP: px, why = c[t], 'closed through the level'
            elif hm[t] >= R.FLAT or t == n - 1: px, why = c[t], 'session end'
            if why:
                pnl = d * (px - pos['e']) - R.COST; nloss += pnl < 0
                trades.append(dict(session=ses, entry=b.ts[pos['i']], exit=b.ts[t], side=d, e=pos['e'], risk=abs(pos['e'] - pos['stop']),
                                   pnl=pnl, why=why, level=pos['name'], lvl=pos['lvl']))
                pos = None
            if pos or why: continue
        if nloss >= DAY_N or hm[t] > R.LAST: continue
        best = None
        for name, L in use.items():
            v = L[t]
            if np.isnan(v) or t - used.get(name, -99) < 8: continue
            d = 1 if c[t - 1] > v + TOL else -1 if c[t - 1] < v - TOL else 0
            if d == 0: continue
            ok = {'confirm': dtr[t - 1] == d, 'none': True, 'against': dtr[t - 1] == -d}[NEED]
            lim = v + d * TOL
            if not ok or not ((l[t] <= lim) if d == 1 else (h[t] >= lim)): continue
            if best is None or abs(c[t - 1] - v) < abs(c[t - 1] - best[1]): best = (name, v, d)
        if best:
            name, v, d = best; used[name] = t
            lim = v + d * TOL; e = min(o[t], lim) if d == 1 else max(o[t], lim)
            pos = dict(i=t, d=d, e=e, stop=v - d * STOP, tgt=e + d * TGT, name=name, lvl=v)
            # entry bar itself: handled at the top of the next loop pass for exits -> re-check now
            hit_s = (l[t] <= pos['stop']) if d == 1 else (h[t] >= pos['stop'])
            if hit_s:
                pnl = d * (pos['stop'] - e) - R.COST; nloss += 1
                trades.append(dict(session=ses, entry=b.ts[t], exit=b.ts[t], side=d, e=e, risk=abs(e - pos['stop']), pnl=pnl,
                                   why='stop (entry bar)', level=name, lvl=v)); pos = None
    return trades


if __name__ == '__main__':
    rows = []
    for ses in S.SESSIONS: rows += run(ses)
    t = pd.DataFrame(rows); out = os.environ.get('OUT', 'results/orderflow/rejection/touch')
    t.to_csv(out + '_trades.csv', index=False)
    if len(t): print('TOTAL', len(t), round(2 * t.pnl.sum()), '$/MNQ, win', round((t.pnl > 0).mean(), 2))
