"""REJ: failure / rejection at a price level, confirmed by the delta trend.

Levels (price), all known at the bar's close (no look-ahead):
  vwap : VWAP from the 18:00 Globex open, not reset at 9:30 (REJ_VWAP=session for the 9:30 VWAP)
  ma   : cluster of moving averages on continuous 2-min closes (EMA 9/21/50/100/200, SMA 50/200):
         the tightest group of >= MA_N of them inside MA_W points; level = their average
  vp   : volume profile of the PREVIOUS market-hours session (POC, VAH, VAL; 70% value area, 1-pt bins)
         and of tonight's overnight session 18:00-9:30 (POC)
  hl   : previous session high / low, overnight high / low
ZONE: the number of DIFFERENT level families (vwap, ma, profile, highs/lows, round, gex) within REJ_ZONE points of the tested level (itself included); REJ_CONF=2 trades only
      zones where at least 2 different levels stack up (e.g. VWAP + MA cluster), 3 = three or more.
  gex  : QQQ gamma from DeltaMint (call wall, put wall, flip) converted to NQ; only Nov 24 - Dec 4 exist
  dev  : developing profile of today's session (POC / VAH / VAL from 10:00)
  or   : opening range 9:30-10:00 high/low, initial balance 9:30-10:30 high/low
  band : VWAP +-1 and +-2 standard deviations
  round: round 100s above / below price;  pc: previous session close
  ma200: 200 SMA and 200 EMA on 2-min, 200 SMA on 5-min (continuous data)

Rejection, SELL at resistance (mirror for BUY at support):
  test   : a 2-min bar that opened below the level (or the previous close was below it), reached it
           (high >= level - TOL) and CLOSED back below it = failed to pass
  window : the next REJ_K bars; the test is cancelled if any bar closes above level + TOL (it passed)
  delta  : REJ_DELTA=trend -> delta trend (labels) is DOWN at a bar close inside the window
           REJ_DELTA=turn  -> same, but the delta trend was NOT down at the test (it turned after)
           REJ_DELTA=div   -> at the test, delta's high stayed below its last swing high while price
                              reached the level (absorption), then delta trend not up
  entry  : next bar's open.  stop: 1 tick above the highest high since the test, min 4 / max 50 pts
EXIT (REJ_EXIT): flip = delta trend turns UP (against);  1R / 1.5R / 2R / 3R (any number + R) = fixed target or the flip, whichever first;
                 trend0 = delta trend no longer down.   Always: stop, flat 15:55.
KIND: each trade is tagged 'reversal' (price trend at the test pointed INTO the level, so the rejection turns it)
      or 'continuation'; REJ_KIND=reversal / continuation trades only that kind.
REJ_PART=1: half off at 1R, stop to breakeven +1 pt, the rest runs to the delta flip / target.
REJ_DELTA=any: delta trend OR divergence.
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
FULL = os.environ.get('MARKET_HOURS') != '1'          # full Globex session 18:00 -> 17:00 (bars, delta, VWAP from 18:00)
if FULL: FLAT, LAST = (16 * 60 + 55 - 18 * 60) % 1440, (16 * 60 + 45 - 18 * 60) % 1440    # compared with minutes since 18:00
VWAP_FROM = os.environ.get('REJ_VWAP', 'globex')     # globex: VWAP from 18:00 (continuous); session: reset at 9:30
SBUF = float(os.environ.get('REJ_SBUF', '0'))         # extra points beyond the rejection extreme for the stop
ALLSIG = os.environ.get('REJ_ALLSIG') == '1'          # record every signal (no trades) into SIGS
SIGS = []
PART_R = float(os.environ.get('REJ_PART', '0'))       # >0: take half off at this many R, move the stop to breakeven (+BE_OFF)
BE_OFF = float(os.environ.get('REJ_BE_OFF', '1'))

# continuous 2-min closes over all data, for the moving averages (they need history before 9:30)
_d = S.df.sort_values('time')
_c2 = _d.groupby(_d.time // 120).c.last()
_mas = pd.DataFrame({f'e{n}': _c2.ewm(span=n, adjust=False).mean() for n in (9, 21, 50, 100, 200)})
_mas['s50'], _mas['s200'] = _c2.rolling(50).mean(), _c2.rolling(200).mean()
_mas.index = _mas.index * 120                         # bar start time (epoch s)
# 200 MAs as their own levels: SMA/EMA 200 on 2-min, SMA 200 on 5-min (value of the last COMPLETED bar)
_c5 = _d.groupby(_d.time // 300).c.last()
_s5 = _c5.rolling(200).mean(); _s5.index = _s5.index * 300 + 300     # known from the 5-min bar's end
_m200 = pd.DataFrame({'sma200': _mas.s200, 'ema200': _mas.e200})


def ma_cluster(row, w=None):
    w = MA_W if w is None or np.isnan(w) else w
    v = np.sort(row[~np.isnan(row)])
    best = None
    for i in range(len(v) - MA_N + 1):
        j = i + MA_N - 1
        if v[j] - v[i] <= w and (best is None or v[j] - v[i] < best[1] - best[0]):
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


_gex = None


def gex_levels(ses):
    """QQQ gamma (DeltaMint, computed ~7:00 ET from the open interest of 2-5 days before): call wall, put wall,
    zero-gamma flip, converted to NQ with the NQ/QQQ ratio of the previous session's last hour"""
    global _gex
    if _gex is None:
        import glob
        g = pd.read_csv('results/orderflow/gex/qqq_gex_daily.csv').set_index('day')
        q = pd.concat([pd.read_csv(f) for f in sorted(glob.glob('/home/user/market-data/intraday_1m/QQQ_1m_*.csv.gz'))])
        q = q.drop_duplicates('Timestamp').set_index('Timestamp').Close
        _gex = (g, q)
    g, q = _gex
    if ses not in g.index: return {}
    m = S.df.set_index('time').c.to_frame().join(q.rename('qc'), how='inner')
    m['ts'] = pd.to_datetime(m.index, unit='s', utc=True).tz_convert('America/New_York')
    m = m[(m.ts < pd.Timestamp(ses, tz='America/New_York')) & (m.ts.dt.hour == 15)]
    if not len(m): return {}
    ratio = (m.c / m.qc).iloc[-60:].median(); r = g.loc[ses]
    return {'gex_cw': r.call_wall * ratio, 'gex_pw': r.put_wall * ratio, 'gex_flip': r.flip * ratio}


