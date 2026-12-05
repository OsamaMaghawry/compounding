"""Trade charts: one full Globex session (18:00 -> 16:00 NY time) per image, 5-min candles, Globex VWAP and NY session
VWAP, overnight-rule and NY-fade trades (next-level target exit), stop / target lines, exit markers; panel 2 = cumulative delta.
usage: python3 orderflow_trade_charts.py 2026-10-26 2026-11-03 ..."""
import sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
D = 'results/orderflow/rejection/anatomy/'; OUT = 'results/orderflow/rejection/charts/'
raw = pd.read_csv('results/orderflow/nq_flow_1m_all.csv.gz')
raw['t'] = pd.to_datetime(raw.time, unit='s', utc=True).dt.tz_convert('America/New_York')
T = pd.concat([pd.read_csv(D + 'overnight_NEXT_trades.csv').assign(book='overnight'), pd.read_csv(D + 'runner_NEXT_trades.csv').assign(book='NY')])
T['entry'] = pd.to_datetime(T.entry, utc=True).dt.tz_convert('America/New_York')
S = pd.concat([pd.read_csv(D + 'signals_labelled_full.csv'), pd.read_csv(D + 'signals_labelled.csv')])
S['entry'] = pd.to_datetime(S.entry, utc=True).dt.tz_convert('America/New_York'); S = S.drop_duplicates(['entry', 'side'])
T = T.merge(S[['entry', 'side', 'next_lvl', 'zone', 'lvl']], on=['entry', 'side'], how='left')


