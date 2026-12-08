"""Phone charts for the structure trigger: price (fair, stretch, push extreme, lower high, broken swing low) + cumulative delta."""
import os, textwrap, numpy as np, pandas as pd, matplotlib
os.environ.update(START='2026-06-01', END='2026-12-05')
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import fair_price as FP
OUT = 'results/fair_price/structure/charts/'; os.makedirs(OUT, exist_ok=True)
INK, MUTE, GRID, UP, DN, FAIR, PUR = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#257de0', '#6d3fd8'
T = pd.concat([pd.read_csv(f'results/fair_price/structure/trades_{p}_pre60_lh.csv') for p in ('tune', 'check')])
T = T[T.session.isin(['TOKYO', 'NY', 'NEWS_INLINE'])]
for col in ('entry', 'exit', 'lower_high_bar'): T[col] = pd.to_datetime(T[col], utc=True).dt.tz_convert('America/New_York')
idx = {t: i for i, t in enumerate(FP.ts)}; o, h, l, c, dl, atr, ts, m = FP.o, FP.h, FP.l, FP.c, FP.dl, FP.atr, FP.ts, FP.F.m.values


def chart(r, num, kind):
    ei, xi, k2 = idx[r.entry], idx[r.exit], idx[r.lower_high_bar]; d = int(r.side)
    starts = {'TOKYO': (1200, 1140), 'NY': (570,), 'NEWS_INLINE': (510, 840)}[r.session]
    i0 = max(j for j in range(ei - 200, ei + 1) if m[j] in starts); a = atr[i0]
    kX = i0 + int(np.argmax(h[i0:ei]) if d == -1 else np.argmin(l[i0:ei]))
    sw_i = kX + 1 + int(np.argmin(l[kX + 1:k2]) if d == -1 else np.argmax(h[kX + 1:k2])); sw = l[sw_i] if d == -1 else h[sw_i]
    tgt = r.e + d * 1.5 * r.risk; stretch = r.fair - d * 2 * a
    lo, hi = i0 - 30, min(xi + 20, len(o) - 1); x = np.arange(lo, hi + 1); sl = slice(lo, hi + 1)
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.3, 1], hspace=.06))
    for xx, oo, hh, ll, cc in zip(x, o[sl], h[sl], l[sl], c[sl]):
        col = UP if cc >= oo else DN; ax.plot([xx, xx], [ll, hh], color=col, lw=.8, zorder=3)
        ax.add_patch(plt.Rectangle((xx - .35, min(oo, cc)), .7, max(abs(cc - oo), .25), color=col, zorder=4))
    ax.axvline(i0 - .5, color='#888', ls='--', lw=1)
    ax.hlines(r.fair, lo, hi + 5, color=FAIR, lw=2.2); ax.text(hi + 5.5, r.fair, f'FAIR\n{r.fair:,.0f}', color=FAIR, va='center', fontsize=8, fontweight='bold')
    ax.hlines(stretch, i0, hi + 5, color='#e07b00', lw=1.3, ls=(0, (5, 3))); ax.text(hi + 5.5, stretch, '2 ATR\nstretch', color='#e07b00', va='center', fontsize=7.5, fontweight='bold')
    ax.scatter([kX], [h[kX] if d == -1 else l[kX]], s=90, facecolor='none', edgecolor=INK, lw=1.5, zorder=8)
    ax.annotate('push extreme', (kX, h[kX] if d == -1 else l[kX]), xytext=(0, 12 if d == -1 else -16), textcoords='offset points', ha='center', fontsize=7.5, color=INK)
    ax.scatter([k2], [h[k2] if d == -1 else l[k2]], s=90, facecolor='none', edgecolor=PUR, lw=2, zorder=8)
    ax.annotate('LOWER HIGH' if d == -1 else 'HIGHER LOW', (k2, h[k2] if d == -1 else l[k2]), xytext=(0, 12 if d == -1 else -16), textcoords='offset points', ha='center', fontsize=7.5, color=PUR, fontweight='bold')
    ax.hlines(sw, sw_i, ei, color=PUR, lw=1.6); ax.annotate('swing broken -> ENTRY', (ei - 1, sw), xytext=(-4, -14 if d == -1 else 8), textcoords='offset points', ha='right', fontsize=7.5, color=PUR, fontweight='bold')
    ax.hlines(r.stop, ei - .5, xi + 3, color=DN, lw=1.6, ls=(0, (3, 2))); ax.text(xi + 3.5, r.stop, f'stop {r.stop:,.0f}', color=DN, va='center', fontsize=8, fontweight='bold')
    ax.hlines(tgt, ei - .5, xi + 3, color=UP, lw=1.6, ls=(0, (3, 2))); ax.text(xi + 3.5, tgt, f'target {tgt:,.0f}', color=UP, va='center', fontsize=8, fontweight='bold')
    ax.axvspan(ei - .5, xi + .5, color='#191919', alpha=.05)
    ax.scatter([ei], [r.e], marker='v' if d == -1 else '^', s=180, color=INK, edgecolor='white', zorder=9)
    cd = np.cumsum(dl[i0:hi + 1]); xc = np.arange(i0, hi + 1)
    ax2.plot(xc, cd, color=INK, lw=1.6); ax2.axhline(0, color='#999', lw=.7); ax2.axvline(i0 - .5, color='#888', ls='--', lw=1)
    pk = i0 + int(np.argmax(cd[:ei - i0]) if d == -1 else np.argmin(cd[:ei - i0]))
    ax2.scatter([pk], [cd[pk - i0]], s=70, facecolor='none', edgecolor=INK, lw=1.5, zorder=5)
    ax2.annotate('delta peak' if d == -1 else 'delta low', (pk, cd[pk - i0]), xytext=(0, 9 if d == -1 else -14), textcoords='offset points', ha='center', fontsize=7.5)
    ax2.scatter([ei - 1], [cd[ei - 1 - i0]], s=70, color=PUR, zorder=6)
    ax2.annotate('delta broke its\nown swing ' + ('low' if d == -1 else 'high'), (ei - 1, cd[ei - 1 - i0]), xytext=(10, -24 if d == -1 else 14), textcoords='offset points', fontsize=7.5, color=PUR, fontweight='bold')
    ax2.axvspan(ei - .5, xi + .5, color='#191919', alpha=.05); ax2.set_ylabel('cumulative delta since the open', color=MUTE, fontsize=8)
    for a_ in (ax, ax2):
        a_.grid(axis='y', color=GRID, lw=.7); a_.set_axisbelow(True)
        for s in ('top', 'right', 'left'): a_.spines[s].set_visible(False)
        a_.tick_params(colors=MUTE, length=0, labelsize=8)
    tk = [j for j in x if ts[j].minute % 15 == 0]; ax2.set_xticks(tk); ax2.set_xticklabels([f'{ts[j]:%H:%M}' for j in tk]); ax2.set_xlim(lo - 1, hi + 15)
    what = {'TOKYO': 'Tokyo open', 'NY': 'New York open', 'NEWS_INLINE': 'in-line news'}[r.session]; res = f'{"+" if r.usd > 0 else "-"}${abs(r.usd):,.0f}'
    ax.set_title(f'{kind} {res} ({r.R:+.1f}R) · {"SHORT" if d == -1 else "LONG"} · {what}\n{r.entry:%a %b %-d %Y}, ET', loc='left', fontsize=12, fontweight='bold', color=INK, pad=14)
    hl = 'lower high' if d == -1 else 'higher low'
    txt = [f'1 FAIR = VWAP of the hour before the open: {r.fair:,.0f}. Price stretched > 2 ATR ({2 * a:.0f} pts) {"above" if d == -1 else "below"} it.',
           f'2 PRICE STRUCTURE: after the push extreme, a {hl} formed ({ts[k2]:%H:%M}), then a candle CLOSED {"below" if d == -1 else "above"} the swing {"low" if d == -1 else "high"} {sw:,.0f}.',
           f'3 DELTA STRUCTURE: cumulative delta also made a {hl} and broke its own swing {"low" if d == -1 else "high"}.',
           f'4 ENTRY next open {r.e:,.2f}. STOP beyond the {hl} {r.stop:,.2f} ({r.risk:.0f} pts = 1R). TARGET 1.5R {tgt:,.2f}.',
           f'5 RESULT: {r.why} at {r.exit:%H:%M} -> {res}.']
    txt = sum((textwrap.wrap(t, 62, subsequent_indent='   ') for t in txt), [])
    fig.text(.03, .012, '\n'.join(txt), fontsize=8.2, family='monospace', va='bottom', color=INK)
    fig.subplots_adjust(left=.13, right=.83, top=.93, bottom=.035 + .0118 * len(txt))
    p = OUT + f'{num}_{kind.lower()}_{r.session.lower()}_{r.entry:%m%d}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); return p


W_ = T[T.R > 0].sort_values('entry'); L_ = T[T.R < 0].sort_values('entry')
picks = [('WIN', W_[W_.session == 'TOKYO'].iloc[len(W_[W_.session == 'TOKYO']) // 2]), ('WIN', W_[W_.session == 'NY'].iloc[len(W_[W_.session == 'NY']) // 2]),
         ('WIN', W_[W_.session == 'NEWS_INLINE'].iloc[0]),
         ('LOSS', L_[L_.session == 'TOKYO'].iloc[len(L_[L_.session == 'TOKYO']) // 2]), ('LOSS', L_[L_.session == 'NY'].iloc[len(L_[L_.session == 'NY']) // 2])]
for n, (k, r) in enumerate(picks, 1): print(chart(r, n, k))
