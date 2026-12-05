"""Delta + price structure strategy on NQ 5-minute candles, with several take-profit methods.

Structure: orderflow_structure.structure() (3-candle zigzag; HH/HL = up, LH/LL = down,
breaking the last HL/LH flips the trend). Run separately on price and on delta candles.
Everything is known at the bar's close; orders fill at the next bar's open.

ENTRY SETUPS (long shown; shorts are the mirror)
  PULLBACK : price trend UP and delta trend UP, and a new higher low has just been
             confirmed (in price or in delta)  -> buy (trend continuation after a pullback).
  DELTA_LEAD: delta flipped to UP within the last 12 bars (1 hour) and price now flips
             to UP too (price confirms what delta started) -> buy.
STOP: 1 tick below the last confirmed price swing low (the HL). Skipped if the risk is
      over 3 x ATR(14) or under 2 points.

TAKE-PROFIT METHODS (same entries for every method)
  2R        : all out at 2 x risk; stop fixed.
  TRAIL     : no target; stop trails up to each new confirmed price HL (structure trail).
  1R+TRAIL  : 1/2 at 1R, stop to breakeven; rest rides the structure trail.
  ATR       : 1/2 at +1 ATR, 1/4 at +2 ATR, stop to breakeven after the first; runner trails.
  SWING     : 1/2 at the last price swing high (if at least 0.5R away, else 1R); rest trails.
  DELTA     : all out when delta's trend flips against the trade (or the stop).
  DYNAMIC   : 1/2 at 1R, stop to breakeven; runner trails price structure AND leaves early
              if delta's trend flips against the trade (whichever comes first).
One position at a time. Flat by 16:55 ET. Cost 0.75 pt per round trip (1 tick each side +
commission). If a stop and a target are in the same bar, the stop is assumed hit first.
"""
import sys
import numpy as np, pandas as pd
from orderflow_structure import structure

TICK, COST = 0.25, 0.75
import os
DATA = os.environ.get('DATA', 'results/orderflow/nq_flow_1m_4days.csv')
SESSIONS = ['2026-09-28', '2026-09-29', '2026-09-30', '2026-10-01']
TPS = ['2R', 'TRAIL', '1R+TRAIL', 'ATR', 'SWING', 'DELTA', 'DYNAMIC']

df = pd.read_csv(DATA)
df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York')
OUT = os.environ.get('OUT', 'results/orderflow/structure_strategy')
MARKET_HOURS = os.environ.get('MARKET_HOURS') == '1'
TF = int(os.environ.get('TF', '5'))          # candle size in minutes
# RTH_TRADES: structure and delta run from the 18:00 open (no reset), but trades only 9:30-15:30, flat 15:55
RTH_TRADES = os.environ.get('RTH_TRADES') == '1'
# MAX_RISK_PTS: skip a trade if entry-to-stop is more than this many NQ points
# (25 pts = $50 per MNQ / $500 per NQ; 50 pts = $100 / $1,000).  Unset = old 3 x ATR(14) rule.
MAXR = float(os.environ.get('MAX_RISK_PTS', '0'))
# STRUCT_EXIT: extra exit when the structure turns against an open trade (closes at that bar's close)
#   E1 = delta trend turns against the trade      E2 = price confirms a swing against it (LH for a buy, HL for a sell)
#   E3 = price trend turns against the trade      combine with '+', e.g. 'E1+E3'.  Empty = no extra exit.
#   'A&B' = exit only when BOTH have happened (E2 counts if price confirmed an opposing swing any time since entry),
#   e.g. 'E1&E2' or 'E1&E3'.
STRUCT_EXIT = [set(r.split('&')) for r in filter(None, os.environ.get('STRUCT_EXIT', '').split('+'))]
# ENTRY_N1=1: also enter the moment price and delta come to agree, if the latest swing in BOTH already points
#   that way (a LH confirmed in price and in delta within the last 30 minutes for a sell; HL for a buy).
ENTRY_N1 = os.environ.get('ENTRY_N1') == '1'
FLAT, LAST_ENTRY = (15 * 60 + 55, 15 * 60 + 30) if (MARKET_HOURS or RTH_TRADES) else (16 * 60 + 55, 16 * 60 + 30)
# compare in minutes since 18:00 so evening bars (18:00-23:59) are not mistaken for 'after 16:30'
SFLAT, SLAST = (FLAT - 18 * 60) % 1440, (LAST_ENTRY - 18 * 60) % 1440
if 'nq_flow_1m_4days' not in DATA:
    # every Globex session in the file: session date = ET date of trading after 18:00 the day before
    sd = (df.ts + pd.Timedelta(hours=6)).dt.strftime('%Y-%m-%d')
    cnt = sd.value_counts()
    SESSIONS = sorted(d for d in cnt.index if cnt[d] >= 600 and pd.Timestamp(d).weekday() < 5)
    if os.environ.get('ONLY'): SESSIONS = os.environ['ONLY'].split(',')


