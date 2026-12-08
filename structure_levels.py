"""Turning points on the 5-second chart, Dow-theory style (user, Dec 8). No size threshold: nothing is skipped.
MINOR        every turning point: a candle whose high is above the highs on both sides (lows mirror).
             Highs and lows always alternate: two highs in a row get the lowest low between them added (and vice versa).
INTERMEDIATE a minor high above the minor highs on both sides of it (lows mirror), alternation enforced the same way.
MAJOR        the same rule once more, on the intermediate points.
Each point is labeled against the previous point of the same kind AT ITS LEVEL: HH/LH for highs, HL/LL for lows.
Delta (cumulative, from 18:00 ET) gets its own turning points from its own line, same three levels."""
import os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
OUT = 'results/structure_5s/levels/'
INK, MUTE, GRID, UP, DN, VW, PUR = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#e0a000', '#6d3fd8'


def alternate(P, hi, lo):
    """P = sorted [(idx, kind)] ; enforce H/L alternation by inserting the extreme between two same-kind points."""
    out = []
    for i, k in P:
        if out and out[-1][1] == k:
            j0 = out[-1][0]
            if i - j0 >= 2:                               # the turn between them: extreme of the candles strictly between
                if k == 1: m = j0 + 1 + int(np.argmin(lo[j0 + 1:i])); out.append((m, -1))
                else:      m = j0 + 1 + int(np.argmax(hi[j0 + 1:i])); out.append((m, 1))
            else:                                         # nothing between: keep the more extreme of the two
                prev = out[-1]
                if (k == 1 and hi[i] > hi[prev[0]]) or (k == -1 and lo[i] < lo[prev[0]]): out[-1] = (i, k)
                continue
        out.append((i, k))
    return out


def minor(hi, lo, first_low=None):
    n = len(hi); P = []
    for i in range(1, n - 1):
        isH = hi[i] > hi[i - 1] and hi[i] >= hi[i + 1]; isL = lo[i] < lo[i - 1] and lo[i] <= lo[i + 1]
        if isH and isL:   # outside candle: order by its colour (red candle = high came first)
            P += [(i, 1), (i, -1)] if first_low is not None and not first_low[i] else [(i, -1), (i, 1)]
        elif isH: P.append((i, 1))
        elif isL: P.append((i, -1))
    return alternate(P, hi, lo)


def upper(P, hi, lo):
    """Next level: a high above the highs before and after it at this level (lows mirror)."""
    H = [p for p in P if p[1] == 1]; L = [p for p in P if p[1] == -1]; Q = []
    for S, k, v in ((H, 1, hi), (L, -1, lo)):
        for a in range(1, len(S) - 1):
            x, y, z = v[S[a - 1][0]], v[S[a][0]], v[S[a + 1][0]]
            if (k == 1 and y > x and y >= z) or (k == -1 and y < x and y <= z): Q.append(S[a])
    return alternate(sorted(Q), hi, lo)


def labels(P, hi, lo):
    prev = {}; out = {}
    for i, k in P:
        v = hi[i] if k == 1 else lo[i]; r = prev.get(k); prev[k] = v
        out[(i, k)] = None if r is None else (('HH' if v > r else 'LH') if k == 1 else ('HL' if v > r else 'LL'))
    return out


def levels(hi, lo, first_low=None):
    m = minor(hi, lo, first_low); it = upper(m, hi, lo); mj = upper(it, hi, lo)
    return [(m, labels(m, hi, lo)), (it, labels(it, hi, lo)), (mj, labels(mj, hi, lo))]


def draw(ax, LV, hi, lo, a0, a1, big_labels):
    col = lambda lab: UP if lab in ('HH', 'HL') else DN if lab else MUTE
    style = [dict(lw=.8, c='#9a9a9a', s=14), dict(lw=1.6, c='#4a4a4a', s=55), dict(lw=2.6, c=INK, s=130)]
    for lev, (P, lab) in enumerate(LV):
        V = [(i, hi[i] if k == 1 else lo[i], k) for i, k in P if a0 - 400 <= i <= a1 + 400]
        ax.plot([v[0] - a0 for v in V], [v[1] for v in V], color=style[lev]['c'], lw=style[lev]['lw'], zorder=5 + lev)
        for i, y, k in V:
            if not (a0 <= i <= a1): continue
            L = lab[(i, k)]
            if lev == 0:
                ax.scatter([i - a0], [y], s=style[0]['s'], color=col(L), zorder=8, edgecolor='white', lw=.4)
                ax.annotate(L or '', (i - a0, y), xytext=(0, 4 if k == 1 else -5), textcoords='offset points', ha='center',
                            va='bottom' if k == 1 else 'top', fontsize=6.3 if big_labels else 5.8, color=col(L), zorder=9)
            else:
                ax.scatter([i - a0], [y], s=style[lev]['s'], facecolor='none', edgecolor=col(L), lw=1.6 if lev == 1 else 2.2, zorder=10)
                if big_labels:
                    ax.annotate(f"{'INT' if lev == 1 else 'MAJOR'} {L or ''}", (i - a0, y), xytext=(0, 13 + 9 * lev if k == 1 else -14 - 9 * lev),
                                textcoords='offset points', ha='center', va='bottom' if k == 1 else 'top', fontsize=7.2 + lev,
                                fontweight='bold', color=col(L), zorder=11, bbox=dict(boxstyle='round,pad=.12', fc='white', ec='none', alpha=.85))


