"""Chart one trade of the VWAP-fail model (the user's rejection), step by step.
usage: python3 orderflow_vwap_fail_chart.py 2026-10-30 10:42  [trades csv]"""
import os, sys, numpy as np, pandas as pd, matplotlib
os.environ['FAIL_VWAP'] = 'globex'
exec(open('orderflow_vwap_fail.py').read().split("def fail_signals")[0])
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
ses, hhmm = sys.argv[1:3]
f = sys.argv[3] if len(sys.argv) > 3 else 'results/orderflow/rejection/vwap_fail/globex_fail_vwap_div_2R_trades.csv'
T = pd.read_csv(f); T['entry'] = pd.to_datetime(T.entry, utc=True).dt.tz_convert('America/New_York'); T['exit'] = pd.to_datetime(T.exit, utc=True).dt.tz_convert('America/New_York')
tr = T[(T.session == ses) & (T.entry.dt.strftime('%H:%M') == hhmm)].iloc[0]
b, st, ny, vw, ema = prep(ses); d = int(tr.side)
ie = int(np.nonzero((b.ts == tr.entry).values)[0][0]); ix = int(np.nonzero((b.ts == tr.exit).values)[0][0]); ifail = ie - 1
w = b.atr.values[ifail]; A = vw
# find the probe start: first bar back from the fail bar whose extreme reached the VWAP area after 10 closes on the other side
ip = ifail
for u in range(ifail, max(11, ifail - 7), -1):
    came = np.all(b.c.values[u - 10:u] < A[u - 10:u]) if d == -1 else np.all(b.c.values[u - 10:u] > A[u - 10:u])
    if came and ((b.h.values[u] >= A[u] - .1 * w) if d == -1 else (b.l.values[u] <= A[u] + .1 * w)): ip = u; break
lo, hi = max(0, ip - 40), min(len(b) - 1, ix + 30); x = np.arange(lo, hi + 1); B = b.iloc[lo:hi + 1]
fig, ax = plt.subplots(2, 1, figsize=(17, 12), sharex=True, gridspec_kw=dict(height_ratios=[2.3, 1], hspace=.05))
def candles(a, o, h, l, c):
    col = np.where(c >= o, '#26a69a', '#ef5350'); a.vlines(x, l, h, color=col, lw=1); a.bar(x, np.abs(c - o) + 1e-9, bottom=np.minimum(o, c), color=col, width=.7)
candles(ax[0], B.o.values, B.h.values, B.l.values, B.c.values)
ax[0].plot(x, A[lo:hi + 1], color='#f2a600', lw=2.4, label='VWAP (from the 18:00 Globex open) = the level')
ax[0].fill_between(x, A[lo:hi + 1] - .1 * b.atr.values[lo:hi + 1], A[lo:hi + 1] + .1 * b.atr.values[lo:hi + 1], color='#f2a600', alpha=.2)
ax[0].plot(x, ema[lo:hi + 1], color='#6a4ce2', lw=1.4, ls='--', label='EMA 200 (2-min)')
ax[0].axvspan(ip - 10.5, ip - .5, color='#257de0' if d == -1 else '#ef5350', alpha=.06)
ax[0].hlines(tr.stop, ie, ix, color='#d62728', lw=2, ls=':'); tgt = tr.e + d * 2 * tr.risk
ax[0].hlines(tgt, ie, ix, color='#008a17', lw=2, ls=':')
ax[0].text(ix + 1, tr.stop, f'STOP {tr.stop:.2f} (above the failed push + 0.1 ATR)' if d == -1 else f'STOP {tr.stop:.2f} (below the failed push - 0.1 ATR)', color='#d62728', fontsize=10, weight='bold', va='center')
ax[0].text(ix + 1, tgt, f'TARGET {tgt:.2f} (2 x risk)', color='#008a17', fontsize=10, weight='bold', va='center')
xp = tr.e + d * (tr.pts + .75)
ax[0].scatter(ie, tr.e, marker='v' if d == -1 else '^', s=420, color='#d62728' if d == -1 else '#008a17', edgecolor='k', zorder=6)
ax[0].scatter(ix, xp, s=260, color='#008a17' if tr.usd > 0 else '#d62728', edgecolor='k', zorder=6); ax[0].plot([ie, ix], [tr.e, xp], 'k--', lw=1.2)
def note(a, n, xy, txt, fx, fy):
    a.annotate(f'{n}  {txt}', xy, xytext=(fx, fy), textcoords='axes fraction', fontsize=10.5, weight='bold', va='center',
               bbox=dict(boxstyle='round,pad=.4', fc='white', ec='#333'), arrowprops=dict(arrowstyle='->', lw=1.5, color='#333'), zorder=8)
