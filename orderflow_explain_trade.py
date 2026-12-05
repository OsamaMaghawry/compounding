"""One trade, explained step by step on the chart (same rules as the backtest, nothing changed).
usage:  python3 orderflow_explain_trade.py NY 2026-10-26 12:36
        MARKET_HOURS=0 python3 orderflow_explain_trade.py NIGHT 2026-12-01 23:52   (overnight trades: full Globex session)"""
import os, sys, inspect, textwrap
os.environ.update(REJ_ALLSIG='1', REJ_VWAP='session', REJ_LEVELS='vwap,ma,vp,hl,dev,or,band,round,pc,gex', REJ_ZONE='25', REJ_CONF='3', REJ_DELTA='trend')
os.environ.setdefault('DATA', 'results/orderflow/nq_flow_1m_all.csv.gz')
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import orderflow_rejection as R
S = R.S
book, ses, hhmm = sys.argv[1:4]
D = 'results/orderflow/rejection/anatomy/'
T = pd.read_csv(D + ('runner_NEXT_trades.csv' if book == 'NY' else 'overnight_NEXT_trades.csv'))
T['entry'] = pd.to_datetime(T.entry, utc=True).dt.tz_convert('America/New_York')
tr = T[(T.session == ses) & (T.entry.dt.strftime('%H:%M') == hhmm)].iloc[0]
# rebuild the levels exactly as the model sees them (the first part of R.simulate)
src = inspect.getsource(R.simulate).split('    tests = []')[0] + '    return names, L, fam, b, st\n'
ns = {}; exec(src.replace('def simulate', 'def levels'), R.__dict__, ns); names, L, fam, b, st = ns['levels'](ses)
R.SIGS.clear(); R.simulate(ses); sig = pd.DataFrame(R.SIGS)
sg = sig[(sig.entry == tr.entry) & (sig.side == tr.side)].iloc[0]
d = int(tr.side); e = tr.e; atr = sg.atr; t_test = int(np.nonzero((b.ts == sg.test_bar).values)[0][0]); t_ent = int(sg.i); t_sig = t_ent - 1
stop = e - d * 1.5 * atr; tgt_d = min(sg.next_lvl, 4 * atr) if np.isfinite(sg.next_lvl) else atr; tgt = e + d * tgt_d
exit_t = tr.entry + pd.Timedelta(minutes=int(tr.minutes) - 1); xp = e + d * (tr.pts + .75)
zone = [(names[k], L[k, t_test]) for k in range(len(names)) if np.isfinite(L[k, t_test]) and abs(L[k, t_test] - sg.lvl) <= R.ZONE_W]
dist = (L[:, t_sig] - e) * d; ok = np.isfinite(dist) & (dist >= .5 * atr); nxt = names[int(np.nanargmin(np.where(ok, dist, np.nan)))] if ok.any() else '1 ATR'
NICE = {'vwap': 'VWAP', 'ma': 'MA cluster', 'ma200': '200 MA', 'pvah': "yesterday's value-area high", 'pval': "yesterday's value-area low",
        'ppoc': "yesterday's POC", 'dpoc': "today's POC (developing)", 'dvah': "today's value-area high", 'dval': "today's value-area low",
        'pclose': "yesterday's close", 'onh': 'overnight high', 'onl': 'overnight low', 'onpoc': 'overnight POC', 'r100up': 'round 100',
        'r100dn': 'round 100', 'ibh': 'initial-balance high', 'ibl': 'initial-balance low', 'orh': 'opening-range high', 'orl': 'opening-range low', 'pdh': "yesterday's high", 'pdl': "yesterday's low"}
nice = lambda k: NICE.get(k, k.replace('vw+', 'VWAP band +').replace('vw-', 'VWAP band -'))
# window: 70 min before the entry to 70 min after the exit, 2-min bars (the model's bars)
i_x = int(np.searchsorted(b.ts.values, exit_t.floor('2min').to_datetime64()))
lo_i, hi_i = max(0, t_test - 35), min(len(b) - 1, i_x + 35); w = b.iloc[lo_i:hi_i + 1]; x = np.arange(lo_i, hi_i + 1)
fig, ax = plt.subplots(2, 1, figsize=(17, 12), sharex=True, gridspec_kw=dict(height_ratios=[2.3, 1], hspace=.05))
def candles(a, o, h, l, c, up='#26a69a', dn='#ef5350'):
    col = np.where(c >= o, up, dn); a.vlines(x, l, h, color=col, lw=1); a.bar(x, np.abs(c - o) + 1e-9, bottom=np.minimum(o, c), color=col, width=.7)
