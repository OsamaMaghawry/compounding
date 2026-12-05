"""Zoomed swing chart that shows HOW each swing is confirmed: every counted opposite-colour candle is numbered
1, 2, 3 (the 3rd confirms the swing).  The counting below is a copy of orderflow_structure.zigzag() that also
records the count on each bar; the script checks that it finds exactly the same swings.
usage: MARKET_HOURS=1 TF=2 DATA=... python3 orderflow_swing_zoom.py <session> <HH:MM> <HH:MM> [price|delta]"""
import os, sys, numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
os.environ.setdefault('ONLY', sys.argv[1])
import orderflow_structure_strategy as S
from orderflow_structure import zigzag, structure, MIN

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

ses, t0, t1 = sys.argv[1:4]; series = sys.argv[4] if len(sys.argv) > 4 else 'price'
b = S.bars(ses)
o, h, l, c = ((b.o, b.h, b.l, b.c) if series == 'price' else (b.co, b.ch, b.cl, b.cc))
o, h, l, c = (v.values.astype(float) for v in (o, h, l, c))
sw, marks = zigzag_traced(o, h, l, c)
assert [s[:2] for s in sw] == [s[:2] for s in zigzag(o, h, l, c)], 'traced copy differs from zigzag()'
_, lab, tr = structure(h, l, c, o)
hm = b.hm.values; a0 = int(np.argmax(hm >= int(t0[:2]) * 60 + int(t0[3:]))); a1 = int(np.argmax(hm >= int(t1[:2]) * 60 + int(t1[3:])))
x = np.arange(len(b)); W = slice(a0, a1 + 1)
fig, ax = plt.subplots(figsize=(18, 8))
col = np.where(c >= o, '#26a69a', '#ef5350')
ax.vlines(x[W], l[W], h[W], color=col[W], lw=1); ax.bar(x[W], np.abs(c - o)[W] + 1e-9, bottom=np.minimum(o, c)[W], color=col[W], width=0.7)
for v, cc in ((1, '#2e7d32'), (-1, '#c62828')):
    ax.fill_between(x[W], 0, 1, where=tr[W] == v, transform=ax.get_xaxis_transform(), color=cc, alpha=0.07, lw=0, step='mid')
rng_ = h[W].max() - l[W].min(); pad = rng_ * 0.02
for k, n, d in marks:
    if a0 <= k <= a1:   # counted red candles under a high (d=1) are numbered below the bar; green ones above
        ax.annotate(str(n), (k, l[k] - pad if d == 1 else h[k] + pad), ha='center', va='top' if d == 1 else 'bottom',
                    fontsize=9, weight='bold', color='#c62828' if d == 1 else '#1b7f3b')
sx = [s for s in sw if a0 - 30 <= s[0] <= a1]
ax.plot([s[0] for s in sx], [s[2] for s in sx], color='#1f5fbf', lw=1.4)
for s, lb in zip(sw, lab):
    if a0 <= s[0] <= a1:
        cc = '#1b7f3b' if lb in ('HH', 'HL') else '#c62828' if lb in ('LH', 'LL') else '#555'
        ax.annotate(f'{lb}', (s[0], s[2]), textcoords='offset points', xytext=(0, 16 if s[3] == 'H' else -24), ha='center', fontsize=11, weight='bold', color=cc)
        if s[1] <= a1: ax.axvline(s[1], color=cc, lw=0.8, ls=':', alpha=0.7)
ax.set_xlim(a0 - 1, a1 + 1); ax.set_ylim(l[W].min() - rng_ * 0.12, h[W].max() + rng_ * 0.12); ax.grid(alpha=0.2)
ticks = [i for i in range(a0, a1 + 1) if hm[i] % 10 == 0]
ax.set_xticks(ticks); ax.set_xticklabels([f'{hm[i] // 60}:{hm[i] % 60:02d}' for i in ticks])
ax.set_title(f"NQ {ses} {t0}-{t1}, {S.TF}-min {'price' if series == 'price' else 'cumulative delta'} candles: how each swing is confirmed.\n"
             f"Red numbers 1-2-3 = red candles counted after a high (3rd confirms the swing HIGH; dotted line = confirmation bar). "
             f"Green numbers = green candles counted after a low. A new extreme restarts the count.", loc='left', fontsize=10)
out = f'results/orderflow/charts/swing_zoom_{ses}_{t0.replace(":", "")}_{series}_{S.TF}m.png'
fig.tight_layout(); fig.savefig(out, dpi=110); print(out)
