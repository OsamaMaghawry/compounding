"""Market structure on the 5-second NQ chart (user, Dec 8). Price, VWAP (from 18:00 ET) and cumulative delta only.
Swings = zigzag: a swing high is confirmed once price falls THR points below it (and the reverse for lows).
Labels shown ONLY for the side of VWAP the swing is on:
  above VWAP -> HH (higher high) / HL (higher low)      below VWAP -> LH (lower high) / LL (lower low)
Delta gets its own swings (same zigzag on cumulative delta) labeled the same way, using price vs VWAP at that moment."""
import sys, os, numpy as np, pandas as pd, databento as db, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
SRC = '/home/user/market-data/databento/GLBX_NQ_trades/2026-06/'; OUT = 'results/structure_5s/'
INK, MUTE, GRID, UP, DN, VW, PUR = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#e0a000', '#6d3fd8'


def load(days):
    t = pd.concat([db.DBNStore.from_file(f'{SRC}NQ_trades_{d}.dbn.zst').to_df(price_type='float', pretty_ts=True, map_symbols=False).reset_index() for d in days])
    t['sgn'] = np.where(t.side == 'B', 1, np.where(t.side == 'A', -1, 0)) * t['size']
    t['b'] = t.ts_event.dt.floor('5s'); g = t.groupby('b')
    B = pd.DataFrame({'o': g.price.first(), 'h': g.price.max(), 'l': g.price.min(), 'c': g.price.last(), 'v': g['size'].sum(),
                      'pv': (t.price * t['size']).groupby(t.b).sum(), 'dl': g.sgn.sum()}).reset_index()
    B['ts'] = B.b.dt.tz_convert('America/New_York'); B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date
    B['vwap'] = B.groupby('gday').pv.cumsum() / B.groupby('gday').v.cumsum()
    B['cvd'] = B.groupby('gday').dl.cumsum()
    # adaptive swing size, known before each bar: K x 1-minute ATR(14) for price, K x average |1-minute delta|(14) for delta
    m = B.set_index('ts').resample('1min').agg({'h': 'max', 'l': 'min', 'c': 'last', 'dl': 'sum'}).dropna()
    tr = np.maximum(m.h - m.l, np.maximum(abs(m.h - m.c.shift()), abs(m.l - m.c.shift())))
    m['atr'] = tr.rolling(14).mean().shift(); m['adl'] = m.dl.abs().rolling(14).mean().shift()
    k = B.ts.dt.floor('1min'); B['atr1m'] = k.map(m.atr).values; B['adl1m'] = k.map(m.adl).values
    return B


def zigzag(hi, lo, thr):
    """Alternating swings [(index, price, +1 high / -1 low)], confirmed after a reversal of thr (number or per-bar array)."""
    thr = np.broadcast_to(np.asarray(thr, float), (len(hi),)); S = []; d = 0; ei, ex = 0, hi[0]; li, lx = 0, lo[0]
    for i in range(1, len(hi)):
        # a swing is confirmed only by LATER candles (never by the same 5-second candle that made the high/low)
        if d == 1:
            if hi[i] > ex: ei, ex = i, hi[i]
            elif ex - lo[i] >= thr[i]: S.append((ei, ex, 1)); d = -1; li, lx = i, lo[i]
            continue
        if d == -1:
            if lo[i] < lx: li, lx = i, lo[i]
            elif hi[i] - lx >= thr[i]: S.append((li, lx, -1)); d = 1; ei, ex = i, hi[i]
            continue
        if hi[i] > ex: ei, ex = i, hi[i]
        if lo[i] < lx: li, lx = i, lo[i]
        if d == 0:
            if ex - lo[i] >= thr[i]: S.append((ei, ex, 1)); d = -1; li, lx = i, lo[i]
            elif hi[i] - lx >= thr[i]: S.append((li, lx, -1)); d = 1; ei, ex = i, hi[i]
    return S


