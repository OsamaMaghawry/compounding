"""Charts for the runner / next-level / full-session study."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
D = 'results/orderflow/rejection/anatomy/'
C = {'T1': '#257de0', 'RUN_TRAIL': '#f47230', 'NEXT': '#00b894', 'HALF_NEXT': '#6a4ce2', 'overnight': '#6a4ce2', 'NY fade': '#257de0', 'both': '#191919'}
NAME = {'T1': 'Fixed target 1 ATR', 'RUN_TRAIL': 'Half at 1 ATR + trailing runner', 'NEXT': 'Target = next level', 'HALF_NEXT': 'Half at 1 ATR + rest to next level'}
plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#999', 'axes.labelcolor': '#444',
                     'xtick.color': '#666', 'ytick.color': '#666', 'font.size': 10, 'axes.titleweight': 'bold', 'axes.titlelocation': 'left'})
fig, ax = plt.subplots(2, 2, figsize=(16, 10.5))
# A: NY equity by exit
A = ax[0, 0]
for k in NAME:
    t = pd.read_csv(f'{D}runner_{k}_trades.csv').sort_values('entry'); y = t.usd.cumsum().values
    A.plot(range(1, len(y) + 1), y, lw=2, color=C[k], label=f'{NAME[k]}: ${y[-1]:,.0f}')
    A.annotate(f'${y[-1]:,.0f}', (len(y), y[-1]), xytext=(4, 0), textcoords='offset points', color='#191919', fontsize=9, va='center')
A.axhline(0, color='#bbb', lw=.8); A.grid(alpha=.15); A.legend(frameon=False, fontsize=9, loc='upper left')
A.set_title('A. NY fade rule (9:30-16:00): equity by exit, $250 risk per trade (MNQ)'); A.set_xlabel('trade number'); A.set_ylabel('cumulative $ (MNQ)')
# B: $ by period
B = ax[0, 1]; s = pd.read_csv(f'{D}runner_summary.csv').set_index('exit'); per = ['Sep 28-Oct 9', 'Oct 12-15', 'Oct 16-30', 'Nov', 'Dec 1-4']
w = .2; x = np.arange(len(per))
for i, k in enumerate(NAME):
    B.bar(x + (i - 1.5) * w, s.loc[k, per].values, w * .9, color=C[k], label=NAME[k])
B.set_xticks(x); B.set_xticklabels(per); B.axhline(0, color='#888', lw=.8); B.grid(axis='y', alpha=.15); B.legend(frameon=False, fontsize=9)
B.set_title('B. NY fade rule: $ by period and exit (Oct 16-Dec 4 = data not used to choose the rule)'); B.set_ylabel('$ (MNQ)')
# C: signal edge by hour, fade vs VWAP-side
Cx = ax[1, 0]; a = pd.read_csv(f'{D}full_signal_exits.csv')
a['hr'] = pd.to_datetime(a.entry, utc=True).dt.tz_convert('America/New_York').dt.hour
order = list(range(18, 24)) + list(range(0, 17)); a['hr'] = pd.Categorical(a.hr, order, ordered=True)
for lab, sel, col in (('Fade: trade back toward VWAP', a.f_vwap_side.str.startswith('trade against'), '#f47230'),
                      ('With VWAP side: buy above / sell below', a.f_vwap_side.str.startswith('trade on'), '#257de0')):
    g = a[sel].groupby('hr', observed=False).NEXT.mean().rolling(3, center=True, min_periods=1).mean()
    Cx.plot(range(len(order)), g.values, lw=2, color=col, marker='o', ms=4, label=lab)
Cx.axvspan(order.index(9) + .5, order.index(16) + 0.5, color='#257de0', alpha=.06); Cx.text(order.index(12), Cx.get_ylim()[1] * .9 if Cx.get_ylim()[1] > 0 else .1, 'NY session', ha='center', color='#666')
Cx.axhline(0, color='#888', lw=.8); Cx.set_xticks(range(len(order))); Cx.set_xticklabels([f'{h}' for h in order], fontsize=8); Cx.grid(alpha=.15)
Cx.set_xlabel('hour (New York time), 18:00 Globex open -> 16:00'); Cx.set_ylabel('avg R per signal after costs (3-h smoothing)')
Cx.legend(frameon=False, fontsize=9, loc='lower left'); Cx.set_title('C. All 4,568 rejection signals, full day: night trends, NY mean-reverts')
# D: overnight rule vs NY vs both (NEXT exit), by day
Dx = ax[1, 1]
on = pd.read_csv(f'{D}overnight_NEXT_trades.csv'); ny = pd.read_csv(f'{D}runner_NEXT_trades.csv')
for lab, t in (('NY fade', ny), ('overnight', on), ('both', pd.concat([on, ny]))):
    g = t.groupby('session').usd.sum().sort_index().cumsum()
    Dx.plot(pd.to_datetime(g.index), g.values, lw=2.4 if lab == 'both' else 1.8, color=C[lab], drawstyle='steps-post', label=f'{lab}: {len(t)} trades, ${g.iloc[-1]:,.0f}')
Dx.axhline(0, color='#bbb', lw=.8); Dx.grid(alpha=.15); Dx.legend(frameon=False, fontsize=9, loc='upper left'); Dx.set_ylabel('cumulative $ (MNQ)')
Dx.set_title('D. Next-level target: NY fade vs overnight rule vs both, by day'); fig.autofmt_xdate()
fig.suptitle('NQ delta-confirmed rejections: runners, next-level targets and the overnight session (49 days, Sep 28-Dec 4; MNQ $2/pt, NQ = x10)',
             fontsize=13, fontweight='bold', x=.01, ha='left')
fig.tight_layout(rect=(0, 0, 1, .96)); fig.savefig(f'{D}runner_dashboard.png', dpi=130)
