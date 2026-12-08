"""Trend -> sideways pause -> continuation (user, Dec 8). 5-second NQ, entries 9:30-15:50, flat 15:59. MNQ.
BUY (mirror for SELL):
  1 TREND   major structure before the pause rising: last two major highs AND lows higher; price above VWAP.
  2 PAUSE   price moves SIDEWAYS (little drift, time in both halves) for >= MINW candles, range <= K x 1-min ATR,
            and price trended INTO it (came from >= half a box height below the box over the window before it).
  3 ENTRY   a candle closes above the range high (previous candle not). Delta in its own uptrend: its last two
            intermediate lows rising and delta now above its last intermediate high (HH, HL). Buy the next open.
  4 STOP    1 tick below the range low. 2 MNQ if risk <= 37.5 pts, 1 MNQ if <= 75, else skip.
  5 EXIT    first close below the newest intermediate low formed after entry (next open); hard stop on touch.
Cost $1.50 per contract round trip."""
import os, numpy as np, pandas as pd
import structure_turn as TU, structure_comp as S
FEE, TICK = 1.5, .25


def run(D, K=1.0, MINW=36, MAXW=360, DRIFT=0.35):
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    n = len(D); mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values; atr = D.atr1m.fillna(D.atr1m.median()).values
    PM, PI, PJ, DI = TU.prep(D); T = []
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        sig = 0
        for d in (1, -1):
            if (c[t] > vw[t]) != (d == 1): continue
            # quick check: is this candle breaking out of the last MINW candles?
            seg_h, seg_l = h[t - MINW:t].max(), l[t - MINW:t].min()
            if not ((c[t] > seg_h >= c[t - 1]) if d == 1 else (c[t] < seg_l <= c[t - 1])): continue
            if seg_h - seg_l > K * atr[t]: continue
            W = MINW                                                          # stretch the range back as long as it stays tight
            while W < MAXW and t - W - 1 >= 0 and max(seg_h, h[t - W - 1]) - min(seg_l, l[t - W - 1]) <= K * atr[t]:
                W += 1; seg_h, seg_l = max(seg_h, h[t - W]), min(seg_l, l[t - W])
            if not ((c[t] > seg_h) if d == 1 else (c[t] < seg_l)): continue     # the close must be beyond the WHOLE box
            if abs(c[t - 1] - c[t - W]) > DRIFT * (seg_h - seg_l): continue    # sideways: little drift from start to end of the box
            mid = (seg_h + seg_l) / 2; box = slice(t - W, t)
            if (c[box] > mid).mean() < .25 or (c[box] < mid).mean() < .25: continue   # price spends time in both halves
            Hs = [p for p in PJ if p[1] == 1 and p[0] < t - W and p[2] <= t][-2:]; Ls = [p for p in PJ if p[1] == -1 and p[0] < t - W and p[2] <= t][-2:]   # trend BEFORE the pause
            if len(Hs) < 2 or len(Ls) < 2: continue
            up = h[Hs[1][0]] > h[Hs[0][0]] and l[Ls[1][0]] > l[Ls[0][0]]; dn = h[Hs[1][0]] < h[Hs[0][0]] and l[Ls[1][0]] < l[Ls[0][0]]
            if not (up if d == 1 else dn): continue
            pre = slice(max(t - 2 * W, 0), t - W)                             # price trended INTO the box: over a window as long as
            if (seg_l - l[pre].min() if d == 1 else h[pre].max() - seg_h) < .5 * (seg_h - seg_l): continue   # the box, it came from >= half a box below
            dl = [p for p in DI if p[1] == -d and p[2] <= t][-2:]; dh = [p for p in DI if p[1] == d and p[2] <= t]
            if len(dl) < 2 or not dh: continue
            if not (((cv[dl[1][0]] > cv[dl[0][0]]) and cv[t] > cv[dh[-1][0]]) if d == 1 else ((cv[dl[1][0]] < cv[dl[0][0]]) and cv[t] < cv[dh[-1][0]])): continue
            sig, rh, rl, w0 = d, seg_h, seg_l, t - W; break
        if not sig: t += 1; continue
        stop = (rl - TICK) if sig == 1 else (rh + TICK); e = o[t + 1]; risk = (e - stop) * sig
        q = 2 if 0 < risk <= 37.5 else 1 if 0 < risk <= 75 else 0
        if q == 0: t += 1; continue
        j = t + 1; out = None
        while j < n and out is None:
            if (l[j] <= stop) if sig == 1 else (h[j] >= stop): out = (j, stop, 'stop')
            elif mins[j] >= 15 * 60 + 59 or j == n - 1: out = (j, c[j], 'end of day')
            else:
                ps = [p for p in PI if p[1] == -sig and p[0] > t and p[2] <= j - 1]
                if ps and j + 1 < n and ((c[j] < l[ps[-1][0]]) if sig == 1 else (c[j] > h[ps[-1][0]])): out = (j + 1, o[j + 1], 'components turned')
            j += 1
        xj, px, why = out
        T.append(dict(entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q,
                      exit=D.ts[xj], exit_px=px, why=why, usd=round(((px - e) * sig * 2 - FEE) * q, 2), contracts_=int(q), range_start=D.ts[w0], range_hi=rh, range_lo=rl,
                      range_min=round((t - w0) / 12, 1), signal_time=D.ts[t]))
        t = max(t + 1, xj + 1)
    return pd.DataFrame(T)


if __name__ == '__main__':
    OUT = 'results/structure_5s/cont/'; os.makedirs(OUT, exist_ok=True); A = S.all_days(); rows = []
    first = [d for d in S.DAYS if d <= '2026-06-10']; last = [d for d in S.DAYS if d > '2026-06-10']
    for K in (1.5, 2.0, 2.5, 3.0, 4.0):
        for MINW in (36, 72):
            r = dict(range_max_atr=K, min_pause_min=MINW / 12)
            for name, days in (('first 8 days', first), ('last 5 days (unseen)', last)):
                Ts = []
                for d in days:
                    T = run(A[d], K, MINW); T['day'] = d; Ts.append(T); T.to_csv(OUT + f'trades_K{K}_W{MINW}_{d}.csv', index=False)
                T = pd.concat(Ts)
                if not len(T): T = pd.DataFrame(columns=['day', 'usd'], dtype=float)
                g = T.groupby('day').usd.sum().reindex(days, fill_value=0); a = sorted(T.usd, reverse=True) if len(T) else []
                r[name] = f"{len(T) / len(days):.1f}/day {(T.usd > 0).mean() if len(T) else 0:.0%} {T.usd.sum() if len(T) else 0:+,.0f} (no top3 {sum(a[3:]):+,.0f}) green {int((g > 0).sum())}/{len(days)} best day {g.max():+,.0f}"
            rows.append(r)
    R = pd.DataFrame(rows); R.to_csv(OUT + 'summary.csv', index=False); pd.set_option('display.width', 300); pd.set_option('display.max_colwidth', 90); print(R.to_string(index=False))