def structure(S):
    """Human-style structure from alternating swings. Uptrend: a swing high ABOVE the last structure high = HH, and the
    lowest low since that old high = HL (the protected low). A swing low BELOW the protected HL flips the trend down.
    Downtrend mirror: a low below the last structure low = LL, the highest high since = LH (protected high).
    Pullbacks that break nothing are internal and get no label. Returns [(idx, price, kind, label, pair_id)]."""
    if len(S) < 3: return []
    out, trend, pid = [], 0, 0
    hs = [s for s in S[:3] if s[2] == 1]; ls_ = [s for s in S[:3] if s[2] == -1]
    mh, ml = max(hs, key=lambda s: s[1]), min(ls_, key=lambda s: s[1])     # current structure high / low
    since = []                                                               # swings since the last break
    for sw in S[3:]:
        i, p, k = sw
        if k == 1 and p > mh[1]:                                             # break up
            lows = [s for s in since if s[2] == -1]
            if trend == 1 and lows:
                hl = min(lows, key=lambda s: s[1]); pid += 1; out += [(*hl, 'HL', pid), (i, p, k, 'HH', pid)]; ml = hl
            else:
                ml = min(lows, key=lambda s: s[1]) if lows else ml
            trend, mh, since = 1, sw, []; continue
        if k == -1 and p < ml[1]:                                            # break down
            highs = [s for s in since if s[2] == 1]
            if trend == -1 and highs:
                lh = max(highs, key=lambda s: s[1]); pid += 1; out += [(*lh, 'LH', pid), (i, p, k, 'LL', pid)]; mh = lh
            else:
                mh = max(highs, key=lambda s: s[1]) if highs else mh
            trend, ml, since = -1, sw, []; continue
        since.append(sw)
    return out


def label(Z, above, vals=None):
    """Every swing compared with the previous swing of the same kind (high vs high, low vs low).
    vals = the series being compared (price swing levels by default, or delta read at the SAME swing candles).
    Kept only if it fits the VWAP side: above -> HH/HL, below -> LH/LL. Returns [(idx, value, kind, label, seq)]."""
    out = []; prev = {}
    for q, (i, p, k) in enumerate(Z):
        v = p if vals is None else vals[i]; r = prev.get(k); prev[k] = v
        if r is None: continue
        lab = ('HH' if v > r else 'LH') if k == 1 else ('HL' if v > r else 'LL')
        out.append((i, v, k, lab, q))
    return out


def side_ok(lab, ab): return (lab in ('HH', 'HL')) == bool(ab)


def chart(W, title, fn, kp, kd):
    W = W.reset_index(drop=True); thr_p = np.maximum(6, kp * W.atr1m.values); thr_d = np.maximum(150, kd * W.adl1m.values); x = np.arange(len(W)); h, l, o, c = W.h.values, W.l.values, W.o.values, W.c.values
    above = (W.c > W.vwap).values
    Z = zigzag(h, l, thr_p); cv = W.cvd.values
    P = label(Z, above); D = {x[4]: x for x in label(Z, above, cv)}
    SP = [x for x in P if side_ok(x[3], above[x[0]])]                     # price labels that fit the VWAP side
    SD = [(*D[x[4]][:4], x[4], x[3]) for x in SP if x[4] in D]             # delta at the same swing candles (+ price label)
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[3, 1.25], hspace=.04))
    up = c >= o
    a.vlines(x, l, h, color=np.where(up, UP, DN), lw=.5, zorder=3)
    a.bar(x, np.maximum(abs(c - o), .25), bottom=np.minimum(o, c), width=.8, color=np.where(up, UP, DN), zorder=4)
    a.plot(x, W.vwap, color=VW, lw=2.2, zorder=5, label='VWAP (from 18:00 ET)')
    for ax_, S, y in ((a, SP, None), (b, SD, cv)):
        for q in range(1, len(S)):                                           # join swings that are next to each other
            if S[q][4] == S[q - 1][4] + 1:
                pl = S[q][-1] if len(S[q]) == 6 else S[q][3]
                ax_.plot([S[q - 1][0], S[q][0]], [S[q - 1][1], S[q][1]], color=UP if pl in ('HH', 'HL') else DN, lw=1.1, alpha=.6, zorder=6)
        for sw in S:
            i, p, k, lab = sw[:4]; agree = len(sw) < 6 or sw[5] == lab
            col = (UP if lab in ('HH', 'HL') else DN) if agree else '#9a9a9a'

            ax_.scatter([i], [p], s=28, color=col, zorder=8, edgecolor='white', lw=.6)
            ax_.annotate(lab, (i, p), xytext=(0, 7 if k == 1 else -12), textcoords='offset points', ha='center', fontsize=8, fontweight='bold', color=col, zorder=9)
    b.plot(x, cv, color=PUR, lw=1.2, zorder=4); b.axhline(cv[0], color=GRID, lw=.8)
    # shade side of VWAP
    for ax_ in (a, b):
        ax_.fill_between(x, 0, 1, where=above, transform=ax_.get_xaxis_transform(), color=UP, alpha=.045, lw=0)
        ax_.fill_between(x, 0, 1, where=~above, transform=ax_.get_xaxis_transform(), color=DN, alpha=.045, lw=0)
        ax_.grid(axis='y', color=GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=MUTE, length=0, labelsize=8)
        for s in ('top', 'right', 'left'): ax_.spines[s].set_visible(False)
    a.set_title(title, loc='left', fontsize=12, fontweight='bold', color=INK, pad=12)
    a.legend(loc='upper left', fontsize=8, frameon=False)
    b.set_ylabel('cumulative delta', color=MUTE, fontsize=8)
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % 5 == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    note = (f'5-second candles. Shading: green = price above VWAP (uptrend structure HH/HL only), red = below (downtrend LH/LL only).\n'
            f'Each high is compared with the previous high, each low with the previous low. Delta is read at the SAME swing candles (grey = delta disagrees with price). Swing = turn of {kp:g} x the 1-minute ATR (~{np.median(thr_p):.0f} pts).')
    fig.text(.03, .012, note, fontsize=7.6, color=INK, va='bottom', wrap=True)
    fig.subplots_adjust(left=.13, right=.97, top=.95, bottom=.07); fig.savefig(OUT + fn, facecolor='white'); plt.close(fig)
    return SP, SD


