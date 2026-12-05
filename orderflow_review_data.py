"""Build review/days.json for the swing review page: version A (market hours, delta from 9:30), 2-min candles,
3-candle swings. Per day: candles, price + delta swings (with the candles that confirmed each), trend per bar,
every trend change with the reason, and automatic 'check this' marks for ambiguous spots."""
import os, glob, json, numpy as np, pandas as pd
os.environ.update(MARKET_HOURS='1', TF='2')
import orderflow_structure_strategy as S
from orderflow_structure import structure
from orderflow_structure import zigzag_traced
DAYS = ['2026-09-30', '2026-10-01', '2026-11-02', '2026-11-05', '2026-11-10', '2026-11-13', '2026-11-19', '2026-11-23']
fl = [pd.read_csv('results/orderflow/nq_flow_1m_4days.csv')] + [pd.read_csv(f) for f in sorted(glob.glob('results/orderflow/nq_flow_1m_nov*.csv.gz')) if 'nov25_30' not in f]
df = pd.concat(fl).drop_duplicates('time').sort_values('time').reset_index(drop=True)
df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York'); S.df = df


def trend_traced(h, l, sw):
    """copy of structure()'s trend loop that also says WHY the trend changed; checked against structure()."""
    trend = np.zeros(len(h), int); st = 0; H = L = prevH = prevL = None; j = 0; ev = []
    for t in range(len(h)):
        while j < len(sw) and sw[j][1] <= t:
            if sw[j][3] == 'H': prevH, H = H, sw[j][2]
            else: prevL, L = L, sw[j][2]
            j += 1
        old = st
        if st == 1 and L is not None and l[t] < L: st = -1; why = ('below the last higher low', L, L - l[t])
        elif st == -1 and H is not None and h[t] > H: st = 1; why = ('above the last lower high', H, h[t] - H)
        elif st == 0 and L is not None and prevL is not None and L > prevL and H is not None and h[t] > H:
            st = 1; why = ('above the last high, with a higher low in place', H, h[t] - H)
        elif st == 0 and H is not None and prevH is not None and H < prevH and L is not None and l[t] < L:
            st = -1; why = ('below the last low, with a lower high in place', L, L - l[t])
        if st != old: ev.append(dict(i=t, to=st, why=why[0], level=round(float(why[1]), 2), by=round(float(why[2]), 2)))
        trend[t] = st
    return trend, ev


out = []
for day in DAYS:
    b = S.bars(day); hm = b.hm.values
    rec = dict(day=day, hm=hm.tolist(), series={})
    for name, cols, small_flip in (('price', ('o', 'h', 'l', 'c'), 2.0), ('delta', ('co', 'ch', 'cl', 'cc'), 25.0)):
        o, h, l, c = (b[k].values.astype(float) for k in cols)
        sw, marks = zigzag_traced(o, h, l, c)
        _, lab, tr = structure(h, l, c, o)
        tr2, flips = trend_traced(h, l, sw); assert (tr2 == tr).all()
        body = np.abs(c - o); med = float(np.median(body[body > 0]))
        S_ = []; mk = {}
        for k_, n_, d_ in marks: mk.setdefault(k_, []).append(n_)
        for n, ((e, cf, px, k), lb) in enumerate(zip(sw, lab), 1):
            counted = [i for i in range(e, cf + 1) if (c[i] < o[i] if k == 'H' else c[i] > o[i])][:3]
            checks = []
            if body[counted].sum() < med: checks.append('confirmed by very small candles')
            if n > 1 and e - sw[n - 2][0] <= 1: checks.append('leg of only 1 candle')
            S_.append(dict(n=n, i=int(e), conf=int(cf), px=round(float(px), 2), k=k, lab=lb, counted=[int(x) for x in counted], checks=checks))
        for f in flips:
            f['checks'] = ['broke the level by only %s' % f['by']] if f['by'] < small_flip else []
        rec['series'][name] = dict(o=np.round(o, 2).tolist(), h=np.round(h, 2).tolist(), l=np.round(l, 2).tolist(), c=np.round(c, 2).tolist(),
                                   swings=S_, trend=tr.tolist(), flips=flips)
    out.append(rec)
    print(day, len(b), 'bars', {k: (len(v['swings']), len(v['flips'])) for k, v in rec['series'].items()})
json.dump(out, open('review/days.json', 'w'), separators=(',', ':'))
print(os.path.getsize('review/days.json') // 1024, 'KB')
