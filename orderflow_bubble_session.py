"""All trades of one session on one chart with big-trade bubbles (knife + flip / reverse with active management).
usage: python3 orderflow_bubble_session.py <trades csv> <session>"""
import sys, textwrap, numpy as np, pandas as pd, matplotlib
f, ses = sys.argv[1:3]; sys.argv = ['x']
exec(open('orderflow_vwap_cross.py').read().split("if __name__")[0])
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
T = pd.read_csv(f); T = T[T.session == ses].copy()
for k in ('entry', 'exit'): T[k] = pd.to_datetime(T[k], utc=True).dt.tz_convert('America/New_York')
P = prep(ses); b, st, A = P['b'], P['st'], P['A']
pos = lambda t: int(np.nonzero((b.ts == t).values)[0][0])
ie0, ix1 = pos(T.entry.min()), pos(T.exit.max())
lo, hi = max(0, ie0 - 50), min(len(b) - 1, ix1 + 30); x = np.arange(lo, hi + 1); B = b.iloc[lo:hi + 1]
fig, ax = plt.subplots(2, 1, figsize=(19, 12.5), sharex=True, gridspec_kw=dict(height_ratios=[2.5, 1], hspace=.05))
def candles(a, o, h, l, c):
    col = np.where(c >= o, '#26a69a', '#ef5350'); a.vlines(x, l, h, color=col, lw=1, zorder=2); a.bar(x, np.abs(c - o) + 1e-9, bottom=np.minimum(o, c), color=col, width=.7, zorder=2)
candles(ax[0], B.o.values, B.h.values, B.l.values, B.c.values)
ax[0].plot(x, A[lo:hi + 1], color='#f2a600', lw=2.4, label='VWAP (from 18:00)', zorder=3)
if os.environ.get('BANDS'):
    tp = (b.h + b.l + b.c) / 3; v = b.vol.clip(lower=0); m = (tp * v).cumsum() / v.cumsum(); sd = np.sqrt(((tp * tp * v).cumsum() / v.cumsum() - m * m).clip(lower=0)).values
    SD = np.r_[np.nan, sd[:-1]]
    for k, ls in ((1, '--'), (2, ':')):
        for sg in (1, -1):
            ax[0].plot(x, A[lo:hi + 1] + sg * k * SD[lo:hi + 1], color='#f2a600', lw=1.3, ls=ls, alpha=.9, zorder=3, label=f'VWAP +-{k} SD' if sg == 1 else None)
tt = np.array([int(t.timestamp()) for t in b.ts]); g = P['big']; g = g[(g.time >= tt[lo]) & (g.time < tt[hi] + 120)]
gx = lo + (g.time.values - tt[lo]) / 120 - .5
for dr, col, lab in ((1, '#00a040', 'big aggressive BUYER (>= 20 lots)'), (-1, '#e0301e', 'big aggressive SELLER (>= 20 lots)')):
    m = g.dir.values == dr
    ax[0].scatter(gx[m], g.px.values[m], s=g['size'].values[m] * 5, color=col, alpha=.28, edgecolor=col, lw=.6, zorder=4, label=lab)
rows = []
NAME = {'KNIFE': 'falling knife', 'FLIP': 'VWAP rejection after the knife', 'REVERSE': 'stop-and-reverse (support broke)', 'WEAK-REVERSE': 'reverse on weakness', 'PUSHFAIL': 'failed push + weakness'}
WHY = {'target': 'target', 'stop': 'stop', 'weakening': 'exit: weakness (delta/bubbles)', 'session end': 'session end', 'breakeven': 'breakeven'}
for k, r in enumerate(T.itertuples(), 1):
    d = int(r.side); ie, ix = pos(r.entry), pos(r.exit); xp = r.e + d * (r.pts + .75)
    ax[0].hlines(r.stop, ie, ix, color='#d62728', lw=1.8, ls=':', zorder=5)
    if np.isfinite(r.tgt): ax[0].hlines(r.tgt, ie, ix, color='#008a17', lw=1.8, ls=':', zorder=5)
    cc = '#008a17' if d == 1 else '#d62728'
    ax[0].scatter(ie, r.e, marker='^' if d == 1 else 'v', s=430, color=cc, edgecolor='k', zorder=7)
    ax[0].annotate(f"#{k} {'BUY' if d == 1 else 'SELL'}", (ie, r.e), xytext=(0, -30 if d == 1 else 22), textcoords='offset points', ha='center', fontsize=11, weight='bold', color=cc,
                   bbox=dict(fc='white', ec=cc, pad=1.5), zorder=8)
    ax[0].scatter(ix, xp, s=240, color='#008a17' if r.usd > 0 else '#d62728', edgecolor='k', zorder=7); ax[0].plot([ie, ix], [r.e, xp], 'k--', lw=1.1, zorder=6)
    ax[0].annotate(f'#{k} out', (ix, xp), xytext=(8, 8), textcoords='offset points', fontsize=9.5, weight='bold', zorder=8)
    rows.append(f"#{k} {'BUY ' if d == 1 else 'SELL'} {r.entry:%H:%M} {NAME[r.setup]:<34} at {r.e:.2f}  stop {r.stop:.2f} ({r.risk:.0f} pts)  ->  {r.exit:%H:%M} "
                f"{WHY.get(r.why, r.why):<28} {r.pts:+7.1f} pts x {r.mnq} MNQ = ${r.usd:+,.0f}   (1 NQ ${r.pts * 20:+,.0f})")
ax[0].legend(loc='upper right', fontsize=9, framealpha=.9); ax[0].grid(alpha=.15); ax[0].set_ylabel('NQ price (2-min candles)')
candles(ax[1], B.co.values, B.ch.values, B.cl.values, B.cc.values)
for v, colr in ((1, '#008a17'), (-1, '#d62728')):
    ax[1].fill_between(x, 0, 1, where=st['dtr'][lo:hi + 1] == v, transform=ax[1].get_xaxis_transform(), color=colr, alpha=.12, lw=0, step='mid')
ax[1].set_ylabel('cumulative delta\n(green bg = delta trend up,\nred bg = down)'); ax[1].grid(alpha=.15)
tk = [i for i in x if b.ts[i].minute % 10 == 0]; ax[1].set_xticks(tk); ax[1].set_xticklabels([f'{b.ts[i]:%H:%M}' for i in tk]); ax[1].set_xlim(lo - 1, hi + 6)
ax[0].set_title(f"NQ {ses}  |  falling knife + active exit + the trade the other way  |  {len(T)} trades = ${T.usd.sum():+,.0f} on MNQ (NQ ${T.usd.sum() * 10:+,.0f})", loc='left', fontsize=14, weight='bold')
fig.text(.01, .005, '\n'.join(rows), fontsize=10, family='monospace', va='bottom')
fig.subplots_adjust(left=.06, right=.98, top=.96, bottom=.035 + .02 * len(rows))
out = f'{OUT}session_{ses}{os.environ.get("TAG", "")}.png'; fig.savefig(out, dpi=95); print(out)