def chart(D, LVp, LVd, t0, t1, title, fn):
    m = ((D.ts >= t0) & (D.ts < t1)).values; idx = np.nonzero(m)[0]; a0, a1 = idx[0], idx[-1]
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); o, h, l, c = W.o.values, W.h.values, W.l.values, W.c.values
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.6, 1.6], hspace=.05))
    up = c >= o
    a.vlines(x, l, h, color=np.where(up, UP, DN), lw=.9, zorder=3)
    a.bar(x, np.maximum(abs(c - o), .25), bottom=np.minimum(o, c), width=.6, color=np.where(up, UP, DN), zorder=4)
    a.plot(x, W.vwap, color=VW, lw=2.2, zorder=4)
    b.plot(x, W.cvd, color=PUR, lw=1.2, zorder=4)
    draw(a, LVp, D.h.values, D.l.values, a0, a1, True); cv = D.cvd.values; draw(b, LVd, cv, cv, a0, a1, True)
    above = (W.c > W.vwap).values
    for ax_ in (a, b):
        ax_.fill_between(x, 0, 1, where=above, transform=ax_.get_xaxis_transform(), color=UP, alpha=.04, lw=0)
        ax_.fill_between(x, 0, 1, where=~above, transform=ax_.get_xaxis_transform(), color=DN, alpha=.04, lw=0)
        ax_.grid(axis='y', color=GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=MUTE, length=0, labelsize=8)
        for s in ('top', 'right', 'left'): ax_.spines[s].set_visible(False)
    for ax_, lo_, hi_ in ((a, l.min(), h.max()), (b, W.cvd.min(), W.cvd.max())):        # scale to what is in this window
        pad = (hi_ - lo_) * .12; ax_.set_ylim(lo_ - pad, hi_ + pad)
    a.set_title(title + '   (VWAP = gold line)', loc='left', fontsize=12, fontweight='bold', color=INK, pad=12)
    b.set_ylabel('cumulative delta', color=MUTE, fontsize=8); b.set_xlim(-2, len(W) + 2)
    tk = [j for j in x if W.ts[j].second % 15 == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' if W.ts[j].second == 0 else f':{W.ts[j].second}' for j in tk])
    note = ('MINOR (small dot, thin grey line) = every turning point; label vs the previous minor point.\n'
            'INTERMEDIATE (ring, dark line) = a minor point beyond the minor points on both sides.  MAJOR (big ring, black line) = same rule again.\n'
            'Delta (bottom) has its OWN turning points from its own line, same three levels.  Shading: green above VWAP, red below.')
    fig.text(.03, .012, note, fontsize=7.2, color=INK, va='bottom')
    fig.subplots_adjust(left=.13, right=.97, top=.95, bottom=.07); fig.savefig(OUT + fn, facecolor='white'); plt.close(fig)


if __name__ == '__main__':
    B = pd.read_csv('results/structure_5s/nq_5s_2026-06-01_02.csv.gz'); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
    B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str); rows = []
    win = [(f'09:{m:02d}', f'{9 + (m + 5) // 60:02d}:{(m + 5) % 60:02d}') for m in range(30, 60, 5)]
    for day in ('2026-06-01', '2026-06-02'):
        D = B[B.gday == day].reset_index(drop=True)
        LVp = levels(D.h.values, D.l.values, (D.c < D.o).values); LVd = levels(D.cvd.values, D.cvd.values)
        for nm, LV, hv, lv in (('price', LVp, D.h.values, D.l.values), ('delta', LVd, D.cvd.values, D.cvd.values)):
            for lev, (P, lab) in zip(('minor', 'intermediate', 'major'), LV):
                for i, k in P:
                    if '09:30' <= f'{D.ts[i]:%H:%M}' < '11:30':
                        rows.append(dict(day=day, series=nm, level=lev, time=f'{D.ts[i]:%H:%M:%S}', kind='high' if k == 1 else 'low',
                                         value=hv[i] if k == 1 else lv[i], label=lab[(i, k)]))
        for s, e in win:
            fn = f'{day}_{s.replace(":", "")}.png'; chart(D, LVp, LVd, f'{day} {s}', f'{day} {e}', f'NQ 5-second · {pd.Timestamp(day):%a %b %-d} · {s}–{e} ET', fn); print(fn)
    pd.DataFrame(rows).to_csv(OUT + 'turning_points.csv', index=False)
