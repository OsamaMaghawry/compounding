"""'Dow turn' test, built from the user's June 1 hand trades (DeltaMint replay). 5-second NQ, entries 9:30-15:50, flat 15:59. MNQ.
SELL (mirror for BUY):
  1 STRUCTURE  H1 = last MAJOR high, L = the MAJOR low after it (both already known), H2 = highest high since L.
               H2 is a lower high or a double top: H2 <= H1 + 1 pt.
  2 ENTRY      a candle closes below L (the trend turns: lower high, then lower low), price below VWAP,
               and delta is below its value at L (delta made its own lower low). Sell the next candle's open.
  3 STOP       1 tick above H2. 2 MNQ if risk <= 37.5 pts, 1 MNQ if <= 75 pts, else no trade.
  4 EXITS      contract 1 at 1R, contract 2 at 1.5R (both on the original stop).
  5 One trade per L.
Cost $1.50 per contract round trip. If stop and target are both inside one candle, the stop counts."""
import os, numpy as np, pandas as pd
import structure_turn as TU
OUT = 'results/structure_5s/dow/'; os.makedirs(OUT, exist_ok=True)
FEE, TICK, DT = 1.5, .25, 1.0


def run(D, r2=1.5, big=False, pen=0.0, bub=0, bub_from='H2', mgmt=None, mdelta=True, only_loss=False, only_big=False):
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    n = len(D); mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values
    PM, PI, PJ, DI = TU.prep(D)
    PK = sorted(TU.ST.upper_known(PJ, h, l))                                    # one level above major (the bigger structure)
    atr = D.atr1m.fillna(D.atr1m.median()).values
    net = (D.bigs.values - D.bigb.values) if 'bigs' in D else np.zeros(n)      # big sell minus big buy (contracts)
    used = set(); T = []
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        sig = 0
        for d in (-1, 1):
            if (c[t] < vw[t]) != (d == -1): continue
            Ls = [p for p in PJ if p[1] == d and p[2] <= t]                    # last major low (sell) / high (buy)
            if not Ls: continue
            L = Ls[-1][0]
            if L in used: continue
            H1s = [p for p in PJ if p[1] == -d and p[0] < L and p[2] <= t]
            if not H1s: continue
            H1 = H1s[-1][0]; seg = slice(L + 1, t + 1)
            if seg.start >= seg.stop: continue
            H2 = L + 1 + (int(np.argmax(h[seg])) if d == -1 else int(np.argmin(l[seg])))
            ok = (h[H2] <= h[H1] + DT) if d == -1 else (l[H2] >= l[H1] - DT)
            if not ok: continue
            lvl = l[L] if d == -1 else h[L]
            if not ((c[t] < lvl and c[t - 1] >= lvl) if d == -1 else (c[t] > lvl and c[t - 1] <= lvl)) and not pen: continue
            if pen and not (d * (c[t] - lvl) > 0 and d * (c[t - 1] - lvl) < pen * atr[t - 1] and t - L <= 120): continue
            if not ((cv[t] < cv[L]) if d == -1 else (cv[t] > cv[L])): continue
            if pen and d * (c[t] - lvl) < pen * atr[t]: continue
            if big:                                                           # bigger structure must have turned: a LH or LL (sell)
                hs = [p for p in PK if p[1] == -d and p[2] <= t]; ls = [p for p in PK if p[1] == d and p[2] <= t]
                if len(hs) < 2 or len(ls) < 2: continue
                if d == -1: turned = h[hs[-1][0]] < h[hs[-2][0]] or l[ls[-1][0]] < l[ls[-2][0]] or c[t] < l[ls[-1][0]]
                else: turned = l[hs[-1][0]] > l[hs[-2][0]] or h[ls[-1][0]] > h[ls[-2][0]] or c[t] > h[ls[-1][0]]
                if not turned: continue
            if bub:                                                           # bubbles confirm: net big aggression in trade direction
                a0 = H2 if bub_from == 'H2' else max(t - bub // 5, 0)
                if -d * net[a0:t + 1].sum() <= 0: continue
            sig, top, Lk, h1 = d, H2, L, H1; break
        if not sig: t += 1; continue
        used.add(Lk); stop = (h[top] + TICK) if sig == -1 else (l[top] - TICK); e = o[t + 1]; risk = (e - stop) * sig
        q = 2 if 0 < risk <= 37.5 else 1 if 0 < risk <= 75 else 0
        if q == 0: t += 1; continue
        tg = {1: e + sig * risk, 2: e + sig * r2 * risk}; legs = {1: None, 2: None} if q == 2 else {2: None}; j = t + 1
        MP = {'minor': PM, 'int': PI, 'major': PJ}.get(mgmt, [])
        while j < n and any(v is None for v in legs.values()):
            last = mins[j] >= 15 * 60 + 59 or j == n - 1
            if mgmt:                                     # manual exit: first close through the newest structure low (long) / high (short) made after entry
                ps = [p for p in MP if p[1] == -sig and p[0] > t and p[2] <= j - 1]
                if ps:
                    q0 = ps[-1][0]; lv = l[q0] if sig == 1 else h[q0]
                    brk = (c[j] < lv) if sig == 1 else (c[j] > lv)
                    dok = (not mdelta) or ((cv[j] < cv[q0]) if sig == 1 else (cv[j] > cv[q0]))
                    if only_loss and (c[j] - e) * sig >= 0: brk = False
                    if only_big and risk <= 37.5: brk = False
                    if brk and dok and j + 1 < n:
                        for k_ in legs:
                            if legs[k_] is None: legs[k_] = (j + 1, o[j + 1], 'structure exit')
                        break
            for k_ in list(legs):
                if legs[k_] is not None: continue
                hit_s = (h[j] >= stop) if sig == -1 else (l[j] <= stop)
                hit_t = (l[j] <= tg[k_]) if sig == -1 else (h[j] >= tg[k_])
                if hit_s: legs[k_] = (j, stop, 'stop')
                elif hit_t: legs[k_] = (j, tg[k_], f'target {"1R" if k_ == 1 else f"{r2}R"}')
                elif last: legs[k_] = (j, c[j], 'end of day')
            j += 1
        for k_, (xj, px, why) in legs.items():
            T.append(dict(entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q, leg=k_,
                          exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * sig * 2 - FEE, 2),
                          H1_time=D.ts[h1], H1=h[h1] if sig == -1 else l[h1], L_time=D.ts[Lk], L=l[Lk] if sig == -1 else h[Lk],
                          H2_time=D.ts[top], H2=h[top] if sig == -1 else l[top], signal_time=D.ts[t]))
        t = max(t + 1, max(v[0] for v in legs.values()) + 1)
    return pd.DataFrame(T)


if __name__ == '__main__':
    B = TU.load(); res = []
    for day in ('2026-06-01', '2026-06-02', '2026-06-03'):
        D = B[B.gday == day].reset_index(drop=True); T = run(D); T.to_csv(OUT + f'trades_{day}.csv', index=False)
        g = T.groupby('entry').usd.sum() if len(T) else pd.Series(dtype=float)
        res.append(dict(day=day, trades=len(g), win=f'{(g > 0).mean():.0%}' if len(g) else '-', usd=round(T.usd.sum()) if len(T) else 0,
                        best=round(g.max()) if len(g) else 0, worst=round(g.min()) if len(g) else 0))
        if len(T):
            print(day); print(T.groupby('entry').agg(side=('side', 'first'), q=('contracts', 'first'), risk=('risk_pts', 'first'), L=('L_time', 'first'), usd=('usd', 'sum')).to_string())
    R = pd.DataFrame(res); R.to_csv(OUT + 'summary.csv', index=False); print(R.to_string(index=False))
