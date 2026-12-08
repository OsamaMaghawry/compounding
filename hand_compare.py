"""Read-only comparison: the user's hand replay trades (DeltaMint terminal replay RMXEK4YCB, June 1-2 2026, 1-minute candles)
vs. the 5-second structure (turn / shelf / delta shelf / VWAP) and vs. our structure_turn.py test trades."""
import json, numpy as np, pandas as pd
import structure_turn as TU
OUT = 'results/structure_5s/hand/'
F = json.load(open(OUT + 'deltamint_fills_RMXEK4YCB.json'))
B = TU.load()

# rebuild round trips
trades = []; pos = 0; cur = None
for f in F:
    s = 1 if f['side'] == 'buy' else -1; t = pd.Timestamp(f['time'] + 1, unit='s', tz='UTC').tz_convert('America/New_York')
    for _ in range(f['qty']):
        if pos == 0: cur = dict(dir=s, ent=[], ex=[], why=[])
        (cur['ent'] if s == cur['dir'] else cur['ex']).append((t, f['price'])); pos += s
        if s != cur['dir'] and f['why']: cur['why'].append(f['why'])
        if pos == 0: trades.append(cur)

days = {d: B[B.gday == d].reset_index(drop=True) for d in B.gday.unique()}
prep = {}
bot = pd.concat([pd.read_csv(TU.OUT + f'trades_{d}.csv', parse_dates=['entry']) for d in ('2026-06-01', '2026-06-02')])
bot['entry'] = pd.to_datetime(bot.entry, utc=True).dt.tz_convert('America/New_York')
rows = []
for n, T in enumerate(trades, 1):
    d = T['dir']; t0 = T['ent'][0][0]; e = np.mean([p for _, p in T['ent']])
    gd = str((t0 + pd.Timedelta(hours=6)).date()); D = days[gd]
    if gd not in prep: prep[gd] = TU.prep(D)
    PM, PI, PJ, DI = prep[gd]
    i = int(np.searchsorted(D.ts.values, t0.to_datetime64())) - 1           # last 5s candle at entry
    h, l, c, cv, vw = D.h.values, D.l.values, D.c.values, D.cvd.values, D.vwap.values
    # the turn: extreme since last MAJOR opposite point (for a sell: highest high since last major low)
    dd = -d
    opp = [p for p in PJ if p[1] == dd and p[2] <= i]
    m = opp[-1][0] if opp else max(i - 720, 0); seg = slice(m + 1, i + 1)
    k = m + 1 + (int(np.argmax(h[seg])) if d == -1 else int(np.argmin(l[seg])))
    ext = h[k] if d == -1 else l[k]
    sh = [p for p in PI if p[1] == dd and p[0] < k and p[2] <= i]
    shelf = (l if d == -1 else h)[sh[-1][0]] if sh else np.nan
    brk = None
    if sh:
        lvl = shelf; idx = np.nonzero(((c[k:i + 1] < lvl) if d == -1 else (c[k:i + 1] > lvl)))[0]
        brk = D.ts[k + idx[0]] if len(idx) else None
    dsh = [p for p in DI if p[1] == dd and p[0] < k and p[2] <= i]
    dshelf = cv[dsh[-1][0]] if dsh else np.nan
    dbroke = (cv[k:i + 1].min() < dshelf) if d == -1 else (cv[k:i + 1].max() > dshelf)
    near = bot[(bot.entry - t0).abs() <= pd.Timedelta(minutes=10)].drop_duplicates('entry')
    pts = d * (sum(p for _, p in T['ex']) - sum(p for _, p in T['ent'])); q = len(T['ent'])
    rows.append(dict(n=n, session='RTH' if 9 * 60 + 30 <= t0.hour * 60 + t0.minute < 16 * 60 else 'night',
        entry=t0.strftime('%m-%d %H:%M'), side='long' if d == 1 else 'short', contracts=q, entry_px=round(e, 2),
        exit=T['ex'][-1][0].strftime('%H:%M'), exit_px=round(np.mean([p for _, p in T['ex']]), 2), how=','.join(T['why']) or 'manual',
        usd=round(pts * 2 - 1.6 * q, 1), vwap=round(vw[i], 2), vs_vwap=round(c[i] - vw[i], 1),
        right_side=bool((c[i] > vw[i]) == (d == 1)), turn_time=D.ts[k].strftime('%H:%M:%S'), turn_px=ext,
        mins_after_turn=round((t0 - D.ts[k]).total_seconds() / 60, 1), entry_from_turn_pts=round((e - ext) * -d, 2) * -1,
        shelf=shelf, shelf_broken_at=brk.strftime('%H:%M:%S') if brk is not None else '-', delta_shelf_broken=bool(dbroke),
        cvd_5min=int(cv[i] - cv[max(i - 60, 0)]), zk=k, zsh=sh[-1][0] if sh else -1, zds=dsh[-1][0] if dsh else -1, zgd=gd, zT=T, zi=i, bot_trade_within_10m=';'.join(f"{r.entry:%H:%M:%S} {r.side}" for r in near.itertuples()) or '-'))
