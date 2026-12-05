"""Chart one session with the strategy's signals, so the rules can be checked by eye.
usage: MARKET_HOURS=1 TF=2 MAX_RISK_PTS=50 DATA=... python3 orderflow_signal_chart.py <session> [setup] [tp]
Top: NQ price candles; bottom: cumulative-delta candles. Both: zigzag swings labelled HH/HL/LH/LL
(label placed at the swing, a small tick where it was CONFIRMED), background = trend (green up / red down).
Arrows: green up = BUY, red down = SELL at the entry bar's open (signal = previous bar's close).
Hollow grey arrows = signals not taken (stop too far / too close, or already in a trade).
Dashed lines: red = stop, green = target, from entry to exit.  Exit dot shows the result."""
import os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False      # show $ signs literally
os.environ.setdefault('ONLY', sys.argv[1])
import orderflow_structure_strategy as S
from orderflow_structure import structure

ses = sys.argv[1]; setup = sys.argv[2] if len(sys.argv) > 2 else 'PULLBACK'; tp = sys.argv[3] if len(sys.argv) > 3 else '2R'
b = S.bars(ses); st = S.state(b)
if setup == 'DSB':                     # delta structure-break model (orderflow_delta_break.py)
    import orderflow_delta_break as DSB
    trades = DSB.simulate_dsb(b, st); tp = 'hold'
    sig = np.zeros(len(b), int)
    for tr in trades: sig[list(b.ts).index(pd.Timestamp(tr['entry'])) - 1] = tr['side']
elif setup == 'DPB':                   # delta trend + price pullback entry (orderflow_delta_pullback.py; PB_TF must equal TF)
    import orderflow_delta_pullback as DPB
    trades, _, _ = DPB.simulate_dpb(S, ses); tp = 'hold'
    sig = np.zeros(len(b), int)
    pos_ = {t: i for i, t in enumerate(b.ts)}
    for tr in trades:
        i = pos_.get(pd.Timestamp(tr['entry']))
        if i: sig[i - 1] = tr['side']
else:
    sig = S.signals(b, st, setup)
    trades = S.simulate(b, st, sig, tp, rth_only=S.RTH_TRADES)
if S.RTH_TRADES:                       # version B: show only the market-hours part (structure still from 18:00)
    keep = (b.hm >= 9 * 60) & (b.hm < 16 * 60)
    off = int(np.argmax(keep.values)); b = b[keep].reset_index(drop=True)
    st = {k: v[off:off + len(b)] for k, v in st.items()}; sig = sig[off:off + len(b)]
else: off = 0
x = np.arange(len(b)); idx = {t: i for i, t in enumerate(b.ts)}
UP, DN, GRN, RED = '#26a69a', '#ef5350', '#1b7f3b', '#c62828'
fig, ax = plt.subplots(2, 1, figsize=(20, 11), sharex=True, gridspec_kw=dict(height_ratios=[3, 2], hspace=0.05))


def candles(a, o, h, l, c):
    col = np.where(c >= o, UP, DN)
    a.vlines(x, l, h, color=col, lw=0.8)
    a.bar(x, np.abs(c - o) + 1e-9, bottom=np.minimum(o, c), color=col, width=0.7, lw=0)


def swings(a, o, h, l, c, rng):
    sw, lab, tr = structure(h, l, c, o)
    for v, colr in ((1, '#2e7d32'), (-1, '#c62828')):
        a.fill_between(x, 0, 1, where=tr == v, transform=a.get_xaxis_transform(), color=colr, alpha=float(os.environ.get('TREND_ALPHA', '0.07')), lw=0, step='mid')
    a.plot([s[0] for s in sw], [s[2] for s in sw], color='#1f5fbf', lw=1.2, alpha=0.8)
    for s, lb in zip(sw, lab):
        colr = GRN if lb in ('HH', 'HL') else RED if lb in ('LH', 'LL') else '#555'
        a.annotate(lb, (s[0], s[2]), textcoords='offset points', xytext=(0, 8 if s[3] == 'H' else -15),
                   ha='center', fontsize=8.5, color=colr, weight='bold')
        a.plot([s[1]], [s[2]], marker='|', color=colr, ms=7, alpha=0.6)      # confirmation bar
    return tr