def intraday_levels(ses, b):
    """levels that build up during the session; each value known at the PREVIOUS bar's close"""
    n = len(b); out = {}
    t0 = b.ts.iloc[0]; hm = b.hm.values
    s1 = S.df[(S.df.ts >= t0) & (S.df.ts < b.ts.iloc[-1] + pd.Timedelta(minutes=S.TF))]
    t930 = pd.Timestamp(f'{ses} 09:30', tz='America/New_York')
    if 'dev' in LEVELS:                                # developing profile of today's session
        for k in ('poc', 'vah', 'val'): out['d' + k] = np.full(n, np.nan)
        step = 5 if FULL else 1                        # full session: refresh every 5 bars (10 min), carried forward
        for t in range(15, n):                         # from 30 min after the session start
            if (t - 15) % step:
                for k in ('poc', 'vah', 'val'): out['d' + k][t] = out['d' + k][t - 1]
                continue
            p = profile(s1[s1.ts < b.ts.iloc[t]])
            for k in ('poc', 'vah', 'val'): out['d' + k][t] = p[k]
    if 'or' in LEVELS:                                 # opening range 9:30-10:00 and initial balance 9:30-10:30
        for nm, end in (('or', 600), ('ib', 630)):
            te = t930 + pd.Timedelta(minutes=end - 570)
            w = b[(b.ts >= t930) & (b.ts < te)]; known = (b.ts >= te).values
            if not len(w): continue
            out[nm + 'h'] = np.where(known, w.h.max(), np.nan); out[nm + 'l'] = np.where(known, w.l.min(), np.nan)
    if 'band' in LEVELS:                               # VWAP +-1 / 2 standard deviations (volume weighted)
        if 'vwsd' in b:
            sd = b.vwsd.values
        else:
            tp = (b.h + b.l + b.c) / 3
            var = (b.vol * tp ** 2).cumsum() / b.vol.cumsum().replace(0, np.nan) - b.vwap ** 2
            sd = np.sqrt(var.clip(lower=0)).values
        for m_ in (1, 2):
            out[f'vw+{m_}'] = np.r_[np.nan, (b.vwap.values + m_ * sd)[:-1]]
            out[f'vw-{m_}'] = np.r_[np.nan, (b.vwap.values - m_ * sd)[:-1]]
    if 'round' in LEVELS:                              # round 100s just above and below the previous close
        pc = np.r_[b.o.values[0], b.c.values[:-1]]
        out['r100up'] = np.ceil(pc / 100) * 100; out['r100dn'] = np.floor(pc / 100) * 100
    if 'pc' in LEVELS:                                 # previous session close (16:00)
        p = S.df[(S.df.ts < t0) & (S.df.ts.dt.hour * 60 + S.df.ts.dt.minute < 960) & (S.df.ts.dt.hour * 60 + S.df.ts.dt.minute >= 570)]
        if len(p) and (t0 - p.ts.iloc[-1]).days <= 4: out['pclose'] = np.full(n, p.c.iloc[-1])
    if 'gex' in LEVELS:
        for k, v in gex_levels(ses).items(): out[k] = np.full(n, float(v))
    if 'ma200' in LEVELS:
        tt = np.array([int(x.timestamp()) for x in b.ts])
        m = _m200.reindex(tt - 120)
        out['sma200_2m'], out['ema200_2m'] = m.sma200.values, m.ema200.values
        out['sma200_5m'] = _s5.reindex(_s5.index.union(tt)).ffill().reindex(tt).values
    return out


