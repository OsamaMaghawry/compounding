"""Market structure by 3-bar zigzag (the owner's definition), on price and on CVD.

Swing rule (min leg = 3 bars; bar direction = candle colour), see zigzag():
  - up bar = green candle (close > open), down bar = red candle (close < open); dojis count for neither.
  - In an up leg, the leg's high is the highest high so far. Once 3 red candles have
    printed since (and including) that high's bar, without a new high (bounces don't reset the count), the high is a SWING HIGH and the
    leg turns down. Mirror for swing lows.
  e.g. 4 bars up -> 3 bars down (swing high fixed) -> up bars break above it = higher high.
Trend:
  Crossing the last higher low flips an uptrend to DOWN at once (mirror for downtrends).
  UP   when a higher low is in and price breaks above the last swing high (HH),
       stays UP while price holds above the last higher low; ends on a break below it.
  DOWN mirror. Otherwise NONE.
"""
import os, sys
import numpy as np, pandas as pd

MIN = int(os.environ.get('SWING_MIN', '3'))   # opposite-colour candles needed to confirm a swing


# SWING_ENGULF=1: a swing is ALSO confirmed when a candle closes beyond the far end of the pivot candle
#   (a close above the swing-low candle's high / below the swing-high candle's low) after at least N opposite-colour
#   candles, even before 3 of them.
ENGULF = int(os.environ.get('SWING_ENGULF', '0'))   # value = min opposite-colour candles needed with the close-beyond (1, 2)
# SWING_ENGULF_OPEN=1: the close-beyond confirmation is used only at the session start, until the first swing confirmed
#   the normal way (3 opposite candles). Fixes one-way opens (Nov 5) without adding small wiggles later in the day.
ENGULF_OPEN = os.environ.get('SWING_ENGULF_OPEN') == '1'
# SWING_TIME=N: an extreme is also a swing once N candles have passed without a new extreme
#   (owner: a correction can be in price OR time; candle colours do not matter for the time one).
# SWING_ORIGIN=1: if a leg breaks back through the swing it started from (an up leg trading below its swing low),
#   the leg's extreme is confirmed as a swing at that bar (the lower high before the break).
TIMEN = int(os.environ.get('SWING_TIME', '0'))
BRK_CLOSE = os.environ.get('STRUCT_BREAK') == 'close'
# STRUCT_OPEN=drive: opening drive. The opening candle is the first swing high AND low; a CLOSE beyond its range
#   starts the trend at once (the open high acts as the lower high of a drive down, mirror for up) instead of
#   waiting for the first pullback. After that the normal rules apply (the open high/low can end the trend too).
DRIVE = os.environ.get('STRUCT_OPEN') == 'drive'   # trend start / end only on a candle CLOSE beyond the swing, not a wick
ORIGIN = os.environ.get('SWING_ORIGIN') == '1'


def zigzag(o, h, l, c, nmin=MIN, engulf=None):
    """Owner's 3-bar zigzag, same rule for price and delta candles.
    up bar = green candle (close > open), down bar = red candle (close < open).
    In an up leg the swing high is the highest high so far. Once nmin red candles have
    printed since (and including) the bar that made that high, without a new high,
    the high is a SWING HIGH and the leg turns down. Mirror for down legs.
    e.g. 4 green bars up -> 3 red bars down = swing high; green bars breaking it = HH.
    Returns list of (idx_of_extreme, confirm_idx, price, 'H'/'L')."""
    engulf = ENGULF if engulf is None else engulf
    eng_until = len(h)
    if engulf and ENGULF_OPEN:                 # only before the first swing the normal 3-candle rule confirms
        base = zigzag(o, h, l, c, nmin, 0)
        eng_until = base[0][1] if base else len(h)
    up = c > o; dn = c < o
    sw, d, ext, cnt = [], 0, 0, 0
    for t in range(1, len(h)):
        if d == 0:
            d = 1 if up[t] else -1 if dn[t] else 0; ext = t; cnt = 0; continue
        if d == 1:
            if h[t] >= h[ext]: ext, cnt = t, int(dn[t])
            else: cnt += int(dn[t])
        else:
            if l[t] <= l[ext]: ext, cnt = t, int(up[t])
            else: cnt += int(up[t])
        # confirm; a confirmation can immediately complete the next leg too, so loop.
        # After a flip, the new leg's extreme is searched AFTER the old one, and the
        # opposite-colour candles already printed since it are counted (not lost).
        while t > ext and (cnt >= nmin or (engulf and t < eng_until and cnt >= engulf
                                           and (c[t] < l[ext] if d == 1 else c[t] > h[ext]))
                           or (TIMEN and t - ext >= TIMEN)
                           or (ORIGIN and sw and (l[t] < sw[-1][2] if d == 1 else h[t] > sw[-1][2]))):
            if d == 1:
                sw.append((ext, t, h[ext], 'H')); d = -1
                ext = ext + 1 + int(np.argmin(l[ext + 1:t + 1]))
                cnt = int(up[ext:t + 1].sum())
            else:
                sw.append((ext, t, l[ext], 'L')); d = 1
                ext = ext + 1 + int(np.argmax(h[ext + 1:t + 1]))
                cnt = int(dn[ext:t + 1].sum())
    return sw


