"""Phone charts of trades from the LOSING out-of-sample period (Jul-Dec 2025, price only, no delta in that file).
Rule shown = the user's choice: normal stop, move the stop to halfway (0.5R) once the trade is +1R.  Target 1.5R."""
import os, sys, textwrap, numpy as np, pandas as pd, matplotlib
os.environ.update(FP_FILE='results/atr_band/oos_year/nq_1m_2025-07_2026-06.csv.gz', LOCAL='1', START='2025-07-01', END='2026-01-01')
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import fair_price as FP
OUT = 'results/fair_price/structure/charts_2025/'; os.makedirs(OUT, exist_ok=True)
INK, MUTE, GRID, UP, DN, FAIR, PUR, ORG = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#257de0', '#6d3fd8', '#e07b00'
T = pd.read_csv('results/fair_price/structure/y2025_h2_price_only.csv')
for col in ('entry', 'exit', 'lower_high_bar'): T[col] = pd.to_datetime(T[col], utc=True).dt.tz_convert('America/New_York')
o, h, l, c, atr, ts = FP.o, FP.h, FP.l, FP.c, FP.atr, FP.ts
W = 0.5  # London half risk


def replay(r):
    """Halfway-after-+1R management. Returns exit bar, exit price, why, bar where the stop moved (or None)."""
    d, e, risk, ei, tend = int(r.side), r.e, r.risk, int(r.ei), int(r.tend)
    tp = e + d * 1.5 * risk; st = e - d * risk; moved = None; why = 'time'
    for v in range(ei, tend + 1):
        if (h[v] >= st) if d == -1 else (l[v] <= st): return v, (st if (o[v] - st) * d > 0 or v == ei else o[v]), ('stop at -0.5R (moved)' if moved else 'stop'), moved
        if (l[v] <= tp) if d == -1 else (h[v] >= tp): return v, (tp if (o[v] - tp) * d < 0 or v == ei else o[v]), 'target', moved
        if moved is None and ((e - l[v]) if d == -1 else (h[v] - e)) / risk >= 1.0: st = e - d * .5 * risk; moved = v
    return tend, c[tend], 'time exit', moved


