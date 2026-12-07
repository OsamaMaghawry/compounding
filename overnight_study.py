"""How NQ behaves OUTSIDE the New York session (after-hours, Asia, London, pre-market) after each NY session.
Samples (no contract roll inside):  A = Sep 16 - Dec 4 2026 (latest ~3 months)   B = Sep 18 - Dec 12 2025 (same season last year)
Cycle for NY day D:  NY 09:30-16:00 | POST 16:00-17:00 | (17-18 closed) | EVENING/ASIA 18:00-02:00 | LONDON 02:00-08:00 | PRE 08:00-09:30
Friday -> Sunday cycles are excluded (weekend gap).  ATR-free: moves are measured in points and as % of the NY day's range."""
import os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
OUT = 'results/overnight_study/'; os.makedirs(OUT, exist_ok=True)
TZ = 'America/New_York'


def load(path, a, b):
    F = pd.read_csv(path, usecols=['time', 'o', 'h', 'l', 'c', 'v']).drop_duplicates('time').sort_values('time')
    F['ts'] = pd.to_datetime(F.time, unit='s', utc=True).dt.tz_convert(TZ)
    F['m'] = F.ts.dt.hour * 60 + F.ts.dt.minute
    F['gday'] = (F.ts + pd.Timedelta(hours=6)).dt.strftime('%Y-%m-%d')        # Globex trading day (18:00 belongs to the next day)
    return F[(F.gday >= a) & (F.gday <= b)].reset_index(drop=True)


SEG = [('POST', 960, 1020), ('ASIA', 1080, 1440 + 120), ('LONDON', 120, 480), ('PRE', 480, 570)]


def cycles(F):
    days = sorted(F.gday.unique()); rows, paths = [], []
    G = {d: g for d, g in F.groupby('gday')}
    for k in range(1, len(days) - 1):
        D, N, P = days[k], days[k + 1], days[k - 1]
        d0, d1 = pd.Timestamp(D), pd.Timestamp(N)
        if (d1 - d0).days != 1: continue                                     # skip Friday -> Monday (weekend)
        g, gn, gp = G[D], G[N], G[P]
        ny = g[(g.m >= 570) & (g.m < 960)]; nyp = gp[(gp.m >= 570) & (gp.m < 960)]
        post = g[(g.m >= 960) & (g.m < 1020)]
        ext = gn[(gn.m >= 1080) | (gn.m < 570)]
        nyn = gn[(gn.m >= 570) & (gn.m < 960)]
        if len(ny) < 300 or len(ext) < 600 or len(nyn) < 300 or len(nyp) < 300: continue
        ext = pd.concat([post, ext])                                          # the whole outside-NY stretch, in time order
        o, c, hi, lo = ny.o.iloc[0], ny.c.iloc[-1], ny.h.max(), ny.l.min(); rng = hi - lo
        tp = (ny.h + ny.l + ny.c) / 3; vw_ny = (tp * ny.v).sum() / ny.v.sum()
        last = ny[ny.m >= 900]; last_ret = last.c.iloc[-1] - last.o.iloc[0]
        # overnight VWAP anchored 18:00 (Globex open)
        on = gn[(gn.m >= 1080) | (gn.m < 570)].copy(); tpo = (on.h + on.l + on.c) / 3
        on['vw'] = (tpo * on.v).cumsum() / on.v.cumsum()
        r = dict(day=D, ny_open=o, ny_close=c, ny_hi=hi, ny_lo=lo, ny_rng=rng, ny_ret=c - o, last_hour=last_ret, ny_vwap=vw_ny,
                 prev_hi=nyp.h.max(), prev_lo=nyp.l.min(), ext_hi=ext.h.max(), ext_lo=ext.l.min(), pre_close=ext.c.iloc[-1],
                 ext_ret=ext.c.iloc[-1] - c, ext_rng=ext.h.max() - ext.l.min(),
                 next_open=nyn.o.iloc[0], next_hi=nyn.h.max(), next_lo=nyn.l.min(), next_close=nyn.c.iloc[-1],
                 hi_time=ext.ts.iloc[int(ext.h.values.argmax())], lo_time=ext.ts.iloc[int(ext.l.values.argmin())])
        for nm, a, b in SEG:
            s = ext[(ext.m >= a) & (ext.m < b)] if a < b and b <= 1440 else ext[(ext.m >= a) | (ext.m < b - 1440)] if b > 1440 else ext[(ext.m >= a) & (ext.m < b)]
            if nm == 'ASIA': s = ext[(ext.m >= 1080) | (ext.m < 120)]
            r[nm + '_ret'] = (s.c.iloc[-1] - s.o.iloc[0]) if len(s) else np.nan
            r[nm + '_rng'] = (s.h.max() - s.l.min()) if len(s) else np.nan
        # VWAP crossings per hour (overnight vs NY), and time near VWAP
        x = np.sign(on.c.values - on.vw.values); r['on_cross_per_h'] = (np.abs(np.diff(x)) > 0).sum() / (len(on) / 60)
        tpn = (nyn.h + nyn.l + nyn.c) / 3; vwn = (tpn * nyn.v).cumsum() / nyn.v.cumsum(); xn = np.sign(nyn.c.values - vwn.values)
        r['ny_cross_per_h'] = (np.abs(np.diff(xn)) > 0).sum() / (len(nyn) / 60)
        r['on_vw_end'] = on.vw.iloc[-1]
        # touches of the NY close / NY VWAP during the extended session
        onx = ext[(ext.m >= 1080) | (ext.m < 570)]
        r['touch_close'] = (onx.l.min() <= c <= onx.h.max()); r['touch_vwap'] = (onx.l.min() <= vw_ny <= onx.h.max())
        r['pre_last'] = ext.c.iloc[-1]
        rows.append(r)
        p = ext.set_index('ts').c; mins = ((p.index - ny.ts.iloc[-1]).total_seconds() / 60).astype(int)
        paths.append(pd.Series((p.values - c) / rng, index=mins, name=D))
    return pd.DataFrame(rows), paths


