"""Teaching charts for Sep 30 (version A, 2-min, PULLBACK 2R, $100/MNQ cap): callout boxes + arrows on the chart
that explain in plain words when each trend started, why each trade opened, its safety exit and goal, why it closed,
and why some signals were ignored."""
import os
os.environ.update(MARKET_HOURS='1', TF='2', MAX_RISK_PTS='50', DATA='results/orderflow/nq_flow_1m_4days.csv', ONLY='2026-09-30')
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
plt.rcParams['text.parse_math'] = False
import orderflow_structure_strategy as S
from orderflow_structure import structure

b = S.bars('2026-09-30'); st = S.state(b); sig = S.signals(b, st, 'PULLBACK'); trades = S.simulate(b, st, sig, '2R')
hm = b.hm.values; X = lambda s: int(np.argmax(hm >= int(s.split(':')[0]) * 60 + int(s.split(':')[1])))
GRN, RED, BLU, GRY = '#1b7f3b', '#c62828', '#1f5fbf', '#666'
P = structure(b.h.values, b.l.values, b.c.values, b.o.values); D = structure(b.ch.values, b.cl.values, b.cc.values, b.co.values)


def panel(a, o, h, l, c, sw, lab, tr, W):
    x = np.arange(len(b)); col = np.where(c >= o, '#26a69a', '#ef5350')
    a.vlines(x[W], l[W], h[W], color=col[W], lw=1); a.bar(x[W], np.abs(c - o)[W] + 1e-9, bottom=np.minimum(o, c)[W], color=col[W], width=0.7)
    for v, cc in ((1, '#2e7d32'), (-1, '#c62828')):
        a.fill_between(x[W], 0, 1, where=tr[W] == v, transform=a.get_xaxis_transform(), color=cc, alpha=0.08, lw=0, step='mid')
    s = [q for q in sw if W.start - 15 <= q[0] <= W.stop + 5]
    a.plot([q[0] for q in s], [q[2] for q in s], color=BLU, lw=1.3, alpha=0.75)
    for q, lb in zip(sw, lab):
        if W.start <= q[0] < W.stop:
            cc = GRN if lb in ('HH', 'HL') else RED if lb in ('LH', 'LL') else GRY
            a.annotate(lb, (q[0], q[2]), textcoords='offset points', xytext=(0, 9 if q[3] == 'H' else -17), ha='center', fontsize=10, weight='bold', color=cc)
    a.grid(alpha=0.2)


def box(a, text, at, to, color, size=9.5):
    """callout: text box at 'to' (time, y) with an arrow pointing at 'at' (time, y)."""
    a.annotate(text, xy=(X(at[0]) if isinstance(at[0], str) else at[0], at[1]), xytext=(X(to[0]), to[1]), fontsize=size, color='#111',
               ha='left', va='center', zorder=10,
               bbox=dict(boxstyle='round,pad=0.45', fc='white', ec=color, lw=1.8, alpha=0.96),
               arrowprops=dict(arrowstyle='-|>', color=color, lw=1.8, mutation_scale=16, shrinkA=2, shrinkB=3,
                               connectionstyle='arc3,rad=0.12'))


def trade_zones(a, k):
    t = trades[k]; i = X(pd.Timestamp(t['entry']).strftime('%H:%M')); j = X(pd.Timestamp(t['exit']).strftime('%H:%M'))
    d = t['side']; e = t['e']; stop = e - d * t['risk']; tgt = e + d * 2 * t['risk']
    a.add_patch(Rectangle((i - 0.4, min(e, stop)), j - i + 0.8, abs(e - stop), color=RED, alpha=0.13, lw=0, zorder=1))
    a.add_patch(Rectangle((i - 0.4, min(e, tgt)), j - i + 0.8, abs(tgt - e), color=GRN, alpha=0.11, lw=0, zorder=1))
    a.hlines([stop], i - 0.4, j + 0.4, colors=RED, lw=1.4, ls='--'); a.hlines([tgt], i - 0.4, j + 0.4, colors=GRN, lw=1.4, ls='--')
    a.hlines([e], i - 0.4, j + 0.4, colors='#333', lw=1, ls=':')
    y = b.l[i] - 6 if d == 1 else b.h[i] + 6
    a.annotate('', xy=(i, b.l[i] - 1 if d == 1 else b.h[i] + 1), xytext=(i, y - d * 14),
               arrowprops=dict(arrowstyle='-|>', color=GRN if d == 1 else RED, lw=3, mutation_scale=22))
    xp = e + d * (t['pnl'] + S.COST)
    a.plot(j, xp, 'o', ms=12, mfc=GRN if t['pnl'] > 0 else RED, mec='white', mew=2, zorder=6)
    return t, e, stop, tgt


