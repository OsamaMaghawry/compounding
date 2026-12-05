"""Step 3: stop / exit designs on every rejection signal (1-min paths, up to 120 min, flat 15:55). All sizes in ATR units
(2-min ATR at the signal).  Result per signal in R (R = the stop distance) -> with a constant $ risk per trade the
contracts shrink when volatility is high, so the same rules can run in every regime.
Designs:
  fixed   : stop k_s ATR from entry, target k_t ATR
  delta   : stop k_s ATR, no target, exit when the delta trend turns AGAINST (2-min close)
  half    : stop k_s ATR, half off at k_t ATR, rest exits on the delta flip (stop stays, or moves to breakeven)
  close   : 2-min CLOSE beyond the LEVEL by k_c ATR exits (+ disaster stop 3 ATR); target k_t ATR
  time    : fixed, plus exit after N min if price never got 0.5 ATR in our favour
Same 1-min bar touching stop and target -> stop first."""
import os
import numpy as np, pandas as pd
TAG = os.environ.get('ANAT_TAG', '')
a = pd.read_csv(f'results/orderflow/rejection/anatomy/signals_paths{TAG}.csv')
for _c in ('entry', 'delta_against'): a[_c] = pd.to_datetime(a[_c], utc=True)
import os; os.environ.setdefault('DATA', 'results/orderflow/nq_flow_1m_all.csv.gz')
import orderflow_structure_strategy as S
m1 = S.df.set_index('time')[['o', 'h', 'l', 'c']]
COST = 0.75
P = []; keep = []
for _, x in a.iterrows():
    t0 = int(x.entry.timestamp()); end = int(pd.Timestamp(f'{x.session} {"16:55" if TAG else "15:55"}', tz='America/New_York').timestamp())
    w = m1.loc[t0: min(end, t0 + 7200)]; d = x.side
    keep.append(len(w) >= 2)
    if len(w) < 2: continue
    fav_hi = ((w.h - x.e) if d == 1 else (x.e - w.l)).values / x.atr         # best point of each minute, ATR
    fav_lo = ((w.l - x.e) if d == 1 else (x.e - w.h)).values / x.atr         # worst point of each minute (negative = against)
    cls = ((w.c - x.e) * d).values / x.atr
    lvl = (x.lvl - x.e) * d / x.atr                                          # level position vs entry (negative = behind us)
    fl = int((x.delta_against.timestamp() - t0) // 60) + 1                   # minute index of the 2-min close where delta turns
    nl = x.next_lvl / x.atr if 'next_lvl' in x and np.isfinite(x.next_lvl) else np.nan
    vd = x.vwap_dist / x.atr if 'vwap_dist' in x else np.nan
    P.append((fav_hi, fav_lo, cls, lvl, min(fl, len(cls) - 1), COST / x.atr, nl, vd))


a = a[keep].reset_index(drop=True)


def run(design, ks, kt=None, kc=None, tmin=None, be=False):
    out = np.empty(len(P))
    for j, (hi, lo, cl, lvl, fl, cst, _nl, _vd) in enumerate(P):
        n = len(cl); res = None; part = 0.0; q = 1.0; stop = -ks
        for i in range(n):
            if design == 'close':
                if lo[i] <= -3: res = -3; break
            elif lo[i] <= stop: res = part + q * stop; break
            if design in ('fixed', 'close', 'time') and hi[i] >= kt: res = kt; break
            if design == 'half' and q == 1 and hi[i] >= kt:
                part = 0.5 * kt; q = 0.5; stop = 0.0 if be else stop
            if design == 'close' and i % 2 == 1 and cl[i] <= lvl - kc: res = cl[i]; break
            if design in ('delta', 'half') and i >= fl: res = part + q * cl[i]; break
            if design == 'time' and i == tmin and hi[:i + 1].max() < 0.5: res = cl[i]; break
        if res is None: res = part + q * cl[n - 1]
        R = ks if design != 'close' else max(-lvl + kc, 0.5)                   # risk unit
        out[j] = (res - cst) / R
    return out


rows = []
grid = [('fixed', dict(ks=s, kt=t)) for s in (0.5, 1, 1.5, 2, 2.5, 3) for t in (0.5, 1, 1.5, 2, 3)] + \
       [('delta', dict(ks=s)) for s in (1, 1.5, 2, 2.5, 3)] + \
       [('half', dict(ks=s, kt=t, be=b)) for s in (1.5, 2, 2.5, 3) for t in (1, 1.5) for b in (False, True)] + \
       [('close', dict(ks=3, kt=t, kc=c)) for t in (1, 1.5, 2) for c in (0.25, 0.5, 1)] + \
       [('time', dict(ks=s, kt=t, tmin=m)) for s in (2, 2.5) for t in (1, 1.5, 2) for m in (10, 20)]
for name, kw in grid:
    r = run(name, **kw)
    row = dict(design=name, **{k: v for k, v in kw.items()}, avgR=round(r.mean(), 3), win=round((r > 0).mean(), 2))
    for p, idx in a.groupby('period').groups.items(): row[f'R {p}'] = round(r[idx].mean(), 3)
    rows.append(row)
res = pd.DataFrame(rows)
per = [c for c in res.columns if c.startswith('R ')]
res['worst_period_R'] = res[per].min(axis=1); res['periods_positive'] = (res[per] > 0).sum(axis=1)
res.to_csv('results/orderflow/rejection/anatomy/exit_designs.csv', index=False)
pd.set_option('display.width', 300); pd.set_option('display.max_rows', 200)
print(res.sort_values('worst_period_R', ascending=False).head(30).to_string(index=False))
print('\nold-style for reference (stop 0.5 ATR):'); print(res[(res.design == 'fixed') & (res.ks == 0.5)].to_string(index=False))
