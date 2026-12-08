"""Structure strategy on the 5-second chart (user, Dec 8), June 1-2 2026, NY session 9:30-16:00.
Turning points = structure_levels.py (minor = every turn; intermediate = swing of the minors). Each point carries the
candle when it became KNOWN, and the strategy only uses points known at that moment.
SHORT (only when the candle closes BELOW VWAP):
  price made a lower high (or a double top: within 1 pt of the previous minor high), then a candle closes below the minor
  low before that high = lower low.  Delta confirms: delta's own last minor high is lower than its previous one.
  Entry next candle's open. Stop 1 tick above the lower high.  LONG = mirror, only ABOVE VWAP.
SIZE  MNQ ($2/pt). Risk $100-150: stop <= 37.5 pts -> 2 MNQ, 37.5-75 pts -> 1 MNQ, wider -> skip.
EXITS contract 1: 1R target.  contract 2 (three versions): 1.5R target | minor break (trail the stop to the last minor
      high/low formed after entry) | intermediate break (same with intermediate points).  1 position at a time, flat 15:59.
COST  $1.50 per contract round trip.  Fills: if stop and target are both inside one candle, the stop counts."""
import numpy as np, pandas as pd
import structure_levels as SL
OUT = 'results/structure_5s/trades/'; import os; os.makedirs(OUT, exist_ok=True)
FEE, TICK = 1.5, .25


def minor_known(hi, lo, first_low):
    n = len(hi); P = []
    for i in range(1, n - 1):
        isH = hi[i] > hi[i - 1] and hi[i] >= hi[i + 1]; isL = lo[i] < lo[i - 1] and lo[i] <= lo[i + 1]
        if isH and isL: P += [(i, 1, i + 1), (i, -1, i + 1)] if not first_low[i] else [(i, -1, i + 1), (i, 1, i + 1)]
        elif isH: P.append((i, 1, i + 1))
        elif isL: P.append((i, -1, i + 1))
    return alt(P, hi, lo)


def alt(P, hi, lo):
    out = []
    for i, k, kn in P:
        if out and out[-1][1] == k:
            j0 = out[-1][0]
            if i - j0 >= 2:
                m = j0 + 1 + (int(np.argmin(lo[j0 + 1:i])) if k == 1 else int(np.argmax(hi[j0 + 1:i])))
                out.append((m, -k, kn))
            else:
                if (k == 1 and hi[i] > hi[out[-1][0]]) or (k == -1 and lo[i] < lo[out[-1][0]]): out[-1] = (i, k, kn)
                continue
        out.append((i, k, kn))
    return out


def upper_known(P, hi, lo):
    Q = []
    for k, v in ((1, hi), (-1, lo)):
        S = [p for p in P if p[1] == k]
        for a in range(1, len(S) - 1):
            x, y, z = v[S[a - 1][0]], v[S[a][0]], v[S[a + 1][0]]
            if (k == 1 and y > x and y >= z) or (k == -1 and y < x and y <= z): Q.append((S[a][0], k, max(S[a][2], S[a + 1][2])))
    Q.sort(key=lambda q: (q[2], q[0]))                 # in the order they became known
    Q2 = sorted(Q); return alt(Q2, hi, lo)


def known(P, t):  # points known at the close of candle t, in time order
    return [p for p in P if p[2] <= t]