if __name__ == '__main__':
    B = load(['2026-06-01', '2026-06-02', '2026-06-03'])
    B.drop(columns='b').to_csv(OUT + 'nq_5s_2026-06-01_02.csv.gz', index=False)
    thr_p, thr_d = float(os.environ.get('KP', .6)), float(os.environ.get('KD', .6))
    rows = []
    for day in ('2026-06-01', '2026-06-02'):
        for s, e in (('09:30', '10:00'), ('10:00', '10:30'), ('10:30', '11:00'), ('11:00', '11:30')):
            W = B[(B.ts >= f'{day} {s}') & (B.ts < f'{day} {e}')]
            fn = f'{day}_{s.replace(":", "")}.png'
            SP, SD = chart(W, f'NQ 5-second · {pd.Timestamp(day):%a %b %-d} · {s}–{e} ET', fn, thr_p, thr_d)
            for i, p, k, lab, _ in SP:
                if 1: rows.append(dict(day=day, window=s, what='price', time=f'{W.ts.iloc[i]:%H:%M:%S}', level=p, label=lab))
            for i, p, k, lab, _, plab in SD:
                if 1: rows.append(dict(day=day, window=s, what='delta', time=f'{W.ts.iloc[i]:%H:%M:%S}', level=p, label=lab))
            print(fn)
    pd.DataFrame(rows).to_csv(OUT + 'swings.csv', index=False)


