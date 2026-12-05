"""How well does each level type stop price, and does the delta trend make it better?
Every touch of every level (2-min bars, NY session 9:30-16:00, 34 sessions + Oct 12-15):
  touch : a bar comes within TOL of the level from one side (previous close on that side)
  HELD  : within the next 30 min price moves >= AWAY pts back from the level before any 2-min close >= THRU pts through it
  PASSED: a close >= THRU pts through comes first;  else: undecided
Split by whether the delta trend (labels) at the touch bar already points AWAY from the level (confirmation)."""
import os, sys
import numpy as np, pandas as pd
os.environ.setdefault('REJ_LEVELS', 'vwap,ma,ma200,vp,hl,dev,or,band,round,pc,gex')
import orderflow_rejection as R
S = R.S
TOL, AWAY, THRU, WIN = 3.0, 20.0, 5.0, 15
D34 = open('orderflow_run_rej.sh').read().split('D34=')[1].split('\n')[0].split(',') + ['2026-10-12', '2026-10-13', '2026-10-14', '2026-10-15']
rows = []
for ses in D34:
    for mode in ('globex', 'session'):
        R.VWAP_FROM = mode
        b = S.bars(ses); st = S.state(b); n = len(b)
        if n < 30: continue
        if mode == 'globex': b = R.add_globex_vwap(ses, b)
        lv = {'vwap': np.r_[np.nan, b.vwap.values[:-1]]}
        if mode == 'globex':
            m = R._mas.reindex(np.array([int(x.timestamp()) for x in b.ts]) - 120)
            lv['ma'] = np.array([R.ma_cluster(r) for r in m.values])
            for k, v in R.day_levels(ses).items(): lv[k] = np.full(n, float(v))
            lv.update(R.intraday_levels(ses, b))
        else:
            sd = R.intraday_levels(ses, b)                                  # bands on the 9:30 VWAP
            lv.update({k: v for k, v in sd.items() if k.startswith('vw')})
        h, l, c, dtr = b.h.values, b.l.values, b.c.values, st['dtr']
        if mode == 'globex':                               # control: 8 random price lines inside the day's range
            rng = np.random.default_rng(abs(hash(ses)) % 2**32)
            for k_, v_ in enumerate(rng.uniform(l.min(), h.max(), 8)): lv[f'rand{k_}'] = np.full(n, v_)
        for name, L in lv.items():
            fam = 'RANDOM lines (control)' if name.startswith('rand') else R.family(name) + ('' if not R.family(name) == 'vwap' else f' ({mode})')
            if mode == 'session' and R.family(name) != 'vwap': continue
            last = -99
            for t in range(1, n - 1):
                v = L[t]
                if np.isnan(v) or t - last < 8: continue
                side = 1 if c[t - 1] > v else -1                            # 1: level is support (price above)
                if not ((side == 1 and l[t] <= v + TOL) or (side == -1 and h[t] >= v - TOL)): continue
                last = t; res = 'undecided'
                for u in range(t, min(n, t + WIN + 1)):
                    if (c[u] - v) * side <= -THRU: res = 'PASSED'; break
                    if ((h[u] - v) if side == 1 else (v - l[u])) >= AWAY and u > t: res = 'HELD'; break
                rows.append(dict(session=ses, family=fam, level=name, res=res, delta_confirms=dtr[t] == side, delta_against=dtr[t] == -side))
d = pd.DataFrame(rows); d.to_csv('results/orderflow/rejection/level_touches.csv', index=False)
def tab(g):
    dec = g[g.res != 'undecided']
    return pd.Series(dict(touches=len(g), held=(g.res == 'HELD').sum(), passed=(g.res == 'PASSED').sum(),
                          hold_rate=round((dec.res == 'HELD').mean(), 2) if len(dec) else np.nan))
out = []
for f, g in d.groupby('family'):
    a = tab(g); b_ = tab(g[g.delta_confirms]); c_ = tab(g[g.delta_against])
    out.append(dict(level=f, touches=a.touches, hold_rate_all=a.hold_rate, touches_delta_confirms=b_.touches, hold_rate_delta_confirms=b_.hold_rate,
                    touches_delta_against=c_.touches, hold_rate_delta_against=c_.hold_rate))
r = pd.DataFrame(out).sort_values('hold_rate_delta_confirms', ascending=False)
a = tab(d); b_ = tab(d[d.delta_confirms]); c_ = tab(d[d.delta_against])
r.loc[len(r)] = dict(level='ALL', touches=a.touches, hold_rate_all=a.hold_rate, touches_delta_confirms=b_.touches, hold_rate_delta_confirms=b_.hold_rate,
                     touches_delta_against=c_.touches, hold_rate_delta_against=c_.hold_rate)
r.to_csv('results/orderflow/rejection/level_quality.csv', index=False); pd.set_option('display.width', 250); print(r.to_string(index=False))
