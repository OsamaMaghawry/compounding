"""June 2026 order-flow trades with the FULL signal drawn: 2-min price candles, Globex VWAP (from 18:00) with its +-1 / +-2 SD
bands (the lines the model uses), big aggressive orders (>= 20 lots) as bubbles, cumulative delta as CANDLES with the delta-trend
background and its swing labels, and every condition of the setup marked on the bar where the model checked it.
Same model code as orderflow_june_oos.py (struct_00); nothing is re-fit."""
import os, sys
os.chdir('/home/user/compounding'); sys.path.insert(0, '/home/user/compounding'); sys.argv = ['x']
JUL = ['2026-06-08', '2026-06-09', '2026-06-10', '2026-06-11', '2026-06-12', '2026-06-15', '2026-06-16', '2026-06-17', '2026-06-18',
       '2026-06-22', '2026-06-23', '2026-06-24', '2026-06-25', '2026-06-26', '2026-06-29', '2026-06-30']
SRC = open('orderflow_structure_layer.py').read().split("\nif __name__ == '__main__'")[0]
SRC = SRC.replace("nq_flow_1m_ext2.csv.gz", "nq_flow_1m_ext4.csv.gz").replace("os.environ['OOS_DAYS'] = ','.join(AUG + SEP + REST)", "os.environ['OOS_DAYS'] = ','.join(JUL)")
exec(SRC)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False

T = pd.read_csv('results/atr_band/june/orderflow_june_trades.csv')
T['k'] = pd.to_datetime(T.entry).dt.strftime('%Y-%m-%d %H:%M')
KF = os.environ.get('KNIFE_FILE')
PICK0 = [('W', '2026-06-08 11:54'), ('W', '2026-06-24 16:22'), ('W', '2026-06-24 11:40'),
        ('L', '2026-06-18 16:12'), ('L', '2026-06-29 12:14'), ('L', '2026-06-10 09:00')]
if KF:
    T = pd.read_csv(KF); T = T[T.setup == 'KNIFE'].copy(); T['k'] = T.entry.str[:16]
    PICK = [('W' if u > 0 else 'L', k) for u, k in zip(T.usd, T.k)]
else: PICK = PICK0
INK, MUTE, GRID, UP, DN, BUY, SELL, VW, BAND = '#1a1a1a', '#6b6b6b', '#e6e6e6', '#1d7a3a', '#c8371e', '#00a888', '#e24d8b', '#257de0', '#7aa7e6'
OUTD = 'results/atr_band/knife_true/charts/knife_' if KF else 'results/atr_band/june/'
PHONE = os.environ.get('PHONE') == '1'
FIG, DPI = ((7.2, 12.5), 200) if PHONE else ((13, 10.2), 150)
if PHONE: plt.rcParams['font.size'] = 9
NICE = {'vwap': 'VWAP', 'ma': 'MA cluster', 'ma200': '200 MA', 'pvah': "yesterday's value-area high", 'pval': "yesterday's value-area low",
        'ppoc': "yesterday's POC", 'dpoc': "today's POC", 'dvah': "today's value-area high", 'dval': "today's value-area low",
        'pclose': "yesterday's close", 'onh': 'overnight high', 'onl': 'overnight low', 'onpoc': 'overnight POC', 'r100up': 'round 100',
        'r100dn': 'round 100', 'ibh': 'initial-balance high', 'ibl': 'initial-balance low', 'orh': 'opening-range high', 'orl': 'opening-range low',
        'pdh': "yesterday's high", 'pdl': "yesterday's low"}


def find_signal(P, row):
    b = P['b']; i = int(np.nonzero((b.ts == pd.Timestamp(row.entry)).values)[0][0]); d = int(row.side)
    if row.setup == 'KNIFE': pool = knife_setups(P)
    elif row.setup == 'PUSHFAIL': pool = _pf0(P)
    elif row.setup == 'REVERSE': pool = [reverse_setup(P, i - 1, -d)]
    elif row.setup == 'FLIP': pool = []
    else: pool = []
    s = next((x for x in pool if x and x['i'] == i and x['side'] == d), None)
    return i, s