def level_stats(R, thr_frac=.05):
    """Walls: for each NY-session level, did the outside-NY session TOUCH it (within 5% of the NY range) and BREAK it
    (trade beyond it by more than 10% of the NY range)?  Compared with the next NY session on the same levels."""
    out = []
    for nm, up in (('NY high (today)', True), ('NY low (today)', False), ('previous day high', True), ('previous day low', False)):
        col = {'NY high (today)': 'ny_hi', 'NY low (today)': 'ny_lo', 'previous day high': 'prev_hi', 'previous day low': 'prev_lo'}[nm]
        L = R[col]; t = thr_frac * R.ny_rng; b = 2 * t
        if up:
            ext_touch = R.ext_hi >= L - t; ext_break = R.ext_hi >= L + b
            ny_touch = R.next_hi >= L - t; ny_break = R.next_hi >= L + b
        else:
            ext_touch = R.ext_lo <= L + t; ext_break = R.ext_lo <= L - b
            ny_touch = R.next_lo <= L + t; ny_break = R.next_lo <= L - b
        # levels still intact when the next NY session opens (the extended session did not break them)
        intact = ~ext_break
        back = (R.pre_last < L) if up else (R.pre_last > L)                  # broke it, but price was back inside by 09:30
        fb = f'{(back[ext_break]).mean():.0%}' if ext_break.any() else '-'
        out.append(dict(level=nm, days=len(R), ext_touched=f'{ext_touch.mean():.0%}', ext_broke=f'{ext_break.mean():.0%}',
                        ext_broke_if_touched=f'{(ext_break[ext_touch]).mean():.0%}' if ext_touch.any() else '-', ext_break_back_inside_by_0930=fb,
                        nextNY_touched=f'{ny_touch.mean():.0%}', nextNY_broke=f'{ny_break.mean():.0%}',
                        nextNY_broke_if_touched=f'{(ny_break[ny_touch]).mean():.0%}' if ny_touch.any() else '-',
                        nextNY_broke_if_intact_and_touched=f'{(ny_break[ny_touch & intact]).mean():.0%}' if (ny_touch & intact).any() else '-'))
    # overnight high / low themselves: how often does the next NY session break them?
    t = .05 * R.ny_rng
    out.append(dict(level='overnight high (for next NY)', days=len(R), nextNY_touched=f'{(R.next_hi >= R.ext_hi - t).mean():.0%}', nextNY_broke=f'{(R.next_hi >= R.ext_hi + 2 * t).mean():.0%}'))
    out.append(dict(level='overnight low (for next NY)', days=len(R), nextNY_touched=f'{(R.next_lo <= R.ext_lo + t).mean():.0%}', nextNY_broke=f'{(R.next_lo <= R.ext_lo - 2 * t).mean():.0%}'))
    return pd.DataFrame(out)


