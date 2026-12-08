"""ONE RULE (user, Dec 8): 5-second market structure. Up = higher highs + higher lows -> buy (above VWAP).
Down = lower highs + lower lows -> sell (below VWAP). Enter when the structure confirms, exit when it breaks.
BUY (mirror for SELL), using confirmed swing points of one size (small / medium / large; calibrated, not a rule):
  ENTRY  the last swing low is a HIGHER LOW (or equal within 1 pt) than the swing low before it, and a candle closes
         above the last swing high -> a higher high is printing: structure is up (whether it just turned or continues).
         Price above VWAP. Delta in its own up-structure: its last swing low higher than the one before, and delta
         now above its last swing high. Buy the next candle's open.
  STOP   1 tick below that higher low. 2 MNQ if risk <= 37.5 pts, 1 MNQ if <= 75, else skip.
  EXIT   contract 1 at 1R. Contract 2 at 1.5R, or earlier when the structure breaks: a close below the newest higher
         low formed after entry (out at next open).
One trade per swing high broken. Entries 9:30-15:50, flat 15:59. $1.50 per contract round trip."""
import numpy as np, pandas as pd, structure_turn as TU
FEE, TICK, EQ = 1.5, .25, 1.0


def run(D, size='medium', late=True, dsame=True, dretr=1/3):
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    n = len(D); mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values
    PM, PI, PJ, DI = TU.prep(D); P = {'small': sorted(PM), 'medium': PI, 'large': PJ}[size]
    DM = TU.ST.minor_known(cv, cv, np.zeros(n, bool)); DP = {'small': sorted(DM), 'medium': DI, 'large': sorted(TU.ST.upper_known(DI, cv, cv))}[size]
    used = set(); T = []
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        sig = 0
        for d in (1, -1):
            if (c[t] > vw[t]) != (d == 1): continue
            hs = [p for p in P if p[1] == d and p[2] <= t]; ls = [p for p in P if p[1] == -d and p[2] <= t]
            if not hs or len(ls) < 2: continue
            H = hs[-1][0]; L1, L0 = ls[-1][0], ls[-2][0]
            if H in used or L1 > H and False: continue
            lv = h[H] if d == 1 else l[H]
            hl = (l[L1] >= l[L0] - EQ) if d == 1 else (h[L1] <= h[L0] + EQ)          # higher low (or double bottom)
            if not hl: continue
            fresh = (c[t] > lv >= c[t - 1]) if d == 1 else (c[t] < lv <= c[t - 1])
            if not fresh:
                # AGREED_RULES item 10 (user OK Dec 8): the points are only seen ~20-50 s after they print. If the close
                # beyond the first low already happened after the lower/higher high printed, enter now when the points
                # become visible, unless price already ran more than 1R (break level to stop) past the break level.
                if not late or H > L1 or max(hs[-1][2], ls[-1][2]) != t: continue
                lo_k = (l[L1] - TICK) if d == 1 else (h[L1] + TICK)
                past = (c[L1:t + 1] > lv) if d == 1 else (c[L1:t + 1] < lv)
                if not past.any() or not ((c[t] > lv) if d == 1 else (c[t] < lv)): continue
                if (c[t] - lv) * d > (lv - lo_k) * d: continue
            if dsame:
                # AGREED_RULES item 11 (user Dec 8): delta does the SAME pattern as price, read on the same swings:
                # delta top (around the price top), delta first low (lowest delta between the price top and the price
                # lower high), delta lower high after it (below the delta top), and delta now below its first low. Sell; buy mirrors.
                a_ = ls[-2][0] if len(ls) >= 2 and ls[-2][0] < L0 else max(L0 - 60, 0)
                top = cv[a_:H + 1].max() if d == -1 else cv[a_:H + 1].min()
                f = L0 + (int(np.argmin(cv[L0:L1 + 1])) if d == -1 else int(np.argmax(cv[L0:L1 + 1])))
                bounce = cv[f + 1:t + 1].max() if d == -1 else cv[f + 1:t + 1].min()
                if f >= t: continue
                if not ((bounce < top and cv[t] < cv[f]) if d == -1 else (bounce > top and cv[t] > cv[f])): continue
                # item 12 (user Dec 8): no broadening (delta high, then straight to a lower low). The delta lower high must be a
                # real bounce: at least dretr (1/3, my number) of the delta drop from its top to its first low.
                if (bounce - cv[f]) < dretr * (top - cv[f]) if d == -1 else (cv[f] - bounce) < dretr * (cv[f] - top): continue
                sig, Hk, Lk = d, H, L1; break
            dl = [p for p in DP if p[1] == -d and p[2] <= t][-2:]; dh = [p for p in DP if p[1] == d and p[2] <= t]
            if len(dl) < 2 or not dh: continue
            if not (((cv[dl[1][0]] > cv[dl[0][0]]) and cv[t] > cv[dh[-1][0]]) if d == 1 else ((cv[dl[1][0]] < cv[dl[0][0]]) and cv[t] < cv[dh[-1][0]])): continue
            sig, Hk, Lk = d, H, L1; break
        if not sig: t += 1; continue
        used.add(Hk); stop = (l[Lk] - TICK) if sig == 1 else (h[Lk] + TICK); e = o[t + 1]; risk = (e - stop) * sig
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
            if legs.get(2) is None and j + 1 < n:                          # structure break against contract 2
                ps = [p for p in P if p[1] == -sig and p[0] > t and p[2] <= j - 1]
                if ps and ((c[j] < l[ps[-1][0]]) if sig == 1 else (c[j] > h[ps[-1][0]])): legs[2] = (j + 1, o[j + 1], 'structure broke')
            j += 1
        for k, (xj, px, why) in legs.items():
            T.append(dict(entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q, leg=k,
                          exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * sig * 2 - FEE, 2), swing_high_time=D.ts[Hk], swing_high=h[Hk] if sig == 1 else l[Hk],
                          higher_low_time=D.ts[Lk], higher_low=l[Lk] if sig == 1 else h[Lk], signal_time=D.ts[t]))
        t = max(t + 1, max(v[0] for v in legs.values()) + 1)
    return pd.DataFrame(T)