def candles(a, x, o, h, l, c, up=UP, dn=DN, w=.66):
    for xi, oo, hh, ll, cc in zip(x, o, h, l, c):
        col = up if cc >= oo else dn
        a.plot([xi, xi], [ll, hh], color=col, lw=1, zorder=3)
        a.add_patch(plt.Rectangle((xi - w / 2, min(oo, cc)), w, max(abs(cc - oo), 1e-6 + (hh - ll) * .02), color=col, zorder=4))


def box(a, xy, txt, at, n, col=INK):
    if PHONE:
        import textwrap; txt = '\n'.join(textwrap.fill(z, 36) for z in txt.split('\n')); at = (.01, at[1]) if at[0] == .30 else (.40, .78 if at[1] > .5 else .22) if at[0] >= .6 else at
    a.annotate(f'{n}  {txt}', xy, xytext=at, textcoords='axes fraction', ha='left', va='center', fontsize=7.3 if PHONE else 8.6, color=col, fontweight='bold',
               bbox=dict(boxstyle='round,pad=.35', fc='white', ec=col, lw=.9), arrowprops=dict(arrowstyle='->', lw=1.1, color=col), zorder=9)


def chart(row, tag, num):
    P = PP[row.session]; b = P['b']; st = P['st']; A, SD, bb, bs = P['A'], P['SD'], P['bb'], P['bs']
    o, h, l, c, w = b.o.values, b.h.values, b.l.values, b.c.values, b.atr.values
    i, s = find_signal(P, row); u = i - 1; d = int(row.side); side = 'BUY' if d == 1 else 'SELL'
    ix = int(np.searchsorted(b.ts.values, pd.Timestamp(row.exit).to_datetime64(), side='right')) - 1
    ix = max(ix, i)
    lo_i, hi_i = max(1, u - 32), min(len(b) - 1, ix + 22); x = np.arange(lo_i, hi_i + 1); sl = slice(lo_i, hi_i + 1)
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=FIG, dpi=DPI, sharex=True, gridspec_kw=dict(height_ratios=[2.3, 1.25], hspace=.05))
    # --- price: VWAP + bands (as known at each bar, the model's lines) ---
    for k_, lab in ((2, '±2 SD'), (1, '±1 SD')):
        for sg in (1, -1):
            ax.plot(x, A[sl] + sg * k_ * SD[sl], color=BAND, lw=1, ls=(0, (5, 3)) if k_ == 2 else '-', alpha=.9, zorder=2,
                    label=f'VWAP {lab} band' if sg == 1 else None)
    ax.plot(x, A[sl], color=VW, lw=2, zorder=2, label='VWAP (Globex, from 18:00)')
    candles(ax, x, o[sl], h[sl], l[sl], c[sl])
    # big orders
    g = P['big']; tt = np.array([int(t.timestamp()) for t in b.ts]); gk = np.searchsorted(tt, g.time.values, side='right') - 1
    m = (gk >= lo_i) & (gk <= hi_i)
    for dd, col, lab in ((1, BUY, 'big aggressive BUY ≥20 lots'), (-1, SELL, 'big aggressive SELL ≥20 lots')):
        mm = m & (g.dir.values == dd)
        ax.scatter(gk[mm] + (.2 if dd == 1 else -.2), g.px.values[mm], s=np.clip(g['size'].values[mm] * 2, 20, 500), facecolor=col, alpha=.33,
                   edgecolor=col, lw=.7, zorder=5, label=lab)
    # trade
    xp = row.e + d * row.pts
    ax.axvspan(i - .5, ix + .5, color='#f2a600', alpha=.09, zorder=0); ax2.axvspan(i - .5, ix + .5, color='#f2a600', alpha=.09, zorder=0)
    ax.hlines(row.stop, i - .5, ix + 4, color=DN, lw=1.6, ls=(0, (4, 2)), zorder=6); ax.text(ix + 4.3, row.stop, f'stop {row.stop:,.0f}', color=DN, va='center', fontsize=9, fontweight='bold')
    ax.hlines(row.tgt, i - .5, ix + 4, color=UP, lw=1.6, ls=(0, (4, 2)), zorder=6); ax.text(ix + 4.3, row.tgt, f'target {row.tgt:,.0f}', color=UP, va='center', fontsize=9, fontweight='bold')
    ax.scatter([i], [row.e], marker='^' if d == 1 else 'v', s=230, color=INK, edgecolor='white', zorder=8, label=f'entry {side} {row.e:,.2f}')
    ax.scatter([ix], [xp], marker='X', s=170, color=UP if row.usd > 0 else DN, edgecolor='white', lw=1, zorder=8, label=f'exit {xp:,.2f} ({row.why})')
    # --- delta candles ---
    candles(ax2, x, b.co.values[sl], b.ch.values[sl], b.cl.values[sl], b.cc.values[sl])
    dtr = st['dtr']
    for v, colr in ((1, UP), (-1, DN)):
        ax2.fill_between(x, 0, 1, where=dtr[sl] == v, transform=ax2.get_xaxis_transform(), color=colr, alpha=.10, lw=0, step='mid')
    Dsw = S.structure(b.ch.values, b.cl.values, b.cc.values, b.co.values)
    for (k_, conf, px, kk), lb in zip(Dsw[0], Dsw[1]):
        if lo_i <= k_ <= hi_i and lb: ax2.annotate(lb, (k_, px), xytext=(0, 5 if kk == 'H' else -12), textcoords='offset points', ha='center', fontsize=8, fontweight='bold', color='#444')
    ax2.set_ylabel('Cumulative delta (2-min candles)\nbackground: delta trend  green = up, red = down', color=MUTE, fontsize=8.5)
    # --- the signal, step by step ---
    lines = []
    tr_now = {1: 'UP', -1: 'DOWN', 0: 'none'}[int(dtr[u])]
    if row.setup == 'PUSHFAIL':
        seg = slice(u - 7, u + 1)
        k = u - 7 + (int(np.argmax(h[seg])) if d == -1 else int(np.argmin(l[seg]))); H = h[k] if d == -1 else l[k]
        k0 = max(0, k - 8) + (int(np.argmin(l[max(0, k - 8):k + 1])) if d == -1 else int(np.argmax(h[max(0, k - 8):k + 1]))); L0 = l[k0] if d == -1 else h[k0]
        ax.plot([k0, k], [L0, H], color='#8a5cf6', lw=2.2, zorder=7, alpha=.85)
        LN = {0: 'VWAP', 1: '+1 SD', 2: '+2 SD', -1: '-1 SD', -2: '-2 SD'}
        near = [(LN[q], A[u] + q * SD[u]) for q in (-2, -1, 0, 1, 2) if abs(A[u] + q * SD[u] - H) <= .25 * w[u]]
        net = (bb[u - 2:u + 1].sum() - bs[u - 2:u + 1].sum())
        ax.add_patch(plt.Rectangle((u - 2.5, l[u - 2:u + 1].min()), 3, h[u - 2:u + 1].max() - l[u - 2:u + 1].min(), fill=False, ec='#8a5cf6', lw=1.4, ls='--', zorder=7))
        ax2.add_patch(plt.Rectangle((u - 2.5, b.cl.values[u - 2:u + 1].min()), 3, b.ch.values[u - 2:u + 1].max() - b.cl.values[u - 2:u + 1].min(), fill=False, ec='#8a5cf6', lw=1.4, ls='--', zorder=7))
        dir_push = 'UP' if d == -1 else 'DOWN'
        box(ax, ((k0 + k) / 2, (L0 + H) / 2), f'PUSH {dir_push}: {abs(H - L0):.0f} pts in {k - k0} bars\n(needs ≥ 1 ATR = {w[u]:.0f} pts)', (.01, .9 if d == 1 else .1), 1, '#6d3fd8')
        where = (' + '.join(n_ for n_, _ in near) if near else '') or ('a lower high' if d == -1 else 'a higher low')
        box(ax, (k, H), f'{b.ts[k]:%H:%M} push {"high" if d == -1 else "low"} {H:,.0f}\nfailed at: {s["conf"].replace("at ", "") if s else where}', (.30, .95 if d == -1 else .05), 2, '#6d3fd8')
        ncol = sum(((b.cc.values[u - 2:u + 1] - b.co.values[u - 2:u + 1]) * d > 0))
        box(ax2, (u, b.cc.values[u]), f'{b.ts[u - 2]:%H:%M}-{b.ts[u]:%H:%M}: {ncol} of 3 delta candles {"red" if d == -1 else "green"} (need 2)\n'
            f'net big {"sells" if d == -1 else "buys"} {abs(net):.0f} lots (need ≥ 100)\nbar closes {"under the previous low" if d == -1 else "over the previous high"}', (.01, .88 if d == -1 else .14), 3, '#6d3fd8')
        lines = [f'1 PUSH: price ran {abs(H - L0):.0f} pts {dir_push.lower()} ({b.ts[k0]:%H:%M}→{b.ts[k]:%H:%M}), at least 1 ATR ({w[u]:.0f}).',
                 f'2 FAILED: the push {"high" if d == -1 else "low"} {H:,.0f} failed at: {s["conf"].replace("at ", "") if s else where}.',
                 f'3 TRIGGER (bar {b.ts[u]:%H:%M}): {ncol}/3 delta candles {"red" if d == -1 else "green"}, net big {"sellers" if d == -1 else "buyers"} {abs(net):.0f} lots, bar broke the previous {"low" if d == -1 else "high"}.',
                 f'   Delta trend at the signal: {tr_now}.']
    elif row.setup == 'KNIFE':
        t = u; s3 = slice(t - 2, t + 1); ext = l[s3].min() if d == 1 else h[s3].max()
        lv = P['L'][:, t]; okv = np.isfinite(lv); kk = np.nanargmin(np.where(okv, np.abs(lv - ext), np.nan)); lvl = lv[kk]; nm = NICE.get(P['names'][kk], P['names'][kk])
        ax.axhline(lvl, color='#b07800', lw=1.2, ls='--', zorder=2); ax.text(lo_i + .5, lvl, f' level: {nm} {lvl:,.0f}', color='#7a5400', fontsize=8.5, va='bottom', fontweight='bold')
        far = (A[t] - c[t]) * d
        ax.annotate('', (t, A[t]), (t, c[t]), arrowprops=dict(arrowstyle='<->', color=VW, lw=1.4), zorder=7)
        b3, s3v = (bb[s3].sum(), bs[s3].sum())
        buy3, sell3 = (b3, s3v) if d == 1 else (s3v, b3)
        ax.add_patch(plt.Rectangle((t - 2.5, l[s3].min()), 3, h[s3].max() - l[s3].min(), fill=False, ec='#8a5cf6', lw=1.4, ls='--', zorder=7))
        box(ax, (t, (A[t] + c[t]) / 2), f'{far:.0f} pts {"below" if d == 1 else "above"} VWAP\n(needs ≥ 1.5 ATR = {1.5 * w[t]:.0f})', (.01, .5), 1, VW)
        box(ax, (t, ext), f'3-bar {"low" if d == 1 else "high"} {ext:,.0f} at {nm} ({abs(ext - lvl):.1f} pts away)', (.30, .05 if d == 1 else .95), 2, '#7a5400')
        box(ax, (t, c[t]), f'big {"buyers" if d == 1 else "sellers"} {buy3:.0f} lots vs {sell3:.0f} (need ≥ 50 and more)\n+ {(s["conf"] if s else row.conf).replace("cons", "consolidation")}', (.62, .95 if d == -1 else .05), 3, '#6d3fd8')
        lines = [f'1 STRETCHED: close {far:.0f} pts {"below" if d == 1 else "above"} VWAP (needs 1.5 ATR = {1.5 * w[t]:.0f}).',
                 f'2 AT A LEVEL: 3-bar {"low" if d == 1 else "high"} {ext:,.0f} within 0.3 ATR of {nm} {lvl:,.0f}.',
                 f'3 BIG {"BUYERS" if d == 1 else "SELLERS"} step in: {buy3:.0f} lots against {sell3:.0f}; {(s["conf"] if s else row.conf).replace("cons", "consolidation")}.',
                 f'   Target = VWAP; stop beyond the 3-bar {"low" if d == 1 else "high"} ({row.risk:.0f} pts). Delta trend at the signal: {tr_now}.']
    elif row.setup == 'REVERSE':
        k = u; net = (bs[k - 2:k + 1].sum() - bb[k - 2:k + 1].sum()) * -d
        ax.add_patch(plt.Rectangle((k - 3.5, l[k - 3:k + 1].min()), 4, h[k - 3:k + 1].max() - l[k - 3:k + 1].min(), fill=False, ec='#8a5cf6', lw=1.4, ls='--', zorder=7))
        box(ax, (k, c[k]), f'{b.ts[k]:%H:%M} our {"short" if d == 1 else "long"} KNIFE was stopped:\nthe level broke', (.01, .9), 1, DN)
        box(ax2, (k, b.cc.values[k]), f'delta trend {tr_now}, net big {"buyers" if d == 1 else "sellers"} {net:.0f} lots\n(need trend with us OR ≥ 40 lots)', (.01, .85 if d == 1 else .15), 2, '#6d3fd8')
        lines = [f'1 The KNIFE {"short" if d == 1 else "long"} before it was stopped at {b.ts[k]:%H:%M}: the level did not hold.',
                 f'2 Order flow confirms the break: delta trend {tr_now}, net big {"buyers" if d == 1 else "sellers"} {net:.0f} lots in 3 bars.',
                 f'3 Reverse right away: {side} at the next open, stop beyond the last 4 bars ({row.risk:.0f} pts), target 2R.']
    # exit explanation
    whyx = {'target': 'target reached', 'stop': 'stop hit', 'weakening': 'order flow weakened against us (delta turn / big orders / bar break)'}.get(row.why, row.why)
    lines.append(f'EXIT {b.ts[ix]:%H:%M}: {whyx}.  {row.pts:+.1f} pts × {row.mnq} MNQ = ${row.usd:+,.0f}.  Size: $250 risk ÷ ({row.risk:.0f} pts × $2).')
    # cosmetics
    for a in (ax, ax2):
        a.grid(axis='y', color=GRID, lw=.8); a.set_axisbelow(True)
        for sp in ('top', 'right', 'left'): a.spines[sp].set_visible(False)
        a.spines['bottom'].set_color('#bdbdbd'); a.tick_params(colors=MUTE, length=0)
        a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:,.0f}'))
    tk = [j for j in x if b.ts[j].minute % 20 == 0]; ax2.set_xticks(tk); ax2.set_xticklabels([f'{b.ts[j]:%H:%M}' for j in tk])
    ax2.set_xlim(lo_i - 1, hi_i + (14 if PHONE else 9))
    vis = np.r_[l[sl], h[sl], row.stop, row.tgt, A[sl]]; vis = vis[np.isfinite(vis)]; y0, y1 = vis.min(), vis.max(); pad = (y1 - y0) * .05
    ax.set_ylim(y0 - pad, y1 + pad)
    res = f'{"+" if row.usd > 0 else "−"}${abs(row.usd):,.0f}'
    ax.set_title(f'{"WIN" if row.usd > 0 else "LOSS"} {res}  ·  {row.setup} {"long" if d == 1 else "short"}  ·  {pd.Timestamp(row.entry):%a %b %-d, %H:%M} ET',
                 loc='left', color=INK, fontsize=12.5 if PHONE else 14, fontweight='bold', pad=62 if PHONE else 34)
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=2 if PHONE else 4, frameon=False, fontsize=7.5 if PHONE else 8, labelcolor=INK, handletextpad=.3, columnspacing=1, markerscale=.6)
    import textwrap
    lines = sum((textwrap.wrap(z, 58, subsequent_indent='   ') for z in lines), []) if PHONE else lines
    fig.text(.03 if PHONE else .06, .012, '\n'.join(['THE SIGNAL'] + lines), fontsize=8.4 if PHONE else 9.2, family='monospace', va='bottom', color=INK)
    fig.subplots_adjust(left=.13, right=.83, top=.85, bottom=.03 + .0118 * (len(lines) + 1)) if PHONE else fig.subplots_adjust(left=.07, right=.9, top=.9, bottom=.04 + .0175 * (len(lines) + 1))
    p = f'{OUTD}{"phone_" if PHONE else ""}signal_{num}_{tag}_{pd.Timestamp(row.entry):%m%d_%H%M}.png'; fig.savefig(p, facecolor='white'); plt.close(fig); return p


need = sorted({T[T.k == key].iloc[0].session for _, key in PICK})
PP = {ses: prep(ses) for ses in need}
for P_ in PP.values(): add_bands(P_); structure(P_)
for n_, (tag, key) in enumerate(PICK, 1):
    r = T[T.k == key].iloc[0]; print(chart(r, 'win' if tag == 'W' else 'loss', n_), r.setup, flush=True)