def add_globex_vwap(ses, b):
    """continuous VWAP from the 18:00 Globex open of this session (1-min data), with its volume-weighted variance;
    value at each 2-min bar = as of that bar's close"""
    t0 = pd.Timestamp(ses, tz='America/New_York') - pd.Timedelta(hours=6)
    x = S.df[(S.df.ts >= t0) & (S.df.ts < b.ts.iloc[-1] + pd.Timedelta(minutes=S.TF))].sort_values('time')
    v = (x.buy + x.sell).values; tp = ((x.h + x.l + x.c) / 3).values
    cv = np.cumsum(v); vw = np.cumsum(v * tp) / np.where(cv > 0, cv, np.nan)
    var = np.cumsum(v * tp ** 2) / np.where(cv > 0, cv, np.nan) - vw ** 2
    end = np.array([int(t.timestamp()) for t in b.ts]) + 60 * S.TF - 60        # last 1-min bar inside each 2-min bar
    j = np.searchsorted(x.time.values, end, side='right') - 1
    b = b.copy(); b['vwap'] = np.where(j >= 0, vw[np.clip(j, 0, None)], np.nan)
    b['vwsd'] = np.where(j >= 0, np.sqrt(np.clip(var[np.clip(j, 0, None)], 0, None)), np.nan)
    return b


def next_level(vals, e, d, atr):
    """distance (pts) to the nearest level in the trade's direction at least 0.5 ATR away; nan if none"""
    dist = (vals - e) * d
    dist = dist[np.isfinite(dist) & (dist >= 0.5 * atr)]
    return float(dist.min()) if len(dist) else np.nan


def family(name):
    """levels of one kind count once in a zone (VWAP and its bands are one element)"""
    if name.startswith('vw'): return 'vwap'
    if name == 'ma': return 'ma'
    if '200' in name: return 'ma200'
    if name.startswith('gex'): return 'gex'
    if name.startswith('r100'): return 'round'
    if name in ('ppoc', 'pvah', 'pval', 'onpoc', 'dpoc', 'dvah', 'dval'): return 'profile'
    return 'highs/lows'                                # pdh pdl onh onl orh orl ibh ibl pclose