def zigzag_traced(o, h, l, c, nmin=MIN):
    up = c > o; dn = c < o; sw, d, ext, cnt = [], 0, 0, 0; marks = []        # marks: (bar, number, leg)
    counted = []
    for t in range(1, len(h)):
        if d == 0:
            d = 1 if up[t] else -1 if dn[t] else 0; ext = t; cnt = 0; counted = []; continue
        if d == 1:
            if h[t] >= h[ext]: ext, cnt, counted = t, int(dn[t]), ([t] if dn[t] else [])
            elif dn[t]: cnt += 1; counted.append(t)
        else:
            if l[t] <= l[ext]: ext, cnt, counted = t, int(up[t]), ([t] if up[t] else [])
            elif up[t]: cnt += 1; counted.append(t)
        while cnt >= nmin and t > ext:
            marks += [(k, n + 1, d) for n, k in enumerate(counted[:nmin])]
            if d == 1:
                sw.append((ext, t, h[ext], 'H')); d = -1
                ext = ext + 1 + int(np.argmin(l[ext + 1:t + 1])); counted = [k for k in range(ext, t + 1) if up[k]]
            else:
                sw.append((ext, t, l[ext], 'L')); d = 1
                ext = ext + 1 + int(np.argmax(h[ext + 1:t + 1])); counted = [k for k in range(ext, t + 1) if dn[k]]
            cnt = len(counted)
    return sw, marks


def _trend_confirm(sw, h, l, c, anchor_open):
    """Owner's trend rule (STRUCT_MODE=confirm):
      UP   is confirmed when a HIGHER LOW exists and price then breaks above the last swing high.
      DOWN is confirmed when a LOWER HIGH exists and price then breaks below the last swing low.
      A trend ENDS (-> 0, no trend) when price breaks its last swing against it (an uptrend breaking its last
      higher low); the opposite trend needs its own confirmation (a high made from a lower low is not an uptrend).
      If the break happens while the confirming swing is still forming, the trend starts the bar the swing is
      confirmed (the break after that swing's pivot counts).
    The session's opening candle counts as the first swing high and low (for comparing HH/LH, HL/LL)."""
    n = len(c); trend = np.zeros(n, int); st = 0
    H = L = prevH = prevL = None; Hbar = Lbar = -1
    if anchor_open and n: H, L = h[0], l[0]; Hbar = Lbar = 0
    brkDn = brkUp = -1                      # last bar where price broke the then-current swing low / high
    j = 0
    for t in range(n):
        while j < len(sw) and sw[j][1] <= t:
            i, conf, px, k = sw[j]
            if k == 'H': prevH, H, Hbar = H, px, i
            else: prevL, L, Lbar = L, px, i
            j += 1
        lo, hi = (c[t], c[t]) if BRK_CLOSE else (l[t], h[t])   # STRUCT_BREAK=close: a break needs a candle CLOSE beyond
        if L is not None and (c[t] if Lbar == 0 else lo) < L and not (anchor_open and Lbar == 0 and not DRIVE): brkDn = t
        if H is not None and (c[t] if Hbar == 0 else hi) > H and not (anchor_open and Hbar == 0 and not DRIVE): brkUp = t
        lh = H is not None and prevH is not None and H < prevH
        hl = L is not None and prevL is not None and L > prevL
        if st == 1 and brkDn == t: st = 0
        elif st == -1 and brkUp == t: st = 0
        if st != -1 and (lh or (DRIVE and Hbar == 0)) and brkDn > Hbar and brkDn > brkUp: st = -1
        elif st != 1 and (hl or (DRIVE and Lbar == 0)) and brkUp > Lbar and brkUp > brkDn: st = 1
        trend[t] = st
    return trend


