"""Bollinger mean reversion (bands 2.0 / 2.5 / 3.0 standard deviations: python bollinger_exits.py 2.5 [20s,30s,45s]): SAME entries as bollinger_test.py (close beyond a band, next candle of the reversing colour,
enter next open), DIFFERENT EXITS. All exit rules listed below were fixed before running. 1 MNQ per trade unless the exit
splits into 2 contracts (then 2 MNQ, results are the total). Stop and target in the same candle -> stop counted.
Exits:
  A  stop 2 ATR, target 2 ATR            (the original, for reference)
  B  stop 1 ATR, target 1 ATR
  C  stop 1 ATR, target 2 ATR
  D  stop 1.5 ATR, target 1.5 ATR
  E  stop 2 ATR, target 1 ATR
  F  stop 2 ATR, target 3 ATR
  G  stop 2 ATR, target = OPPOSITE band (buy -> upper band)
  H  stop 2 ATR, exit on the first CLOSE beyond the middle band (not a touch)
  I  stop beyond the setup's extreme (lowest low since the band close, 1 tick), target 1R
  J  stop beyond the setup's extreme, target 2R
  K  stop 2 ATR, then trail the stop 1 ATR behind the best close
  L  stop 2 ATR, time exit after 10 candles
  M  2 contracts, stop 2 ATR: contract 1 at the middle band, contract 2 at the opposite band (stop to entry after contract 1)"""
import os, numpy as np, pandas as pd, bollinger_test as BT, structure_classic as C
FEE, TICK = 1.5, .25; OUT = 'results/bollinger/'
EXITS = 'ABCDEFGHIJKLM'


PATTERNS = ['any green', 'hammer', 'engulfing', 'close above prior high', 'pin bar at band', 'morning star', 'tweezer', 'any pattern',
            'hanging man', 'three crows', 'any pattern+', 'harami', 'any pattern + harami']
# For SELLS every pattern is the mirror: hammer -> SHOOTING STAR, hanging man (sell) <-> inverted hammer (buy),
# three black crows (sell) <-> three white soldiers (buy).


def pattern(o, h, l, c, lo, up, i, d, name):
    """Candle pattern on the trigger candle i (buy, d=+1; sell mirrors by flipping prices). Fixed definitions:
    hammer: lower wick >= 2x body and close in the top third of the range; engulfing: body engulfs the previous red body;
    close above prior high: closes above the previous candle's high; pin bar at band: low below the lower band, close back
    inside, lower wick >= 2x body; morning star: red candle, small-body candle (body <= 1/3 of the red's), then this green
    closes above the red's midpoint; tweezer: this low equal (within 1 tick) to the previous low."""
    if d == -1: o, h, l, c, lo = -o, -l, -h, -c, -up
    rng = h[i] - l[i]; body = abs(c[i] - o[i]); lw = min(o[i], c[i]) - l[i]
    pats = {
        'hammer': rng > 0 and lw >= 2 * body and c[i] >= l[i] + 2 / 3 * rng,
        'engulfing': c[i - 1] < o[i - 1] and c[i] >= o[i - 1] and o[i] <= c[i - 1],
        'close above prior high': c[i] > h[i - 1],
        'pin bar at band': l[i] < lo[i] and c[i] > lo[i] and lw >= 2 * body,
        'morning star': c[i - 2] < o[i - 2] and abs(c[i - 1] - o[i - 1]) <= abs(c[i - 2] - o[i - 2]) / 3 and c[i] > (o[i - 2] + c[i - 2]) / 2,
        'tweezer': abs(l[i] - l[i - 1]) <= .25,
        # hanging man (sell): long LOWER wick >= 2x body, close in the top third, at the top. Written here in buy space
        # (prices flipped for sells), where it reads as an inverted hammer: upper wick >= 2x body, close in the bottom third.
        'hanging man': rng > 0 and (h[i] - max(o[i], c[i])) >= 2 * body and c[i] <= l[i] + rng / 3,
        # three black crows (sell): three red candles, each closing lower and opening inside the previous body.
        # Buy space: three white soldiers.
        'three crows': all(c[k] > o[k] for k in (i - 2, i - 1, i)) and c[i - 1] > c[i - 2] and c[i] > c[i - 1]
                       and o[i - 2] < o[i - 1] <= c[i - 2] and o[i - 1] < o[i] <= c[i - 1],
        # harami ('pregnant', the opposite of engulfing): previous candle red with a bigger body, this green body sits
        # inside the previous body. Sells: bearish harami (mirror).
        'harami': c[i - 1] < o[i - 1] and o[i] >= c[i - 1] and c[i] <= o[i - 1] and body < abs(o[i - 1] - c[i - 1])}
    if name == 'any green': return True
    if name == 'any pattern': return any(v for k, v in pats.items() if k not in ('hanging man', 'three crows', 'harami'))
    if name == 'any pattern + harami': return any(v for k, v in pats.items() if k not in ('hanging man', 'three crows'))
    if name == 'any pattern+': return any(v for k, v in pats.items() if k != 'harami')
    return bool(pats[name])