def legend_box(fig):
    fig.text(0.006, 0.985, "HOW TO READ:  each candle = 2 minutes (green = price went up, red = went down).   "
             "Blue line = the swings: HH/HL = higher high / higher low (staircase UP), LH/LL = lower high / lower low (staircase DOWN).\n"
             "Background green = trend UP, red = trend DOWN.   Big arrow = we BUY (green) or SELL (red).   Red box/dashed line = safety exit (stop: "
             "where we admit we were wrong).   Green box/dashed line = goal (2x what we risk).   Dot = where the trade ended.\n"
             "Bottom chart = DELTA: a running score of buyers minus sellers (people who were in a hurry to buy vs. to sell). "
             "We only trade when price AND the score point the same way.", fontsize=10, va='top', family='DejaVu Sans',
             bbox=dict(boxstyle='round', fc='#fffbe6', ec='#d4a017'))


def figure(t0, t1, name, boxes_price, boxes_delta, ylim, dlim, title):
    W = slice(X(t0), X(t1) + 1)
    fig, ax = plt.subplots(2, 1, figsize=(24, 15), sharex=True, gridspec_kw=dict(height_ratios=[3, 1.6], hspace=0.06))
    panel(ax[0], b.o.values, b.h.values, b.l.values, b.c.values, *P, W)
    panel(ax[1], b.co.values, b.ch.values, b.cl.values, b.cc.values, *D, W)
    for k in range(len(trades)):
        en = pd.Timestamp(trades[k]['entry']).strftime('%H:%M')
        if X(t0) <= X(en) <= X(t1): trade_zones(ax[0], k)
    for bx in boxes_price: box(ax[0], *bx)
    for bx in boxes_delta: box(ax[1], *bx)
    ax[0].set_ylim(*ylim); ax[1].set_ylim(*dlim); ax[0].set_xlim(X(t0) - 1, X(t1) + 1)
    ax[0].set_title(title, loc='left', fontsize=13, weight='bold'); ax[0].set_ylabel('NQ price'); ax[1].set_ylabel('Delta score (buyers - sellers)')
    ticks = [i for i in range(X(t0), X(t1) + 1) if hm[i] % 10 == 0]
    ax[1].set_xticks(ticks); ax[1].set_xticklabels([f'{hm[i] // 60}:{hm[i] % 60:02d}' for i in ticks])
    legend_box(fig); fig.subplots_adjust(left=0.045, right=0.995, top=0.905, bottom=0.04)
    out = f'results/orderflow/charts/teach_2026-09-30_{name}.png'; fig.savefig(out, dpi=95); print(out)


