"""Market structure by 3-bar zigzag (the owner's definition), on price and on CVD.

Swing rule (min leg = 3 bars):
  - up bar   = high above the previous bar's high (CVD: close above previous close)
  - down bar = low below the previous bar's low   (CVD: close below previous close)
  - inside bars are ignored; they don't count and don't break a count.
  - In an up leg, the leg's high is the highest high so far. Once 3 down bars have
    printed since that high (without a new high), the high is a SWING HIGH and the
    leg turns down. Mirror for swing lows.
  e.g. 4 bars up -> 3 bars down (swing high fixed) -> up bars break above it = higher high.
Trend:
  UP   when a higher low is in and price breaks above the last swing high (HH),
       stays UP while price holds above the last higher low; ends on a break below it.
  DOWN mirror. Otherwise NONE.
"""
import sys
import numpy as np, pandas as pd

MIN = int(sys.argv[1]) if len(sys.argv) > 1 else 3


def zigzag(h, l, nmin=MIN):
    """Returns list of swings (idx_of_extreme, confirm_idx, price, 'H'/'L')."""
    sw, d = [], 0                     # d: +1 up leg, -1 down leg, 0 unknown
    ext_i = 0; cnt = 0
    for t in range(1, len(h)):
        up, dn = h[t] > h[t - 1], l[t] < l[t - 1]
        if up and dn:                 # outside bar: treat by direction of close-ish (bigger side)
            up, dn = (h[t] - h[t - 1]) >= (l[t - 1] - l[t]), (h[t] - h[t - 1]) < (l[t - 1] - l[t])
        if d >= 0:
            if h[t] >= h[ext_i] or d == 0 and not dn:
                if h[t] >= h[ext_i]: ext_i, cnt = t, 0
                if d == 0 and up: d = 1
            if dn and d == 1:
                cnt += 1
            elif up and h[t] < h[ext_i]:
                cnt = 0
            if d == 1 and cnt >= nmin:
                sw.append((ext_i, t, h[ext_i], 'H'))
                d = -1; ext_i = int(np.argmin(l[ext_i:t + 1])) + ext_i; cnt = 0
                continue
        if d <= 0:
            if l[t] <= l[ext_i]:
                ext_i, cnt = t, 0
                if d == 0 and dn: d = -1
            if up and d == -1:
                cnt += 1
            elif dn and l[t] > l[ext_i]:
                cnt = 0
            if d == -1 and cnt >= nmin:
                sw.append((ext_i, t, l[ext_i], 'L'))
                d = 1; ext_i = int(np.argmax(h[ext_i:t + 1])) + ext_i; cnt = 0
    return sw


def structure(h, l, c):
    """Labels each swing HH/LH/HL/LL and returns per-bar trend (+1/-1/0)."""
    sw = zigzag(h, l)
    lab, lastH, lastL = [], None, None
    for s in sw:
        if s[3] == 'H':
            lab.append('HH' if lastH is not None and s[2] > lastH else 'LH' if lastH is not None else 'H'); lastH = s[2]
        else:
            lab.append('HL' if lastL is not None and s[2] > lastL else 'LL' if lastL is not None else 'L'); lastL = s[2]
    trend = np.zeros(len(c), int); st = 0
    H = L = None; prevH = prevL = None; j = 0
    for t in range(len(c)):
        while j < len(sw) and sw[j][1] <= t:
            if sw[j][3] == 'H': prevH, H = H, sw[j][2]
            else: prevL, L = L, sw[j][2]
            j += 1
        if st == 1 and L is not None and l[t] < L: st = 0          # broke the last higher low
        if st == -1 and H is not None and h[t] > H: st = 0         # broke the last lower high
        if st != 1 and L is not None and prevL is not None and L > prevL and H is not None and h[t] > H:
            st = 1                                                  # HL in, breaks above last high
        elif st != -1 and H is not None and prevH is not None and H < prevH and L is not None and l[t] < L:
            st = -1
        trend[t] = st
    return sw, lab, trend


if __name__ == '__main__':
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    df = pd.read_csv('results/orderflow/nq_flow_1m_4days.csv')
    df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York')
    df['hm'] = df.ts.dt.hour * 60 + df.ts.dt.minute
    out = []
    for day in sorted(df.day.unique()):
        s = df[(df.day == day) & (df.hm >= 570) & (df.hm < 960)].reset_index(drop=True)
        cvd = (s.buy - s.sell).cumsum().values.astype(float)
        P = structure(s.h.values, s.l.values, s.c.values)
        C = structure(cvd, cvd, cvd)
        fig, ax = plt.subplots(2, 1, figsize=(16, 9), sharex=True, gridspec_kw=dict(height_ratios=[3, 2]))
        x = np.arange(len(s))
        for a, (sw, lab, tr), yh, yl, yc, name in [(ax[0], P, s.h.values, s.l.values, s.c.values, 'NQ price'),
                                                    (ax[1], C, cvd, cvd, cvd, 'Cumulative delta')]:
            if name == 'NQ price':
                a.vlines(x, yl, yh, color='#888', lw=0.8)
            a.plot(x, yc, color='#333', lw=0.8)
            zx = [q[0] for q in sw]; zy = [q[2] for q in sw]
            a.plot(zx, zy, color='#1f6fd1', lw=1.4)
            for q, lb in zip(sw, lab):
                col = '#138a36' if lb in ('HH', 'HL') else '#c0392b' if lb in ('LH', 'LL') else '#555'
                a.annotate(lb, (q[0], q[2]), textcoords='offset points', xytext=(0, 7 if q[3] == 'H' else -13),
                           ha='center', fontsize=7.5, color=col, weight='bold')
            for v, col in ((1, '#2ecc71'), (-1, '#e74c3c')):
                m = tr == v
                a.fill_between(x, 0, 1, where=m, transform=a.get_xaxis_transform(), color=col, alpha=0.13, lw=0)
            a.set_title(f'{name} - {day} (green = uptrend, red = downtrend; swings need {MIN}+ bars)', fontsize=10, loc='left')
            a.grid(alpha=0.25)
        ticks = [i for i in x if s.hm[i] % 30 == 0]
        ax[1].set_xticks(ticks); ax[1].set_xticklabels([f'{s.hm[i]//60}:{s.hm[i]%60:02d}' for i in ticks])
        fig.tight_layout(); f = f'results/orderflow/structure_{day}.png'; fig.savefig(f, dpi=110); plt.close(fig)
        for name, (sw, lab, tr) in (('price', P), ('cvd', C)):
            out.append(dict(day=day, series=name, swings=len(sw), up_min=int((tr == 1).sum()),
                            down_min=int((tr == -1).sum()), none_min=int((tr == 0).sum())))
        agree = ((P[2] == C[2]) & (P[2] != 0)).mean()
        out[-1]['agree_share'] = round(agree, 2)
    print(pd.DataFrame(out).to_string(index=False))