candles(ax[0], w.o.values, w.h.values, w.l.values, w.c.values)
ax[0].plot(x, w.vwap, color='#257de0', lw=1.6, label='VWAP (from the 18:00 Globex open)' if R.FULL else 'VWAP (NY session, from 9:30)')
y0, y1 = w.l.min(), w.h.max(); pad = (y1 - y0) * .08
# the zone
zl = min(v for _, v in zone); zh = max(v for _, v in zone)
ax[0].axhspan(zl - 1, zh + 1, color='#f2a600', alpha=.25, lw=0)
grp = []
for nm, v in sorted(zone, key=lambda z: z[1]):
    ax[0].axhline(v, color='#b07800', lw=.9, ls='--', alpha=.8)
    if grp and abs(v - grp[-1][1]) < 4: grp[-1][0].append(nice(nm))
    else: grp.append([[nice(nm)], v])
for nm, v in grp: ax[0].text(hi_i + .8, v, ' + '.join(dict.fromkeys(nm)), color='#7a5400', fontsize=9, va='center', weight='bold')
# stop / target / trade
xe, xx = t_ent, i_x
ax[0].hlines(stop, xe, xx, color='#d62728', lw=2, ls=':'); ax[0].text(xx + 1, stop, f'STOP {stop:.2f}  (1.5 x ATR = {1.5 * atr:.1f} pts)', color='#d62728', ha='left', va='center', fontsize=10, weight='bold', bbox=dict(fc='white', ec='none', alpha=.8, pad=1))
ax[0].hlines(tgt, xe, xx, color='#008a17', lw=2, ls=':'); ax[0].text(xx + 1, tgt, f'TARGET {tgt:.2f}  (next level: {nice(nxt)})', color='#008a17', ha='left', va='center', fontsize=10, weight='bold', bbox=dict(fc='white', ec='none', alpha=.8, pad=1))
c = '#008a17' if d == 1 else '#d62728'
ax[0].scatter(xe, e, marker='^' if d == 1 else 'v', s=420, color=c, edgecolor='black', zorder=6)
ax[0].scatter(xx, xp, marker='o', s=260, color='#008a17' if tr.usd > 0 else '#d62728', edgecolor='black', zorder=6)
ax[0].plot([xe, xx], [e, xp], color='#333', lw=1.4, ls='--', zorder=5)
ax[0].axvspan(xe - .5, xx + .5, color='#191919', alpha=.05)
def note(a, n, xy, txt, dx, dy):
    a.annotate(f'{n}  {txt}', xy, xytext=(dx, dy), textcoords='axes fraction', ha='left', va='center', fontsize=10.5, weight='bold',
               bbox=dict(boxstyle='round,pad=.4', fc='white', ec='#333', lw=1), arrowprops=dict(arrowstyle='->', lw=1.5, color='#333'), zorder=8)
side = 'SELL' if d == -1 else 'BUY'
ext = w.h.values[t_test - lo_i] if d == -1 else w.l.values[t_test - lo_i]
note(ax[0], '1', (t_test, ext), f"{b.ts[t_test]:%H:%M}  price {'pokes into' if d == -1 else 'dips into'} the zone\nand closes back {'below' if d == -1 else 'above'} it = REJECTION",
     .02, .92 if d == -1 else .08)
note(ax[0], '3', (xe, e), f"{tr.entry:%H:%M}  {side} at {e:.2f}\n(open of the next bar)", .02, .45)
won = tr.usd > 0
note(ax[0], '4', (xx, xp), f"{exit_t:%H:%M}  EXIT at {xp:.2f}: {'target hit' if tr.why == 'target' else tr.why}\n{tr.pts:+.1f} pts after costs  x {tr.mnq} MNQ = ${tr.usd:+,.0f}\n(1 NQ = ${tr.pts * 20:+,.0f})",
     .62, .4 if d == -1 else .6)
# what happened after the exit
aft = b.iloc[i_x + 1:hi_i + 1]
if len(aft):
    more = (aft.l.min() - xp) * -1 if d == -1 else aft.h.max() - xp
    k = int((aft.l.values.argmin() if d == -1 else aft.h.values.argmax())) + i_x + 1; px = aft.l.min() if d == -1 else aft.h.max()
    if more > .5 * atr:
        msg = (f'after our exit price went another {more:.0f} pts in the trade direction\n(not captured: the rule closes the whole position at the next level)' if tr.why == 'target' else
               f'after the stop, price turned and moved {more - abs(xp - e):.0f} pts our way past the entry:\nthe level and the delta were right, the stop was hit first')
        ax[0].annotate(msg,
                       (k, px), xytext=(.62, .2 if d == -1 else .8), textcoords='axes fraction', fontsize=9.5, color='#444', arrowprops=dict(arrowstyle='->', color='#888'))
    else:
        rev = (aft.h.max() - xp) if d == -1 else (xp - aft.l.min())
        ax[0].text(.62, .2 if d == -1 else .8, f'after the target, price turned back {rev:.0f} pts:\nthe next level held, so taking profit there was right', transform=ax[0].transAxes, fontsize=9.5, color='#444')
