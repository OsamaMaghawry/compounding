"""Combine the context conditions that held across periods, then test stops / exits on them.
Conditions (all known at the signal):
  FADE : the day moved AGAINST the trade (session move from 9:30 open to the signal, in ATR, < -K) or the trade goes back
         toward VWAP (buy below VWAP / sell above)
  ZONE : 4+ level kinds in the zone, or a round 100
  FIRST: first test of that level today
Exit designs in ATR (see orderflow_exit_design.py). Walk-forward check: conditions picked on Sep 28 - Oct 15 only."""
import numpy as np, pandas as pd, sys
sys.argv = ['x']
exec(open('orderflow_exit_design.py').read().split('rows = []')[0])
L = pd.read_csv('results/orderflow/rejection/anatomy/signals_labelled.csv')
assert len(L) == len(a)
a = a.assign(**{c: L[c].values for c in L.columns if c.startswith('f_')})
fade = (a.f_daymove == 'day moved AGAINST trade') | (a.f_vwap_side == 'trade against VWAP side')
fade_strict = (a.f_daymove == 'day moved AGAINST trade') & (a.f_vwap_side == 'trade against VWAP side')
zone = (a.zone >= 4) | (a.f_level == 'round')
first = a.f_test == 'first test of the level today'
FILTERS = {'all signals': np.ones(len(a), bool), 'fade': fade, 'fade strict': fade_strict, 'zone4+/round': zone,
           'fade + zone4+/round': fade & zone, 'fade strict + zone4+/round': fade_strict & zone,
           'fade + zone4+/round + first test': fade & zone & first, 'fade + first test': fade & first}
DES = [('fixed', dict(ks=s, kt=t)) for s in (1, 1.5, 2, 2.5) for t in (0.75, 1, 1.5, 2)] + \
      [('delta', dict(ks=s)) for s in (1.5, 2, 2.5)] + [('half', dict(ks=s, kt=1, be=False)) for s in (1.5, 2, 2.5)] + \
      [('time', dict(ks=s, kt=t, tmin=10)) for s in (1.5, 2) for t in (1, 1.5)]
per = ['Sep 28-Oct 9', 'Oct 12-15', 'Oct 16-30', 'Nov', 'Dec 1-4']
early = a.period.isin(['Sep 28-Oct 9', 'Oct 12-15']).values
res = {}
rows = []
for dn, kw in DES:
    r = run(dn, **kw); res[(dn, tuple(kw.items()))] = r
    for fn, m in FILTERS.items():
        m = np.asarray(m)
        row = dict(filter=fn, design=dn + ' ' + ' '.join(f'{k}={v}' for k, v in kw.items()), n=int(m.sum()),
                   avgR=round(r[m].mean(), 3), win=round((r[m] > 0).mean(), 2),
                   R_early_pick=round(r[m & early].mean(), 3), R_later_test=round(r[m & ~early].mean(), 3), n_later=int((m & ~early).sum()))
        for p in per:
            mm = m & (a.period == p).values
            row[p] = round(r[mm].mean(), 3) if mm.sum() >= 5 else np.nan
        row['periods_pos'] = int(sum(row[p] > 0 for p in per if not np.isnan(row[p])))
        rows.append(row)
t = pd.DataFrame(rows); t.to_csv('results/orderflow/rejection/anatomy/fade_combos.csv', index=False)
pd.set_option('display.width', 320); pd.set_option('display.max_rows', 300)
print('=== best design per filter, chosen on the EARLY days only (Sep 28 - Oct 15), judged on LATER days ===')
best = t.loc[t.groupby('filter').R_early_pick.idxmax()].sort_values('R_later_test', ascending=False)
print(best.to_string(index=False))
print('\n=== filters, same design for all (stop 2 ATR, target 1 ATR) ===')
print(t[t.design == 'fixed ks=2 kt=1'].sort_values('avgR', ascending=False).to_string(index=False))
