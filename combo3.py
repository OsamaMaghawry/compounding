"""Three strategies, ONE position at a time (first signal wins, every other signal is skipped while a trade is open):
  1. main order-flow model (struct_00, $250 risk per trade, its own MNQ sizing)
  2. ATR-band 2x long, entries 9:30-10:00
  3. shooting-star short at a 1-hour high, entries 10:00-16:00, 3-bar hold
Strategies 2 and 3 at a fixed Q MNQ.  Outputs results/atr_band/combo3_*."""
import os, sys, numpy as np, pandas as pd
src = open('combo_band_star.py').read().split('keep, busy = [], None')[0]
exec(src)                                   # -> L, S (raw trade lists, $ per 1 MNQ in .usd, .points)
M = pd.read_csv(os.environ.get('MAIN_TRADES', 'results/orderflow/rejection/vwap_cross/struct_00_trades.csv'))
M['t_in'] = pd.to_datetime(M.entry, utc=True).dt.tz_convert(tz); M['t_out'] = pd.to_datetime(M.exit, utc=True).dt.tz_convert(tz) + pd.Timedelta(minutes=2)
M = M.assign(strategy='Order-flow model')[['session', 't_in', 't_out', 'strategy', 'usd', 'mnq']]


def combine(Q, use_main=True, use_band=True, use_star=True):
    parts = []
    if use_main: parts.append(M.assign(usd_q=M.usd))
    if use_band: parts.append(L.assign(usd_q=(L.points * 2 - 1.5) * Q, mnq=Q))
    if use_star: parts.append(S.assign(usd_q=(S.points * 2 - 1.5) * Q, mnq=Q))
    A = pd.concat(parts).sort_values(['t_in', 'strategy']).reset_index(drop=True)
    keep, busy = [], None
    for _, r in A.iterrows():
        ok = busy is None or r.t_in >= busy
        keep.append(ok)
        if ok: busy = r.t_out
    return A[keep].reset_index(drop=True), (~pd.Series(keep)).groupby(A.strategy).sum()


def stats(x):
    p = x.usd_q.values; eq = np.cumsum(p); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    d = x.groupby('session').usd_q.sum()
    return dict(trades=len(x), win_pct=round(100 * (p > 0).mean()), usd=round(eq[-1]), maxDD=round(dd), ret_dd=round(eq[-1] / -dd, 2),
                worst_day=round(d.min()), best_day=round(d.max()), green_days_pct=round(100 * (d > 0).mean()))


if __name__ == '__main__':
    rows = []
    rows.append(dict(system='Order-flow model alone', Q='-', **stats(combine(0, True, False, False)[0])))
    for Q in (1, 2, 3):
        rows.append(dict(system='Band + star alone', Q=Q, **stats(combine(Q, False)[0])))
        X, sk = combine(Q); rows.append(dict(system='All three, 1 position', Q=Q, **stats(X)))
        print('Q', Q, 'skipped:', sk.to_dict(), 'kept:', X.strategy.value_counts().to_dict())
        X.to_csv(f'results/atr_band/combo3_trades_Q{Q}.csv', index=False)
    R = pd.DataFrame(rows); R.to_csv('results/atr_band/combo3_summary.csv', index=False); print(R.to_string(index=False))
    X, _ = combine(3); X['m'] = X.session.str[:7]
    print(X.pivot_table(index='m', columns='strategy', values='usd_q', aggfunc='sum').round().assign(total=lambda t: t.sum(axis=1)).to_string())

    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as mdates
    Q = 2; X, _ = combine(Q)
    INK, MUTE, GRID = '#1a1a1a', '#6b6b6b', '#e6e6e6'
    col = {'All three': '#257de0', 'Order-flow model': '#f47230', 'ATR-band long': '#00a888', 'Shooting-star short': '#d28e05'}
    start = pd.to_datetime(X.session.min()) - pd.Timedelta(days=1)
    fig, ax = plt.subplots(figsize=(11, 5.6), dpi=200)
    for name, x, lw in (('Order-flow model', X[X.strategy == 'Order-flow model'], 2), ('ATR-band long', X[X.strategy == 'ATR-band long'], 2),
                        ('Shooting-star short', X[X.strategy == 'Shooting-star short'], 2), ('All three', X, 2.6)):
        e = x.assign(d=pd.to_datetime(x.session)).groupby('d').usd_q.sum().cumsum(); e = pd.concat([pd.Series([0.0], index=[start]), e])
        ax.plot(e.index, e.values, color=col[name], lw=lw, solid_capstyle='round', label=name, zorder=3 if name == 'All three' else 2)
        ax.annotate(f'{name}  ${e.iloc[-1]:,.0f}', (e.index[-1], e.iloc[-1]), xytext=(8, 0), textcoords='offset points', va='center', color=INK, fontsize=10.5)
    s = stats(X)
    ax.axhline(0, color='#bdbdbd', lw=1, zorder=1); ax.grid(axis='y', color=GRID, lw=0.8); ax.set_axisbelow(True)
    for sp in ('top', 'right', 'left'): ax.spines[sp].set_visible(False)
    ax.spines['bottom'].set_color('#bdbdbd'); ax.tick_params(colors=MUTE, length=0)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'${v:,.0f}'))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d')); ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.set_xlim(start, pd.Timestamp('2026-12-26'))
    ax.set_title('Three strategies, one position at a time  (Aug 4 – Dec 4, 2026, after fees)', loc='left', color=INK, fontsize=14, fontweight='bold', pad=44)
    ax.text(0, 1.015, f'Order-flow model at \\$250 risk per trade; ATR-band long and shooting-star short at {Q} MNQ.  First signal wins, others skipped.\n'
            f'Combined: {s["trades"]} trades, {s["win_pct"]}% winners, max drawdown −\\${-s["maxDD"]:,}, worst day −\\${-s["worst_day"]:,}',
            transform=ax.transAxes, color=MUTE, fontsize=10)
    ax.legend(loc='upper left', frameon=False, labelcolor=INK)
    fig.subplots_adjust(left=0.07, right=0.84, top=0.82, bottom=0.08); fig.savefig('results/atr_band/combo3_equity.png', facecolor='white')