def summary(R, label):
    bear = R.ny_ret < 0; s = {}
    for nm, m in (('all days', R.index == R.index), ('NY closed DOWN', bear), ('NY closed UP', ~bear),
                  ('strong DOWN (bottom third)', R.ny_ret <= R.ny_ret.quantile(1 / 3)), ('strong UP (top third)', R.ny_ret >= R.ny_ret.quantile(2 / 3))):
        z = R[m]; d = np.sign(z.ny_ret)
        s[nm] = {'days': len(z),
                 'outside NY moved AGAINST the NY day': f'{(np.sign(z.ext_ret) == -d).mean():.0%}',
                 'median move vs NY close (pts)': round(z.ext_ret.median()),
                 'median give-back (% of NY move, + = against)': f'{(-z.ext_ret / z.ny_ret).median():.0%}',
                 'max counter-move (% of NY range, median)': f'{np.where(d > 0, (z.ny_close - z.ext_lo), (z.ext_hi - z.ny_close)).__truediv__(z.ny_rng).mean():.0%}' if len(z) else '-',
                 'stayed inside NY range (outside session)': f'{((z.ext_hi <= z.ny_hi + .1 * z.ny_rng) & (z.ext_lo >= z.ny_lo - .1 * z.ny_rng)).mean():.0%}',
                 'outside range / NY range (median)': f'{(z.ext_rng / z.ny_rng).median():.0%}',
                 'back at NY close after 18:00': f'{z.touch_close.mean():.0%}', 'back at NY VWAP after 18:00': f'{z.touch_vwap.mean():.0%}',
                 'POST 16-17 against NY': f'{(np.sign(z.POST_ret) == -d).mean():.0%}', 'ASIA 18-02 against NY': f'{(np.sign(z.ASIA_ret) == -d).mean():.0%}',
                 'LONDON 02-08 against NY': f'{(np.sign(z.LONDON_ret) == -d).mean():.0%}', 'PRE 08-09:30 against NY': f'{(np.sign(z.PRE_ret) == -d).mean():.0%}',
                 'next NY day same direction as yesterday': f'{(np.sign(z.next_close - z.next_open) == d).mean():.0%}'}
    S = pd.DataFrame(s); S.to_csv(OUT + f'summary_{label}.csv'); return S