def _trend_labels(sw, lab, h, l, c):
    """Owner's label rule (STRUCT_MODE=labels):
      UP   when the last swing high is a HH and the last swing low is a HL (both labels agree), or
           a HL exists and price CLOSES above the last swing high (break, before the HH is confirmed).
      DOWN when the last swing high is a LH and the last swing low is a LL, or
           a LH exists and price CLOSES below the last swing low.
      Mixed labels (HH + LL, LH + HL) = no trend. A close beyond the last swing against the trend ends it
      (no trend) until a new swing is confirmed and the labels say otherwise."""
    n = len(c); trend = np.zeros(n, int); st = 0
    Hl = Ll = None; H = L = None; Hbar = Lbar = -1; j = 0; broken = 0
    for t in range(n):
        while j < len(sw) and sw[j][1] <= t:
            i, conf, px, k = sw[j]
            if k == 'H': H, Hl, Hbar = px, lab[j], i
            else: L, Ll, Lbar = px, lab[j], i
            j += 1; broken = 0
        lo, hi = (c[t], c[t]) if BRK_CLOSE else (l[t], h[t])
        if st == 1 and L is not None and lo < L: broken = 1
        if st == -1 and H is not None and hi > H: broken = -1
        up = (Hl == 'HH' and Ll == 'HL') or (Ll == 'HL' and H is not None and hi > H and t > Lbar)
        dn = (Hl == 'LH' and Ll == 'LL') or (Hl == 'LH' and L is not None and lo < L and t > Hbar)
        cand = 1 if up and not dn else -1 if dn and not up else 0
        st = 0 if cand == broken and cand != 0 else cand
        trend[t] = st
    return trend


def structure(h, l, c, o=None, anchor_open=None):
    """Labels each swing HH/LH/HL/LL and returns per-bar trend (+1/-1/0).
    anchor_open (default env STRUCT_ANCHOR=open): the session's opening candle counts as the first
    swing high AND low, so the first swing after it is already a LH/HH (HL/LL) compared with the open.
    E.g. delta opens with high +124, swings to a low, bounces to a high below +124 = lower high."""
    if anchor_open is None: anchor_open = os.environ.get('STRUCT_ANCHOR') == 'open'
    # STRUCT_START=break: with no trend yet, the first break of a REAL confirmed swing high (low) starts an
    # uptrend (downtrend). The opening candle labels the first swings but breaking it starts nothing.
    start_break = os.environ.get('STRUCT_START') == 'break'
    cH = cL = None                                   # last real (confirmed) swing high / low
    if o is None: o = np.r_[c[0], c[:-1]]       # no open given: use previous close
    sw = zigzag(o, h, l, c)
    lab, lastH, lastL = [], None, None
    if anchor_open and len(h): lastH, lastL = h[0], l[0]
    for s in sw:
        if s[3] == 'H':
            lab.append('HH' if lastH is not None and s[2] > lastH else 'LH' if lastH is not None else 'H'); lastH = s[2]
        else:
            lab.append('HL' if lastL is not None and s[2] > lastL else 'LL' if lastL is not None else 'L'); lastL = s[2]
    trend = np.zeros(len(c), int); st = 0
    if os.environ.get('STRUCT_MODE') == 'labels':
        return sw, lab, _trend_labels(sw, lab, h, l, c)
    if os.environ.get('STRUCT_MODE') == 'confirm':
        return sw, lab, _trend_confirm(sw, h, l, c, anchor_open)
    H = L = None; prevH = prevL = None; j = 0
    if anchor_open and len(h): H, L = h[0], l[0]
    for t in range(len(c)):
        while j < len(sw) and sw[j][1] <= t:
            if sw[j][3] == 'H': prevH, H = H, sw[j][2]; cH = H
            else: prevL, L = L, sw[j][2]; cL = L
            j += 1
        # crossing the last higher low ends the uptrend AND starts a downtrend (mirror)
        if st == 1 and L is not None and l[t] < L: st = -1
        elif st == -1 and H is not None and h[t] > H: st = 1
        elif st == 0 and DRIVE and anchor_open and t > 0 and ((cL is None and c[t] < l[0]) or (cH is None and c[t] > h[0])):
            st = -1 if (cL is None and c[t] < l[0]) else 1          # opening drive: close beyond the opening candle
        elif st == 0 and start_break and (cL is not None and l[t] < cL or cH is not None and h[t] > cH):
            dn = cL is not None and l[t] < cL; up = cH is not None and h[t] > cH
            st = (1 if c[t] >= o[t] else -1) if (dn and up) else (1 if up else -1)
        elif st == 0 and L is not None and prevL is not None and L > prevL and H is not None and h[t] > H:
            st = 1                                                  # HL in, breaks above last high
        elif st == 0 and H is not None and prevH is not None and H < prevH and L is not None and l[t] < L:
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
