"""DSB: delta structure-break model (what the user marks by eye on the delta panel).

Signals come from CUMULATIVE DELTA structure (2-min candles, 3-candle swings, the same
structure() used everywhere). Price only blocks a trade when its own trend points the other way.

ENTRY (flat, at the next bar's open after the signal bar closes) for direction d:
  delta trend == d, price trend != -d (up / none is fine for a long), and one of:
    a) delta trend just turned to d (delta broke its last swing against the old trend)
    b) price just stopped disagreeing while delta is still d
    c) delta closes beyond its last swing in the trend direction (break of structure),
       e.g. after a stop-out, while delta still trends d
EXIT: delta trend turns against the trade (delta breaks its last swing low for a long /
      high for a short) -> out at that bar's close; reverse right away if price allows.
      Protective stop: 1 tick beyond price's last swing low/high, capped at MAX_RISK_PTS
      (never skips a trade, the stop is just pulled in to the cap). Flat at 15:55.
"""
import os, sys
import numpy as np, pandas as pd

TICK, COST = 0.25, 0.75
CAP = float(os.environ.get('MAX_RISK_PTS', '50'))     # 0 = no cap (stop at price's last swing, however far)
PRICE_VETO = os.environ.get('DSB_PRICE', '1') == '1'  # 0 = delta only
# DSB_PFILT: price filter on entries.  veto  = price trend must not point the other way (same as DSB_PRICE=1)
#   agree = price trend must point the SAME way as delta (entry also when price comes into line while delta trends)
#   vwap  = buy only above the session VWAP, sell only below it
PFILT = os.environ.get('DSB_PFILT', 'veto' if PRICE_VETO else '')
TPR = float(os.environ.get('DSB_TP', '0'))             # >0: take profit at TPR x risk, then re-enter on the next delta break
FIXED = float(os.environ.get('DSB_FIXED', '0'))        # >0: fixed stop of this many points instead of the price swing
# DSB_STOP=atr: stop at price's last swing only if price already follows (price trend == trade side) and the
#   swing gives 4..CAP pts of risk; otherwise (delta early, price not following) stop = DSB_ATRK x ATR(14).
#   Then, when price confirms a NEW swing in the trade's direction (a swing low for a buy), the stop moves
#   1 tick beyond it (never further than CAP from entry). DSB_TRAIL=all: keep moving to every new swing
#   (only ever tightening); DSB_TRAIL=once: only the first swing after an ATR stop.
STOPMODE = os.environ.get('DSB_STOP', 'swing')
ATRK = float(os.environ.get('DSB_ATRK', '1.5'))
TRAIL = os.environ.get('DSB_TRAIL', 'once')
MINR = 4.0
# DSB_REENTRY=1: flat inside a delta trend (e.g. after a stop) -> re-enter when delta CLOSES at a new extreme
#   for that trend (a new lowest close since the downtrend began, for a sell).
REENTRY = os.environ.get('DSB_REENTRY') == '1'
# DSB_REENTRY=2: after a STOP, still in the same delta trend -> re-enter when delta CLOSES beyond the most extreme
#   delta close since the stop (lowest for a sell), after at least one candle that did not (a pause).
REENTRY2 = os.environ.get('DSB_REENTRY') == '2'
# ---- exits after entry ----
# DSB_BE=1      : once the trade has gone +1R (risk) in favour, the stop moves to entry + 1 tick (breakeven)
# DSB_PART=1    : take HALF off at +1R (or 2 = at +2R); the rest runs on the normal exits
# DSB_MA=21     : delta moving average (on the same candles); DSB_MA_EXIT=full -> exit when delta CLOSES back
#                 through it against the trade; half -> take half off there (once), the rest runs
BE_R = float(os.environ.get('DSB_BE', '0'))
PART_R = float(os.environ.get('DSB_PART', '0'))
MA_N = int(os.environ.get('DSB_MA', '0'))
MA_EXIT = os.environ.get('DSB_MA_EXIT', 'full')
# ---- drawdown control (per day) ----
# DSB_DAYSTOP=2 : no new trades after 2 losing trades that day;  DSB_DAYLOSS=60 : no new trades once the day is -60 pts
DAY_N = int(os.environ.get('DSB_DAYSTOP', '0'))
DAY_LOSS = float(os.environ.get('DSB_DAYLOSS', '0'))
# ---- entry ----
# DSB_ENTRY=pullback : after the signal, wait for PRICE to pull back and turn (a candle closing beyond the previous
#   candle's low for a sell, after at least one candle without a new low); stop 1 tick beyond the pullback; entry
#   next open; skipped (keep waiting) if the stop is more than MAX_RISK_PTS away; cancelled if delta trend ends.
ENTRY_PB = os.environ.get('DSB_ENTRY') == 'pullback'