T = [(t['side'], t['e'], t['e'] - t['side'] * t['risk'], t['e'] + t['side'] * 2 * t['risk'], t['pnl']) for t in trades]
for k, t in enumerate(T, 1): print(k, t)
# ---------- part 1: trades 1-3 ----------
figure('10:50', '13:06', 'part1_trades1-3',
 boxes_price=[
  ("11:20  PRICE TREND TURNS DOWN\nPrice fell below its last higher low (the 'floor'\nat 30,813). The up-staircase is broken.", ('11:20', 30808), ('10:50', 30770), RED),
  ("SELL #1 at 11:26 (price 30,816)\nWhy: price trend DOWN + delta DOWN, and price\njust made a LOWER top (LH at 30,858).\nSellers are in charge -> we sell.\nSafety exit just above that top (30,858) = risk $83.", ('11:26', 30846), ('10:50', 30905), RED),
  ("CLOSED 11:30: safety exit hit, -$84\nPrice jumped back above the top. Our idea\nwas wrong, so we got out with a small loss.\nThat jump also turned the PRICE TREND UP.", ('11:30', 30858), ('11:33', 30760), RED),
  ("BUY #2 at 11:58 (price 30,872)\nWhy: price trend UP + delta UP, and BOTH just made\na HIGHER low (HL) -> the dip is over, buyers are back.\nSafety exit under the higher low (30,825) = risk $95.\nGoal 30,967 (2x the risk).", ('11:58', 30860), ('11:57', 30935), GRN),
  ("12:28  PRICE TREND TURNS DOWN\nPrice fell below its last higher low (30,846).", ('12:28', 30843), ('12:04', 30790), RED),
  ("CLOSED 12:36: safety exit hit, -$96\nPrice never reached the goal; it fell\nall the way to the safety exit (30,825).", ('12:36', 30825), ('12:14', 30757), RED),
  ("SELL #3 at 12:56 (price 30,841)\nWhy: price DOWN + delta DOWN, and BOTH\njust made a LOWER top (LH).\nSafety exit above the top (30,867) = risk $50.", ('12:56', 30866), ('12:32', 30915), RED),
  ("CLOSED 13:00: -$52\nA quick spike above the top\nhit the safety exit.", ('13:00', 30867), ('12:46', 30770), RED),
 ],
 boxes_delta=[
  ("Delta has been DOWN since 10:32:\nsellers have been winning the score.", ('11:00', 1300), ('10:50', 300), RED),
  ("11:48  DELTA TURNS UP\nThe score broke above its last top:\nbuyers take over.", ('11:48', 1150), ('11:28', 1350), GRN),
  ("12:16  DELTA TURNS DOWN\nScore fell below its last low:\nsellers back in charge.", ('12:16', 300), ('12:20', 1150), RED),
 ],
 ylim=(30735, 30960), dlim=(-450, 1650),
 title='NQ Sep 30, part 1 (10:50-13:06): three trades, all stopped out.  Version A, 2-min candles, PULLBACK setup, goal = 2x risk, max risk $100 per MNQ')
# ---------- part 2: trade 4 and the ignored signals ----------
figure('13:00', '15:58', 'part2_trade4',
 boxes_price=[
  ("13:12  PRICE TREND TURNS DOWN\nPrice fell below its last higher low (30,834).", ('13:12', 30832), ('13:00', 30790), RED),
  ("SELL #4 at 13:14 (price 30,834)\nWhy: price trend just turned DOWN, delta is DOWN,\nand delta just made a LOWER top (LH).\nSafety exit above the last top (30,871) = risk $76.\nGoal 30,758 (2x the risk).", ('13:14', 30850), ('13:02', 30905), RED),
  ("13:26  SO CLOSE!\nLow 30,760.5, goal 30,758:\nmissed by 2.5 points.\nThe trade stays open.", ('13:26', 30761), ('13:31', 30738), GRY),
  ("14:12  BOTH TRENDS UP -> a BUY signal...\nIGNORED: we already have a trade open.\nProblem: we keep the SELL while the\nmarket turns UP against us.", ('14:12', 30825), ('13:42', 30905), '#e08a00'),
  ("14:46-14:48  SELL signals: ignored\n(already in a trade).", ('14:48', 30839), ('14:24', 30742), GRY),
  ("15:02-15:38  BOTH TRENDS UP again.\n15:28-15:30 BUY signals: IGNORED again.\nPrice comes within ~10 points of our\nsafety exit (30,871). Very risky.", ('15:30', 30828), ('14:44', 30908), '#e08a00'),
  ("CLOSED 15:54: GOAL hit, +$150\nA sudden drop at the end of the day\nreached our goal. This win came from\nluck, not from the rules.", ('15:54', 30758), ('15:13', 30745), GRN),
 ],
 boxes_delta=[
  ("Delta has been DOWN since 12:16.\n13:12: it made a LOWER top (LH)\n= the trigger for SELL #4.", ('13:06', 533), ('13:00', 1700), RED),
  ("13:32  DELTA TURNS UP\n(buyers winning) ...", ('13:32', 900), ('13:36', 1900), GRN),
  ("14:58  DELTA TURNS UP again,\nbuyers in charge until 15:54.", ('14:58', 800), ('14:38', 1950), GRN),
 ],
 ylim=(30700, 30925), dlim=(-450, 2450),
 title='NQ Sep 30, part 2 (13:00-15:58): one trade held for 2h40m.  LESSON: the rules have no "get out when both trends flip against us" exit')
