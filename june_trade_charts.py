"""Pictures of June 2026 order-flow trades (unseen month): 2-min candles, session VWAP, the stop and target, entry/exit,
big aggressive orders (>= 20 contracts) as bubbles, and the session's cumulative delta underneath."""
import sys, pandas as pd, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
tz = 'America/New_York'
T = pd.read_csv('results/atr_band/june/orderflow_june_trades.csv')
F = pd.read_csv('results/orderflow/nq_flow_1m_ext4.csv.gz'); F = F[(F.time >= 1780000000) & (F.time < 1783000000)].sort_values('time')
F['ts'] = pd.to_datetime(F.time, unit='s', utc=True).dt.tz_convert(tz)
G = pd.read_csv('results/orderflow/nq_big_trades_10plus.csv.gz', usecols=['time', 'dir', 'size', 'px']); G = G[(G.time >= F.time.min()) & (G.time <= F.time.max()) & (G['size'] >= 20)]
INK, MUTE, GRID, UP, DN, BUY, SELL, VW = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#00a888', '#e24d8b', '#257de0'
PICK = [('W', '2026-06-08 11:54'), ('W', '2026-06-24 16:22'), ('W', '2026-06-24 11:40'),
        ('L', '2026-06-18 16:12'), ('L', '2026-06-29 12:14'), ('L', '2026-06-10 09:00')]


def chart(row, tag, k):
    t_in, t_out = pd.Timestamp(row.entry), pd.Timestamp(row.exit) + pd.Timedelta(minutes=2)
    s0 = (t_in - pd.Timedelta(hours=18)).normalize() + pd.Timedelta(hours=18)        # CME session start 18:00 ET
    if t_in.hour >= 18: s0 = t_in.normalize() + pd.Timedelta(hours=18)
    S = F[(F.ts >= s0) & (F.ts < s0 + pd.Timedelta(hours=23))].copy()
    tp = (S.h + S.l + S.c) / 3; S['vwap'] = (tp * S.v).cumsum() / S.v.cumsum(); S['cd'] = (S.buy - S.sell).cumsum()
    w0, w1 = t_in - pd.Timedelta(minutes=70), t_out + pd.Timedelta(minutes=40)
    W = S[(S.ts >= w0) & (S.ts < w1)].copy(); W['k'] = W.time // 120 * 120
    b = W.groupby('k').agg(o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'), vwap=('vwap', 'last'), cd=('cd', 'last')).reset_index()
    b['ts'] = pd.to_datetime(b.k, unit='s', utc=True).dt.tz_convert(tz); x = np.arange(len(b)); pos = {kk: i for i, kk in enumerate(b.k)}
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(11, 7.4), dpi=170, sharex=True, gridspec_kw=dict(height_ratios=[3.2, 1], hspace=.06))
    for i, r in b.iterrows():
        c = UP if r.c >= r.o else DN
        ax.plot([i, i], [r.l, r.h], color=c, lw=1, zorder=2); ax.add_patch(plt.Rectangle((i - .33, min(r.o, r.c)), .66, max(abs(r.c - r.o), .4), color=c, zorder=3))
    ax.plot(x, b.vwap, color=VW, lw=1.6, zorder=2, label='Session VWAP')
    g = G[(G.time >= b.k.min()) & (G.time < b.k.max() + 120)]
    gx = (g.time // 120 * 120).map(pos)
    for d_, col, lab in ((1, BUY, 'Big aggressive BUY (≥20 lots)'), (-1, SELL, 'Big aggressive SELL (≥20 lots)')):
        m = g.dir == d_; ax.scatter(gx[m] + (.18 if d_ == 1 else -.18), g.px[m], s=np.clip(g['size'][m] * 2.2, 25, 600), facecolor=col, alpha=.38, edgecolor=col, lw=.8, zorder=4, label=lab)
    i0 = pos.get(int(t_in.timestamp()) // 120 * 120, 0); i1 = pos.get(int(pd.Timestamp(row.exit).timestamp()) // 120 * 120, i0)
    ax.axvspan(i0 - .5, i1 + .5, color='#f2a600', alpha=.10, zorder=0)
    ax.hlines(row.stop, i0 - .5, i1 + 3, color=DN, lw=1.4, ls=(0, (4, 2)), zorder=5); ax.text(i1 + 3.2, row.stop, f'stop {row.stop:,.0f}', color=DN, va='center', fontsize=9)
    ax.hlines(row.tgt, i0 - .5, i1 + 3, color=UP, lw=1.4, ls=(0, (4, 2)), zorder=5); ax.text(i1 + 3.2, row.tgt, f'target {row.tgt:,.0f}', color=UP, va='center', fontsize=9)
    xp = row.e + row.side * row.pts
    ax.scatter([i0], [row.e], marker='^' if row.side == 1 else 'v', s=170, color=INK, zorder=7, label=f'Entry {"BUY" if row.side == 1 else "SELL"} {row.e:,.2f}')
    ax.scatter([i1], [xp], marker='X', s=130, color=UP if row.usd > 0 else DN, edgecolor='white', lw=1, zorder=7, label=f'Exit {xp:,.2f} ({row.why})')
    ax2.plot(x, b.cd, color=INK, lw=1.6); ax2.axvspan(i0 - .5, i1 + .5, color='#f2a600', alpha=.10, zorder=0)
    ax2.set_ylabel('Cum. delta', color=MUTE, fontsize=9)
    for a in (ax, ax2):
        a.grid(axis='y', color=GRID, lw=.8); a.set_axisbelow(True)
        for s in ('top', 'right', 'left'): a.spines[s].set_visible(False)
        a.spines['bottom'].set_color('#bdbdbd'); a.tick_params(colors=MUTE, length=0)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:,.0f}'))
    ax2.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:,.0f}'))
    tk = [i for i, t in enumerate(b.ts) if t.minute % 20 == 0]; ax2.set_xticks(tk); ax2.set_xticklabels([b.ts[i].strftime('%H:%M') for i in tk])
    lo, hi = min(b.l.min(), row.stop, row.tgt), max(b.h.max(), row.stop, row.tgt); ax.set_ylim(lo - (hi - lo) * .04, hi + (hi - lo) * .04); ax.set_xlim(-1, len(b) + 6)
    res = f'{"+" if row.usd > 0 else "−"}${abs(row.usd):,.0f}'
    ax.set_title(f'{"WIN" if row.usd > 0 else "LOSS"} {res}  ·  {row.setup} {"long" if row.side == 1 else "short"} ({row.conf})  ·  {t_in.strftime("%a %b %-d, %H:%M")} ET',
                 loc='left', color=INK, fontsize=13.5, fontweight='bold', pad=50)
    ax.text(0, 1.085, f'{row.mnq} MNQ, risk {row.risk:.0f} pts, held {int((t_out - t_in).total_seconds() // 60)} min, VIX prior close {row.vix:.1f}.  Shaded = time in the trade.  2-minute bars.',
            transform=ax.transAxes, color=MUTE, fontsize=9.5)
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=5, frameon=False, fontsize=8.3, labelcolor=INK, handletextpad=.3, columnspacing=1.1, markerscale=.6)
    fig.subplots_adjust(left=.07, right=.9, top=.86, bottom=.06)
    p = f'results/atr_band/june/trade_{k}_{tag}_{t_in.strftime("%m%d_%H%M")}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); return p


T['k'] = pd.to_datetime(T.entry).dt.strftime('%Y-%m-%d %H:%M')
for k, (tag, key) in enumerate(PICK, 1): print(chart(T[T.k == key].iloc[0], 'win' if tag == 'W' else 'loss', k))
