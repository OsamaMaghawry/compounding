"""ONE RULE, read the moment it happens (user, Dec 8, on the 12:26 buy: "we buy at this point after closing the candle").
BUY (sell mirrors), on the major trend:
  1. A confirmed major LOW (the bottom).  Price above VWAP for buys, below for sells.
  2. After it price rises to a FIRST HIGH, then pulls back to a HIGHER LOW (above the bottom). The pullback must be real:
     at least 1/3 of the rise from the bottom to the first high (my number, same as item 12).
  3. A candle CLOSES above the first high -> buy the next candle's open. No waiting for the points to be "confirmed".
  4. (item 14) If delta does not confirm on that candle, skip it and wait for a breakout of a new, higher high.
  5. Delta does the same thing on its own line at that moment: delta bottom, delta first high, delta higher low (real
     pullback, 1/3), and delta now above its first high (no broadening).
  Stop (item 16) beyond the major bottom by 1 pt (away from wicks; reaching it = new structure).
  Item 8 exit: if price turns (high, low, lower high for a long) and a candle closes below that low, close all.
  Item 15: the first high must be >= 1/3 of the major leg into the bottom (price and delta).
  (Old: stop 1 tick below the higher low.) 2 MNQ if <= 37.5 pts, 1 if <= 75, else skip. Contract 1 at 1R, contract 2 at 1.5R or
  a close below the newest confirmed low after entry. One trade per bottom/top. $1.50 per contract round trip."""
import numpy as np, pandas as pd, structure_turn as TU
FEE, TICK = 1.5, .25


def pattern(x_hi, x_lo, a, t, d, retr):
    """Bottom at a (top for d=-1); in (a, t-1]: first high fh, then pullback low pl. Returns (fh, pl) or None."""
    if t - a < 3: return None
    seg = slice(a + 1, t)
    fh = a + 1 + (int(np.argmax(x_hi[seg])) if d == 1 else int(np.argmin(x_lo[seg])))
    if fh >= t - 1: return None
    pl = fh + 1 + (int(np.argmin(x_lo[fh + 1:t])) if d == 1 else int(np.argmax(x_hi[fh + 1:t])))
    base = x_lo[a] if d == 1 else x_hi[a]; peak = x_hi[fh] if d == 1 else x_lo[fh]; back = x_lo[pl] if d == 1 else x_hi[pl]
    rise = (peak - base) * d; pull = (peak - back) * d
    if rise <= 0 or (back - base) * d <= 0 or pull < retr * rise: return None
    return fh, pl