def _hm(v, dflt):
    return int(v.split(':')[0]) * 60 + int(v.split(':')[1]) if v else dflt


def simulate_dsb(b, st, flat_hm=None, last_hm=None):
    # DSB_LAST=10:30 -> no new trades after 10:30;  DSB_FLAT=10:30 -> everything closed at 10:30
    full = os.environ.get('MARKET_HOURS') != '1'      # full Globex session 18:00 -> 17:00: times compared as minutes since 18:00
    flat_hm = flat_hm or _hm(os.environ.get('DSB_FLAT'), (16 if full else 15) * 60 + 55)
    last_hm = last_hm or _hm(os.environ.get('DSB_LAST'), 16 * 60 + 45 if full else 15 * 60 + 30)
    o, h, l, c, cc = b.o.values, b.h.values, b.l.values, b.c.values, b.cc.values
    hm, n = b.hm.values, len(b)
    if full:
        hm = b.sm.values; flat_hm = (flat_hm - 18 * 60) % 1440; last_hm = (last_hm - 18 * 60) % 1440
    ptr, dtr, dH, dL = st['ptr'], st['dtr'], st['dH'], st['dL']
    vw = b.vwap.values if 'vwap' in b else c
    trades, pos = [], None

    day = dict(nloss=0, pnl=0.0)

    def close(t, px, why):
        nonlocal pos
        pnl = pos['real'] + pos['q'] * pos['d'] * (px - pos['e']) - COST
        day['pnl'] += pnl; day['nloss'] += pnl < 0
        trades.append(dict(entry=b.ts[pos['i']], exit=b.ts[t], side=pos['d'], e=pos['e'], risk=pos['risk'],
                           pnl=pnl, R=pnl / pos['risk'], why=why, bars=t - pos['i'], reason=pos['reason'],
                           fills=f"0|{b.ts[t].isoformat()}|1.0000|{px}|{why}"))
        if why == 'stop': stopinfo.update(t=t, d=pos['d'], x=cc[t], xbar=t)
        pos = None

    stopinfo = dict(t=-1, d=0, x=np.nan, xbar=-1)

    def signal(t):
        for d in (1, -1):
            if dtr[t] != d: continue
            if PFILT == 'veto' and ptr[t] == -d: continue
            if PFILT == 'agree' and ptr[t] != d: continue
            if PFILT == 'vwap' and not ((c[t] - vw[t]) * d > 0): continue
            if dtr[t - 1] != d: return d, 'delta trend turned'
            if PFILT == 'veto' and ptr[t - 1] == -d: return d, 'price stopped disagreeing'
            if PFILT == 'agree' and ptr[t - 1] != d: return d, 'price trend joined delta'
            if PFILT == 'vwap' and not ((c[t - 1] - vw[t - 1]) * d > 0): return d, 'price crossed VWAP with delta'
            if REENTRY2 and stopinfo['d'] == d and stopinfo['t'] > tstart[0] and t > stopinfo['t'] + 1 \
                    and (cc[t] - stopinfo['x']) * d > 0 and stopinfo['xbar'] < t - 1:
                return d, 'trend continues after stop (re-entry)'
            if REENTRY and t > tstart[0] and (cc[t] - prevx[0]) * d > 0:
                return d, 'delta new trend extreme (re-entry)'
            lv = dH[t - 1] if d == 1 else dL[t - 1]
            if not np.isnan(lv) and (cc[t] - lv) * d > 0 and (cc[t - 1] - lv) * d <= 0:
                return d, 'delta broke its last swing'
        return 0, ''

    atr = b.atr.values
    ma = pd.Series(cc).rolling(MA_N).mean().values if MA_N else None
    arm = None
    xt = np.nan; tstart = [0]; prevx = [np.nan]
    reset_at = _hm(os.environ.get('DSB_DAYRESET'), None)          # e.g. 9:30: loss counter starts again for the NY session
    if reset_at is not None and full: reset_at = (reset_at - 18 * 60) % 1440
    for t in range(1, n):
        if reset_at is not None and hm[t - 1] < reset_at <= hm[t]: day.update(nloss=0, pnl=0.0)
        # extreme delta CLOSE since the current delta trend began (for DSB_REENTRY); prevx = extreme before bar t
        if dtr[t] != dtr[t - 1]: xt = np.nan; tstart[0] = t
        prevx[0] = xt
        # extreme delta close since the last stop, through bar t-1 (for DSB_REENTRY=2)
        if stopinfo['d'] and t - 1 > stopinfo['t'] and (cc[t - 1] - stopinfo['x']) * stopinfo['d'] > 0:
            stopinfo['x'] = cc[t - 1]; stopinfo['xbar'] = t - 1
        if dtr[t] in (1, -1):
            xt = cc[t] if np.isnan(xt) else (max(xt, cc[t]) if dtr[t] == 1 else min(xt, cc[t]))
        if pos:
            d = pos['d']
            if STOPMODE == 'atr' and t > pos['i']:
                sw = st['pL'][t - 1] if d == 1 else st['pH'][t - 1]
                if not np.isnan(sw) and sw != pos['sw0'] and (pos['atr_stop'] or TRAIL == 'all'):
                    ns = sw - TICK if d == 1 else sw + TICK
                    ns = ns if (pos['e'] - ns) * d <= CAP else pos['e'] - d * CAP
                    if (ns - o[t]) * d < 0 and (TRAIL == 'once' or (ns - pos['stop']) * d > 0):
                        pos['stop'] = ns; pos['atr_stop'] = False; pos['sw0'] = sw
            if (d == 1 and l[t] <= pos['stop']) or (d == -1 and h[t] >= pos['stop']):
                close(t, pos['stop'] if (o[t] - pos['stop']) * d > 0 else o[t], 'stop')
            elif PART_R and pos['q'] == 1 and ((h[t] if d == 1 else l[t]) - pos['e']) * d >= PART_R * pos['risk']:
                pos['real'] += 0.5 * PART_R * pos['risk']; pos['q'] = 0.5          # half off at +PART_R
                if dtr[t] != d: close(t, c[t], 'delta broke structure')
            elif MA_N and not np.isnan(ma[t]) and (cc[t] - ma[t]) * d < 0 and (cc[t - 1] - ma[t - 1]) * d >= 0 \
                    and (MA_EXIT == 'full' or pos['q'] == 1):
                if MA_EXIT == 'full': close(t, c[t], 'delta crossed MA')
                else:
                    pos['real'] += 0.5 * d * (c[t] - pos['e']); pos['q'] = 0.5
                    if dtr[t] != d: close(t, c[t], 'delta broke structure')
            elif pos.get('tgt') and ((d == 1 and h[t] >= pos['tgt']) or (d == -1 and l[t] <= pos['tgt'])):
                close(t, pos['tgt'], 'target')
            elif dtr[t] != d:
                close(t, c[t], 'delta broke structure')
            elif hm[t] >= flat_hm or t == n - 1:
                close(t, c[t], 'session end')
            if pos and BE_R and ((h[t] if d == 1 else l[t]) - pos['e']) * d >= BE_R * pos['risk']:
                be = pos['e'] + d * TICK                                             # breakeven from the next bar
                if (be - pos['stop']) * d > 0: pos['stop'] = be
        if pos is None and arm and (dtr[t] != arm['d'] or (PFILT == 'veto' and ptr[t] == -arm['d'])): arm = None
        blocked = (DAY_N and day['nloss'] >= DAY_N) or (DAY_LOSS and day['pnl'] <= -DAY_LOSS)
        if pos is None and arm and not blocked and t + 1 < n and hm[t + 1] <= last_hm:
            ad, xi = arm['d'], arm['xi']
            if (l[t] <= l[xi]) if ad == -1 else (h[t] >= h[xi]): arm['xi'] = t
            elif t - 1 > xi and ((c[t] < l[t - 1]) if ad == -1 else (c[t] > h[t - 1])):
                s = (h[xi + 1:t + 1].max() + TICK) if ad == -1 else (l[xi + 1:t + 1].min() - TICK)
                e = o[t + 1]; risk = (e - s) * ad
                if 0 < risk <= CAP:
                    risk = max(risk, MINR)
                    pos = dict(i=t + 1, d=ad, e=e, stop=e - ad * risk, risk=risk, reason=arm['why'] + ' + pullback',
                               atr_stop=False, sw0=st['pL'][t] if ad == 1 else st['pH'][t], q=1.0, real=0.0,
                               tgt=e + ad * TPR * risk if TPR else None)
                    arm = None
            continue
        if pos is None and not blocked and t + 1 < n and hm[t + 1] <= last_hm:
            d, why = signal(t)
            if d and ENTRY_PB:
                arm = dict(d=d, xi=t, why=why); continue
            if d:
                e = o[t + 1]
                sl = st['pL'][t] - TICK if d == 1 else st['pH'][t] + TICK
                risk = (e - sl) * d if not np.isnan(sl) else (CAP or 50)
                risk = max(risk, MINR)
                if CAP: risk = min(risk, CAP)
                if FIXED: risk = FIXED
                atr_stop = False
                if STOPMODE == 'atr':
                    swing_ok = (ptr[t] == d or os.environ.get('DSB_SWING_ANY') == '1') and not np.isnan(sl) and MINR <= (e - sl) * d <= CAP
                    if not swing_ok:
                        a = atr[t] if not np.isnan(atr[t]) else 20.0
                        risk = min(max(ATRK * a, MINR), CAP); atr_stop = True; why += ' (ATR stop)'
                pos = dict(i=t + 1, d=d, e=e, stop=e - d * risk, risk=risk, reason=why, atr_stop=atr_stop, q=1.0, real=0.0,
                           sw0=st['pL'][t] if d == 1 else st['pH'][t],
                           tgt=e + d * TPR * risk if TPR else None)
                # the entry bar itself is checked on the next loop pass (t+1)
    return trades


if __name__ == '__main__':
    # usage: MARKET_HOURS=1 TF=2 DATA=... ONLY=d1,d2 OUT=prefix python3 orderflow_delta_break.py
    import orderflow_structure_strategy as S
    rows = []
    for ses in S.SESSIONS:
        b = S.bars(ses)
        if len(b) < 30: continue
        st = S.state(b)
        for tr in simulate_dsb(b, st):
            tr['session'] = ses; rows.append(tr)
    t = pd.DataFrame(rows)
    out = os.environ.get('OUT', 'results/orderflow/dsb/dsb')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t.to_csv(out + '_trades.csv', index=False)
    if len(t):
        g = t.groupby('session').pnl.agg(['count', 'sum'])
        print(g.round(2).to_string()); print('TOTAL', len(t), 'trades', round(t.pnl.sum(), 2), 'pts', round(2 * t.pnl.sum(), 2), '$/MNQ')
