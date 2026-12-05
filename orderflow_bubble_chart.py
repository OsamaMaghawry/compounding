"""One trade with BIG-TRADE BUBBLES: green = aggressive buyer order >= 20 contracts, red = aggressive seller; bubble area ~ size.
usage: python3 orderflow_bubble_chart.py <trades csv> <session> <HH:MM>"""
import sys, numpy as np, pandas as pd, matplotlib
f, ses, hhmm = sys.argv[1:4]; sys.argv = ['x']
exec(open('orderflow_vwap_cross.py').read().split("if __name__")[0])
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
T = pd.read_csv(f)
for k in ('entry', 'exit'): T[k] = pd.to_datetime(T[k], utc=True).dt.tz_convert('America/New_York')
tr = T[(T.session == ses) & (T.entry.dt.strftime('%H:%M') == hhmm)].iloc[0]
P = prep(ses); b, st, A = P['b'], P['st'], P['A']; d = int(tr.side)
ie = int(np.nonzero((b.ts == tr.entry).values)[0][0]); ix = int(np.nonzero((b.ts == tr.exit).values)[0][0])
lo, hi = max(0, ie - 45), min(len(b) - 1, ix + 25); x = np.arange(lo, hi + 1); B = b.iloc[lo:hi + 1]
fig, ax = plt.subplots(2, 1, figsize=(17, 12), sharex=True, gridspec_kw=dict(height_ratios=[2.4, 1], hspace=.05))
def candles(a, o, h, l, c):
    col = np.where(c >= o, '#26a69a', '#ef5350'); a.vlines(x, l, h, color=col, lw=1, zorder=2); a.bar(x, np.abs(c - o) + 1e-9, bottom=np.minimum(o, c), color=col, width=.7, zorder=2)
candles(ax[0], B.o.values, B.h.values, B.l.values, B.c.values)
ax[0].plot(x, A[lo:hi + 1], color='#f2a600', lw=2.4, label='VWAP (from 18:00)', zorder=3)
tt = np.array([int(t.timestamp()) for t in b.ts]); g = P['big']; g = g[(g.time >= tt[lo]) & (g.time < tt[hi] + 120)]
gx = lo + (g.time.values - tt[lo]) / 120 - .5
for dr, col, lab in ((1, '#00a040', 'aggressive BUYER order (>= 20 contracts)'), (-1, '#e0301e', 'aggressive SELLER order (>= 20 contracts)')):
    m = g.dir.values == dr
    ax[0].scatter(gx[m], g.px.values[m], s=g['size'].values[m] * 6, color=col, alpha=.35, edgecolor=col, lw=.8, zorder=4, label=lab)
for sz in (20, 50, 100):
    ax[0].scatter([], [], s=sz * 6, color='#888', alpha=.35, label=f'{sz} contracts')
# support level used (knife) = nearest level to the 3-bar extreme
if tr.setup == 'KNIFE':
    t0 = ie - 1; ext = (b.l.values[t0 - 2:t0 + 1].min() if d == 1 else b.h.values[t0 - 2:t0 + 1].max())
    lv = P['L'][:, t0]; k = int(np.nanargmin(np.abs(lv - ext))); nm = P['names'][k]; nm = {'onl': 'overnight low', 'onh': 'overnight high', 'pdl': "yesterday's low", 'pdh': "yesterday's high", 'pclose': "yesterday's close", 'ma': 'MA cluster', 'ppoc': "yesterday's POC", 'pval': "yesterday's value-area low", 'pvah': "yesterday's value-area high", 'dpoc': "today's POC"}.get(nm, nm)
    ax[0].axhline(lv[k], color='#6a4ce2', lw=1.6, ls='--'); ax[0].text(hi + 1, lv[k], f'support: {nm}' if d == 1 else f'resistance: {nm}', color='#6a4ce2', fontsize=10, weight='bold', va='center')
