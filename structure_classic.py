"""CLASSIC trend test (user, Dec 8: "one last time"). ONE RULE: higher highs + higher lows (mirror), read the way classic
chart books read trends. Flags, pennants, triangles, double bottoms, boxes all share it: trend / pause that holds the
structure / break in the trend's direction - so no pattern is named. SETTINGS FIXED BEFORE ANY RESULT, never tuned:
  SWINGS  a swing counts only if price moved at least K x 1-minute ATR away from it (zigzag, live: a swing is known the
          moment price has moved K x ATR away from it). Delta the same on its own line (KD x its typical 1-minute move).
  BUY     price above VWAP; low (L0), high (H1), HIGHER low (L1 > L0), and the candle CLOSES above H1 -> buy next open.
  DELTA   on that candle: delta's last swing low is a higher low (no broadening) and delta is above its last swing high.
          Otherwise skip that breakout and wait for the next one.
  STOP    below the higher low L1 by a quarter swing (away from wicks; reaching it = the structure failed).
          2 MNQ if risk <= 37.5 pts, 1 MNQ if <= 75, else skip.
  EXIT    contract 1 at 1R, contract 2 at 1.5R; both out earlier if the structure breaks: a candle closes below a swing
          low that formed after entry (out at next open).  SELL mirrors everything.
Entries 9:30-15:50, flat 15:59, one position at a time, one trade per broken swing. $1.50 per contract round trip."""
import os, numpy as np, pandas as pd
K, KD, BUFQ = 1.0, 1.0, 0.25            # fixed before testing
FEE = 1.5
FILES = ['results/structure_5s/nq_5s_2026-06-01_02.csv.gz', 'results/structure_5s/nq_5s_2026-06-04_10.csv.gz',
         'results/structure_5s/nq_5s_2026-06-11_23.csv.gz', 'results/structure_5s/nq_5s_2026-06-24_30.csv.gz']
DAYS = ['2026-06-01', '2026-06-02', '2026-06-03', '2026-06-04', '2026-06-05', '2026-06-08', '2026-06-09', '2026-06-10', '2026-06-11',
        '2026-06-17', '2026-06-18', '2026-06-22', '2026-06-23', '2026-06-24', '2026-06-25', '2026-06-26', '2026-06-29', '2026-06-30']


def all_days():
    out = {}
    for f in FILES:
        B = pd.read_csv(f); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York'); B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str)
        for d in DAYS:
            X = B[B.gday == d]
            if len(X) > len(out.get(d, [])): out[d] = X.reset_index(drop=True)
    return out


def zigzag(hi, lo, thr):
    """Live swings: [(idx, kind +1 high / -1 low, known_at)]. A swing is known when price has moved thr[t] away from it."""
    P = []; n = len(hi); up = None; ex = 0
    for t in range(1, n):
        if up is None:
            if hi[t] - lo[:t + 1].min() >= thr[t]: up = True; ex = t
            elif hi[:t + 1].max() - lo[t] >= thr[t]: up = False; ex = t
            continue
        if up:
            if hi[t] >= hi[ex]: ex = t
            elif hi[ex] - lo[t] >= thr[t]: P.append((ex, 1, t)); up = False; ex = t
        else:
            if lo[t] <= lo[ex]: ex = t
            elif hi[t] - lo[ex] >= thr[t]: P.append((ex, -1, t)); up = True; ex = t
    return P


def thresholds(D):
    atr = D.atr1m.ffill().bfill().fillna(10).values
    dmov = D.cvd.diff(12).abs().rolling(360, min_periods=12).median().ffill().bfill().fillna(50).values
    return np.maximum(K * atr, 4.0), np.maximum(KD * dmov, 30.0)


