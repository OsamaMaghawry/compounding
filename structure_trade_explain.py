"""Step-by-step chart of single trades from the June 1 test (major setup, intermediate entry and trail)."""
import numpy as np, pandas as pd, matplotlib, textwrap
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_trade as ST
OUT = 'results/structure_5s/trades/explain/'; import os; os.makedirs(OUT, exist_ok=True)
DAY = '2026-06-01'; PURP, ORG = '#6d3fd8', '#e07b00'
B = pd.read_csv('results/structure_5s/nq_5s_2026-06-01_02.csv.gz'); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str); D = B[B.gday == DAY].reset_index(drop=True)
h, l, o, c, cv, vw = D.h.values, D.l.values, D.o.values, D.c.values, D.cvd.values, D.vwap.values
PM0 = ST.minor_known(h, l, (D.c < D.o).values); PI0 = ST.upper_known(PM0, h, l)
ENT = sorted(PI0, key=lambda p: p[2]); MAJ = sorted(ST.upper_known(sorted(PI0), h, l), key=lambda p: p[2])      # entry level = intermediate, setup = major
DM = ST.minor_known(cv, cv, np.zeros(len(cv), bool)); DI = sorted(ST.upper_known(ST.upper_known(DM, cv, cv), cv, cv), key=lambda p: p[2])
T = pd.read_csv('results/structure_5s/trades/major_trades_2026-06-01_minor.csv')
for col in ('entry', 'exit', 'swing_time'): T[col] = pd.to_datetime(T[col], utc=True).dt.tz_convert('America/New_York')
G = T.groupby('entry', sort=True).first().reset_index(); G['n'] = np.arange(1, len(G) + 1)
at = lambda t: int(np.nonzero((D.ts == t).values)[0][0]); money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'