def simulate(ses):
    b = S.bars(ses); st = S.state(b)
    if len(b) < 30: return [], b
    o, h, l, c, cc, ch, cl = (b[k].values for k in ('o', 'h', 'l', 'c', 'cc', 'ch', 'cl'))
    hm, n, dtr, dH, dL = b.hm.values, len(b), st['dtr'], st['dH'], st['dL']
    lv = {}                                            # level name -> array over bars
    if VWAP_FROM == 'globex': b = add_globex_vwap(ses, b)          # VWAP + bands from the 18:00 open, not reset at 9:30
    if 'vwap' in LEVELS: lv['vwap'] = np.r_[np.nan, b.vwap.values[:-1]]      # VWAP known at the previous close
    if 'ma' in LEVELS:
        m = _mas.reindex(np.array([int(x.timestamp()) for x in b.ts]) - 120)                  # MAs of the previous 2-min bar
        aw = np.r_[np.nan, b.atr.values[:-1]] * MA_ATR if MA_ATR else np.full(n, np.nan)
        lv['ma'] = np.array([ma_cluster(r, w) for r, w in zip(m.values, aw)])
    for k, v in day_levels(ses).items(): lv[k] = np.full(n, float(v))
    if FULL:                                           # the overnight profile / high / low exist only once the night is over
        night_done = (b.ts >= pd.Timestamp(f'{ses} 09:30', tz='America/New_York')).values
        for k in ('onh', 'onl', 'onpoc'):
            if k in lv: lv[k] = np.where(night_done, lv[k], np.nan)
    lv.update(intraday_levels(ses, b))
    clock = b.hm.values
    if FULL: hm = b.sm.values
    names = list(lv); L = np.array([lv[k] for k in names]) if names else np.zeros((0, n))
    fam = [family(k) for k in names]
    tests = []                                         # active tests: dict(d, lvl, name, t, ext, div)
    trades, pos, nloss = [], None, 0
    sigs = SIGS; ntests = {}

    def close(t, px, why):
        nonlocal pos, nloss
        pnl = pos['real'] + pos['q'] * pos['d'] * (px - pos['e']) - COST; nloss += pnl < 0
        trades.append(dict(session=ses, entry=b.ts[pos['i']], exit=b.ts[t], side=pos['d'], e=pos['e'], risk=pos['risk'],
                           pnl=pnl, R=pnl / pos['risk'], why=why, bars=t - pos['i'], level=pos['level'],
                           lvl=pos['lvl'], kind=pos['kind'], zone=pos['zone'], reason=pos['reason']))
        pos = None

    for t in range(1, n):
        if pos:
            d = pos['d']
            if (d == 1 and l[t] <= pos['stop']) or (d == -1 and h[t] >= pos['stop']):
                close(t, pos['stop'] if (o[t] - pos['stop']) * d > 0 else o[t], 'stop'); continue
            if pos['part'] is not None and pos['q'] == 1 and (h[t] >= pos['part'] if d == 1 else l[t] <= pos['part']):
                pos['real'] = 0.5 * d * (pos['part'] - pos['e']); pos['q'] = 0.5          # half off, rest at breakeven
                pos['stop'] = pos['e'] + d * BE_OFF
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
            near = len({fam[j] for j in np.nonzero(np.abs(L[:, t] - v) <= ZONE_W)[0]})   # how many DIFFERENT families make this zone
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
            elif DELTA == 'any': ok = dtr[t] == d or (x['div'] and dtr[t] != -d and (c[t] - c[x['t']]) * d > 0)
            else: ok = False
            if not ok: continue
            if ALLSIG:                                  # record the signal only (anatomy study), no position
                fl = next((u for u in range(t + 1, n) if dtr[u] == -d), n - 1)          # first bar the delta trend is against
                f0 = next((u for u in range(t + 1, n) if dtr[u] != d), n - 1)            # first bar it is no longer with us
                sigs.append(dict(session=ses, i=t + 1, entry=b.ts[t + 1], side=d, e=o[t + 1], lvl=x['lvl'], ext=x['ext'],
                                 level=x['name'], zone=x['near'], kind=kind, atr=b.atr.values[t], test_bar=b.ts[x['t']],
                                 delta_against=b.ts[fl], delta_not_with=b.ts[f0], vwap=b.vwap.values[t],
                                 ptr=st['ptr'][t], div=x['div'], dslope=(cc[t] - cc[max(0, t - 5)]) * d,
                                 pslope=(c[t] - c[max(0, t - 5)]) * d, vwslope=(b.vwap.values[t] - b.vwap.values[max(0, t - 15)]) * d,
                                 ntest=ntests.get(x['name'], 0), hm=clock[t + 1], dtr0=x['dtr0'],
                                 next_lvl=next_level(L[:, t], o[t + 1], d, b.atr.values[t]),
                                 vwap_dist=(b.vwap.values[t] - o[t + 1]) * d,
                                 orng=(h[:15].max() - l[:15].min()) if t >= 15 else np.nan,
                                 day_move=(c[t] - o[0]) * d, sess_rng=h[:t + 1].max() - l[:t + 1].min()))
                ntests[x['name']] = ntests.get(x['name'], 0) + 1
                tests = [y for y in tests if y is not x]; break
            e = o[t + 1]; stop = x['ext'] - d * (TICK + SBUF); risk = (e - stop) * d
            if risk > CAP or risk <= 0: continue
            risk = max(risk, MINR)
            R = float(EXIT[:-1]) if EXIT.endswith('R') else None
            pos = dict(i=t + 1, d=d, e=e, stop=e - d * risk, risk=risk, tgt=e + d * R * risk if R else None,
                       part=e + d * PART_R * risk if PART_R else None, q=1, real=0.0,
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