def run(R, flt, X, BW=2.0, pat='any green'):
    o, h, l, c = R.o.values, R.h.values, R.l.values, R.c.values; n = len(R); ts = R.index
    mid = R.groupby('seg').c.transform(lambda v: v.rolling(20).mean()).values; sd = R.groupby('seg').c.transform(lambda v: v.rolling(20).std()).values
    lo, up = mid - BW * sd, mid + BW * sd
    pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.c_[h - l, abs(h - pc), abs(l - pc)], axis=1); atr = pd.Series(tr).rolling(14).mean().values
    mins = (ts.hour * 60 + ts.minute).values; day = ts.date
    T = []; arm = 0; i = 20; ext = None
    while i < n - 1:
        if mins[i] < 9 * 60 + 30 or mins[i] >= 15 * 60 + 50: arm = 0; i += 1; continue
        if c[i] < lo[i]:
            ext = l[i] if arm != 1 else min(ext, l[i]); arm = 1
        elif c[i] > up[i]:
            ext = h[i] if arm != -1 else max(ext, h[i]); arm = -1
        elif arm and ((arm == 1 and c[i] > o[i]) or (arm == -1 and c[i] < o[i])):
            d = arm; ext = min(ext, l[i]) if d == 1 else max(ext, h[i])
            if pat == 'three crows' and not pattern(o, h, l, c, lo, up, i, d, pat):
                # three crows / soldiers need 3 candles: stay armed until the 3rd, cancel once price closes past the middle band
                if (c[i] > mid[i]) if d == 1 else (c[i] < mid[i]): arm = 0
                i += 1; continue
            arm = 0
            if flt is not None and flt[i] != d: i += 1; continue
            if not pattern(o, h, l, c, lo, up, i, d, pat): i += 1; continue
            e = o[i + 1]; A = atr[i]
            if not A > 0: i += 1; continue
            sm = {'B': 1, 'C': 1, 'D': 1.5}.get(X, 2)
            stop = (ext - TICK) if d == 1 else (ext + TICK) if X in 'IJ' else e - d * sm * A
            risk = (e - stop) * d
            if risk <= 0: i += 1; continue
            tpm = {'A': 2, 'B': 1, 'C': 2, 'D': 1.5, 'E': 1, 'F': 3}.get(X)
            tp = e + d * tpm * A if tpm else e + d * risk if X == 'I' else e + d * 2 * risk if X == 'J' else None
            legs = [None, None] if X == 'M' else [None]; best = e; j = i + 1; st = [stop, stop]
            while j < n and any(v is None for v in legs):
                eod = day[j] != day[i] or mins[j] >= 15 * 60 + 59
                for k in range(len(legs)):
                    if legs[k] is not None: continue
                    if eod: legs[k] = (j, c[j - 1] if day[j] != day[i] else c[j], 'end of day'); continue
                    if (l[j] <= st[k]) if d == 1 else (h[j] >= st[k]): legs[k] = (j, st[k], 'stop'); continue
                    if X in 'ABCDEFIJ': tg = tp
                    elif X == 'G' or (X == 'M' and k == 1): tg = up[j - 1] if d == 1 else lo[j - 1]
                    elif X == 'M': tg = mid[j - 1]
                    else: tg = None
                    if tg is not None and ((h[j] >= tg) if d == 1 else (l[j] <= tg)):
                        legs[k] = (j, max(tg, o[j]) if d == 1 else min(tg, o[j]), 'target')
                        if X == 'M' and k == 0: st[1] = e                          # runner to break-even
                        continue
                    if X == 'H' and ((c[j] > mid[j]) if d == 1 else (c[j] < mid[j])) and j + 1 < n: legs[k] = (j + 1, o[j + 1], 'close past mid')
                    elif X == 'L' and j - i >= 10 and j + 1 < n: legs[k] = (j + 1, o[j + 1], '10 candles')
                if X == 'K':
                    best = max(best, c[j]) if d == 1 else min(best, c[j]); ns = best - d * A
                    st[0] = max(st[0], ns) if d == 1 else min(st[0], ns)
                j += 1
            if any(v is None for v in legs): break
            for k, (xj, px, why) in enumerate(legs):
                T.append(dict(day=str(day[i]), entry=ts[i + 1], side='long' if d == 1 else 'short', leg=k + 1, entry_px=e, exit=ts[xj], exit_px=px, why=why,
                              pts=round((px - e) * d, 2), usd=round((px - e) * d * 2 - FEE, 2)))
            i = max(v[0] for v in legs) + 1; continue
        i += 1
    return pd.DataFrame(T)


if __name__ == '__main__':
    import sys; BW = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0; SUF = '' if BW == 2.0 else f'_bands{BW:g}'
    B = BT.load(); rows = []
    TFL = sys.argv[2].split(',') if len(sys.argv) > 2 else ['15s', '1min', '10s', '5s']
    if len(sys.argv) > 2: SUF += '_' + '_'.join(TFL)
    for tf in TFL:
        R = BT.bars(B, tf); flts = {'none': None, '15min': BT.htf_filter(B, R, '15min'), '1h': BT.htf_filter(B, R, '1h')}
        for fn, F in flts.items():
            for X in EXITS:
                T = run(R, F, X, BW)
                if not len(T): continue
                g = T.groupby('entry').usd.sum(); dd = T.groupby('day').usd.sum(); a = g.sort_values(ascending=False).values
                rows.append(dict(bands=BW, timeframe=tf, filter=fn, exit=X, trades=len(g), win=f'{(g > 0).mean():.0%}', usd=round(g.sum()), per_trade=round(g.mean(), 1),
                                 no_top3=round(a[3:].sum()), green_days=f'{(dd > 0).sum()}/{len(C.DAYS)}'))
                print(rows[-1], flush=True)
        pd.DataFrame(rows).to_csv(OUT + f'exits_summary{SUF}.csv', index=False)
    S = pd.DataFrame(rows); print(S.sort_values('usd', ascending=False).head(25).to_string(index=False))