def chart(r, num, note):
    d = int(r.side); ei, tend = int(r.ei), int(r.tend); i0 = tend - 150; a = atr[i0]
    k2 = int(np.nonzero((ts == r.lower_high_bar).values)[0][0])
    kX = i0 + int(np.argmax(h[i0:ei]) if d == -1 else np.argmin(l[i0:ei]))
    sw_i = kX + 1 + int(np.argmin(l[kX + 1:k2]) if d == -1 else np.argmax(h[kX + 1:k2])); sw = l[sw_i] if d == -1 else h[sw_i]
    xi, xp, why, mv = replay(r); R = ((xp - r.e) * d - FP.COST) / r.risk
    usd = R * 250 * (W if r.session == 'LONDON' else 1)
    tgt = r.e + d * 1.5 * r.risk; stretch = r.fair - d * 2 * a
    lo, hi = max(i0 - 30, 0), min(max(xi + 25, ei + 40), len(o) - 1); x = np.arange(lo, hi + 1); sl = slice(lo, hi + 1)
    fig, ax = plt.subplots(figsize=(7.2, 12.5), dpi=200)
    for xx, oo, hh, ll, cc in zip(x, o[sl], h[sl], l[sl], c[sl]):
        col = UP if cc >= oo else DN; ax.plot([xx, xx], [ll, hh], color=col, lw=.8, zorder=3)
        ax.add_patch(plt.Rectangle((xx - .35, min(oo, cc)), .7, max(abs(cc - oo), .25), color=col, zorder=4))
    ax.axvline(i0 - .5, color='#888', ls='--', lw=1); ax.text(i0, ax.get_ylim()[1] if False else max(h[sl]), ' open', color=MUTE, fontsize=7.5, va='bottom')
    ax.hlines(r.fair, lo, hi + 4, color=FAIR, lw=2.2); ax.text(hi + 5, r.fair, f'FAIR\n{r.fair:,.0f}', color=FAIR, va='center', fontsize=8, fontweight='bold')
    ax.hlines(stretch, i0, hi + 4, color=ORG, lw=1.3, ls=(0, (5, 3))); ax.text(hi + 5, stretch, '2 ATR\nstretch', color=ORG, va='center', fontsize=7.5, fontweight='bold')
    px = h[kX] if d == -1 else l[kX]; ax.scatter([kX], [px], s=90, facecolor='none', edgecolor=INK, lw=1.5, zorder=8)
    near = abs(k2 - kX) <= 6
    ax.annotate('push extreme', (kX, px), xytext=((-8 if near else 0), (24 if near else 12) if d == -1 else (-28 if near else -16)), textcoords='offset points', ha='right' if near else 'center', fontsize=7.5)
    p2 = h[k2] if d == -1 else l[k2]; ax.scatter([k2], [p2], s=90, facecolor='none', edgecolor=PUR, lw=2, zorder=8)
    ax.annotate('LOWER HIGH' if d == -1 else 'HIGHER LOW', (k2 if not near else kX, p2 if not near else px), xytext=((-8 if near else 0), 12 if d == -1 else -16), textcoords='offset points', ha='right' if near else 'center', fontsize=7.5, color=PUR, fontweight='bold')
    ax.hlines(sw, sw_i, ei, color=PUR, lw=1.6); ax.annotate('swing broken -> ENTRY', (ei - 1, sw), xytext=(-4, -14 if d == -1 else 8), textcoords='offset points', ha='right', fontsize=7.5, color=PUR, fontweight='bold')
    ax.hlines(r.stop, ei - .5, (mv or xi) + .5, color=DN, lw=1.6, ls=(0, (3, 2))); ax.text(hi + 5, r.stop, f'stop\n{r.stop:,.0f}', color=DN, va='center', fontsize=8, fontweight='bold')
    if mv:
        hs = r.e - d * .5 * r.risk; ax.hlines(hs, mv - .5, xi + .5, color=DN, lw=1.6, ls=(0, (1, 1)))
        ax.annotate('stop moved halfway to entry\n(-0.5R) once trade was +1R', (mv, hs), xytext=(6, 14 if d == 1 else -26), textcoords='offset points', fontsize=7.5, color=DN, fontweight='bold')
    ax.hlines(tgt, ei - .5, hi + 4, color=UP, lw=1.6, ls=(0, (3, 2))); ax.text(hi + 5, tgt, f'target\n{tgt:,.0f}', color=UP, va='center', fontsize=8, fontweight='bold')
    ax.axvspan(ei - .5, xi + .5, color='#191919', alpha=.05)
    ax.scatter([ei], [r.e], marker='v' if d == -1 else '^', s=180, color=INK, edgecolor='white', zorder=9)
    ax.scatter([xi], [xp], marker='X', s=120, color=UP if R > 0 else DN, edgecolor='white', zorder=9)
    ax.grid(axis='y', color=GRID, lw=.7); ax.set_axisbelow(True)
    for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
    ax.tick_params(colors=MUTE, length=0, labelsize=8)
    tk = [j for j in x if ts[j].minute % 15 == 0]; ax.set_xticks(tk); ax.set_xticklabels([f'{ts[j]:%H:%M}' for j in tk]); ax.set_xlim(lo - 1, hi + 14)
    what = {'TOKYO': 'Tokyo open', 'NY': 'New York open', 'LONDON': 'London open (half risk)'}[r.session]
    res = f'{"+" if usd > 0 else "-"}${abs(usd):,.0f}'; kind = 'WIN' if R > 0 else 'LOSS'
    ax.set_title(f'{kind} {res} ({R:+.1f}R) · {"SHORT" if d == -1 else "LONG"} · {what}\n{r.entry:%a %b %-d %Y}, ET', loc='left', fontsize=12, fontweight='bold', color=INK, pad=14)
    hl = 'lower high' if d == -1 else 'higher low'
    txt = [f'1 FAIR = VWAP of the hour before the open {r.fair:,.0f}. Price stretched > 2 ATR ({2 * a:.0f} pts) {"above" if d == -1 else "below"} it.',
           f'2 After the push extreme a {hl} formed ({ts[k2]:%H:%M}), then a candle closed {"below" if d == -1 else "above"} the swing {"low" if d == -1 else "high"} {sw:,.0f}.',
           f'3 ENTRY {r.e:,.2f} at {r.entry:%H:%M}. STOP {r.stop:,.2f} ({r.risk:.0f} pts = 1R). TARGET 1.5R {tgt:,.2f}. No delta in this file (price only).',
           f'4 RESULT: {why} at {ts[xi]:%H:%M} -> {res}.',
           f'{"WHAT WENT WRONG" if R < 0 else "WHY IT WORKED"}: {note}']
    txt = sum((textwrap.wrap(t, 64, subsequent_indent='   ') for t in txt), [])
    fig.text(.03, .012, '\n'.join(txt), fontsize=8.2, family='monospace', va='bottom', color=INK)
    fig.subplots_adjust(left=.12, right=.85, top=.93, bottom=.035 + .0118 * len(txt))
    p = OUT + f'{num:02d}_{kind.lower()}_{r.session.lower()}_{r.entry:%Y%m%d}.png'; fig.savefig(p, facecolor='white'); plt.close(fig)
    return p, dict(n=num, session=r.session, date=f'{r.entry:%Y-%m-%d %H:%M}', side='short' if d == -1 else 'long', why=why, R=round(R, 2), usd=round(usd),
                   risk_pts=round(r.risk, 1), stretch_atr=round(abs(px - r.fair) / a, 1), fair_dist_R=round(abs(r.fair - r.e) / r.risk, 1),
                   went_against_pts=round(((h[ei:xi + 1].max() - r.e) if d == -1 else (r.e - l[ei:xi + 1].min())), 1), mins_in_trade=xi - ei)


if __name__ == '__main__':
    T['day'] = T.entry.dt.strftime('%Y-%m-%d')
    pick = [x.split(':') for x in sys.argv[1].split(',')]      # session:YYYY-MM-DD:note-key
    NOTES = dict(line.split('|', 1) for line in open(sys.argv[2]).read().strip().split('\n'))
    rows = []
    for n, (s, dday, key) in enumerate(pick, 1):
        r = T[(T.session == s) & (T.day == dday)].iloc[0]; p, info = chart(r, n, NOTES[key]); info['note'] = NOTES[key]; rows.append(info); print(p)
    pd.DataFrame(rows).to_csv(OUT + 'picked_trades.csv', index=False)
