"""Step 1-2: every rejection signal (zones of 3+ level kinds, delta trend confirms, 9:30 VWAP) on all 49 sessions,
no stops / no exits; then its path on 1-min bars for up to 120 min (flat 15:55):
  MAE / MFE in points and in ATR units (ATR = 14 x 2-min bars at the signal), and in what order they happened."""
import os
os.environ.update(REJ_ALLSIG='1', REJ_VWAP='session', REJ_LEVELS='vwap,ma,vp,hl,dev,or,band,round,pc,gex',
                  REJ_ZONE='25', REJ_CONF=os.environ.get('REJ_CONF', '3'), REJ_DELTA='trend')
import numpy as np, pandas as pd
TAG = os.environ.get('ANAT_TAG', '')
import orderflow_rejection as R
S = R.S
D34 = open('orderflow_run_rej.sh').read().split('D34=')[1].split('\n')[0].split(',')
NEW = '2026-10-12 2026-10-13 2026-10-14 2026-10-15 2026-10-16 2026-10-19 2026-10-20 2026-10-21 2026-10-22 2026-10-23 2026-10-26 2026-10-27 2026-10-28 2026-10-29 2026-10-30'.split()
DAYS = sorted(set(D34 + NEW))
for ses in DAYS: R.simulate(ses)
s = pd.DataFrame(R.SIGS)
m1 = S.df.set_index('time')[['o', 'h', 'l', 'c']]
rows = []
for _, x in s.iterrows():
    t0 = int(x.entry.timestamp()); end = int(pd.Timestamp(f'{x.session} {"16:55" if R.FULL else "15:55"}', tz='America/New_York').timestamp())
    w = m1.loc[t0: min(end, t0 + 7200)]
    d = x.side; fav = (w.h - x.e).values if d == 1 else (x.e - w.l).values; adv = (x.e - w.l).values if d == 1 else (w.h - x.e).values
    mfe = np.maximum.accumulate(fav); mae = np.maximum.accumulate(adv)
    r = dict(x)
    r.update(mfe=mfe[-1], mae=mae[-1], minutes=len(w))
    for k in (1, 2, 3):                                  # worst point BEFORE price first got k ATR in our favour
        hit = np.nonzero(fav >= k * x.atr)[0]
        r[f'mae_before_{k}atr'] = mae[hit[0]] if len(hit) else np.nan
        r[f'min_to_{k}atr'] = hit[0] if len(hit) else np.nan
    for mins in (10, 30, 60):
        r[f'mfe_{mins}m'] = mfe[min(mins, len(mfe)) - 1]; r[f'mae_{mins}m'] = mae[min(mins, len(mae)) - 1]
    r['level_dist'] = (x.e - x.lvl) * d                 # entry distance from the level (pts)
    r['ext_dist'] = (x.e - x.ext) * d                   # entry distance from the rejection extreme (pts)
    rows.append(r)
a = pd.DataFrame(rows)
a['period'] = pd.cut(pd.to_datetime(a.session), pd.to_datetime(['2026-09-01', '2026-10-10', '2026-10-16', '2026-11-01', '2026-12-01', '2027-01-01']),
                     labels=['Sep 28-Oct 9', 'Oct 12-15', 'Oct 16-30', 'Nov', 'Dec 1-4'], right=False)
a['part'] = np.where((a.hm >= 570) & (a.hm < 960), 'NY 9:30-16:00', 'overnight / outside NY')
a.to_csv(f'results/orderflow/rejection/anatomy/signals_paths{TAG}.csv', index=False)
print(len(a), 'signals on', a.session.nunique(), 'days')
