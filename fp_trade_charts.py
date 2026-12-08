"""Phone charts of winning and losing trades: Tokyo open + in-line news fair-price fade, 1.5R target."""
import os, textwrap, numpy as np, pandas as pd, matplotlib
os.environ.update(START='2026-06-01', END='2026-12-05')
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import fair_price as FP
OUT = 'results/fair_price/challenge/charts/'; os.makedirs(OUT, exist_ok=True)
INK, MUTE, GRID, UP, DN, FAIR = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#257de0'
T = pd.concat([pd.read_csv(f'results/fair_price/challenge/tokyo_rr15_trades_{x}.csv') for x in ('tune', 'check')])
T['entry'] = pd.to_datetime(T.entry, utc=True).dt.tz_convert('America/New_York'); T['exit'] = pd.to_datetime(T.exit, utc=True).dt.tz_convert('America/New_York')
idx = {t: i for i, t in enumerate(FP.ts)}
o, h, l, c, dl, atr, ts = FP.o, FP.h, FP.l, FP.c, FP.dl, FP.atr, FP.ts
NEWSNAME = {'2026-09-16 14': 'FOMC rate hike (expected)', '2026-10-14 08': 'CPI (Sep), in line', '2026-06-10 08': 'CPI (May), in line',
            '2026-07-29 14': 'FOMC hold (expected)', '2026-11-13 08': 'PPI (Oct), in line', '2026-09-10 08': 'PPI (Aug), in line', '2026-09-11 08': 'CPI (Aug), in line'}


