"""Out-of-sample test: the frozen model and v2 (rules frozen on Oct 5 - Dec 4) on September 2026, never seen before.
Data: Databento NQ trades Sep 1 - Oct 1 (Sep 1-4 = warm-up for the moving averages and prior-day levels).
Sessions: Sep 8-11 (Sep contract) and Sep 18 - Oct 1 (Dec contract).  Skipped: Sep 14-17 = roll week - Databento's
volume-based front month stayed on the expiring contract (thin trading) until Sep 15 20:00, so those days' flow and the
next day's prior-day levels are not clean."""
import os
os.environ['FLOW_DATA'] = 'results/orderflow/nq_flow_1m_ext.csv.gz'
os.environ['OOS_DAYS'] = ','.join(['2026-09-08', '2026-09-09', '2026-09-10', '2026-09-11', '2026-09-18', '2026-09-21', '2026-09-22',
                                   '2026-09-23', '2026-09-24', '2026-09-25', '2026-09-28', '2026-09-29', '2026-09-30', '2026-10-01'])
exec(open('orderflow_v2.py').read().rsplit("if __name__", 1)[0])
_lb = lbase_ok
lbase_ok = lambda P, s: (not P['ny'][s['i']]) or _lb(P, s)                 # v2: the base rule is for NY longs only
PP = {ses: prep(ses) for ses in DAYS}
for P in PP.values(): add_bands(P)
res = []
for name, kw in (('frozen model', {}), ('v2', dict(OPEN=True, KLONG=True, LBASE=True))):
    t = run3(PP, **kw); t.to_csv(f'{OUT}oos_sep_{name.replace(" ", "_")}_trades.csv', index=False)
    for bk in ('NY', 'overnight', 'both'):
        x = t if bk == 'both' else t[t.book == bk]
        x = x.assign(ent=pd.to_datetime(x.entry, utc=True)).sort_values('ent'); e = x.usd.cumsum(); day = x.groupby('session').usd.sum()
        res.append(dict(model=name, book=bk, sessions=len(DAYS), trades=len(x), win=f'{(x.usd > 0).mean():.0%}', usd=round(x.usd.sum()), nq_usd=round(x.usd.sum() * 10),
                        avg_R=round(x.R.mean(), 2), max_dd=round((e.cummax().clip(lower=0) - e).max()), worst_day=round(day.min()) if len(day) else 0,
                        best_day=round(day.max()) if len(day) else 0, green_days=f'{(day > 0).sum()}/{len(day)}'))
    print(name); print(t.groupby(['book', 'setup', 'side']).usd.agg(['count', 'sum']).round().to_string()); print(t.groupby('session').usd.sum().round().to_string())
r = pd.DataFrame(res); r.to_csv(OUT + 'oos_sep_summary.csv', index=False)
pd.set_option('display.width', 250); print(r.to_string(index=False))