side = 'below' if d == -1 else 'above'
note(ax[0], '1', (ip - 5, B.c.values[ip - 5 - lo]), f'20 min {side} VWAP\n(price came from {side})', .02, .1 if d == -1 else .9)
note(ax[0], '2', (ip, b.h.values[ip] if d == -1 else b.l.values[ip]), f"{b.ts[ip]:%H:%M}  price pushes {'up into' if d == -1 else 'down into'} VWAP", .02, .9 if d == -1 else .1)
note(ax[0], '3', (ifail, b.c.values[ifail]), f"{b.ts[ifail]:%H:%M}  the push FAILS: bar closes back\n{side} VWAP = REJECTION", .3, .92 if d == -1 else .08)
note(ax[0], '5', (ie, tr.e), f"{tr.entry:%H:%M}  {'SELL' if d == -1 else 'BUY'} at {tr.e:.2f} (next bar open)\nrisk {tr.risk:.1f} pts -> {tr.mnq} MNQ", .3, .55)
note(ax[0], '6', (ix, xp), f"{tr.exit:%H:%M}  EXIT {tr.why} at {xp:.2f}\n{tr.pts:+.1f} pts x {tr.mnq} MNQ = ${tr.usd:+,.0f}\n(1 NQ = ${tr.pts * 20:+,.0f})", .64, .35 if d == -1 else .65)
ax[0].set_ylabel('NQ price (2-min candles)'); ax[0].grid(alpha=.15); ax[0].legend(loc='upper right', fontsize=9)
candles(ax[1], B.co.values, B.ch.values, B.cl.values, B.cc.values)
for v, colr in ((1, '#008a17'), (-1, '#d62728')):
    ax[1].fill_between(x, 0, 1, where=st['dtr'][lo:hi + 1] == v, transform=ax[1].get_xaxis_transform(), color=colr, alpha=.12, lw=0, step='mid')
dmax = (np.nanmax if d == -1 else np.nanmin)(b.ch.values[ip - 10:ip] if d == -1 else b.cl.values[ip - 10:ip])
ax[1].axhline(dmax, color='#555', ls=':', lw=1.2); ax[1].text(lo, dmax, f"  delta {'high' if d == -1 else 'low'} of the 20 min before", fontsize=8.5, va='bottom', color='#555')
note(ax[1], '4', (ifail, b.cc.values[ifail]), ("delta did NOT make a new high on the push\n(buyers did not follow) or delta trend is DOWN = CONFIRMED" if d == -1 else
     "delta did NOT make a new low on the push\n(sellers did not follow) or delta trend is UP = CONFIRMED"), .02, .15 if d == -1 else .85)
ax[1].set_ylabel('cumulative delta\n(buy - sell, from 18:00)'); ax[1].grid(alpha=.15)
tk = [i for i in x if b.ts[i].minute % 10 == 0]; ax[1].set_xticks(tk); ax[1].set_xticklabels([f'{b.ts[i]:%H:%M}' for i in tk]); ax[1].set_xlim(lo - 1, hi + 12)
ax[0].set_title(f"VWAP rejection (your definition)  |  NQ {ses}  |  {'SELL' if d == -1 else 'BUY'} {tr.entry:%H:%M} -> {tr.exit:%H:%M}  |  {tr.pts:+.1f} pts = ${tr.usd:+,.0f} on {tr.mnq} MNQ", loc='left', fontsize=14, weight='bold')
fig.subplots_adjust(left=.06, right=.8, top=.96, bottom=.04)
out = f'results/orderflow/rejection/vwap_fail/chart_{ses}_{hhmm.replace(":", "")}.png'; fig.savefig(out, dpi=100); print(out)