y0 = min(y0, stop, tgt); y1 = max(y1, stop, tgt); pad = (y1 - y0) * .1; ax[0].set_ylim(y0 - pad, y1 + pad); ax[0].set_ylabel('NQ price (2-min candles = the bars the model uses)'); ax[0].grid(alpha=.15)
ax[0].legend(loc='upper left', fontsize=9)
# delta panel: cumulative delta as candles, background = delta trend, swing labels
candles(ax[1], w.co.values, w.ch.values, w.cl.values, w.cc.values)
dtr = st['dtr']
for v, colr in ((1, '#008a17'), (-1, '#d62728')):
    ax[1].fill_between(x, 0, 1, where=dtr[lo_i:hi_i + 1] == v, transform=ax[1].get_xaxis_transform(), color=colr, alpha=.12, lw=0, step='mid')
Dsw = S.structure(b.ch.values, b.cl.values, b.cc.values, b.co.values)
for (i, conf, px, kk), lb in zip(Dsw[0], Dsw[1]):
    if lo_i <= i <= hi_i and lb: ax[1].annotate(lb, (i, px), xytext=(0, 6 if kk == 'H' else -14), textcoords='offset points', ha='center', fontsize=8.5, weight='bold', color='#444')
note(ax[1], '2', (t_sig, w.cc.values[t_sig - lo_i]), f"{b.ts[t_sig]:%H:%M}  delta trend is {'DOWN' if d == -1 else 'UP'} (red background):\nsellers in control = the rejection is CONFIRMED" if d == -1 else
     f"{b.ts[t_sig]:%H:%M}  delta trend is UP (green background):\nbuyers in control = the rejection is CONFIRMED", .02, .15 if d == -1 else .85)
ax[1].set_ylabel('cumulative delta\n(buy - sell volume)'); ax[1].grid(alpha=.15)
tk = [i for i in x if b.ts[i].minute % 10 == 0]; ax[1].set_xticks(tk); ax[1].set_xticklabels([f'{b.ts[i]:%H:%M}' for i in tk])
ax[1].set_xlim(lo_i - 1, hi_i + 9)
when = 'NY session' if book == 'NY' else 'overnight session'
ax[0].set_title(f"One trade explained  |  NQ {ses} ({when})  |  {side} {tr.entry:%H:%M} -> exit {exit_t:%H:%M}  |  {tr.pts:+.1f} pts  =  ${tr.usd:+,.0f} on {tr.mnq} MNQ",
                loc='left', fontsize=14, weight='bold')
zone_txt = ', '.join(sorted({nice(n) for n, _ in zone}))
txt = (f"WHY WE ENTERED\n"
       f"1. Price reached a ZONE where {sg.zone:.0f} different kinds of level sit within {R.ZONE_W:.0f} pts of each other: {zone_txt}.\n"
       f"   The 2-min bar at {b.ts[t_test]:%H:%M} traded into the zone ({'high' if d == -1 else 'low'} {ext:.2f}) but closed back {'below' if d == -1 else 'above'} it: the level held = rejection.\n"
       f"2. The cumulative delta trend (swing highs/lows of buy-minus-sell volume) was {'DOWN: lower highs and lower lows' if d == -1 else 'UP: higher highs and higher lows'} -> order flow agrees.\n"
       f"3. Filter: {'NY fade rule - the day had moved against this direction and the trade points back toward VWAP' if book == 'NY' else 'overnight rule - trade in the VWAP-side direction after a pull-back'}.\n"
       f"   -> {side} at the open of the next bar, {e:.2f}.  Size: $250 risk / ({1.5 * atr:.1f} pts stop x $2) = {tr.mnq} MNQ.\n"
       f"WHY WE EXITED\n"
       f"4. Stop = 1.5 x ATR ({1.5 * atr:.1f} pts) above/below the entry.  Target = the next level in the trade direction ({nice(nxt)}, {tgt_d:.1f} pts away).\n"
       f"   {'The target was hit' if tr.why == 'target' else 'The ' + tr.why + ' was hit'} at {exit_t:%H:%M}: the whole position is closed there. Result {tr.pts:+.1f} pts (after 0.75 pt costs) x {tr.mnq} MNQ x $2 = ${tr.usd:+,.0f}.")
fig.text(.01, .005, txt, fontsize=10.5, family='monospace', va='bottom')
fig.subplots_adjust(left=.06, right=.84, top=.96, bottom=.2)
out = f'results/orderflow/rejection/charts/explain_{book}_{ses}_{hhmm.replace(":", "")}.png'; fig.savefig(out, dpi=100); print(out)
