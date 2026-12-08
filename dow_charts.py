"""Step-by-step charts of Dow-turn test trades (no filters): every turning point, H1 / L / H2, the break, entry, stop, 1R / 1.5R, exits."""
import os, sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL, structure_dow as SD
OUT = 'results/structure_5s/dow/charts/'; os.makedirs(OUT, exist_ok=True); PURP, ORG, BLU = '#6d3fd8', '#e07b00', '#1f6fd1'
money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'
FILES = ['results/structure_5s/nq_5s_2026-06-01_02.csv.gz', 'results/structure_5s/nq_5s_2026-06-04_10.csv.gz', 'results/structure_5s/nq_5s_2026-06-11_23.csv.gz']
def bars(day):
    for f in FILES:
        B = pd.read_csv(f); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York'); B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str)
        if (B.gday == day).any(): return B[B.gday == day].reset_index(drop=True)


def chart(day, hhmmss, D=None, T=None, tag=''):
    D = bars(day) if D is None else D; T = SD.run(D) if T is None else T
    h, l, cv = D.h.values, D.l.values, D.cvd.values
    legs = T[T.entry.dt.strftime('%H:%M:%S') == hhmmss]; r = legs.iloc[0]; d = 1 if r.side == 'long' else -1
    at = lambda t: int(np.nonzero((D.ts == t).values)[0][0])
    ie, i1, iL, i2, isg = at(r.entry), at(r.H1_time), at(r.L_time), at(r.H2_time), at(r.signal_time); xs = [at(x) for x in legs.exit]; ix = max(xs)
    a0 = max(i1 - 36, 0); a1 = min(max(ix, ie + 48) + 24, len(D) - 1)
    if a1 - a0 > 480: a1 = a0 + 480
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda i: i - a0
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.5, 1.2], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.6, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    SL.draw(a, SL.levels(h, l, (D.c < D.o).values), h, l, a0, a1, False); SL.draw(b, SL.levels(cv, cv), cv, cv, a0, a1, False)
    hk, lk = ('H1', 'L') if d == -1 else ('L1', 'H')
    def tagpt(i, y, txt, col, below):
        a.scatter([X(i)], [y], s=430, facecolor='none', edgecolor=col, lw=2.6, zorder=14)
        a.annotate(txt, (X(i), y), xytext=(0, -26 if below else 20), textcoords='offset points', ha='center', fontsize=8.5, fontweight='bold', color=col, zorder=15,
                   bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
    tagpt(i1, r.H1, f'1 MAJOR {"HIGH" if d == -1 else "LOW"} {r.H1:,.2f}', PURP, d == 1)
    tagpt(iL, r.L, f'2 MAJOR {"LOW" if d == -1 else "HIGH"} {r.L:,.2f}', ORG, d == -1)
    tagpt(i2, r.H2, f'3 {"LOWER HIGH" if r.H2 < r.H1 - 1 else "DOUBLE TOP"}' if d == -1 else f'3 {"HIGHER LOW" if r.H2 > r.H1 + 1 else "DOUBLE BOTTOM"}', PURP, d == 1)
    a.hlines(r.L, X(iL), X(isg) + 6, color=ORG, lw=2, ls='--', zorder=13)
    b.scatter([X(iL)], [cv[iL]], s=200, facecolor='none', edgecolor=ORG, lw=2.2, zorder=14); b.hlines(cv[iL], X(iL), X(isg) + 6, color=ORG, lw=1.8, ls='--', zorder=13)
    b.annotate(f'delta at the major {"low" if d == -1 else "high"} {cv[iL]:,.0f}', (X(iL), cv[iL]), xytext=(-4, -12 if d == -1 else 6), textcoords='offset points', ha='right', fontsize=8, fontweight='bold', color=ORG, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
    for ax_ in (a, b): ax_.axvline(X(ie), color=SL.INK, lw=.7, ls=':')
    a.scatter([X(ie)], [r.entry_px], marker='^' if d == 1 else 'v', s=240, color=SL.INK, edgecolor='white', zorder=16)
    a.annotate('4 ENTRY', (X(ie), r.entry_px), xytext=(12, 0), textcoords='offset points', fontsize=8.5, fontweight='bold', color=SL.INK, va='center', zorder=16, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.9))
    t1, t2 = r.entry_px + d * r.risk_pts, r.entry_px + d * 1.5 * r.risk_pts
    for y, col, lab in ((r.stop, SL.DN, 'STOP'), (t1, SL.UP, '1R'), (t2, BLU, '1.5R')):
        a.hlines(y, X(ie), X(ix) + 4, color=col, lw=1.6, ls=(0, (3, 2)), zorder=12); a.text(X(ix) + 6, y, f'{lab} {y:,.2f}', color=col, fontsize=8, fontweight='bold', va='center')
    for (_, q), j in zip(legs.iterrows(), xs):
        a.scatter([X(j)], [q.exit_px], marker='X', s=150, color=SL.UP if q.usd > 0 else SL.DN, edgecolor='white', zorder=16)
    lo_, hi_ = min(W.l.min(), r.stop, t2), max(W.h.max(), r.stop, t2); pad = (hi_ - lo_) * .06; a.set_ylim(lo_ - pad, hi_ + pad)
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 30)
    every = 1 if len(W) <= 240 else 2
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % every == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    tot = legs.usd.sum(); a.set_title(f'{tag}{"WIN" if tot > 0 else "LOSS"} {money(tot)} · {r.side.upper()} {r.contracts} MNQ · {pd.Timestamp(day):%b %-d} {r.entry:%H:%M:%S}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    hi, lo = ('high', 'low') if d == -1 else ('low', 'high')
    txt = [f'1 Major {hi} {r.H1:,.2f} at {r.H1_time:%H:%M:%S}.',
           f'2 Major {lo} {r.L:,.2f} at {r.L_time:%H:%M:%S} (the level that must break).',
           f'3 Price comes back but stops at {r.H2:,.2f} ({r.H2_time:%H:%M:%S}): {"not above" if d == -1 else "not below"} point 1 = trend is turning.',
           f'4 Candle {r.signal_time:%H:%M:%S} closes {"below" if d == -1 else "above"} {r.L:,.2f}, price {"below" if d == -1 else "above"} VWAP, delta {"below" if d == -1 else "above"}',
           f'  its value at point 2. {"Sell" if d == -1 else "Buy"} next candle open {r.entry_px:,.2f}.',
           f'5 STOP {r.stop:,.2f} = 1 tick past point 3: {r.risk_pts:.2f} pts x {r.contracts} MNQ = ${r.risk_pts * r.contracts * 2:,.0f} risk.',
           f'6 Contract 1 exits at 1R, contract 2 at 1.5R (same stop).']
    for _, q in legs.iterrows(): txt.append(f'  c{q.leg}: {q.why} {q.exit:%H:%M:%S} at {q.exit_px:,.2f} -> {money(q.usd)}')
    fig.text(.03, .01, '\n'.join(txt), fontsize=7.2, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.95, top=.95, bottom=.03 + .0118 * len(txt)); p = OUT + f'{tag.strip(" ·").replace(" ", "_") or "t"}_{day}_{hhmmss.replace(":", "")}.png'
    fig.savefig(p, facecolor='white'); plt.close(fig); return p


if __name__ == '__main__':
    for arg in sys.argv[1:]: day, tm = arg.split('@'); print(chart(day, tm))