tgt = tr.tgt if tr.setup == 'KNIFE' else tr.e + d * 2 * tr.risk
ax[0].hlines(tr.stop, ie, ix, color='#d62728', lw=2, ls=':'); ax[0].text(ix + 1, tr.stop, f'STOP {tr.stop:.2f}', color='#d62728', fontsize=10, weight='bold', va='center')
ax[0].hlines(tgt, ie, ix, color='#008a17', lw=2, ls=':'); ax[0].text(ix + 1, tgt, f"TARGET {tgt:.2f} ({'VWAP' if tr.setup == 'KNIFE' else '2 x risk'})", color='#008a17', fontsize=10, weight='bold', va='center')
xp = tr.e + d * (tr.pts + .75)
ax[0].scatter(ie, tr.e, marker='^' if d == 1 else 'v', s=450, color='#008a17' if d == 1 else '#d62728', edgecolor='k', zorder=6)
ax[0].scatter(ix, xp, s=280, color='#008a17' if tr.usd > 0 else '#d62728', edgecolor='k', zorder=6); ax[0].plot([ie, ix], [tr.e, xp], 'k--', lw=1.2, zorder=5)
ax[0].legend(loc='upper left', fontsize=8.5, ncol=2, framealpha=.9, labelspacing=1.2); ax[0].grid(alpha=.15); ax[0].set_ylabel('NQ price (2-min candles)')
candles(ax[1], B.co.values, B.ch.values, B.cl.values, B.cc.values)
for v, colr in ((1, '#008a17'), (-1, '#d62728')):
    ax[1].fill_between(x, 0, 1, where=st['dtr'][lo:hi + 1] == v, transform=ax[1].get_xaxis_transform(), color=colr, alpha=.12, lw=0, step='mid')
ax[1].set_ylabel('cumulative delta'); ax[1].grid(alpha=.15)
tk = [i for i in x if b.ts[i].minute % 10 == 0]; ax[1].set_xticks(tk); ax[1].set_xticklabels([f'{b.ts[i]:%H:%M}' for i in tk]); ax[1].set_xlim(lo - 1, hi + 14)
why = {'KNIFE': ("FALLING KNIFE with big buyers: price was far " + ('below' if d == 1 else 'above') + " VWAP, came to a " + ('support' if d == 1 else 'resistance') +
                 f", big aggressive {'BUYERS' if d == 1 else 'SELLERS'} stepped in (300+ contracts in 6 min) and the candle {'rejected the low' if d == 1 else 'rejected the high'}"
                 f" ({tr.conf}). Entry next bar, stop under the low, target VWAP."),
       'REJECT': (f"VWAP REJECTION: price came from {'above' if d == 1 else 'below'} VWAP, crossed it, could NOT consolidate on the other side and closed back = failed cross. "
                  f"Confirmed by {tr.conf}. Entry next bar, stop beyond the post-cross extreme, target 2 x risk."),
       'ACCEPT': ("VWAP ACCEPTANCE: price crossed VWAP, built a small consolidation on the new side, then broke out of it again with delta / big trades. "
                  "Entry next bar, stop under the box, target 2 x risk.")}[tr.setup]
ax[0].set_title(f"{tr.setup}  |  NQ {ses} ({tr.book})  |  {'BUY' if d == 1 else 'SELL'} {tr.entry:%H:%M} at {tr.e:.2f} -> {tr.exit:%H:%M} {tr.why}  |  {tr.pts:+.1f} pts x {tr.mnq} MNQ = ${tr.usd:+,.0f}  (1 NQ ${tr.pts * 20:+,.0f})",
                loc='left', fontsize=13, weight='bold')
import textwrap; fig.text(.01, .01, '\n'.join(textwrap.wrap(why, 190)), fontsize=11)
fig.subplots_adjust(left=.06, right=.84, top=.96, bottom=.07)
out = f'{OUT}chart_{tr.setup}_{ses}_{hhmm.replace(":", "")}.png'; fig.savefig(out, dpi=100); print(out)
