"""'Act at the turn' structure test (user, Dec 8). 5-second NQ, NY 9:30-15:50 entries, flat 15:59. MNQ.
SELL (mirror for BUY):
  1 TURN   the highest high since the last MAJOR low (the top of the current push), made at least 2 candles ago and
           within the last 5 minutes; the push (top - that major low) >= 1.5 x the 1-minute ATR.
  2 SHELF  the last intermediate low BEFORE the top (the level the final push started from).
  3 ENTRY  a candle closes below the shelf, below VWAP, and DELTA has also broken below its own shelf (delta's last
           intermediate low before the price top) within the last 30 seconds.
           Sell the next candle's open.
  4 STOP   1 tick above the top.  2 MNQ if risk <= 37.5 pts, 1 MNQ if <= 75 pts, else no trade.
  5 EXITS  contract 1 at 1R; contract 2 stays until the MAJOR structure breaks: its stop follows each new major high
           that forms after entry (until then the original stop).
  6 ONE TRADE PER TURN: a top that was traded (or failed) is not used again; the next trade needs a new top.
Cost $1.50 per contract round trip. If stop and target are both inside one candle, the stop counts."""
import os, numpy as np, pandas as pd
import structure_trade as ST
OUT = 'results/structure_5s/turn/'; os.makedirs(OUT, exist_ok=True)
FEE, TICK, LOOK, FRESH = 1.5, .25, 120, 60


def prep(D):
    h, l, cv = D.h.values, D.l.values, D.cvd.values
    PM = ST.minor_known(h, l, (D.c < D.o).values); PI = ST.upper_known(PM, h, l); PJ = ST.upper_known(sorted(PI), h, l)
    DM = ST.minor_known(cv, cv, np.zeros(len(cv), bool)); DI = ST.upper_known(DM, cv, cv)
    return PM, sorted(PI), sorted(PJ), sorted(DI)


def run(D):
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    n = len(D); mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values; atr = D.atr1m.fillna(D.atr1m.median()).values
    PM, PI, PJ, DI = prep(D)
    used = set(); T = []; info = []
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        sig = 0
        for d in (-1, 1):                                    # -1 sell (top), +1 buy (bottom)
            if (c[t] < vw[t]) != (d == -1): continue
            opp = [p for p in PJ if p[1] == d and p[2] <= t]                                      # last MAJOR low (for a sell)
            if not opp: continue
            m = opp[-1][0]; seg = slice(m + 1, t + 1)
            k = m + 1 + (int(np.argmax(h[seg])) if d == -1 else int(np.argmin(l[seg])))             # the top since that low
            if k in used or not (2 <= t - k <= FRESH): continue
            ext = h[k] if d == -1 else l[k]
            push = (ext - l[m]) if d == -1 else (h[m] - ext)
            if push < 1.5 * atr[k]: continue
            sh = [p for p in PI if p[1] == d and p[0] < k and p[2] <= t]                             # shelf: last int. low before the top
            if not sh: continue
            lvl = (l if d == -1 else h)[sh[-1][0]]
            if not ((c[t] < lvl) if d == -1 else (c[t] > lvl)): continue
            if (c[t - 1] < lvl) if d == -1 else (c[t - 1] > lvl): continue                         # the break happens on this candle
            dsh = [p for p in DI if p[1] == d and p[0] < k and p[2] <= t]                            # delta shelf: last delta int. low before the top
            if not dsh: continue
            dl = cv[dsh[-1][0]]; recent = cv[max(t - 5, 0):t + 1]; dk = k
            if not ((recent.min() < dl) if d == -1 else (recent.max() > dl)): continue
            sig, top, shelf, dshelf, dtop = d, k, sh[-1][0], dsh[-1][0], dk; break
        if not sig: t += 1; continue
        used.add(top); stop = (h[top] + TICK) if sig == -1 else (l[top] - TICK); e = o[t + 1]; risk = (e - stop) * sig
        q = 2 if 0 < risk <= 37.5 else 1 if 0 < risk <= 75 else 0
        if q == 0: t += 1; continue
        tp1 = e + sig * risk; legs = {1: None, 2: None} if q == 2 else {2: None}; st2 = stop; j = t + 1
        while j < n and any(v is None for v in legs.values()):
            fresh = [p for p in PJ if p[1] == -sig and p[2] < j and p[0] > t]                        # new MAJOR highs after entry
            if fresh: st2 = min(st2, h[fresh[-1][0]] + TICK) if sig == -1 else max(st2, l[fresh[-1][0]] - TICK)
            last = mins[j] >= 15 * 60 + 59 or j == n - 1
            for k_ in list(legs):
                if legs[k_] is not None: continue
                st = stop if k_ == 1 else st2
                hit_s = (h[j] >= st) if sig == -1 else (l[j] <= st)
                hit_t = k_ == 1 and ((l[j] <= tp1) if sig == -1 else (h[j] >= tp1))
                if hit_s: px = o[j] if (o[j] - st) * sig < 0 and j > t + 1 else st; legs[k_] = (j, px, 'stop' if st == stop else 'major break')
                elif hit_t: legs[k_] = (j, tp1, 'target 1R')
                elif last: legs[k_] = (j, c[j], 'end of day')
            j += 1
        for k_, (xj, px, why) in legs.items():
            T.append(dict(entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q,
                          leg=k_, exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * sig * 2 - FEE, 2),
                          top_time=D.ts[top], top_px=h[top] if sig == -1 else l[top], shelf_time=D.ts[shelf], shelf_px=(l if sig == -1 else h)[shelf],
                          dshelf_time=D.ts[dshelf], dshelf=cv[dshelf], signal_time=D.ts[t]))
        t = t + 1                                            # look for the next turn right away (a new top is required)
        t = max(t, max(v[0] for v in legs.values()) + 1)
    return pd.DataFrame(T)


def load():
    B = pd.read_csv('results/structure_5s/nq_5s_2026-06-01_02.csv.gz'); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
    B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str); return B


if __name__ == '__main__':
    B = load(); res = []
    for day in ('2026-06-01', '2026-06-02', '2026-06-03'):
        D = B[B.gday == day].reset_index(drop=True); T = run(D); T.to_csv(OUT + f'trades_{day}.csv', index=False)
        g = T.groupby('entry').usd.sum() if len(T) else pd.Series(dtype=float)
        res.append(dict(day=day, trades=len(g), win=f'{(g > 0).mean():.0%}' if len(g) else '-', usd=round(T.usd.sum()) if len(T) else 0,
                        contract1=round(T[T.leg == 1].usd.sum()) if len(T) else 0, contract2=round(T[T.leg == 2].usd.sum()) if len(T) else 0,
                        longs=int((T.drop_duplicates('entry').side == 'long').sum()) if len(T) else 0, best=round(g.max()) if len(g) else 0, worst=round(g.min()) if len(g) else 0))
        if len(T):
            print(day); print(T.groupby('entry').agg(side=('side', 'first'), q=('contracts', 'first'), risk=('risk_pts', 'first'), top=('top_time', 'first'), usd=('usd', 'sum')).to_string())
    R = pd.DataFrame(res); R.to_csv(OUT + 'summary.csv', index=False); print(R.to_string(index=False))