def run(D, ex2):
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values
    PM = minor_known(h, l, (D.c < D.o).values); PI = upper_known(PM, h, l); DM = minor_known(cv, cv, np.zeros(len(cv), bool))
    PM_kn = np.array([p[2] for p in PM]); DM_kn = np.array([p[2] for p in DM])
    T = []; t = 0; n = len(D)
    start = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]; t = start
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        pm = PM[:np.searchsorted(PM_kn, t, 'right')]; dm = DM[:np.searchsorted(DM_kn, t, 'right')]
        sig = 0
        for d in (-1, 1):
            if (c[t] < vw[t]) != (d == -1): continue
            ext = [p for p in pm if p[1] == -d][-2:]       # the last two highs (short) / lows (long)
            if len(ext) < 2: continue
            v = h if d == -1 else l
            x1, x2 = v[ext[0][0]], v[ext[1][0]]
            if not ((x2 <= x1 + 1) if d == -1 else (x2 >= x1 - 1)): continue      # lower high / double top (mirror)
            piv = [p for p in pm if p[1] == d and p[0] < ext[1][0]]
            if not piv: continue
            lvl = (l if d == -1 else h)[piv[-1][0]]                               # the low before the lower high
            if not ((c[t] < lvl <= c[t - 1] + 0) if d == -1 else (c[t] > lvl >= c[t - 1])): continue  # closes through it now
            dx = [p for p in dm if p[1] == -d][-2:]
            if len(dx) < 2 or not ((cv[dx[1][0]] < cv[dx[0][0]]) if d == -1 else (cv[dx[1][0]] > cv[dx[0][0]])): continue
            sig = d; stop = x2 - d * TICK; swing_i = ext[1][0]; break
        if not sig: t += 1; continue
        e = o[t + 1]; risk = (stop - e) * sig * -1
        if risk <= 0: t += 1; continue
        q = 2 if risk <= 37.5 else 1 if risk <= 75 else 0
        if q == 0: t += 1; continue
        tp1, tp2 = e + sig * risk, e + sig * 1.5 * risk
        legs = {1: None, 2: None} if q == 2 else {2: None}
        st2 = stop; j = t + 1
        while j < n and any(v is None for v in legs.values()):
            # structure trail for contract 2
            if ex2 in ('minor', 'int'):
                src = PM if ex2 == 'minor' else PI
                fresh = [p for p in src if p[1] == -sig and p[2] < j and p[0] > t]        # highs (short) formed after entry
                if fresh: st2 = min(st2, h[fresh[-1][0]] + TICK) if sig == -1 else max(st2, l[fresh[-1][0]] - TICK)
            last = mins[j] >= 15 * 60 + 59 or j == n - 1
            for k_ in list(legs):
                if legs[k_] is not None: continue
                st = stop if k_ == 1 else st2
                hit_s = (h[j] >= st) if sig == -1 else (l[j] <= st)
                tgt = tp1 if k_ == 1 else (tp2 if ex2 == '1.5R' else None)
                hit_t = tgt is not None and ((l[j] <= tgt) if sig == -1 else (h[j] >= tgt))
                if hit_s: px = o[j] if (o[j] - st) * sig < 0 and j > t + 1 else st; legs[k_] = (j, px, 'stop' if st == stop else 'structure')
                elif hit_t: legs[k_] = (j, tgt, 'target')
                elif last: legs[k_] = (j, c[j], 'time')
            j += 1
        for k_, (xj, px, why) in legs.items():
            T.append(dict(entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q,
                          leg=k_, exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * sig * 2 - FEE, 2), swing_time=D.ts[swing_i]))
        t = max(v[0] for v in legs.values()) + 1
    return pd.DataFrame(T)


if __name__ == '__main__':
    B = pd.read_csv('results/structure_5s/nq_5s_2026-06-01_02.csv.gz'); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
    B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str); res = []
    for ex2 in ('1.5R', 'minor', 'int'):
        for day in ('2026-06-01', '2026-06-02'):
            D = B[B.gday == day].reset_index(drop=True); T = run(D, ex2)
            T.to_csv(OUT + f'trades_{day}_{ex2}.csv', index=False)
            g = T.groupby('entry').usd.sum() if len(T) else pd.Series(dtype=float)
            res.append(dict(contract2=ex2, day=day, trades=len(g), win=f'{(g > 0).mean():.0%}' if len(g) else '-', usd=round(T.usd.sum()) if len(T) else 0,
                            leg1_usd=round(T[T.leg == 1].usd.sum()) if len(T) else 0, leg2_usd=round(T[T.leg == 2].usd.sum()) if len(T) else 0,
                            avg_risk_pts=round(T.drop_duplicates('entry').risk_pts.mean(), 1) if len(T) else 0, worst_trade=round(g.min()) if len(g) else 0,
                            best_trade=round(g.max()) if len(g) else 0, max_dd=round((g.cumsum().cummax().clip(lower=0) - g.cumsum()).max()) if len(g) else 0))
    R = pd.DataFrame(res); R.to_csv(OUT + 'summary.csv', index=False); pd.set_option('display.width', 250); print(R.to_string(index=False))


