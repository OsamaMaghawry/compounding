"""DPB: delta trend + price pullback entry.

The delta trend (2-min candles, same rules as DSB: STRUCT_MODE=confirm etc.) says the SIDE.
The entry waits for PRICE to pull back against that side and then turn back with it, so the stop
sits just beyond the pullback (a real swing) instead of in the middle of a big candle.

Entry trigger bars: PB_TF=1 (1-min price bars) or 2 (the 2-min bars). Trend for a 1-min bar = the delta trend
of the last COMPLETED 2-min candle (no look-ahead).
SELL (mirror for BUY), flat, delta trend down:
  X  = lowest low since the trend started (or since the last exit)
  pullback = at least one bar after X that did not make a new low
  trigger  = a bar CLOSES below the previous bar's low, after the pullback
  stop     = 1 tick above the highest high of the pullback (bars after X, incl. the trigger bar)
  entry    = next bar's open; skipped if the stop is more than MAX_RISK_PTS away (wait for the next one)
EXIT: stop; delta trend no longer down (at the 2-min close); flat time.
PB_TRAIL=1: while in the trade, every new pullback+trigger in the trade's direction moves the stop to that
pullback's high (only tighter).
"""
import os
import numpy as np, pandas as pd

TICK, COST = 0.25, 0.75
CAP = float(os.environ.get('MAX_RISK_PTS', '50'))
MINR = float(os.environ.get('PB_MINR', '4'))
PB_TF = int(os.environ.get('PB_TF', '1'))           # trigger (price pullback) candles, minutes
TTF = int(os.environ.get('PB_TREND_TF', '2'))      # delta-trend candles, minutes (2 or 5)
ENTRY = os.environ.get('PB_ENTRY', 'close')         # close: next open after the trigger closes; stop: stop order 1 tick beyond the previous bar
TRAIL = os.environ.get('PB_TRAIL', '1') == '1'
DEBUG = os.environ.get('PB_DEBUG') == '1'


def _hm(v, dflt):
    return int(v.split(':')[0]) * 60 + int(v.split(':')[1]) if v else dflt


