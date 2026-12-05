"""REJ: failure / rejection at a price level, confirmed by the delta trend.

Levels (price), all known at the bar's close (no look-ahead):
  vwap : session VWAP (from 9:30, same as the bars' vwap)
  ma   : cluster of moving averages on continuous 2-min closes (EMA 9/21/50/100/200, SMA 50/200):
         the tightest group of >= MA_N of them inside MA_W points; level = their average
  vp   : volume profile of the PREVIOUS market-hours session (POC, VAH, VAL; 70% value area, 1-pt bins)
         and of tonight's overnight session 18:00-9:30 (POC)
  hl   : previous session high / low, overnight high / low
ZONE: the number of levels within REJ_ZONE points of the tested level (itself included); REJ_CONF=2 trades only
      zones where at least 2 different levels stack up (e.g. VWAP + MA cluster), 3 = three or more.
  gex  : not available: no historical options open interest (only today's snapshot), see the notes

Rejection, SELL at resistance (mirror for BUY at support):
  test   : a 2-min bar that opened below the level (or the previous close was below it), reached it
           (high >= level - TOL) and CLOSED back below it = failed to pass
  window : the next REJ_K bars; the test is cancelled if any bar closes above level + TOL (it passed)
  delta  : REJ_DELTA=trend -> delta trend (labels) is DOWN at a bar close inside the window
           REJ_DELTA=turn  -> same, but the delta trend was NOT down at the test (it turned after)
           REJ_DELTA=div   -> at the test, delta's high stayed below its last swing high while price
                              reached the level (absorption), then delta trend not up
  entry  : next bar's open.  stop: 1 tick above the highest high since the test, min 4 / max 50 pts
EXIT (REJ_EXIT): flip = delta trend turns UP (against);  2R / 3R = fixed target or the flip, whichever first;
                 trend0 = delta trend no longer down.   Always: stop, flat 15:55.
KIND: each trade is tagged 'reversal' (price trend at the test pointed INTO the level, so the rejection turns it)
      or 'continuation'; REJ_KIND=reversal / continuation trades only that kind.
Day stop: DSB_DAYSTOP losses (default 3).  Last entry 15:45.
"""
import os
import numpy as np, pandas as pd

for k, v in dict(STRUCT_MODE='labels', STRUCT_BREAK='close', SWING_TIME='4', STRUCT_ANCHOR='open',
                 MARKET_HOURS='1', TF='2', MAX_RISK_PTS='50', DATA='results/orderflow/nq_flow_1m_all.csv.gz').items():
    os.environ.setdefault(k, v)
import orderflow_structure_strategy as S

TICK, COST = 0.25, 0.75
CAP, MINR = float(os.environ['MAX_RISK_PTS']), 4.0
LEVELS = os.environ.get('REJ_LEVELS', 'vwap,ma,vp,hl').split(',')
TOL = float(os.environ.get('REJ_TOL', '3'))
K = int(os.environ.get('REJ_K', '5'))
DELTA = os.environ.get('REJ_DELTA', 'trend')
EXIT = os.environ.get('REJ_EXIT', 'flip')
CONF = int(os.environ.get('REJ_CONF', '1'))           # zone: >= this many different levels inside ZONE_W points
ZONE_W = float(os.environ.get('REJ_ZONE', '8'))
KIND = os.environ.get('REJ_KIND', 'all')              # reversal: price trend was running into the level; continuation: it was not
MA_ATR = float(os.environ.get('MA_ATR', '0'))         # >0: MA cluster width = this x ATR(14) instead of MA_W points
MA_N, MA_W = int(os.environ.get('MA_N', '3')), float(os.environ.get('MA_W', '10'))
DAY_N = int(os.environ.get('DSB_DAYSTOP', '3'))
FLAT, LAST = 15 * 60 + 55, 15 * 60 + 45