def run(D):
    h, l, o, c, vw, cv = D.h.values, D.l.values, D.o.values, D.c.values, D.vwap.values, D.cvd.values
    n = len(D); mins = (D.ts.dt.hour * 60 + D.ts.dt.minute).values
    tp, td = thresholds(D); P = zigzag(h, l, tp); Q = zigzag(cv, cv, td)
    used = set(); T = []
    t = np.nonzero(((D.ts.dt.date.astype(str) == D.gday) & (mins >= 9 * 60 + 30)).values)[0][0]
    while t < n - 2 and mins[t] < 15 * 60 + 50:
        sig = 0
        for d in (1, -1):
            if (c[t] > vw[t]) != (d == 1): continue
            K_ = [p for p in P if p[2] <= t]
            hs = [p for p in K_ if p[1] == d]; ls = [p for p in K_ if p[1] == -d]
            if not hs or len(ls) < 2: continue
            H1 = hs[-1][0]; L1 = ls[-1][0]; L0s = [p for p in ls if p[0] < H1]
            if L1 < H1 or not L0s: continue
            L0 = L0s[-1][0]
            if H1 in used: continue
            hl = (l[L1] > l[L0]) if d == 1 else (h[L1] < h[L0])
            lv = h[H1] if d == 1 else l[H1]
            if not hl or not ((c[t] > lv >= c[t - 1]) if d == 1 else (c[t] < lv <= c[t - 1])): continue
            KQ = [p for p in Q if p[2] <= t]; dl = [p for p in KQ if p[1] == -d]; dh = [p for p in KQ if p[1] == d]
            ok = len(dl) >= 2 and dh and ((cv[dl[-1][0]] > cv[dl[-2][0]] and cv[t] > cv[dh[-1][0]]) if d == 1 else (cv[dl[-1][0]] < cv[dl[-2][0]] and cv[t] < cv[dh[-1][0]]))
            used.add(H1)
            if not ok: continue
            sig, A, B_ = d, H1, L1; break
        if not sig: t += 1; continue
        stop = (l[B_] - BUFQ * tp[t]) if sig == 1 else (h[B_] + BUFQ * tp[t]); stop = round(stop * 4) / 4
        e = o[t + 1]; risk = (e - stop) * sig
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
            if j + 1 < n and any(v is None for v in legs.values()):
                ps = [p for p in P if p[1] == -sig and p[0] > t and p[2] <= j - 1]
                if ps and ((c[j] < l[ps[-1][0]]) if sig == 1 else (c[j] > h[ps[-1][0]])):
                    for k in legs:
                        if legs[k] is None: legs[k] = (j + 1, o[j + 1], 'structure broke')
            j += 1
        for k, (xj, px, why) in legs.items():
            T.append(dict(day=D.gday[0], entry=D.ts[t + 1], side='long' if sig == 1 else 'short', entry_px=e, stop=stop, risk_pts=round(risk, 2), contracts=q, leg=k,
                          exit=D.ts[xj], exit_px=px, why=why, usd=round((px - e) * sig * 2 - FEE, 2), signal_time=D.ts[t], broken=D.ts[A], broken_px=h[A] if sig == 1 else l[A],
                          higher_low_time=D.ts[B_], higher_low=l[B_] if sig == 1 else h[B_], from_vwap=round(e - vw[t], 1)))
        t = max(t + 1, max(v[0] for v in legs.values()) + 1)
    return pd.DataFrame(T)


if __name__ == '__main__':
    OUT = 'results/structure_5s/classic/'; os.makedirs(OUT, exist_ok=True)
    A = all_days(); T = pd.concat([run(A[d]) for d in DAYS if d in A], ignore_index=True); T.to_csv(OUT + 'trades_all.csv', index=False)
    g = T.groupby(['day', 'entry']).agg(usd=('usd', 'sum')).reset_index()
    s = g.groupby('day').agg(trades=('usd', 'size'), wins=('usd', lambda x: int((x > 0).sum())), usd=('usd', 'sum')).reindex(DAYS, fill_value=0)
    s.to_csv(OUT + 'by_day.csv'); print(s.to_string()); a = g.usd.sort_values(ascending=False).values
    print(f'TOTAL {len(g)} trades, {(g.usd > 0).mean():.0%} win, ${g.usd.sum():,.0f}; without top 3 ${a[3:].sum():,.0f}; green days {(s.usd > 0).sum()}/{len(s)}')