def run2(D, ex2, setup='int'):
    """INTERMEDIATE setup, MINOR entry.  SHORT: below VWAP, the last intermediate high is a lower high or double top
    (<= previous intermediate high + 1 pt) and delta's last intermediate high is lower than its previous one.
    Entry: after that intermediate high, a candle closes below the last minor low (minor break), price still under the high.
    Stop 1 tick above the intermediate high. One entry per intermediate high. LONG mirror above VWAP."""
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values; n = len(D)
    PM = minor_known(h, l, (D.c < D.o).values); PI = upper_known(PM, h, l)
    DM = minor_known(cv, cv, np.zeros(n, bool)); DI = upper_known(DM, cv, cv)
    if setup == 'major':      # setup on MAJOR points, entry/trail one level down (intermediate)
        PM, PI = sorted(PI, key=lambda p: p[2]), upper_known(sorted(PI), h, l); DI = upper_known(DI, cv, cv)
    kn = lambda P: np.array([p[2] for p in P])
    PIs = sorted(PI, key=lambda p: p[2]); DIs = sorted(DI, key=lambda p: p[2]); kPM, kPI, kDI = kn(PM), kn(PIs), kn(DIs)
    used = set(); T = []
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        pm = PM[:np.searchsorted(kPM, t, 'right')]; pi = sorted(PIs[:np.searchsorted(kPI, t, 'right')]); di = sorted(DIs[:np.searchsorted(kDI, t, 'right')])
        sig = 0
        for d in (-1, 1):
            if (c[t] < vw[t]) != (d == -1): continue
            v = h if d == -1 else l
            ex = [p for p in pi if p[1] == -d][-2:]
            if len(ex) < 2 or ex[1][0] in used: continue
            x1, x2 = v[ex[0][0]], v[ex[1][0]]
            if not ((x2 <= x1 + 1) if d == -1 else (x2 >= x1 - 1)): continue
            if (c[t] >= x2) if d == -1 else (c[t] <= x2): continue                  # still on the right side of the swing
            mp = [p for p in pm if p[1] == d and p[0] > ex[1][0]]                       # minor lows after the intermediate high
            if not mp: continue
            lvl = (l if d == -1 else h)[mp[-1][0]]
            if not ((c[t] < lvl <= c[t - 1]) if d == -1 else (c[t] > lvl >= c[t - 1])): continue
            dx = [p for p in di if p[1] == -d][-2:]
            if len(dx) < 2 or not ((cv[dx[1][0]] < cv[dx[0][0]]) if d == -1 else (cv[dx[1][0]] > cv[dx[0][0]])): continue
            sig = d; stop = x2 - d * TICK; swing_i = ex[1][0]; break
        if not sig: t += 1; continue
        used.add(swing_i); e = o[t + 1]; risk = (e - stop) * sig
        q = 2 if 0 < risk <= 37.5 else 1 if 0 < risk <= 75 else 0
        if q == 0: t += 1; continue
        tp1, tp2 = e + sig * risk, e + sig * 1.5 * risk
        legs = {1: None, 2: None} if q == 2 else {2: None}; st2 = stop; j = t + 1
        while j < n and any(v is None for v in legs.values()):
            if ex2 in ('minor', 'int'):
                src = PM if ex2 == 'minor' else PI
                fresh = [p for p in src if p[1] == -sig and p[2] < j and p[0] > t]
                if fresh: st2 = min(st2, h[fresh[-1][0]] + TICK) if sig == -1 else max(st2, l[fresh[-1][0]] - TICK)
            last = mins[j] >= 15 * 60 + 59 or j == n - 1
            for k_ in list(legs):
                if legs[k_] is not None: continue
                st = stop if k_ == 1 else st2
                hit_s = (h[j] >= st) if sig == -1 else (l[j] <= st)
                tgt = tp1 if k_ == 1 else (tp2 if ex2 == '1.5R' else None)
                hit_t = tgt is not None and ((l[j] <= tgt) if sig == -1 else (h[j] >= tgt))
                if hit_s: px = o[j] if (o[j] - st) * sig < 0 and j > t + 1 else st; legs[k_] = (j, px, 'stop' if st == stop else 'structure')
                elif hit_t: legs[k_] = (j, tgt, 'target')
                elif last: legs[k_] = (j, c[j], 'time')
            j += 1
        for k_, (xj, px, why) in legs.items():
            T.append(dict(entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q,
                          leg=k_, exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * sig * 2 - FEE, 2), swing_time=D.ts[swing_i]))
        t = max(v[0] for v in legs.values()) + 1
    return pd.DataFrame(T)