def explain(n):
    r = G[G.n == n].iloc[0]; legs = T[T.entry == r.entry]; d = 1 if r.side == 'long' else -1
    te = at(r.entry); t = te - 1                                     # signal candle (entry = next candle's open)
    kind = -d                                                        # long: setup on LOWS (-1); short: on HIGHS (+1)
    maj = sorted(p for p in MAJ if p[2] <= t and p[1] == kind)[-2:]; v = l if d == 1 else h
    m1, m2 = maj[0][0], maj[1][0]
    trig = [p for p in sorted(ENT) if p[2] <= t and p[1] == d and p[0] > m2][-1]; lvl = (h if d == 1 else l)[trig[0]]
    dpx = sorted(p for p in DI if p[2] <= t and p[1] == kind)[-2:]
    xs = [at(q) for q in legs.exit]; ix = max(xs)
    trail = sorted(p for p in ENT if p[1] == kind and p[0] > t and p[2] < ix)
    a0 = max(m1 - 30, 0); a1 = min(ix + 40, len(D) - 1); W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda i: i - a0
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.7, 1], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.5, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    # (1) the two major swings
    for i, lab in ((m1, 'A'), (m2, 'B')):
        a.scatter([X(i)], [v[i]], s=260, facecolor='none', edgecolor=PURP, lw=2.4, zorder=10)
        a.annotate(f'{lab}  major {"low" if d == 1 else "high"}\n{v[i]:,.2f}', (X(i), v[i]), xytext=(0, -26 if d == 1 else 18), textcoords='offset points', ha='center', fontsize=8, fontweight='bold', color=PURP, zorder=11)
    a.plot([X(m1), X(m2)], [v[m1], v[m2]], color=PURP, lw=1.6, ls=(0, (4, 2)), zorder=9)
    # (2) trigger level
    a.hlines(lvl, X(trig[0]), X(te) + 6, color=ORG, lw=1.8, zorder=9)
    a.annotate(f'C  intermediate {"high" if d == 1 else "low"} {lvl:,.2f}\n   candle closes {"above" if d == 1 else "below"} it -> ENTER', (X(trig[0]), lvl), xytext=(-6, 10 if d == 1 else -28), textcoords='offset points', ha='right', fontsize=7.8, color=ORG, fontweight='bold', zorder=11)
    a.scatter([X(te)], [r.entry_px], marker='^' if d == 1 else 'v', s=200, color=SL.INK, edgecolor='white', zorder=12)
    # (3) stop and target
    a.hlines(r.stop, X(te), X(ix), color=SL.DN, lw=1.8, ls=(0, (3, 2)), zorder=9); a.text(X(ix) + 2, r.stop, f'STOP {r.stop:,.2f}\n(1 tick past B)', color=SL.DN, fontsize=7.8, fontweight='bold', va='center')
    tgt = r.entry_px + d * r.risk_pts; a.hlines(tgt, X(te), X(ix), color=SL.UP, lw=1.6, ls=(0, (3, 2)), zorder=9); a.text(X(ix) + 2, tgt, f'1R {tgt:,.2f}', color=SL.UP, fontsize=7.8, fontweight='bold', va='center')
    # (4) trailing stop of contract 2
    st = r.stop; steps = []
    for p in trail:
        nv = (l[p[0]] - .25) if d == 1 else (h[p[0]] + .25)
        if (nv - st) * d > 0: steps.append((p[2], nv)); st = nv
    prev_x, prev_v = te, r.stop
    for kx, nv in steps:
        a.hlines(prev_v, X(prev_x), X(kx), color=SL.DN, lw=1.2, zorder=8); a.vlines(X(kx), prev_v, nv, color=SL.DN, lw=1.2, zorder=8); prev_x, prev_v = kx, nv
        a.scatter([X(kx)], [nv], s=22, color=SL.DN, zorder=9)
    if steps: a.hlines(prev_v, X(prev_x), X(ix), color=SL.DN, lw=1.2, zorder=8); a.annotate('contract 2 stop\nfollows each new\nintermediate ' + ('low' if d == 1 else 'high'), (X(steps[0][0]), steps[0][1]), xytext=(8, -40 if d == 1 else 14), textcoords='offset points', fontsize=7.2, color=SL.DN, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
    for (_, q), j in zip(legs.iterrows(), xs):
        a.scatter([X(j)], [q.exit_px], marker='X', s=120, color=SL.UP if q.usd > 0 else SL.DN, edgecolor='white', zorder=12)
        a.annotate(f'c{q.leg} out {money(q.usd)}', (X(j), q.exit_px), xytext=(-8, 8 if q.leg == 1 else -16), textcoords='offset points', ha='right', fontsize=7.6, fontweight='bold', color=SL.UP if q.usd > 0 else SL.DN, zorder=12)
    # delta
    for i in (dpx[0][0], dpx[1][0]):
        if a0 <= i <= a1: b.scatter([X(i)], [cv[i]], s=120, facecolor='none', edgecolor=PURP, lw=2, zorder=8)
    if all(a0 <= p[0] <= a1 for p in dpx): b.plot([X(dpx[0][0]), X(dpx[1][0])], [cv[dpx[0][0]], cv[dpx[1][0]]], color=PURP, lw=1.4, ls=(0, (4, 2)))
    b.axvline(X(te), color=SL.INK, lw=.8, ls=':')
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    lo_, hi_ = min(W.l.min(), r.stop, tgt), max(W.h.max(), r.stop, tgt); pad = (hi_ - lo_) * .08; a.set_ylim(lo_ - pad, hi_ + pad)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 26)
    every = 1 if len(W) <= 200 else 2 if len(W) <= 400 else 5
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % every == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    tot = legs.usd.sum()
    a.set_title(f'Trade #{n} · {r.side.upper()} {r.contracts} MNQ · {r.entry:%H:%M:%S} · {money(tot)}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    w = 'low' if d == 1 else 'high'; ws = 'higher low' if d == 1 else 'lower high'
    vwtxt = f'Price {"above" if d == 1 else "below"} VWAP ({vw[t]:,.0f}) -> only {"longs" if d == 1 else "shorts"} allowed.'
    txt = [f'1 {vwtxt}',
           f'2 Major {w}s A {v[m1]:,.2f} ({D.ts[m1]:%H:%M:%S}) and B {v[m2]:,.2f} ({D.ts[m2]:%H:%M:%S}): B is a {ws if (v[m2] - v[m1]) * d > 0 else "double " + ("bottom" if d == 1 else "top")}.',
           f'   B only counts once the chart confirms it ({D.ts[maj[1][2]]:%H:%M:%S}).',
           f'3 Delta confirms: its last two intermediate {w}s {cv[dpx[0][0]]:,.0f} -> {cv[dpx[1][0]]:,.0f} ({"rising" if d == 1 else "falling"}).',
           f'4 ENTRY: candle at {D.ts[t]:%H:%M:%S} closes {"above" if d == 1 else "below"} C {lvl:,.2f}; buy next candle open {r.entry_px:,.2f}.' if d == 1 else
           f'4 ENTRY: candle at {D.ts[t]:%H:%M:%S} closes below C {lvl:,.2f}; sell next candle open {r.entry_px:,.2f}.',
           f'5 STOP {r.stop:,.2f} = 1 tick past B. Risk {r.risk_pts:.1f} pts x {r.contracts} MNQ x $2 = ${r.risk_pts * r.contracts * 2:,.0f}.',
           f'6 Contract 1 target 1R {tgt:,.2f}. Contract 2: stop moves to each new intermediate {w} (step line).']
    for (_, q), j in zip(legs.iterrows(), xs): txt.append(f'  c{q.leg}: {q.why} {q.exit:%H:%M:%S} at {q.exit_px:,.2f} -> {money(q.usd)} (after $1.50 fee)')
    fig.text(.03, .01, '\n'.join(txt), fontsize=7.2, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.97, top=.95, bottom=.03 + .0118 * len(txt)); p = OUT + f'trade_{n:02d}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); return p


if __name__ == '__main__':
    import sys
    for n in map(int, sys.argv[1].split(',')): print(explain(n))