def chart(ses):
    t1 = pd.Timestamp(f'{ses} 16:00', tz='America/New_York'); t0 = (t1 - pd.Timedelta(days=1)).replace(hour=18)
    m = raw[(raw.t >= t0) & (raw.t < t1)].sort_values('t').drop_duplicates('t').set_index('t')
    m['d'] = m.buy - m.sell; tp = (m.h + m.l + m.c) / 3
    m['gv'] = (tp * m.v).cumsum() / m.v.cumsum()
    ny = m.index.hour * 60 + m.index.minute >= 570
    ny &= m.index.hour < 16
    m['sv'] = np.where(ny, (tp * m.v).where(ny, 0).cumsum() / m.v.where(ny, 0).cumsum().replace(0, np.nan), np.nan)
    b = m.resample('5min', label='left').agg(dict(o='first', h='max', l='min', c='last', d='sum', gv='last', sv='last')).dropna(subset=['o'])
    b['cd'] = b.d.cumsum(); x = np.arange(len(b)); pos = {t: i for i, t in enumerate(b.index)}
    xi = lambda t: pos.get(t.floor('5min'), np.searchsorted(b.index, t.floor('5min')))
    fig, ax = plt.subplots(2, 1, figsize=(22, 11), sharex=True, gridspec_kw=dict(height_ratios=[3.2, 1.3], hspace=.04))
    col = np.where(b.c >= b.o, '#26a69a', '#ef5350')
    ax[0].vlines(x, b.l, b.h, color=col, lw=.8); ax[0].bar(x, (b.c - b.o).abs() + .25, bottom=np.minimum(b.o, b.c), color=col, width=.7)
    ax[0].plot(x, b.gv, color='#f2a600', lw=1.8, label='Globex VWAP (from 18:00)')
    ax[0].plot(x, b.sv, color='#257de0', lw=1.8, label='NY session VWAP (from 9:30)')
    i930 = xi(pd.Timestamp(f'{ses} 09:30', tz='America/New_York'))
    for a in ax: a.axvspan(i930 - .5, len(b), color='#257de0', alpha=.05); a.grid(alpha=.15)
    ax[0].text(i930 + 1, 1, 'NY SESSION', transform=ax[0].get_xaxis_transform(), va='top', color='#257de0', weight='bold')
    ax[0].text(1, 1, 'OVERNIGHT (Asia, London)', transform=ax[0].get_xaxis_transform(), va='top', color='#6a4ce2', weight='bold')
    t = T[T.session == ses].sort_values('entry'); rows = []; rng = b.h.max() - b.l.min()
    for k, r in enumerate(t.itertuples(), 1):
        d = r.side; i = xi(r.entry); ex = r.entry + pd.Timedelta(minutes=r.minutes - 1); j = xi(ex)
        stop = r.e - d * 1.5 * r.atr; xp = r.e + d * (r.pts + .75)
        tgt = r.e + d * (min(r.next_lvl, 4 * r.atr) if np.isfinite(r.next_lvl) else r.atr)
        c = '#008a17' if d == 1 else '#d62728'
        ax[0].scatter(i, r.e, marker='^' if d == 1 else 'v', s=260, color=c, edgecolor='white', lw=1.2, zorder=6)
        ax[0].annotate(f"{'BUY' if d == 1 else 'SELL'} #{k}", (i, r.e - d * (.05 + .045 * (k % 3)) * rng), ha='center', va='top' if d == 1 else 'bottom',
                       color=c, weight='bold', fontsize=10, bbox=dict(fc='white', ec=c, lw=.8, pad=1.5, alpha=.9), zorder=7)
        ax[0].hlines(stop, i, j + .4, colors='#d62728', linestyles=':', lw=1.5)
        ax[0].hlines(tgt, i, j + .4, colors='#008a17', linestyles=':', lw=1.5)
        ax[0].plot([i, j], [r.e, xp], color='#444', lw=1, ls='--', zorder=5)
        ax[0].scatter(j, xp, marker='o', s=120, color='#008a17' if r.usd > 0 else '#d62728', edgecolor='black', lw=1, zorder=6)
        rows.append(f"#{k:<2} {'BUY ' if d == 1 else 'SELL'} {r.entry:%H:%M} [{'night' if r.book == 'overnight' else 'NY'}] at {r.e:.2f}  level {r.level} "
                    f"(zone {r.zone:.0f} kinds)  stop {stop:.2f}  target {tgt:.2f}  ->  {r.why} {ex:%H:%M} at {xp:.2f}  "
                    f"{r.pts:+.1f} pts  {r.mnq} MNQ  ${r.usd:+,.0f}  (NQ x10 per contract: ${r.pts * 20:+,.0f})")
    ax[1].plot(x, b.cd, color='#191919', lw=1.4); ax[1].fill_between(x, b.cd, 0, where=b.cd >= 0, color='#008a17', alpha=.15)
    ax[1].fill_between(x, b.cd, 0, where=b.cd < 0, color='#d62728', alpha=.15); ax[1].axhline(0, color='#888', lw=.8)
    ax[1].set_ylabel('cumulative delta\n(buy - sell, from 18:00)')
    for k, r in enumerate(t.itertuples(), 1): ax[1].axvline(xi(r.entry), color='#008a17' if r.side == 1 else '#d62728', lw=.8, alpha=.6)
    ticks = [i for i, s in enumerate(b.index) if s.minute == 0 and s.hour % 2 == 0]
    ax[1].set_xticks(ticks); ax[1].set_xticklabels([f'{b.index[i]:%H:%M}' for i in ticks]); ax[1].set_xlim(-2, len(b) + 2)
    from matplotlib.lines import Line2D
    h = ax[0].get_legend_handles_labels()[0] + [Line2D([], [], marker='^', ls='', color='#008a17', ms=12, label='BUY entry'),
        Line2D([], [], marker='v', ls='', color='#d62728', ms=12, label='SELL entry'), Line2D([], [], ls=':', color='#d62728', label='stop (1.5 ATR)'),
        Line2D([], [], ls=':', color='#008a17', label='target (next level)'), Line2D([], [], marker='o', ls='', mfc='#008a17', mec='k', ms=9, label='exit: win'),
        Line2D([], [], marker='o', ls='', mfc='#d62728', mec='k', ms=9, label='exit: loss')]
    ax[0].legend(handles=h, loc='lower left', fontsize=9, ncol=4, framealpha=.9)
    ax[0].set_title(f"NQ {ses}  |  full Globex session 18:00 -> 16:00 (New York time), 5-min candles  |  {len(t)} trades "
                    f"({(t.book == 'overnight').sum()} night, {(t.book == 'NY').sum()} NY)  |  ${t.usd.sum():+,.0f} MNQ at $250 risk per trade",
                    loc='left', fontsize=13, weight='bold')
    ax[0].set_ylabel('NQ price')
    fig.text(.01, .005, '\n'.join(rows), fontsize=9.5, family='monospace', va='bottom')
    fig.subplots_adjust(left=.05, right=.99, top=.96, bottom=.06 + .0165 * len(rows))
    out = f'{OUT}trades_{ses}.png'; fig.savefig(out, dpi=95); plt.close(fig); print(out)


for s in sys.argv[1:]: chart(s)