R = pd.DataFrame(rows); R.to_csv(OUT + 'hand_vs_structure.csv', index=False)
pd.set_option('display.width', 250); print(R.drop(columns=['vwap']).to_string(index=False)); print('total usd', R.usd.sum())


# ---------- charts: every turning point on 5-second candles, the user's entry/exits, the turn, shelf, delta shelf
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, structure_levels as SL, os
plt.rcParams['text.parse_math'] = False; CH = OUT + 'charts/'; os.makedirs(CH, exist_ok=True); PURP, ORG = '#6d3fd8', '#e07b00'
money = lambda v: f'{"+" if v > 0 else "-"}${abs(v):,.0f}'
LV = {}
for r in R.itertuples():
    D = days[r.zgd]; h, l, cv = D.h.values, D.l.values, D.cvd.values; d = 1 if r.side == 'long' else -1
    if r.zgd not in LV: LV[r.zgd] = (SL.levels(h, l, (D.c < D.o).values), SL.levels(cv, cv))
    at = lambda t: int(np.searchsorted(D.ts.values, t.to_datetime64()))
    ie = at(r.zT['ent'][0][0]); ix = min(at(r.zT['ex'][-1][0]), len(D) - 1)
    a0 = max(min(x for x in (r.zk, r.zsh, r.zds) if x >= 0) - 40, 0); a1 = min(max(ix, ie + 60) + 24, len(D) - 1, a0 + 480)
    W = D.iloc[a0:a1 + 1].reset_index(drop=True); x = np.arange(len(W)); X = lambda i: i - a0
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 12.5), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.5, 1.2], hspace=.05))
    up = W.c >= W.o
    a.vlines(x, W.l, W.h, color=np.where(up, SL.UP, SL.DN), lw=.6, zorder=3); a.bar(x, np.maximum(abs(W.c - W.o), .25), bottom=np.minimum(W.o, W.c), width=.7, color=np.where(up, SL.UP, SL.DN), zorder=4)
    a.plot(x, W.vwap, color=SL.VW, lw=2, zorder=4); b.plot(x, W.cvd, color=SL.PUR, lw=1.1, zorder=4)
    SL.draw(a, LV[r.zgd][0], h, l, a0, a1, False); SL.draw(b, LV[r.zgd][1], cv, cv, a0, a1, False)
    a.scatter([X(r.zk)], [r.turn_px], s=420, facecolor='none', edgecolor=PURP, lw=2.6, zorder=14)
    a.annotate(f'TURN {r.turn_px:,.2f}', (X(r.zk), r.turn_px), xytext=(0, 20 if d == -1 else -26), textcoords='offset points', ha='center', fontsize=9, fontweight='bold', color=PURP, zorder=15, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
    if r.zsh >= 0:
        a.hlines(r.shelf, X(r.zsh), X(ie), color=ORG, lw=2.2, zorder=13)
        a.annotate(f'SHELF {r.shelf:,.2f}', (X(r.zsh), r.shelf), xytext=(-4, -14 if d == -1 else 8), textcoords='offset points', ha='right', fontsize=8.5, fontweight='bold', color=ORG, zorder=15, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
    if r.zds >= 0:
        b.hlines(cv[r.zds], X(r.zds), X(ie), color=ORG, lw=2.2, zorder=13)
        b.annotate(f'delta shelf {cv[r.zds]:,.0f}', (X(r.zds), cv[r.zds]), xytext=(-4, -12 if d == -1 else 6), textcoords='offset points', ha='right', fontsize=8, fontweight='bold', color=ORG, bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.85))
    for ax_ in (a, b): ax_.axvline(X(ie), color=SL.INK, lw=.7, ls=':')
    for t, p in r.zT['ent']:
        j = at(t)
        if j <= a1: a.scatter([X(j)], [p], marker='^' if d == 1 else 'v', s=220, color=SL.INK, edgecolor='white', zorder=16)
    for t, p in r.zT['ex']:
        j = min(at(t), len(D) - 1)
        if j <= a1: a.scatter([X(j)], [p], marker='X', s=150, color=SL.UP if r.usd > 0 else SL.DN, edgecolor='white', zorder=16)
    ys = [p for _, p in r.zT['ent'] + r.zT['ex']]; lo_, hi_ = min(W.l.min(), *ys), max(W.h.max(), *ys); pad = (hi_ - lo_) * .06; a.set_ylim(lo_ - pad, hi_ + pad)
    for ax_ in (a, b):
        ax_.grid(axis='y', color=SL.GRID, lw=.7); ax_.set_axisbelow(True); ax_.tick_params(colors=SL.MUTE, length=0, labelsize=8)
        for s_ in ('top', 'right', 'left'): ax_.spines[s_].set_visible(False)
    b.set_ylabel('cumulative delta', color=SL.MUTE, fontsize=8); b.set_xlim(-2, len(W) + 6)
    every = 1 if len(W) <= 240 else 2
    tk = [j for j in x if W.ts[j].second == 0 and W.ts[j].minute % every == 0]; b.set_xticks(tk); b.set_xticklabels([f'{W.ts[j]:%H:%M}' for j in tk])
    a.set_title(f'YOUR TRADE {r.n}: {money(r.usd)} · {r.side.upper()} {r.contracts} MNQ · {r.entry}', loc='left', fontsize=12, fontweight='bold', color=SL.INK, pad=10)
    w = 'top' if d == -1 else 'bottom'
    txt = [f'Entry {r.entry_px:,.2f} at the close of the {r.entry[-5:]} 1-min candle (replay), exit {r.exit} {r.exit_px:,.2f} ({r.how}).',
           f'TURN {r.turn_px:,.2f} at {r.turn_time}: {"highest" if d == -1 else "lowest"} point since the last major {"low" if d == -1 else "high"}.',
           f'  You entered {r.mins_after_turn} min after it, {abs(r.entry_from_turn_pts):.1f} pts away from it.',
           f'SHELF {r.shelf:,.2f} (last intermediate {"low" if d == -1 else "high"} before the turn): close through it at {r.shelf_broken_at}.',
           f'Delta broke its own shelf: {"yes" if r.delta_shelf_broken else "no"}. Delta last 5 min: {r.cvd_5min:+,}.',
           f'Price vs VWAP at entry: {r.vs_vwap:+.1f} pts ({"right side" if r.right_side else "WRONG side for a " + r.side}).',
           f'Our test (structure_turn) within 10 min: {r.bot_trade_within_10m}.']
    fig.text(.03, .01, '\n'.join(txt), fontsize=7.2, family='monospace', color=SL.INK, va='bottom')
    fig.subplots_adjust(left=.12, right=.95, top=.95, bottom=.03 + .0118 * len(txt)); fig.savefig(CH + f'hand_{r.n:02d}_{r.entry[:5].replace("-", "")}_{r.entry[-5:].replace(":", "")}.png', facecolor='white'); plt.close(fig)
print('charts', CH)