def chart_all(D, Z, t0, t1, title, fn):
    """Zoomed chart: EVERY swing high and low (H, L alternating), each labeled HH/LH or HL/LL against the previous one.
    Swings are found once on the whole day (D, Z), so a swing never changes between charts."""
    m = ((D.ts >= t0) & (D.ts < t1)).values; idx = np.nonzero(m)[0]; a0, a1 = idx[0], idx[-1]
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); o, h, l, c = W.o.values, W.h.values, W.l.values, W.c.values
    cvd_all = D.cvd.values; L = label(Z, None) ; Ld = {q: v for (_, v, _, _, q) in label(Z, None, cvd_all)}
    S = [(i - a0, p, k, lab, q) for (i, p, k, lab, q) in L if a0 <= i <= a1]
    above = (W.c > W.vwap).values
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[3, 1.25], hspace=.04))
    up = c >= o
    a.vlines(x, l, h, color=np.where(up, UP, DN), lw=.9, zorder=3)
    a.bar(x, np.maximum(abs(c - o), .25), bottom=np.minimum(o, c), width=.7, color=np.where(up, UP, DN), zorder=4)
    a.plot(x, W.vwap, color=VW, lw=2.2, zorder=5, label='VWAP (from 18:00 ET)')
    b.plot(x, W.cvd, color=PUR, lw=1.3, zorder=4)
    def col(lab): return UP if lab in ('HH', 'HL') else DN
    # zigzag through all swings in view (plus the one before / after so the line reaches the edges)
    xs = [s[0] for s in S]; ys = [s[1] for s in S]; a.plot(xs, ys, color='#555', lw=1, zorder=6)
    ds = [Ld.get(s[4], np.nan) for s in S]; dx = [s[0] for s in S]
    dxx = [s[0] for s in S]; dyy = [cvd_all[s[0] + a0] for s in S]; b.plot(dxx, dyy, color='#555', lw=1, zorder=6)
    for (i, p, k, lab, q) in S:
        a.scatter([i], [p], s=34, color=col(lab), zorder=8, edgecolor='white', lw=.7)
        a.annotate(f"{'H' if k == 1 else 'L'}\n{lab}" if k == 1 else f"{lab}\n{'L'}", (i, p), xytext=(0, 8 if k == 1 else -9), textcoords='offset points',
                   ha='center', va='bottom' if k == 1 else 'top', fontsize=7.5, fontweight='bold', color=col(lab), zorder=9, linespacing=.9)
        dv = cvd_all[i + a0]; prev = [cvd_all[s2[0]] for s2 in Z if s2[2] == k and s2[0] < i + a0]
        dlab = None if not prev else (('HH' if dv > prev[-1] else 'LH') if k == 1 else ('HL' if dv > prev[-1] else 'LL'))
        if dlab:
            b.scatter([i], [dv], s=26, color=col(dlab), zorder=8, edgecolor='white', lw=.6)
            b.annotate(dlab, (i, dv), xytext=(0, 6 if k == 1 else -7), textcoords='offset points', ha='center', va='bottom' if k == 1 else 'top',
                       fontsize=7, fontweight='bold', color=col(dlab), zorder=9)
    for ax_ in (a, b):
        ax_.fill_between(x, 0, 1, where=above, transform=ax_.get_xaxis_transform(), color=UP, alpha=.045, lw=0)
        ax_.fill_between(x, 0, 1, where=~above, transform=ax_.get_xaxis_transform(), color=DN, alpha=.045, lw=0)
        ax_.grid(axis='y', color=GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=MUTE, length=0, labelsize=8)
        for s in ('top', 'right', 'left'): ax_.spines[s].set_visible(False)
    a.set_title(title, loc='left', fontsize=12, fontweight='bold', color=INK, pad=12); a.legend(loc='upper left', fontsize=8, frameon=False)
    b.set_ylabel('cumulative delta', color=MUTE, fontsize=8)
    tk = [j for j in x if W.ts[j].second == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' if W.ts[j].minute % 2 == 0 else '' for j in tk])
    b.set_xlim(-2, len(W) + 2)
    note = ('5-second candles. EVERY swing high (H) and swing low (L) is marked, joined by the dark line. Each high is labeled against the high\n'
            'before it (HH higher / LH lower), each low against the low before it (HL higher / LL lower). Green = HH/HL, red = LH/LL.\n'
            'Delta (bottom) is read at the same swing candles and labeled the same way. Shading: green above VWAP, red below.\n'
            'Swing = price turns 0.6 x the 1-minute ATR from the high/low. Swings are found once on the whole day, so they never move.')
    fig.text(.03, .012, note, fontsize=7.2, color=INK, va='bottom')
    fig.subplots_adjust(left=.13, right=.97, top=.95, bottom=.075); fig.savefig(OUT + fn, facecolor='white'); plt.close(fig)
    return [(f'{W.ts[i]:%H:%M:%S}', 'high' if k == 1 else 'low', p, lab) for (i, p, k, lab, q) in S]


def run_all(windows, kp=.6):
    B = pd.read_csv(OUT + 'nq_5s_2026-06-01_02.csv.gz'); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
    B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str); rows = []
    for day, ws in windows.items():
        D = B[B.gday == day].reset_index(drop=True); thr = np.maximum(6, kp * D.atr1m.fillna(D.atr1m.median()).values)
        Z = zigzag(D.h.values, D.l.values, thr)
        for s, e in ws:
            fn = f'zoom_{day}_{s.replace(":", "")}.png'
            for r in chart_all(D, Z, f'{day} {s}', f'{day} {e}', f'NQ 5-second · {pd.Timestamp(day):%a %b %-d} · {s}–{e} ET', fn): rows.append((day, *r))
            print(fn)
    pd.DataFrame(rows, columns=['day', 'time', 'swing', 'price', 'label']).to_csv(OUT + 'zoom_swings.csv', index=False)
