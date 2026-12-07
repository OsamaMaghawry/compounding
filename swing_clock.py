"""WHEN is NQ efficient / aggressive and when does it compress?  30-minute clock profile over the whole Globex day (18:00 -> 17:00 ET).
For every 30-min window of every day (1-min bars):
  range      = high - low of the window (points)          -> how active
  efficiency = |net move| / distance travelled by the closes (1 = straight line)  -> how directional
  TRENDING   = efficiency >= 0.40 ;  CONGESTION = efficiency < 0.15 AND range below that slot's median
  EMA20 touch = share of 1-min bars touching the 20 EMA
  volume     = contracts traded in the window
  AGGRESSIVE swing starts = 2-ATR swings (swing_study.py) in the fastest quarter (ATR per hour), counted by the slot they start in.
Samples: Sep 16 - Dec 4 2026 and Sep 18 - Dec 12 2025."""
import numpy as np, pandas as pd, matplotlib, textwrap
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math'] = False
from overnight_study import load
from swing_study import prep, OUT

ORDER = list(range(1080, 1440, 30)) + list(range(0, 1020, 30))          # 18:00 ... 16:30
LBL = {s: f'{s // 60:02d}:{s % 60:02d}' for s in ORDER}


def windows(F, B1):
    B1 = B1.assign(v=F.v.values, slot=B1.m // 30 * 30, d=(B1.ts + pd.Timedelta(hours=6)).dt.date)
    B1['touch'] = (B1.l <= B1.ema) & (B1.h >= B1.ema)
    rows = []
    for (d, s), g in B1.groupby(['d', 'slot']):
        if len(g) < 25: continue
        c = g.c.values; path = np.abs(np.diff(c)).sum()
        rows.append(dict(d=d, slot=s, rng=g.h.max() - g.l.min(), eff=abs(c[-1] - c[0]) / path if path else 0, touch=g.touch.mean(), vol=g.v.sum()))
    W = pd.DataFrame(rows)
    med = W.groupby('slot').rng.transform('median')
    W['trend'] = W.eff >= .40; W['cong'] = (W.eff < .15) & (W.rng < med)
    return W


def profile(W, T, ndays):
    g = W.groupby('slot')
    P = pd.DataFrame({'range pts': g.rng.median(), 'efficiency': g.eff.median(), 'trending %': g.trend.mean() * 100,
                      'congestion %': g.cong.mean() * 100, 'EMA20 touch %': g.touch.mean() * 100, 'volume': g.vol.median()})
    fast = T[T.speed >= T.speed.quantile(.75)]
    slot = (fast.start.dt.hour * 60 + fast.start.dt.minute) // 30 * 30
    P['aggressive starts / 10 days'] = slot.value_counts().reindex(P.index).fillna(0) / ndays * 10
    return P.reindex([s for s in ORDER if s in P.index])


if __name__ == '__main__':
    A = load('results/orderflow/nq_flow_1m_ext4.csv.gz', '2026-09-16', '2026-12-04')
    B = load('results/atr_band/oos_year/nq_1m_2025-07_2026-06.csv.gz', '2025-09-18', '2025-12-12')
    PR = {}
    for label, F in (('2026', A), ('2025', B)):
        F = F.reset_index(drop=True); B1, B5 = prep(F)
        W = windows(F, B1); T = pd.read_csv(OUT + f'swings_{label}_K2.csv.gz', parse_dates=['start'])
        T['start'] = pd.to_datetime(T.start, utc=True).dt.tz_convert('America/New_York')
        P = profile(W, T, W.d.nunique()); P.index = [LBL[s] for s in P.index]; PR[label] = P
        P.round(2).to_csv(OUT + f'clock_{label}.csv'); pd.set_option('display.width', 200); print('=' * 20, label); print(P.round(2).to_string())

    # ---- phone chart ----
    INK, MUTE, GRID = '#1a1a1a', '#6b6b6b', '#e6e6e6'; COL = {'2026': '#6d3fd8', '2025': '#e07b00'}
    panels = [('range pts', 'How active: median range of each 30 minutes (points)'),
              ('efficiency', 'How straight: median efficiency, 90-min smoothed (1 = straight line)'),
              ('trending %', 'TRENDING 30-min windows, % of days (efficiency >= 0.40), smoothed'),
              ('congestion %', 'CONGESTION 30-min windows, % of days (choppy AND quiet), smoothed'),
              ('aggressive starts / 10 days', 'Where the FASTEST swings start (per 10 days)')]
    fig, axes = plt.subplots(len(panels), 1, figsize=(7.2, 13.5), dpi=200, sharex=True)
    x = np.arange(len(PR['2026']))
    SESS = [('ASIA', '18:00', '02:00'), ('LONDON', '02:00', '08:00'), ('PRE', '08:00', '09:30'), ('NEW YORK', '09:30', '16:00'), ('POST', '16:00', '16:30')]
    idx = list(PR['2026'].index)
    for ax, (col, title) in zip(axes, panels):
        for i, (nm, a, b) in enumerate(SESS):
            ia = idx.index(a); ib = idx.index(b) if b in idx else len(idx) - 1
            ax.axvspan(ia - .5, ib - .5 + (b not in idx), color='#1a1a1a' if nm == 'NEW YORK' else '#ffffff', alpha=.06 if nm == 'NEW YORK' else 0, lw=0)
            ax.axvline(ia - .5, color='#bbb', lw=.7, ls='--')
        for lab in ('2026', '2025'):
            raw = PR[lab][col].reindex(idx)
            v = (raw if col in ('range pts', 'aggressive starts / 10 days') else raw.rolling(3, center=True, min_periods=1).mean()).values
            ax.plot(x, v, color=COL[lab], lw=2, marker='o', ms=2.5, label=f'Sep–Dec {lab}')
        ax.set_title(title, loc='left', fontsize=9.5, fontweight='bold', color=INK)
        ax.grid(axis='y', color=GRID); ax.set_axisbelow(True)
        for s in ('top', 'right'): ax.spines[s].set_visible(False)
        ax.tick_params(colors=MUTE, labelsize=8)
    top = axes[0]
    for nm, a, b in SESS[:4]:
        ia = idx.index(a); ib = idx.index(b)
        top.text((ia + ib) / 2 - .5, .97, nm, transform=top.get_xaxis_transform(), ha='center', va='top', fontsize=8, color=MUTE, fontweight='bold')
    axes[0].legend(loc='upper left', bbox_to_anchor=(0, .88), frameon=False, fontsize=8)
    tk = [i for i, s in enumerate(idx) if s.endswith(':00') and int(s[:2]) % 2 == 0]
    axes[-1].set_xticks(tk); axes[-1].set_xticklabels([idx[i] for i in tk], rotation=0, fontsize=7.5)
    axes[-1].set_xlabel('ET clock time (each point = the 30 minutes starting there).  Shaded = New York session', fontsize=8, color=MUTE)
    fig.suptitle('NQ through the 24 hours: when it trends, when it compresses', x=.03, ha='left', fontsize=12.5, fontweight='bold')
    fig.tight_layout(rect=(0, 0, 1, .975)); fig.savefig(OUT + 'clock_profile.png', facecolor='white'); plt.close(fig)
    print(OUT + 'clock_profile.png')

    # ---- session character (swings of 2 ATR and 4 ATR) ----
    import swing_study as SW
    MET = [('efficiency 5m', 'Efficiency of the swing (5-min closes)', 1), ('EMA20 touched 5m', 'Bars touching the 20 EMA during the move (5-min)', 0),
           ('closes wrong side 5m', 'Bars CLOSING on the wrong side of the 20 EMA (5-min)', 0), ('fully erased (>100%)', 'Move fully erased by the next swing', 0),
           ('size pts (median)', 'Swing size, points (median)', 1), ('minutes (median)', 'Swing duration, minutes (median)', 1)]
    SS = ['NY', 'ASIA', 'LONDON', 'PRE']
    for K in (2, 4):
        fig, axes = plt.subplots(3, 2, figsize=(7.2, 9.5), dpi=200)
        for ax, (col, title, raw) in zip(axes.ravel(), MET):
            y = np.arange(len(SS))
            for j, lab in enumerate(('2026', '2025')):
                S = pd.read_csv(OUT + f'summary_{lab}_K{K}.csv', index_col=0)
                v = S.loc[col, SS].astype(str).str.rstrip('%').astype(float).values
                ax.barh(y + (-.2 if j == 0 else .2), v, height=.38, color=COL[lab], label=f'Sep–Dec {lab}')
                for yy, vv in zip(y, v): ax.text(vv, yy + (-.2 if j == 0 else .2), f' {vv:g}' + ('' if raw else '%'), va='center', fontsize=7)
            ax.set_yticks(y); ax.set_yticklabels(SS, fontsize=8); ax.invert_yaxis(); ax.set_xlim(0, ax.get_xlim()[1] * 1.2)
            ax.set_title('\n'.join(textwrap.wrap(title, 30)), loc='left', fontsize=8.8, fontweight='bold')
            for s_ in ('top', 'right'): ax.spines[s_].set_visible(False)
            ax.tick_params(labelsize=7, colors=MUTE)
        fig.legend(*axes[0, 0].get_legend_handles_labels(), loc='upper left', bbox_to_anchor=(.03, .955), ncol=2, frameon=False, fontsize=8)
        fig.suptitle(f'Character of the moves by session (swings of {K}x ATR or more)', x=.03, ha='left', fontsize=11.5, fontweight='bold')
        fig.tight_layout(rect=(0, 0, 1, .94)); fig.savefig(OUT + f'session_character_K{K}.png', facecolor='white'); plt.close(fig)