def main():
    A = load('results/orderflow/nq_flow_1m_ext4.csv.gz', '2026-09-16', '2026-12-04')
    B = load('results/atr_band/oos_year/nq_1m_2025-07_2026-06.csv.gz', '2025-09-18', '2025-12-12')
    res = {}
    for label, F in (('A_2026_Sep-Dec', A), ('B_2025_Sep-Dec', B)):
        R, paths = cycles(F); R.to_csv(OUT + f'cycles_{label}.csv', index=False)
        S = summary(R, label); L = level_stats(R); L.to_csv(OUT + f'levels_{label}.csv', index=False)
        seg = pd.DataFrame({nm: [R[nm + '_rng'].median(), (R[nm + '_rng'] / R.ny_rng).median()] for nm, _, _ in SEG}, index=['median range pts', 'range / NY range']).round(2)
        seg.to_csv(OUT + f'segments_{label}.csv')
        cr = dict(overnight_vwap_crosses_per_hour=round(R.on_cross_per_h.median(), 2), ny_vwap_crosses_per_hour=round(R.ny_cross_per_h.median(), 2))
        hl = pd.DataFrame({'high': R.hi_time.map(lambda t: seg_of(t)), 'low': R.lo_time.map(lambda t: seg_of(t))})
        hlc = pd.DataFrame({'outside high made in': hl.high.value_counts(normalize=True), 'outside low made in': hl.low.value_counts(normalize=True)}).round(2)
        hlc.to_csv(OUT + f'high_low_time_{label}.csv')
        res[label] = (R, paths, S, L, seg, cr, hlc)
        pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 60)
        print('=' * 30, label, len(R), 'cycles'); print(S.to_string()); print(L.to_string(index=False)); print(seg.to_string()); print(cr); print(hlc.to_string())
    charts(res)


def seg_of(t):
    m = t.hour * 60 + t.minute
    return 'POST 16-17' if 960 <= m < 1020 else 'ASIA 18-02' if (m >= 1080 or m < 120) else 'LONDON 02-08' if m < 480 else 'PRE 08-09:30'


