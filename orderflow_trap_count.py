"""How many trades of the current model have the 'trap' shape the user described: price spent the 20 min before the entry
on the OTHER side of VWAP, crossed it, and the model traded in the crossing direction (bought after crossing up through VWAP,
sold after crossing down) -> i.e. bought into the VWAP test instead of fading it."""
import os, numpy as np, pandas as pd
os.environ['FAIL_VWAP'] = ''
exec(open('orderflow_vwap_fail.py').read().split("def fail_signals")[0])
D = 'results/orderflow/rejection/anatomy/'
rows = []
for f, bk in (('runner_NEXT_trades.csv', 'NY'), ('overnight_NEXT_trades.csv', 'overnight')):
    t = pd.read_csv(D + f); t['entry'] = pd.to_datetime(t.entry, utc=True)
    for ses, g in t.groupby('session'):
        b, st, ny, vw, ema = prep(ses); gv = np.r_[np.nan, b.vwap.values[:-1]]
        ts = b.ts.dt.tz_convert('UTC').values
        for r in g.itertuples():
            i = int(np.searchsorted(ts, r.entry.to_datetime64()))
            for name, A in (('session/Globex VWAP used by the model', vw), ('Globex VWAP', gv)):
                before = (b.c.values[i - 11:i - 1] - A[i - 11:i - 1]) * r.side      # >0 = on the trade's side
                other = np.mean(before < 0)                                        # share of the 20 min on the OTHER side
                now = (r.e - A[i]) * r.side > 0                                    # entry already on the trade's side
                rows.append(dict(book=bk, vwap=name, session=ses, entry=r.entry, side=r.side, usd=r.usd, R=r.R,
                                 trap=bool(other >= .7 and now), stretched=bool((r.e - A[i]) * -r.side > 0)))
x = pd.DataFrame(rows)
x.to_csv('results/orderflow/rejection/vwap_fail/current_model_trap_trades.csv', index=False)
s = x.groupby(['book', 'vwap', 'trap']).agg(trades=('usd', 'size'), win=('usd', lambda v: f'{(v > 0).mean():.0%}'), usd=('usd', 'sum'), avg_R=('R', 'mean')).round(3)
print(s.to_string())