def run(D, size='large', retr=1/3, major=True, stop_top=True, mexit=True, BUF=1.0):
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    n = len(D); mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values
    PM, PI, PJ, DI = TU.prep(D); P = {'small': sorted(PM), 'medium': PI, 'large': PJ}[size]
    used = set(); T = []
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        sig = 0
        for d in (1, -1):
            if (c[t] > vw[t]) != (d == 1): continue
            an = [p for p in P if p[1] == -d and p[2] <= t]
            if not an: continue
            a = an[-1][0]
            if a in used: continue                                                 # one trade per bottom/top
            pt = pattern(h, l, a, t, d, retr)
            if pt is None: continue
            fh, pl = pt; lv = h[fh] if d == 1 else l[fh]
            if (a, fh) in used: continue                                           # this high's breakout was already used or skipped
            if not ((c[t] > lv >= c[t - 1]) if d == 1 else (c[t] < lv <= c[t - 1])): continue   # THE candle that closes beyond the first high
            # delta: same pattern on its own line, bottom = delta extreme around the price bottom
            prev = [p for p in P if p[1] == d and p[0] < a]; a0 = prev[-1][0] if prev else max(a - 60, 0)
            if major:   # item 15: the first high must be a real move of the major leg: >= 1/3 of the leg into the bottom/top
                leg = (h[a0] - l[a]) if d == 1 else (h[a] - l[a0]); mv = (h[fh] - l[a]) if d == 1 else (h[a] - l[fh])
                if leg <= 0 or mv < retr * leg: continue
            da = a0 + (int(np.argmin(cv[a0:fh + 1])) if d == 1 else int(np.argmax(cv[a0:fh + 1])))
            dp = pattern(cv, cv, da, t, d, retr)
            if major and dp is not None:                                            # same for delta on its own line
                db = a0 + (int(np.argmax(cv[a0:da + 1])) if d == 1 else int(np.argmin(cv[a0:da + 1])))
                if abs(cv[dp[0]] - cv[da]) < retr * abs(cv[db] - cv[da]): dp = None
            if dp is None or not ((cv[t] > cv[dp[0]]) if d == 1 else (cv[t] < cv[dp[0]])):
                used.add((a, fh)); continue                     # item 14: delta not confirming on that candle -> skip, wait for a new high's breakout
            stop = (l[pl] - TICK) if d == 1 else (h[pl] + TICK)
            if stop_top:   # item 16: stop away from wicks, where reaching it means a NEW structure: beyond the major bottom/top
                stop = (l[a] - BUF) if d == 1 else (h[a] + BUF)
            if (c[t] - lv) * d > (lv - stop) * d: used.add((a, fh)); continue    # the break candle already ran > 1R: skip it
            sig, A, FH, PL, DF = d, a, fh, pl, dp; break
        if not sig: t += 1; continue
        used.add(A); used.add((A, FH)); e = o[t + 1]; risk = (e - stop) * sig
        q = 2 if 0 < risk <= 37.5 else 1 if 0 < risk <= 75 else 0
        if q == 0: t += 1; continue
        tg = {1: e + sig * risk, 2: e + sig * 1.5 * risk}; legs = {1: None, 2: None} if q == 2 else {2: None}; j = t + 1
        while j < n and any(v is None for v in legs.values()):
            last = mins[j] >= 15 * 60 + 59 or j == n - 1
            for k in list(legs):
                if legs[k] is not None: continue
                if (l[j] <= stop) if sig == 1 else (h[j] >= stop): legs[k] = (j, stop, 'stop')
                elif (h[j] >= tg[k]) if sig == 1 else (l[j] <= tg[k]): legs[k] = (j, tg[k], '1R' if k == 1 else '1.5R')
                elif last: legs[k] = (j, c[j], 'end of day')
            if mexit and j + 1 < n and any(v is None for v in legs.values()):
                # item 8 (manual exit): price turns against us -> low, high, higher low (sell: high, low, lower high... mirrored)
                # and a candle closes beyond that first high -> close everything left at the next open
                if j > t + 2:
                    bb = t + 1 + (int(np.argmax(h[t + 1:j])) if sig == 1 else int(np.argmin(l[t + 1:j])))   # best price since entry
                    rv = pattern(h, l, bb, j, -sig, retr)                                               # then a turn against us
                    if rv is not None and major:   # same size rule (item 15): the turn must be >= 1/3 of the move from the bottom/top to the best price
                        mv_ = (h[bb] - l[A]) if sig == 1 else (h[A] - l[bb]); tn = (h[bb] - l[rv[0]]) if sig == 1 else (h[rv[0]] - l[bb])
                        if tn < retr * mv_: rv = None
                    if rv is not None:
                        lvx = l[rv[0]] if sig == 1 else h[rv[0]]
                        if (c[j] < lvx <= c[j - 1]) if sig == 1 else (c[j] > lvx >= c[j - 1]):
                            for k in legs:
                                if legs[k] is None: legs[k] = (j + 1, o[j + 1], 'structure turned (item 8)')
            if legs.get(2) is None and j + 1 < n:
                ps = [p for p in P if p[1] == -sig and p[0] > t and p[2] <= j - 1]
                if ps and ((c[j] < l[ps[-1][0]]) if sig == 1 else (c[j] > h[ps[-1][0]])): legs[2] = (j + 1, o[j + 1], 'structure broke')
            j += 1
        for k, (xj, px, why) in legs.items():
            T.append(dict(entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q, leg=k,
                          exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * sig * 2 - FEE, 2), signal_time=D.ts[t],
                          bottom_time=D.ts[A], first_high_time=D.ts[FH], first_high=h[FH] if sig == 1 else l[FH],
                          higher_low_time=D.ts[PL], higher_low=l[PL] if sig == 1 else h[PL]))
        t = max(t + 1, max(v[0] for v in legs.values()) + 1)
    return pd.DataFrame(T)


if __name__ == '__main__':
    import structure_comp as S, sys
    day = sys.argv[1] if len(sys.argv) > 1 else '2026-06-01'
    D = S.all_days()[day]; T = run(D); T.to_csv(f'results/structure_5s/one/trades_{day}_large_live.csv', index=False)
    g = T.groupby('entry').agg(side=('side', 'first'), px=('entry_px', 'first'), risk=('risk_pts', 'first'), usd=('usd', 'sum'), how=('why', lambda s: '/'.join(s)),
                               fh=('first_high', 'first'), fht=('first_high_time', 'first'), hl=('higher_low', 'first')).reset_index()
    g['vwap'] = [round(g.px[j] - D.vwap.values[int(np.searchsorted(D.ts.values, e.to_datetime64()))], 1) for j, e in enumerate(g.entry)]
    for k in ('entry', 'fht'): g[k] = pd.to_datetime(g[k]).dt.tz_convert('America/New_York').dt.strftime('%H:%M:%S')
    print(len(g), 'trades', f'{(g.usd > 0).mean():.0%}', round(g.usd.sum())); print(g.to_string(index=False))