def charts(res):
    INK, MUTE = '#1a1a1a', '#6b6b6b'
    # 1. the "breath": average path after the NY close, NY-down vs NY-up days
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 10), dpi=200, sharex=True)
    for ax, (label, (R, paths, *_)) in zip(axes, res.items()):
        P = pd.concat(paths, axis=1); P = P[P.index <= 1050]
        dn = [p.name for p in paths if R.set_index('day').ny_ret[p.name] < 0]; up = [p.name for p in paths if R.set_index('day').ny_ret[p.name] >= 0]
        for cols, col, lab in ((dn, '#c8371e', 'NY closed DOWN'), (up, '#1d7a3a', 'NY closed UP')):
            m = P[cols].median(axis=1).rolling(15, min_periods=1).mean(); q1, q3 = P[cols].quantile(.25, axis=1).rolling(15, min_periods=1).mean(), P[cols].quantile(.75, axis=1).rolling(15, min_periods=1).mean()
            ax.plot(m.index / 60, m.values * 100, color=col, lw=2.2, label=f'{lab} ({len(cols)} days), median')
            ax.fill_between(m.index / 60, q1 * 100, q3 * 100, color=col, alpha=.12, lw=0)
        ax.axhline(0, color='#999', lw=.8)
        for x_, t_ in ((1, 'Globex\nopen 18:00'), (10, 'London\n02:00'), (16, 'pre-market\n08:00')):
            ax.axvline(x_, color='#bbb', lw=.8, ls='--'); ax.text(x_ + .1, ax.get_ylim()[1] * .85 if ax.get_ylim()[1] else 10, t_, fontsize=7.5, color=MUTE)
        ax.set_title(f'{"Sep 16 – Dec 4 2026" if label.startswith("A") else "Sep 18 – Dec 12 2025"}', loc='left', fontsize=11, fontweight='bold')
        ax.set_ylabel('move from the NY close\n(% of that NY day\'s range)', fontsize=8.5, color=MUTE); ax.legend(loc='lower left', frameon=False, fontsize=8)
        for s in ('top', 'right'): ax.spines[s].set_visible(False)
        ax.grid(axis='y', color='#e6e6e6')
    axes[1].set_xlabel('hours after the 16:00 NY close (shaded = middle half of days)', fontsize=9, color=MUTE)
    fig.suptitle('NQ after the NY close: the "breath"', x=.06, ha='left', fontsize=13, fontweight='bold'); fig.tight_layout(); fig.savefig(OUT + '1_breath_after_close.png', facecolor='white'); plt.close(fig)
    # 2. walls: break rate given touch, outside session vs next NY session
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 9.2), dpi=200)
    for ax, (label, (R, paths, S, L, *_)) in zip(axes, res.items()):
        L4 = L.iloc[:4]; y = np.arange(len(L4))
        pc = lambda s: s.str.rstrip('%').astype(float)
        ax.barh(y + .2, pc(L4.ext_broke_if_touched), height=.38, color='#6d3fd8', label='outside NY session (16:00 – 09:30)')
        ax.barh(y - .2, pc(L4.nextNY_broke_if_touched), height=.38, color='#e07b00', label='next NY session (09:30 – 16:00)')
        for yy, v1, v2, t1 in zip(y, pc(L4.ext_broke_if_touched), pc(L4.nextNY_broke_if_touched), L4.ext_touched):
            ax.text(v1 + 1, yy + .2, f'{v1:.0f}%  (touched on {t1} of days)', va='center', fontsize=7.8); ax.text(v2 + 1, yy - .2, f'{v2:.0f}%', va='center', fontsize=7.8)
        ax.set_yticks(y); ax.set_yticklabels(L4.level, fontsize=9); ax.set_xlim(0, 110); ax.invert_yaxis()
        ax.set_title(f'{"Sep 16 – Dec 4 2026" if label.startswith("A") else "Sep 18 – Dec 12 2025"}: when price reaches the level, how often it BREAKS through', loc='left', fontsize=9.5, fontweight='bold')
        for s in ('top', 'right'): ax.spines[s].set_visible(False)
        ax.legend(loc='upper left', bbox_to_anchor=(0, -.06), ncol=2, frameon=False, fontsize=8)
    fig.suptitle('Walls: are NY levels broken outside NY?', x=.06, ha='left', fontsize=13, fontweight='bold'); fig.tight_layout(); fig.savefig(OUT + '2_walls.png', facecolor='white'); plt.close(fig)
    # 3. where the outside-NY high / low is made
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 7), dpi=200)
    order = ['POST 16-17', 'ASIA 18-02', 'LONDON 02-08', 'PRE 08-09:30']
    for ax, (label, (R, paths, S, L, seg, cr, hlc)) in zip(axes, res.items()):
        h = hlc.reindex(order).fillna(0); y = np.arange(4)
        ax.barh(y + .2, h['outside high made in'] * 100, height=.38, color='#1d7a3a', label='session HIGH made here')
        ax.barh(y - .2, h['outside low made in'] * 100, height=.38, color='#c8371e', label='session LOW made here')
        for yy, a_, b_ in zip(y, h['outside high made in'] * 100, h['outside low made in'] * 100):
            ax.text(a_ + 1, yy + .2, f'{a_:.0f}%', va='center', fontsize=8); ax.text(b_ + 1, yy - .2, f'{b_:.0f}%', va='center', fontsize=8)
        ax.set_yticks(y); ax.set_yticklabels(order); ax.invert_yaxis(); ax.set_xlim(0, 75)
        ax.set_title(f'{"Sep 16 – Dec 4 2026" if label.startswith("A") else "Sep 18 – Dec 12 2025"}', loc='left', fontsize=10.5, fontweight='bold')
        for s in ('top', 'right'): ax.spines[s].set_visible(False)
        ax.legend(loc='lower right', frameon=False, fontsize=8)
    fig.suptitle('Where the outside-NY high and low are made', x=.06, ha='left', fontsize=13, fontweight='bold'); fig.tight_layout(); fig.savefig(OUT + '3_high_low_timing.png', facecolor='white'); plt.close(fig)


if __name__ == '__main__':
    main()