candles(ax[0], b.o.values, b.h.values, b.l.values, b.c.values)
ptr = swings(ax[0], b.o.values, b.h.values, b.l.values, b.c.values, b.h.max() - b.l.min())
candles(ax[1], b.co.values, b.ch.values, b.cl.values, b.cc.values)
swings(ax[1], b.co.values, b.ch.values, b.cl.values, b.cc.values, 0)
pad = (b.h.max() - b.l.min()) * 0.025
taken = set()
rows = []
for k, tr in enumerate(trades, 1):
    i = idx.get(pd.Timestamp(tr['entry'])); j = idx.get(pd.Timestamp(tr['exit']))
    if i is None: continue
    taken.add(i - 1); d = tr['side']; e = tr['e']; stop = e - d * tr['risk']
    tgt = e + d * 2 * tr['risk'] if tp == '2R' else None
    y = b.l[i] - pad if d == 1 else b.h[i] + pad
    ax[0].annotate('', xy=(i, b.l[i] - pad * 0.3 if d == 1 else b.h[i] + pad * 0.3), xytext=(i, y - d * pad * 2.2),
                   arrowprops=dict(arrowstyle='simpleo' if False else '-|>', color=GRN if d == 1 else RED, lw=2.2, mutation_scale=18))
    reason = ('price ' if st['pnewHL' if d == 1 else 'pnewLH'][i - 1] else '') + ('delta ' if st['dnewHL' if d == 1 else 'dnewLH'][i - 1] else '')
    reason = reason.strip().replace(' ', '+') + (' new HL' if d == 1 else ' new LH') if setup == 'PULLBACK' else tr.get('reason', 'delta led, price flipped')
    ax[0].annotate(f"{'BUY' if d == 1 else 'SELL'} #{k}", (i, y - d * pad * 2.4), ha='center', va='top' if d == 1 else 'bottom',
                   fontsize=9, weight='bold', color=GRN if d == 1 else RED)
    j = j if j is not None else len(b) - 1
    ax[0].hlines(stop, i, j, colors=RED, linestyles='--', lw=1.2)
    if tgt is not None: ax[0].hlines(tgt, i, j, colors=GRN, linestyles='--', lw=1.2)
    ax[0].hlines(e, i, j, colors='#444', linestyles=':', lw=1)
    xp = tr['e'] + d * (tr['pnl'] + S.COST)          # 2R / stop exits: single fill
    ax[0].plot(j, xp, 'o', ms=9, mfc=GRN if tr['pnl'] > 0 else RED, mec='white', mew=1.5, zorder=5)
    ax[0].annotate(f"{tr['pnl']:+.0f} pts\n${2 * tr['pnl']:+.0f} MNQ", (j, xp), textcoords='offset points',
                   xytext=(6, 0), fontsize=8, va='center', color=GRN if tr['pnl'] > 0 else RED)
    rows.append(f"#{k} {'BUY ' if d == 1 else 'SELL'} {pd.Timestamp(tr['entry']).strftime('%H:%M')}  entry {e:.2f}  stop {stop:.2f} "
                f"(risk {tr['risk']:.1f} pts = ${2 * tr['risk']:.0f}/MNQ)  {'target ' + format(tgt, '.2f') if tgt else ''}  "
                f"exit {pd.Timestamp(tr['exit']).strftime('%H:%M')} {tr['why'] if isinstance(tr['why'], str) and tr['why'] else 'target'}  "
                f"= {tr['pnl']:+.1f} pts / ${2 * tr['pnl']:+.0f} MNQ / ${20 * tr['pnl']:+.0f} NQ   [{reason}]")
for t in np.nonzero(sig)[0]:             # signals that did not become trades
    if t in taken or t + 1 >= len(b): continue
    d = sig[t]; i = t + 1
    if S.RTH_TRADES and not (570 <= b.hm[i] <= 930): continue
    ax[0].plot(i, b.l[i] - pad if d == 1 else b.h[i] + pad, marker='^' if d == 1 else 'v', ms=8, mfc='none', mec='#888')
tot = sum(t['pnl'] for t in trades)
ver = 'A: delta reset 9:30' if S.MARKET_HOURS else 'B: delta from 18:00, trades 9:30-15:30' if S.RTH_TRADES else 'Full day'
ax[0].set_title(f"NQ {ses}  |  {setup} {tp}, {S.TF}-min candles, {ver}, max risk {S.MAXR:.0f} pts (${2 * S.MAXR:.0f}/MNQ)  |  "
                f"{len(trades)} trades, {tot:+.0f} pts = ${2 * tot:+.0f} per MNQ", loc='left', fontsize=12)
ax[1].set_title('Cumulative delta candles. Background = DELTA TREND (green up: HL then break of last high / red down: LH then break of last low / white: no trend)', loc='left', fontsize=10)
for a in ax: a.grid(alpha=0.2)
ticks = [i for i in x if b.hm[i] % 30 == 0]
ax[1].set_xticks(ticks); ax[1].set_xticklabels([f'{b.hm[i] // 60}:{b.hm[i] % 60:02d}' for i in ticks])
ax[1].set_xlim(-2, len(b) + 8)
fig.text(0.01, 0.005, '\n'.join(rows), fontsize=8.5, family='monospace', va='bottom')
fig.subplots_adjust(left=0.04, right=0.99, top=0.96, bottom=0.06 + 0.017 * len(rows))
out = f"results/orderflow/charts/signals_{ses}_{setup}_{tp}_{'A' if S.MARKET_HOURS else 'B' if S.RTH_TRADES else 'full'}{S.TF}m{os.environ.get('CHART_TAG', '')}.png"
os.makedirs('results/orderflow/charts', exist_ok=True); fig.savefig(out, dpi=100); print(out); print('\n'.join(rows))
