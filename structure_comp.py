"""'Components' test (user, Dec 8): the black MAJOR swing is the move we want to be in; its components (minor or
intermediate points) tell us when it ends, where to enter and where to exit. 5-second NQ, entries 9:30-15:50, flat 15:59. MNQ.
SELL (mirror for BUY):
  1 The black up-move: TOP = highest high since the last known MAJOR low (made at least 2 candles ago).
  2 After the top, the components turn: a component LOWER HIGH (LH <= top) is known, and a candle closes below the
    lowest component low between the top and that LH. Price below VWAP, delta below its value at that low.
    Sell the next open.
  3 STOP 1 tick above the LH. 2 MNQ if risk <= 37.5 pts, 1 MNQ if <= 75 pts, else skip.
  4 EXIT on the first candle that CLOSES above the newest component high formed after entry (components turned back up)
    -> out at the next open. The initial stop is a hard stop (touch). Option: contract 1 at 1R.
  5 One trade per LH.
Cost $1.50 per contract round trip."""
import os, numpy as np, pandas as pd
import structure_turn as TU
FEE, TICK = 1.5, .25
FILES = ['results/structure_5s/nq_5s_2026-06-01_02.csv.gz', 'results/structure_5s/nq_5s_2026-06-04_10.csv.gz', 'results/structure_5s/nq_5s_2026-06-11_23.csv.gz']
DAYS = ['2026-06-01', '2026-06-02', '2026-06-03', '2026-06-04', '2026-06-05', '2026-06-08', '2026-06-09', '2026-06-10',
        '2026-06-11', '2026-06-17', '2026-06-18', '2026-06-22', '2026-06-23']


def all_days():
    out = {}
    for f in FILES:
        B = pd.read_csv(f); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York'); B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str)
        for d in DAYS:
            X = B[B.gday == d]
            if len(X) > len(out.get(d, [])): out[d] = X.reset_index(drop=True)          # the file holding the full day
    return out


def run(D, lv='minor', c1='1R', vwap=True, per_top=False):
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    n = len(D); mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values
    PM, PI, PJ, DI = TU.prep(D); PM = sorted(PM); CP = PM if lv == 'minor' else PI
    hk = lambda p, d: p[1] == d                                   # kind: +1 high, -1 low
    used = set(); T = []
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        sig = 0
        for d in (-1, 1):                                         # -1 sell after an up-move, +1 buy after a down-move
            if vwap and (c[t] < vw[t]) != (d == -1): continue
            opp = [p for p in PJ if p[1] == d and p[2] <= t]      # last MAJOR low (sell)
            if not opp: continue
            m = opp[-1][0]
            if m + 1 > t: continue
            k = m + 1 + (int(np.argmax(h[m + 1:t + 1])) if d == -1 else int(np.argmin(l[m + 1:t + 1])))
            if t - k < 2: continue
            lhs = [p for p in CP if p[1] == -d and k < p[0] and p[2] <= t]        # component highs after the top
            if not lhs: continue
            lh = lhs[-1][0]
            if lh in used or (per_top and ('top', k) in used): continue
            lows = [p[0] for p in CP if p[1] == d and k < p[0] < lh and p[2] <= t]
            if not lows: continue
            sw = min(lows, key=lambda i: l[i]) if d == -1 else max(lows, key=lambda i: h[i])
            lvl = l[sw] if d == -1 else h[sw]
            if not ((c[t] < lvl <= c[t - 1]) if d == -1 else (c[t] > lvl >= c[t - 1])): continue
            if not ((cv[t] < cv[sw]) if d == -1 else (cv[t] > cv[sw])): continue
            sig, top, LH, SW = d, k, lh, sw; break
        if not sig: t += 1; continue
        used.add(LH); used.add(('top', top)); stop = (h[LH] + TICK) if sig == -1 else (l[LH] - TICK); e = o[t + 1]; risk = (e - stop) * sig
        q = 2 if 0 < risk <= 37.5 else 1 if 0 < risk <= 75 else 0
        if q == 0: t += 1; continue
        legs = {1: None, 2: None} if q == 2 else {2: None}; tp1 = e + sig * risk; j = t + 1
        while j < n and any(v is None for v in legs.values()):
            last = mins[j] >= 15 * 60 + 59 or j == n - 1
            for k_ in list(legs):
                if legs[k_] is not None: continue
                if (h[j] >= stop) if sig == -1 else (l[j] <= stop): legs[k_] = (j, stop, 'stop')
                elif k_ == 1 and c1 == '1R' and ((l[j] <= tp1) if sig == -1 else (h[j] >= tp1)): legs[k_] = (j, tp1, 'target 1R')
                elif last: legs[k_] = (j, c[j], 'end of day')
            ps = [p for p in CP if p[1] == -sig and p[0] > t and p[2] <= j - 1]          # newest component high after entry (sell)
            if ps and j + 1 < n:
                lvx = h[ps[-1][0]] if sig == -1 else l[ps[-1][0]]
                if (c[j] > lvx) if sig == -1 else (c[j] < lvx):
                    for k_ in legs:
                        if legs[k_] is None: legs[k_] = (j + 1, o[j + 1], 'components turned')
            j += 1
        for k_, (xj, px, why) in legs.items():
            T.append(dict(entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q, leg=k_,
                          exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * sig * 2 - FEE, 2), top_time=D.ts[top], top=h[top] if sig == -1 else l[top],
                          LH_time=D.ts[LH], LH=h[LH] if sig == -1 else l[LH], low_time=D.ts[SW], low=l[SW] if sig == -1 else h[SW], signal_time=D.ts[t]))
        t = max(t + 1, max(v[0] for v in legs.values()) + 1)
    return pd.DataFrame(T)


if __name__ == '__main__':
    OUT = 'results/structure_5s/comp/'; os.makedirs(OUT, exist_ok=True); A = all_days(); rows = []
    for lv in ('minor', 'int'):
        for c1 in ('1R', 'trail'):
            allg = []; r = dict(components=lv, contract1=c1); perday = []
            for d in DAYS:
                T = run(A[d], lv, c1); T.to_csv(OUT + f'trades_{lv}_{c1}_{d}.csv', index=False)
                g = T.groupby('entry').usd.sum() if len(T) else pd.Series(dtype=float); allg += list(g); perday.append(g.sum())
                r[d[5:]] = round(g.sum())
            s = pd.Series(allg); a = sorted(allg, reverse=True)
            r.update(trades=len(s), per_day=round(len(s) / len(DAYS), 1), win=f'{(s > 0).mean():.0%}', total=round(s.sum()), no_top3=round(sum(a[3:])),
                     avg_win=round(s[s > 0].mean()), avg_loss=round(s[s < 0].mean()), green_days=sum(x > 0 for x in perday))
            rows.append(r)
    R = pd.DataFrame(rows); R.to_csv(OUT + 'summary.csv', index=False); pd.set_option('display.width', 300); print(R.to_string(index=False))