def bars(session, tf=None):
    tf = tf or TF
    start = (pd.Timestamp(session) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')
    t0 = pd.Timestamp(f'{start} 18:00', tz='America/New_York'); t1 = pd.Timestamp(f'{session} 17:00', tz='America/New_York')
    if MARKET_HOURS:   # market hours only: structure, delta (reset 9:30) and trades all inside 9:30-16:00
        t0 = pd.Timestamp(f'{session} 09:30', tz='America/New_York'); t1 = pd.Timestamp(f'{session} 16:00', tz='America/New_York')
    s = df[(df.ts >= t0) & (df.ts < t1)].sort_values('time').reset_index(drop=True)
    s['d'] = s.buy - s.sell; s['cvd'] = s.d.cumsum(); s['cvd_o'] = s.cvd - s.d
    s['vol'] = s.buy + s.sell; s['pv'] = s.vol * (s.h + s.l + s.c) / 3     # for the session VWAP
    s['cvd_h'] = np.maximum(s.cvd_o + s.hi.fillna(s.d.clip(lower=0)), s[['cvd', 'cvd_o']].max(axis=1))
    s['cvd_l'] = np.minimum(s.cvd_o + s.lo.fillna(s.d.clip(upper=0)), s[['cvd', 'cvd_o']].min(axis=1))
    s['g'] = s.time // (60 * tf)
    b = s.groupby('g').agg(ts=('ts', 'first'), o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'),
                           co=('cvd_o', 'first'), ch=('cvd_h', 'max'), cl=('cvd_l', 'min'), cc=('cvd', 'last'),
                           vol=('vol', 'sum'), pv=('pv', 'sum')).reset_index(drop=True)
    b['vwap'] = b.pv.cumsum() / b.vol.cumsum().replace(0, np.nan)          # from the first bar of the window
    pc = b.c.shift().fillna(b.o)
    b['atr'] = pd.concat([b.h - b.l, (b.h - pc).abs(), (b.l - pc).abs()], axis=1).max(axis=1).rolling(14, min_periods=5).mean()
    b['hm'] = b.ts.dt.hour * 60 + b.ts.dt.minute
    b['sm'] = (b.hm - 18 * 60) % 1440      # minutes since the 18:00 Globex open (evening bars sort first)
    return b


def state(b):
    """Per-bar structure state known at each bar's close."""
    P = structure(b.h.values, b.l.values, b.c.values, b.o.values)
    D = structure(b.ch.values, b.cl.values, b.cc.values, b.co.values)
    n = len(b)
    st = dict(ptr=P[2], dtr=D[2])
    for key, (sw, lab, _) in (('p', P), ('d', D)):
        lastL = np.full(n, np.nan); lastH = np.full(n, np.nan)
        newHL = np.zeros(n, bool); newLH = np.zeros(n, bool)
        L = H = np.nan
        ev = {}
        for (i, conf, px, k), lb in zip(sw, lab):
            ev.setdefault(conf, []).append((px, k, lb))
        for t in range(n):
            for px, k, lb in ev.get(t, []):
                if k == 'L': L = px; newHL[t] |= lb == 'HL'
                else: H = px; newLH[t] |= lb == 'LH'
            lastL[t], lastH[t] = L, H
        st[key + 'L'], st[key + 'H'], st[key + 'newHL'], st[key + 'newLH'] = lastL, lastH, newHL, newLH
    return st


def signals(b, st, setup):
    n = len(b); sig = np.zeros(n, int)
    ptr, dtr = st['ptr'], st['dtr']
    for t in range(1, n):
        if setup == 'PULLBACK':
            if ptr[t] == 1 and dtr[t] == 1 and (st['pnewHL'][t] or st['dnewHL'][t]): sig[t] = 1
            if ptr[t] == -1 and dtr[t] == -1 and (st['pnewLH'][t] or st['dnewLH'][t]): sig[t] = -1
            if ENTRY_N1 and sig[t] == 0:
                for d, k in ((1, 'newHL'), (-1, 'newLH')):
                    agree_now = ptr[t] == d and dtr[t] == d
                    agree_before = ptr[t - 1] == d and dtr[t - 1] == d
                    w = slice(max(0, t - 30 // TF), t + 1)
                    if agree_now and not agree_before and st['p' + k][w].any() and st['d' + k][w].any(): sig[t] = d
        elif setup == 'DELTA_LEAD':
            for d in (1, -1):
                if ptr[t] == d and ptr[t - 1] != d and dtr[t] == d:
                    w = dtr[max(0, t - 60 // TF):t + 1]   # delta flipped within the last hour
                    flipped = np.any((w[1:] == d) & (w[:-1] != d))
                    # delta must have turned first (or on the same bar), within the last hour
                    if flipped: sig[t] = d
    return sig


def simulate(b, st, sig, tp, rth_only=False):
    o, h, l, c = b.o.values, b.h.values, b.l.values, b.c.values
    atr, hm, sm, n = b.atr.values, b.hm.values, b.sm.values, len(b)
    trades, pos = [], None
    for t in range(1, n):
        if pos:
            d = pos['d']
            # structure trail (after the bar before; only tightens)
            if pos['trail']:
                sw = st['pL'][t - 1] - TICK if d == 1 else st['pH'][t - 1] + TICK
                if not np.isnan(sw) and (sw - pos['stop']) * d > 0: pos['stop'] = sw
            if (d == 1 and l[t] <= pos['stop']) or (d == -1 and h[t] >= pos['stop']):
                px = pos['stop'] if (o[t] - pos['stop']) * d > 0 else o[t]
                pos['fills'].append((t, pos['q'], px, 'stop'))
                pos['pnl'] += pos['q'] * d * (px - pos['e']); pos['q'] = 0; pos['why'] = 'stop'
            else:
                for j, (tpx, frac) in enumerate(pos['tg']):
                    if pos['hit'][j] or pos['q'] <= 1e-9: continue
                    if (d == 1 and h[t] >= tpx) or (d == -1 and l[t] <= tpx):
                        q = min(frac, pos['q']); pos['pnl'] += q * d * (tpx - pos['e']); pos['q'] -= q
                        pos['fills'].append((t, q, tpx, 'target'))
                        pos['hit'][j] = True
                        if j == 0 and tp != '2R': pos['stop'] = pos['e'] if (pos['e'] - pos['stop']) * d > 0 else pos['stop']
                        if tp in ('1R+TRAIL', 'ATR', 'SWING', 'DYNAMIC'): pos['trail'] = True
                if pos['q'] > 1e-9:
                    dflip = st['dtr'][t] == -d
                    if st['pnewLH' if d == 1 else 'pnewHL'][t]: pos['e2seen'] = True
                    cond = {'E1': dflip, 'E3': st['ptr'][t] == -d,
                            'E2': st['pnewLH' if d == 1 else 'pnewHL'][t] if all(len(r) == 1 for r in STRUCT_EXIT) else pos.get('e2seen', False)}
                    sx = any(all(cond[k] for k in r) for r in STRUCT_EXIT)
                    if sx:
                        pos['fills'].append((t, pos['q'], c[t], 'close'))
                        pos['pnl'] += pos['q'] * d * (c[t] - pos['e']); pos['q'] = 0; pos['why'] = 'structure exit'
                    elif (tp == 'DELTA' and dflip) or (tp == 'DYNAMIC' and dflip and any(pos['hit'])):
                        pos['fills'].append((t, pos['q'], c[t], 'close'))
                        pos['pnl'] += pos['q'] * d * (c[t] - pos['e']); pos['q'] = 0; pos['why'] = 'delta flip'
                    elif sm[t] >= SFLAT or t == n - 1:
                        pos['fills'].append((t, pos['q'], c[t], 'close'))
                        pos['pnl'] += pos['q'] * d * (c[t] - pos['e']); pos['q'] = 0; pos['why'] = 'session end'
            if pos['q'] <= 1e-9:
                if pos['why'] == 'stop' and any(pos['hit']): pos['why'] = 'stop after TP'
                pos['pnl'] -= COST
                trades.append(dict(entry=b.ts[pos['i']], exit=b.ts[t], side=d, e=pos['e'], risk=pos['risk'],
                                   pnl=pos['pnl'], R=pos['pnl'] / pos['risk'], why=pos['why'],
                                   bars=t - pos['i'],
                                   fills=';'.join(f"{b.time.values[i] if 'time' in b else 0}|{b.ts[i].isoformat()}|{q:.4f}|{px}|{k}" for i, q, px, k in pos['fills'])))
                pos = None
            continue
        # new entry at this bar's open from the previous bar's signal
        d = sig[t - 1]
        if d == 0 or np.isnan(atr[t - 1]) or sm[t] >= SLAST: continue
        if rth_only and not (570 <= hm[t] <= 15 * 60 + 30): continue
        sl = st['pL'][t - 1] if d == 1 else st['pH'][t - 1]
        if np.isnan(sl): continue
        stop = sl - TICK if d == 1 else sl + TICK
        e = o[t]; risk = (e - stop) * d
        if risk < 2 or (risk > MAXR if MAXR else risk > 3 * atr[t - 1]): continue
        a = atr[t - 1]
        if tp == '2R': tg = [(e + d * 2 * risk, 1.0)]
        elif tp in ('1R+TRAIL', 'DYNAMIC'): tg = [(e + d * risk, 0.5)]
        elif tp == 'ATR': tg = [(e + d * a, 0.5), (e + d * 2 * a, 0.25)]
        elif tp == 'SWING':
            sh = st['pH'][t - 1] if d == 1 else st['pL'][t - 1]
            tgt = sh if (not np.isnan(sh) and (sh - e) * d >= 0.5 * risk) else e + d * risk
            tg = [(tgt, 0.5)]
        else: tg = []
        pos = dict(i=t, d=d, e=e, stop=stop, risk=risk, q=1.0, pnl=0.0, tg=tg, hit=[False] * len(tg),
                   trail=(tp == 'TRAIL'), why='', fills=[])
    return trades


def summary(T):
    if not T: return dict(trades=0, pts=0.0, win=np.nan, avgR=np.nan, pf=np.nan, maxDD=0.0)
    p = np.array([x['pnl'] for x in T]); eq = np.cumsum(p)
    g, ls = p[p > 0].sum(), -p[p < 0].sum()
    return dict(trades=len(p), pts=round(p.sum(), 1), win=round((p > 0).mean(), 2),
                avgR=round(np.mean([x['R'] for x in T]), 2), pf=round(g / ls, 2) if ls else np.inf,
                maxDD=round((eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min(), 1))


if __name__ == '__main__':
    B = {s: bars(s) for s in SESSIONS}
    S = {s: state(B[s]) for s in SESSIONS}
    rows, allT = [], []
    for hours in ('GLOBEX', 'RTH'):
        for setup in ('PULLBACK', 'DELTA_LEAD'):
            for tp in TPS:
                T, byday = [], {}
                for s in SESSIONS:
                    tr = simulate(B[s], S[s], signals(B[s], S[s], setup), tp, rth_only=(hours == 'RTH'))
                    for x in tr: x.update(session=s, hours=hours, setup=setup, tp=tp)
                    byday[s[5:]] = round(sum(x['pnl'] for x in tr), 1)
                    if len(SESSIONS) > 6: byday = {}
                    T += tr
                allT += T
                rows.append(dict(hours=hours, setup=setup, tp=tp, **summary(T), **byday))
    R = pd.DataFrame(rows)
    R.to_csv(OUT + '_summary.csv', index=False)
    pd.DataFrame(allT).to_csv(OUT + '_trades.csv', index=False)
    pd.set_option('display.width', 220)
    print(R.to_string(index=False))
    # baseline: price structure alone (no delta), same PULLBACK logic
    print('\nPrice-only baseline (PULLBACK without the delta condition):')
    rows = []
    for hours in ('GLOBEX', 'RTH'):
        for tp in TPS:
            T = []
            for s in SESSIONS:
                st = dict(S[s]); st['dtr'] = st['ptr']; st['dnewHL'] = st['pnewHL']; st['dnewLH'] = st['pnewLH']
                T += simulate(B[s], st, signals(B[s], st, 'PULLBACK'), tp, rth_only=(hours == 'RTH'))
            rows.append(dict(hours=hours, tp=tp, **summary(T)))
    P = pd.DataFrame(rows); print(P.to_string(index=False))
    P.to_csv(OUT + '_price_only.csv', index=False)