def simulate_dpb(S, ses):
    flat_hm = _hm(os.environ.get('DSB_FLAT'), 15 * 60 + 55)
    last_hm = _hm(os.environ.get('DSB_LAST'), 15 * 60 + 30)
    b2 = S.bars(ses, TTF)
    if len(b2) < 30 // TTF * 3: return [], None, None
    st = S.state(b2)
    dtr2 = st['dtr']
    if PB_TF != TTF:
        b = S.bars(ses, PB_TF)
        # trend known at the close of trigger bar j = trend of the last trend-TF bar completed by then
        ends = (b.ts + pd.Timedelta(minutes=PB_TF) - pd.Timedelta(minutes=TTF)).values
        idx = np.searchsorted(b2.ts.values, ends, side='right') - 1
        tr = np.where(idx >= 0, dtr2[np.clip(idx, 0, None)], 0)
    else:
        b, tr = b2, dtr2
    o, h, l, c, hm, n = b.o.values, b.h.values, b.l.values, b.c.values, b.hm.values, len(b)
    trades, pos = [], None
    xi = 0                                    # bar of the leg extreme (X) for the current side

    def close(t, px, why):
        nonlocal pos, xi
        pnl = pos['d'] * (px - pos['e']) - COST
        trades.append(dict(entry=b.ts[pos['i']], exit=b.ts[t], side=pos['d'], e=pos['e'], risk=pos['risk'],
                           pnl=pnl, R=pnl / pos['risk'], why=why, bars=t - pos['i'], reason=pos['reason'],
                           stop0=pos['stop0'], stop=pos['stop'], session=ses))
        pos = None; xi = t

    def trigger(t, d):
        """pullback + resume after the leg extreme xi -> returns the pullback stop or None"""
        if t - 1 <= xi: return None
        if d == -1 and c[t] < l[t - 1]: return h[xi + 1:t + 1].max() + TICK
        if d == 1 and c[t] > h[t - 1]: return l[xi + 1:t + 1].min() - TICK
        return None

    for t in range(1, n):
        d = tr[t]
        if tr[t] != tr[t - 1] and pos is None: xi = t        # new trend: the leg starts here
        if pos:
            pd_ = pos['d']
            if (pd_ == 1 and l[t] <= pos['stop']) or (pd_ == -1 and h[t] >= pos['stop']):
                close(t, pos['stop'] if (o[t] - pos['stop']) * pd_ > 0 else o[t], 'stop'); continue
            if tr[t] != pd_:
                close(t, c[t], 'delta trend ended'); continue
            if hm[t] >= flat_hm or t == n - 1:
                close(t, c[t], 'session end'); continue
            # leg extreme in the trade direction, for the trailing stop
            if (pd_ == -1 and l[t] <= l[xi]) or (pd_ == 1 and h[t] >= h[xi]): xi = t
            elif TRAIL:
                s = trigger(t, pd_)
                if s is not None and (s - pos['stop']) * pd_ > 0 and (c[t] - s) * pd_ > 0:
                    pos['stop'] = s; xi = t
            continue
        if d == 0: continue
        if ENTRY == 'stop' and t - 1 > xi and hm[t] <= last_hm and hm[t] < flat_hm and tr[t - 1] == d:
            # order placed at the close of bar t-1: 1 tick beyond its low (sell) / high (buy); stop above the pullback so far
            lvl = l[t - 1] - TICK if d == -1 else h[t - 1] + TICK
            s0 = (h[xi + 1:t].max() + TICK) if d == -1 else (l[xi + 1:t].min() - TICK)
            if (l[t] <= lvl if d == -1 else h[t] >= lvl):
                e = min(o[t], lvl) if d == -1 else max(o[t], lvl)
                risk = (e - s0) * d
                if 0 < risk <= CAP:
                    risk = max(risk, MINR)
                    pos = dict(i=t, d=d, e=e, stop=e - d * risk, stop0=e - d * risk, risk=risk,
                               reason='stop entry, pullback %.0f pts' % abs(s0 - (l[xi] if d == -1 else h[xi])))
                    # same bar: did it also reach the stop? (order of highs/lows unknown -> assume yes, conservative)
                    if (h[t] >= pos['stop'] if d == -1 else l[t] <= pos['stop']):
                        close(t, pos['stop'], 'stop')
                    continue
        # leg extreme for the side we want
        if (d == -1 and l[t] <= l[xi]) or (d == 1 and h[t] >= h[xi]):
            xi = t; continue
        if ENTRY == 'stop': continue
        s = trigger(t, d)
        if s is None or t + 1 >= n or hm[t + 1] > last_hm or hm[t + 1] >= flat_hm: continue
        if DEBUG: print("trig", b.ts[t].strftime("%H:%M"), d, "xi", b.ts[xi].strftime("%H:%M"), "stop", s, "entry", o[t + 1], "risk", (o[t + 1] - s) * d)
        e = o[t + 1]
        risk = (e - s) * d
        if risk > CAP or risk <= 0:
            continue                                         # pullback too big (or price already through it)
        risk = max(risk, MINR)
        pos = dict(i=t + 1, d=d, e=e, stop=e - d * risk, stop0=e - d * risk, risk=risk,
                   reason='pullback %.0f pts, resume' % ((h[xi + 1:t + 1].max() - l[xi]) if d == -1 else (h[xi] - l[xi + 1:t + 1].min())))
    return trades, b, tr


if __name__ == '__main__':
    import orderflow_structure_strategy as S
    rows = []
    for ses in S.SESSIONS:
        tr, _, _ = simulate_dpb(S, ses)
        rows += tr
    t = pd.DataFrame(rows)
    out = os.environ.get('OUT', 'results/orderflow/dpb/dpb')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t.to_csv(out + '_trades.csv', index=False)
    if len(t):
        g = t.groupby('session').pnl.agg(['count', 'sum'])
        print(g.round(2).to_string()); print('TOTAL', len(t), 'trades', round(t.pnl.sum(), 2), 'pts', round(2 * t.pnl.sum(), 2), '$/MNQ')
