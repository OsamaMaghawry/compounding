"""Frozen model (knife set + failed push + reverse on opposite + runner on flow break), sized by setup and side.
EQUAL : $250 risk on every trade
TIERS : $250 on the strong groups, $125 on the weaker / higher-drawdown groups
INVDD : risk = $250 x (smallest group drawdown / group drawdown), between $100 and $250
MNQ = floor(risk$ / (stop pts x $2)), minimum 1."""
import numpy as np, pandas as pd
OUT = 'results/orderflow/rejection/vwap_cross/'
t = pd.read_csv(OUT + 'KNIFE_set_+_PUSH-FAIL_+_reverse_+_runner_on_flow_break_trades.csv')
t['grp'] = t.book + ' ' + t.setup.replace({'FLIP': 'FOLLOW-ON', 'REVERSE': 'FOLLOW-ON', 'WEAK-REVERSE': 'FOLLOW-ON'}) + ' ' + np.where(t.side == 1, 'BUY', 'SELL')

def dd(u):
    e = u.cumsum(); return (e.cummax().clip(lower=0) - e).max()

def per_unit(x): return x.pts * 2 * np.maximum(1, np.floor(250 / (x.risk * 2)))
g = t.assign(u=per_unit(t)).groupby('grp').u.apply(dd).clip(lower=150)
strong = {'NY KNIFE BUY', 'NY PUSHFAIL SELL', 'overnight PUSHFAIL BUY'}
plans = {'EQUAL': lambda k: 250, 'TIERS': lambda k: 250 if k in strong else 125,
         'INVDD': lambda k: float(np.clip(250 * g.min() / g[k], 100, 250))}
rows = []
for name, f in plans.items():
    rk = t.grp.map(f); q = np.maximum(1, np.floor(rk / (t.risk * 2))); usd = t.pts * 2 * q
    t[name + '_mnq'] = q; t[name + '_usd'] = usd.round(2)
    for bk in ('NY', 'overnight', 'both'):
        m = (t.book == bk) if bk != 'both' else t.book.notna(); u = usd[m]; s = t[m].copy(); s['u'] = u
        s['ent'] = pd.to_datetime(s.entry, utc=True); s = s.sort_values('ent'); u = s.u
        day = s.groupby('session').u.sum()
        rows.append(dict(plan=name, book=bk, trades=len(u), win=f'{(u > 0).mean():.0%}', usd=round(u.sum()), nq_usd=round(u.sum() * 10),
                         max_dd=round(dd(u)), usd_per_dd=round(u.sum() / max(dd(u), 1), 1), worst_day=round(day.min()), best_day=round(day.max()),
                         green_days=f'{(day > 0).mean():.0%}', **{p: round(u[s.session.between(a, b)].sum()) for p, (a, b) in
                         {'Oct 5-15': ('2026-10-05', '2026-10-15'), 'Oct 16-31': ('2026-10-16', '2026-10-31'), 'Nov': ('2026-11-01', '2026-11-30'), 'Dec 1-4': ('2026-12-01', '2026-12-04')}.items()}))
r = pd.DataFrame(rows); r.to_csv(OUT + 'sizing_summary.csv', index=False); t.to_csv(OUT + 'frozen_model_sized_trades.csv', index=False)
pd.set_option('display.width', 250); print(r.to_string(index=False)); print(); print('group drawdown per $250 unit / INVDD risk $'); print(pd.DataFrame({'dd': g.round(), 'invdd_risk': [round(plans['INVDD'](k)) for k in g.index]}).to_string())