def chart(r, num, kind):
    ei = idx[r.entry]; xi = idx[r.exit]; d = int(r.side)
    # session / release start = first bar of the window that contains the entry
    if r.session == 'TOKYO':
        mm = 1200 if r.entry.month < 11 else 1140
        i0 = max(j for j in range(ei - 200, ei + 1) if FP.F.m.values[j] == mm)
    else:
        i0 = max(j for j in range(ei - 120, ei + 1) if FP.F.m.values[j] in (510, 840))
    a = atr[i0]; fp = r.fair; stretch = fp - d * 2 * a; tgt = r.e + d * 1.5 * r.risk
    lo, hi = i0 - 60, min(xi + 25, len(o) - 1); x = np.arange(lo, hi + 1); sl = slice(lo, hi + 1)
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.4, 1], hspace=.06))
    for xx, oo, hh, ll, cc in zip(x, o[sl], h[sl], l[sl], c[sl]):
        col = UP if cc >= oo else DN
        ax.plot([xx, xx], [ll, hh], color=col, lw=.8, zorder=3)
        ax.add_patch(plt.Rectangle((xx - .35, min(oo, cc)), .7, max(abs(cc - oo), .25), color=col, zorder=4))
    ax.axvspan(lo - .5, i0 - .5, color='#257de0', alpha=.06, lw=0)
    ax.text(lo + 1, 1.0, ' the hour before = where FAIR PRICE is measured', transform=ax.get_xaxis_transform(), va='bottom', fontsize=7.5, color=FAIR)
    ax.axvline(i0 - .5, color='#888', ls='--', lw=1)
    ax.hlines(fp, lo, hi + 6, color=FAIR, lw=2.2, zorder=5); ax.text(hi + 6.5, fp, f'FAIR\n{fp:,.0f}', color=FAIR, va='center', fontsize=8, fontweight='bold')
    ax.hlines(stretch, i0, hi + 6, color='#e07b00', lw=1.4, ls=(0, (5, 3)), zorder=5)
    ax.text(hi + 6.5, stretch, f'2 ATR\nstretch\n{stretch:,.0f}', color='#e07b00', va='center', fontsize=7.5, fontweight='bold')
    ax.hlines(r.stop, ei - .5, xi + 4, color=DN, lw=1.6, ls=(0, (3, 2)), zorder=6); ax.text(xi + 6, r.stop, f'stop {r.stop:,.0f}', color=DN, va='center', fontsize=8, fontweight='bold')
    ax.hlines(tgt, ei - .5, xi + 4, color=UP, lw=1.6, ls=(0, (3, 2)), zorder=6); ax.text(xi + 6, tgt, f'target 1.5R {tgt:,.0f}', color=UP, va='center', fontsize=8, fontweight='bold')
    ax.axvspan(ei - .5, xi + .5, color='#191919', alpha=.05)
    ax.add_patch(plt.Rectangle((ei - 1.5, l[ei - 1] - .1 * a), 1, h[ei - 1] - l[ei - 1] + .2 * a, fill=False, ec='#6d3fd8', lw=2, zorder=7))
    ax.annotate('TRIGGER\ncandle turns\n+ delta agrees', (ei - 1, h[ei - 1] if d == -1 else l[ei - 1]), xytext=(ei - 22, (l[ei - 1] - 1.0 * a) if d == -1 else (h[ei - 1] + 1.0 * a)),
                fontsize=7.5, color='#6d3fd8', fontweight='bold', arrowprops=dict(arrowstyle='->', color='#6d3fd8'), ha='center')
    ax.scatter([ei], [r.e], marker='v' if d == -1 else '^', s=190, color=INK, edgecolor='white', zorder=9)
    xp = r.e + d * r.R * r.risk + d * .75 if r.why != 'stop' else r.stop
    ax.scatter([xi], [xp], marker='X', s=140, color=UP if r.R > 0 else DN, edgecolor='white', zorder=9)
    cols = np.where(dl[sl] >= 0, UP, DN)
    ax2.bar(x, dl[sl], color=cols, width=.8); ax2.axhline(0, color='#999', lw=.7)
    ax2.bar([ei - 1], [dl[ei - 1]], color='#6d3fd8', width=.9)
    ax2.axvline(i0 - .5, color='#888', ls='--', lw=1); ax2.axvspan(ei - .5, xi + .5, color='#191919', alpha=.05)
    ax2.set_ylabel('delta per 1-min bar\n(buy - sell contracts)', color=MUTE, fontsize=8)
    for a_ in (ax, ax2):
        a_.grid(axis='y', color=GRID, lw=.7); a_.set_axisbelow(True)
        for s in ('top', 'right', 'left'): a_.spines[s].set_visible(False)
        a_.tick_params(colors=MUTE, length=0, labelsize=8)
    tk = [j for j in x if ts[j].minute % 15 == 0]; ax2.set_xticks(tk); ax2.set_xticklabels([f'{ts[j]:%H:%M}' for j in tk]); ax2.set_xlim(lo - 1, hi + 18)
    what = 'Tokyo open' if r.session == 'TOKYO' else NEWSNAME.get(f'{ts[i0]:%Y-%m-%d %H}', 'news release')
    res = f'{"+" if r.usd > 0 else "-"}${abs(r.usd):,.0f}'
    ax.set_title(f'{kind} {res} ({r.R:+.1f}R) · {"SHORT" if d == -1 else "LONG"} · {what}\n{r.entry:%a %b %-d %Y}, ET', loc='left', fontsize=12, fontweight='bold', color=INK, pad=22)
    push = 'up' if d == -1 else 'down'
    txt = [f'1 FAIR = VWAP of the hour before the {"open" if r.session == "TOKYO" else "release"}: {fp:,.1f}.',
           f'2 STRETCH: price pushed {push} more than 2 ATR from fair (ATR {a:.0f} pts -> line at {stretch:,.0f}).',
           f'3 TRIGGER: the 1-min candle at {ts[ei - 1]:%H:%M} closed {"red" if d == -1 else "green"} AND its delta was {"negative" if d == -1 else "positive"} ({dl[ei - 1]:+.0f}).',
           f'4 ENTRY: {"sell" if d == -1 else "buy"} the next candle open {r.e:,.2f}.  STOP: push extreme +0.25 ATR = {r.stop:,.2f} ({r.risk:.1f} pts = 1R).',
           f'5 TARGET 1.5R = {tgt:,.2f} (fair is further away: {abs(fp - r.e) / r.risk:.1f}R).  RESULT: {r.why} at {r.exit:%H:%M} -> {res}.']
    txt = sum((textwrap.wrap(t, 62, subsequent_indent='   ') for t in txt), [])
    fig.text(.03, .012, '\n'.join(txt), fontsize=8.2, family='monospace', va='bottom', color=INK)
    fig.subplots_adjust(left=.13, right=.83, top=.92, bottom=.035 + .0118 * len(txt))
    p = OUT + f'{num}_{kind.lower()}_{r.session.lower()}_{r.entry:%m%d}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); return p


PICK = [('WIN', 'TOKYO', '2026-07-28'), ('WIN', 'TOKYO', '2026-10-19'), ('WIN', 'NEWS_INLINE', '2026-09-16'),
        ('LOSS', 'TOKYO', '2026-06-10'), ('LOSS', 'TOKYO', '2026-11-05'), ('LOSS', 'NEWS_INLINE', '2026-10-14')]
for n, (k, s, d) in enumerate(PICK, 1):
    r = T[(T.session == s) & (T.entry.dt.strftime('%Y-%m-%d') == d)].iloc[0]; print(chart(r, n, k))
