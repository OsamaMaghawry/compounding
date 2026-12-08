"""June 1: every trade of the major-setup / intermediate-trail test (+$324), numbered.
Overview = 1-minute candles for the whole session; then 30-minute 5-second charts with the major swings."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
import structure_levels as SL
OUT = 'results/structure_5s/trades/day_2026-06-01/'; import os; os.makedirs(OUT, exist_ok=True)
DAY = '2026-06-01'
B = pd.read_csv('results/structure_5s/nq_5s_2026-06-01_02.csv.gz'); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str); D = B[B.gday == DAY].reset_index(drop=True)
T = pd.read_csv('results/structure_5s/trades/major_trades_2026-06-01_minor.csv')
for col in ('entry', 'exit', 'swing_time'): T[col] = pd.to_datetime(T[col], utc=True).dt.tz_convert('America/New_York')
G = T.groupby('entry').agg(side=('side', 'first'), q=('contracts', 'first'), e=('entry_px', 'first'), stop=('stop', 'first'), risk=('risk_pts', 'first'),
                           usd=('usd', 'sum'), swing=('swing_time', 'first')).reset_index(); G['n'] = np.arange(1, len(G) + 1)
G.assign(cum_usd=G.usd.cumsum()).to_csv(OUT + 'trades_numbered.csv', index=False)
idx = lambda t: int(np.searchsorted(D.ts.values, np.datetime64(t.tz_convert('UTC').tz_localize(None)) if False else t)) if False else int(np.nonzero((D.ts == t).values)[0][0])
money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'


def style(ax):
    ax.grid(axis='y', color=SL.GRID, lw=.7); ax.set_axisbelow(True); ax.tick_params(colors=SL.MUTE, length=0, labelsize=8)
    for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)


def overview():
    S = D[(D.ts >= f'{DAY} 09:30') & (D.ts < f'{DAY} 16:00')].set_index('ts')
    M = S.resample('1min').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last', 'vwap': 'last'}).dropna().reset_index()
    x = np.arange(len(M)); pos = {t: i for i, t in enumerate(M.ts)}
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, gridspec_kw=dict(height_ratios=[3, 1], hspace=.18))
    up = M.c >= M.o
    a.vlines(x, M.l, M.h, color=np.where(up, SL.UP, SL.DN), lw=.6, zorder=3); a.bar(x, np.maximum(abs(M.c - M.o), .25), bottom=np.minimum(M.o, M.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, M.vwap, color=SL.VW, lw=2, zorder=4)
    for _, r in G.iterrows():
        i = pos[r.entry.floor('1min')]; col = SL.UP if r.usd > 0 else SL.DN; d = 1 if r.side == 'long' else -1
        a.scatter([i], [r.e], marker='^' if d == 1 else 'v', s=60, color=col, edgecolor=SL.INK, lw=.6, zorder=8)
        a.annotate(str(r.n), (i, r.e), xytext=(0, -11 if d == 1 else 8), textcoords='offset points', ha='center', va='top' if d == 1 else 'bottom', fontsize=7.5, fontweight='bold', color=col, zorder=9)
    tk = [i for i, t in enumerate(M.ts) if t.minute == 0 or (t.minute == 30)]; a.set_xticks(tk); a.set_xticklabels([f'{M.ts[i]:%H:%M}' for i in tk]); style(a)
    a.set_title(f'June 1 · our test: 22 trades, +$324 (1-minute candles)', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    a.text(.01, .98, '▲ long  ▼ short   green = trade won, red = lost   gold = VWAP', transform=a.transAxes, fontsize=8, color=SL.MUTE, va='top')
    cum = G.usd.cumsum(); b.step(G.n, cum, where='post', color=SL.INK, lw=1.8); b.axhline(0, color=SL.MUTE, lw=.8)
    b.bar(G.n, G.usd, color=np.where(G.usd > 0, SL.UP, SL.DN), alpha=.55, width=.7)
    b.set_xticks(G.n); b.set_title('each trade ($, bars) and running total (line)', loc='left', fontsize=9, color=SL.INK); style(b)
    fig.subplots_adjust(left=.12, right=.97, top=.95, bottom=.04); fig.savefig(OUT + '00_overview.png', facecolor='white'); plt.close(fig)


def window(t0, t1, k):
    LVp = window.LV
    m = ((D.ts >= f'{DAY} {t0}') & (D.ts < f'{DAY} {t1}')).values; ii = np.nonzero(m)[0]; a0, a1 = ii[0], ii[-1]
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); o, h, l, c = W.o.values, W.h.values, W.l.values, W.c.values
    fig, a = plt.subplots(figsize=(7.2, 12.5), dpi=200)
    up = c >= o
    a.vlines(x, l, h, color=np.where(up, SL.UP, SL.DN), lw=.5, zorder=3); a.bar(x, np.maximum(abs(c - o), .25), bottom=np.minimum(o, c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2.2, zorder=4)
    P, lab = LVp[2]; V = [(i, D.h.values[i] if kk == 1 else D.l.values[i], kk) for i, kk in P if a0 - 800 <= i <= a1 + 800]   # MAJOR swings only
    a.plot([v[0] - a0 for v in V], [v[1] for v in V], color=SL.INK, lw=1.6, alpha=.75, zorder=5)
    for i, y, kk in V:
        if a0 <= i <= a1:
            L = lab[(i, kk)]; col = SL.UP if L in ('HH', 'HL') else SL.DN
            a.scatter([i - a0], [y], s=40, facecolor='white', edgecolor=col, lw=1.6, zorder=6)
            a.annotate(L or '', (i - a0, y), xytext=(0, 6 if kk == 1 else -7), textcoords='offset points', ha='center', va='bottom' if kk == 1 else 'top', fontsize=7, fontweight='bold', color=col, zorder=6)
    lines = []
    for _, r in G[(G.entry >= f'{DAY} {t0}') & (G.entry < f'{DAY} {t1}')].iterrows():
        d = 1 if r.side == 'long' else -1; ie = idx(r.entry) - a0; col = SL.UP if r.usd > 0 else SL.DN
        legs = T[T.entry == r.entry]; ix = max(idx(t) for t in legs.exit) - a0
        a.hlines(r.stop, ie, min(ix, len(W) - 1), color=SL.DN, lw=1.3, ls=(0, (3, 2)), zorder=7)
        a.hlines(r.e + d * r.risk, ie, min(ix, len(W) - 1), color=SL.UP, lw=1.1, ls=(0, (3, 2)), zorder=7)
        a.axvspan(ie, min(ix, len(W) - 1), color=col, alpha=.07, zorder=1)
        a.scatter([ie], [r.e], marker='^' if d == 1 else 'v', s=150, color=SL.INK, edgecolor='white', zorder=9)
        a.annotate(f'#{r.n}', (ie, r.e), xytext=(-4, -16 if d == 1 else 10), textcoords='offset points', ha='right', fontsize=9, fontweight='bold', color=col, zorder=10,
                   bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
        for _, q in legs.iterrows():
            j = idx(q.exit) - a0
            if 0 <= j < len(W): a.scatter([j], [q.exit_px], marker='X', s=80, color=SL.UP if q.usd > 0 else SL.DN, edgecolor='white', zorder=9)
        ex = '; '.join(f'c{q.leg} {q.why} {q.exit:%H:%M:%S} {money(q.usd)}' for _, q in legs.iterrows())
        lines.append(f'#{r.n} {r.side.upper()} {r.entry:%H:%M:%S} @{r.e:,.2f} stop {r.stop:,.2f} ({r.risk:.0f}pt x{r.q}) = {money(r.usd)}')
        lines.append(f'    {ex}')
    style(a); tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % 2 == 0]; a.set_xticks(tk); a.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk], rotation=0)
    a.set_xlim(-3, len(W) + 3)
    stops = G[(G.entry >= f'{DAY} {t0}') & (G.entry < f'{DAY} {t1}')].stop
    lo_, hi_ = min(l.min(), stops.min()), max(h.max(), stops.max()); pad = (hi_ - lo_) * .06; a.set_ylim(lo_ - pad, hi_ + pad)
    vv = W.vwap.values[-1]
    if not (lo_ - pad <= vv <= hi_ + pad): a.text(len(W), lo_ - pad * .6 if vv < lo_ else hi_ + pad * .6, f'VWAP {vv:,.0f} is {"below" if vv < lo_ else "above"} this chart', ha='right', fontsize=8, color=SL.VW, fontweight='bold')
    sub = G[(G.entry >= f'{DAY} {t0}') & (G.entry < f'{DAY} {t1}')]
    a.set_title(f'June 1 · {t0}–{t1} · trades #{sub.n.min()}–#{sub.n.max()} · {money(sub.usd.sum())}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    a.text(.01, .995, '5-second candles · black line = MAJOR swings · gold = VWAP\n▲/▼ entry, X exit, red dash = stop, green dash = 1R target', transform=a.transAxes, fontsize=7.5, color=SL.MUTE, va='top')
    fig.text(.03, .01, '\n'.join(lines), fontsize=6.9, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.97, top=.95, bottom=.03 + .0108 * len(lines)); fig.savefig(OUT + f'{k:02d}_{t0.replace(":", "")}.png', facecolor='white'); plt.close(fig)


if __name__ == '__main__':
    overview()
    window.LV = SL.levels(D.h.values, D.l.values, (D.c < D.o).values)
    for k, (t0, t1) in enumerate([('09:50', '10:20'), ('10:25', '11:00'), ('11:15', '11:45'), ('12:25', '12:55'), ('12:55', '13:20'),
                                  ('13:25', '13:55'), ('14:55', '15:30')], 1):
        window(t0, t1, k)
    print(G.to_string())