if __name__ == '__main__':
    import structure_comp as S, os
    OUT = 'results/structure_5s/one/'; os.makedirs(OUT, exist_ok=True)
    D = S.all_days()['2026-06-01']
    hand = [('09:53', 'short', 261), ('10:49', 'long', 148), ('12:54', 'long', 99), ('13:41', 'long', 112), ('14:51', 'short', -13), ('15:50', 'short', 21)]
    for size in ('small', 'medium', 'large'):
        T = run(D, size); T.to_csv(OUT + f'trades_2026-06-01_{size}.csv', index=False)
        g = T.groupby('entry').agg(side=('side', 'first'), risk=('risk_pts', 'first'), q=('contracts', 'first'), usd=('usd', 'sum'), how=('why', lambda s: '/'.join(s))).reset_index()
        m = []
        for tm, sd, u in hand:
            ht = pd.Timestamp(f'2026-06-01 {tm}', tz='America/New_York')
            near = g[(g.side == sd) & ((g.entry - ht).abs() <= pd.Timedelta(minutes=5))]
            m.append(f"{tm} {sd} (you {u:+}): " + (f"ours {near.entry.iloc[0]:%H:%M:%S} {near.usd.iloc[0]:+.0f}" if len(near) else 'not taken'))
        print(f'\n=== swing size {size}: {len(g)} trades, {(g.usd > 0).mean():.0%} win, {g.usd.sum():+,.0f}')
        print('\n'.join(m))
        if size == 'medium': print(g.assign(entry=g.entry.dt.strftime('%H:%M:%S')).to_string(index=False))