# continuous 2-min closes over all data, for the moving averages (they need history before 9:30)
_d = S.df.sort_values('time')
_c2 = _d.groupby(_d.time // 120).c.last()
_mas = pd.DataFrame({f'e{n}': _c2.ewm(span=n, adjust=False).mean() for n in (9, 21, 50, 100, 200)})
_mas['s50'], _mas['s200'] = _c2.rolling(50).mean(), _c2.rolling(200).mean()
_mas.index = _mas.index * 120                         # bar start time (epoch s)


def ma_cluster(row):
    v = np.sort(row[~np.isnan(row)])
    best = None
    for i in range(len(v) - MA_N + 1):
        j = i + MA_N - 1
        if v[j] - v[i] <= MA_W and (best is None or v[j] - v[i] < best[1] - best[0]):
            best = (v[i], v[j], v[i:j + 1].mean())
    return np.nan if best is None else best[2]


def profile(x):
    """volume spread evenly over each 1-min bar's range in 1-pt bins -> POC, VAH, VAL"""
    if len(x) == 0: return {}
    lo = int(np.floor(x.l.min())); hist = np.zeros(int(np.ceil(x.h.max())) - lo + 1)
    for l, h, v in zip(x.l.values, x.h.values, (x.buy + x.sell).values):
        a, b = int(np.floor(l)) - lo, int(np.ceil(h)) - lo
        hist[a:b + 1] += v / (b - a + 1)
    p = int(hist.argmax()); a = b = p; tot = hist.sum(); s = hist[p]
    while s < 0.7 * tot:
        up = hist[b + 1] if b + 1 < len(hist) else -1; dn = hist[a - 1] if a > 0 else -1
        if up >= dn: b += 1; s += up
        else: a -= 1; s += dn
    return dict(poc=p + lo, vah=b + lo, val=a + lo)


def day_levels(ses):
    """constant levels for the session: previous market-hours session + tonight's overnight"""
    ts = S.df.ts; t930 = pd.Timestamp(f'{ses} 09:30', tz='America/New_York')
    rth = S.df[(ts.dt.hour * 60 + ts.dt.minute >= 570) & (ts.dt.hour * 60 + ts.dt.minute < 960) & (ts < t930.normalize())]
    out = {}
    if len(rth):
        pday = rth.ts.dt.date.max(); p = rth[rth.ts.dt.date == pday]
        if len(p) > 300 and (t930.date() - pday).days <= 4:
            if 'vp' in LEVELS:
                out.update({'p' + k: v for k, v in profile(p).items()})
            if 'hl' in LEVELS: out.update(pdh=p.h.max(), pdl=p.l.min())
    on = S.df[(ts >= t930 - pd.Timedelta(hours=15, minutes=30)) & (ts < t930)]
    if len(on) > 300:
        if 'vp' in LEVELS: out['onpoc'] = profile(on)['poc']
        if 'hl' in LEVELS: out.update(onh=on.h.max(), onl=on.l.min())
    return out


def simulate(ses):
    b = S.bars(ses); st = S.state(b)
    if len(b) < 30: return [], b
    o, h, l, c, cc, ch, cl = (b[k].values for k in ('o', 'h', 'l', 'c', 'cc', 'ch', 'cl'))
    hm, n, dtr, dH, dL = b.hm.values, len(b), st['dtr'], st['dH'], st['dL']
    lv = {}                                            # level name -> array over bars
    if 'vwap' in LEVELS: lv['vwap'] = np.r_[np.nan, b.vwap.values[:-1]]      # VWAP known at the previous close
    if 'ma' in LEVELS:
        m = _mas.reindex(np.array([int(x.timestamp()) for x in b.ts]) - 120)                  # MAs of the previous 2-min bar
        lv['ma'] = np.array([ma_cluster(r) for r in m.values])
    for k, v in day_levels(ses).items(): lv[k] = np.full(n, float(v))
    names = list(lv); L = np.array([lv[k] for k in names]) if names else np.zeros((0, n))
    tests = []                                         # active tests: dict(d, lvl, name, t, ext, div)
    trades, pos, nloss = [], None, 0

    def close(t, px, why):
        nonlocal pos, nloss
        pnl = pos['d'] * (px - pos['e']) - COST; nloss += pnl < 0
        trades.append(dict(session=ses, entry=b.ts[pos['i']], exit=b.ts[t], side=pos['d'], e=pos['e'], risk=pos['risk'],
                           pnl=pnl, R=pnl / pos['risk'], why=why, bars=t - pos['i'], level=pos['level'],
                           lvl=pos['lvl'], kind=pos['kind'], zone=pos['zone'], reason=pos['reason']))
        pos = None

    for t in range(1, n):
        if pos:
            d = pos['d']
            if (d == 1 and l[t] <= pos['stop']) or (d == -1 and h[t] >= pos['stop']):
                close(t, pos['stop'] if (o[t] - pos['stop']) * d > 0 else o[t], 'stop'); continue
            if pos['tgt'] is not None and (h[t] >= pos['tgt'] if d == 1 else l[t] <= pos['tgt']):
                close(t, pos['tgt'] if (pos['tgt'] - o[t]) * d > 0 else o[t], 'target'); continue
            if (EXIT == 'trend0' and dtr[t] != d) or (EXIT != 'trend0' and dtr[t] == -d):
                close(t, c[t], 'delta trend against'); continue
            if hm[t] >= FLAT or t == n - 1:
                close(t, c[t], 'session end'); continue
        # 1) update tests: cancel the ones price passed or that expired
        tests = [x for x in tests if t - x['t'] <= K and not ((c[t] - x['lvl']) * -x['d'] > TOL)]
        for x in tests: x['ext'] = max(x['ext'], h[t]) if x['d'] == -1 else min(x['ext'], l[t])
        # 2) new tests at this bar
        for k, name in enumerate(names):
            v = L[k, t]
            if np.isnan(v): continue
            prev = c[t - 1]
            if (o[t] < v or prev < v) and h[t] >= v - TOL and c[t] < v:          # resistance held -> sell side
                d, ext, dv = -1, h[t], not np.isnan(dH[t]) and ch[t] < dH[t]
            elif (o[t] > v or prev > v) and l[t] <= v + TOL and c[t] > v:        # support held -> buy side
                d, ext, dv = 1, l[t], not np.isnan(dL[t]) and cl[t] > dL[t]
            else: continue
            near = int(np.sum(np.abs(L[:, t] - v) <= ZONE_W))                   # how many levels make this zone
            tests = [x for x in tests if x['name'] != name] + [dict(d=d, lvl=v, name=name, t=t, ext=ext, div=dv,
                                                                    dtr0=dtr[t], near=near, ptr0=st['ptr'][t])]
        if pos or nloss >= DAY_N or t + 1 >= n or hm[t + 1] > LAST: continue
        # 3) signal: delta confirms one of the active tests
        for x in sorted(tests, key=lambda x: -x['t']):
            d = x['d']
            if x['near'] < CONF: continue
            kind = 'reversal' if x['ptr0'] == -d else 'continuation'           # price trend ran INTO the level?
            if KIND != 'all' and kind != KIND: continue
            if DELTA == 'trend': ok = dtr[t] == d
            elif DELTA == 'turn': ok = dtr[t] == d and x['dtr0'] != d
            elif DELTA == 'div': ok = x['div'] and dtr[t] != -d and (c[t] - c[x['t']]) * d > 0
            else: ok = False
            if not ok: continue
            e = o[t + 1]; stop = x['ext'] - d * TICK; risk = (e - stop) * d
            if risk > CAP or risk <= 0: continue
            risk = max(risk, MINR)
            R = {'2R': 2, '3R': 3}.get(EXIT)
            pos = dict(i=t + 1, d=d, e=e, stop=e - d * risk, risk=risk, tgt=e + d * R * risk if R else None,
                       level=x['name'], lvl=x['lvl'], kind=kind, zone=x['near'], reason=f"{x['name']} {'held' if d == 1 else 'rejected'} "
                       f"{(t - x['t']) * S.TF} min before, {x['near']} level(s) there")
            tests = [y for y in tests if y is not x]
            break
    return trades, b


if __name__ == '__main__':
    rows = []
    for ses in S.SESSIONS:
        tr, _ = simulate(ses); rows += tr
    t = pd.DataFrame(rows)
    out = os.environ.get('OUT', 'results/orderflow/rejection/rej')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t.to_csv(out + '_trades.csv', index=False)
    if len(t): print('TOTAL', len(t), 'trades', round(2 * t.pnl.sum()), '$/MNQ')
