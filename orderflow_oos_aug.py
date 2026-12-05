"""Unseen test #2: August 11-31, 2026 (15 sessions, Sep contract, no roll; Aug 4-10 = warm-up).
Models, all frozen exactly as committed:
  frozen model                 : the original rules (no context rules, old exits)
  recommended (old exits)      : + no first 30 min + VIX<18 -> no overnight
  FINAL (new exits)            : + VIX>=18: no fixed target, exit on order-flow weakness; VIX<18: target kept, weakness exits after +2R"""
import os
os.environ['FLOW_DATA'] = 'results/orderflow/nq_flow_1m_ext2.csv.gz'
AUG = ['2026-08-11', '2026-08-12', '2026-08-13', '2026-08-14', '2026-08-17', '2026-08-18', '2026-08-19', '2026-08-20', '2026-08-21',
       '2026-08-24', '2026-08-25', '2026-08-26', '2026-08-27', '2026-08-28', '2026-08-31']
os.environ['OOS_DAYS'] = ','.join(AUG)
exec(open('orderflow_exits2.py').read().split("\nif __name__ == '__main__'")[0])
PP = {ses: prep(ses) for ses in DAYS}
for P in PP.values(): add_bands(P)
FINAL = dict(active=dict(frac=0, rule='WEAK'), calm=dict(frac=1.0, arm=2.0))
res, out = [], []
for name, var, fn in (('frozen model', None, lambda: run3(PP)), ('recommended (old exits)', None, lambda: run_ctx(PP, calm='NO_NIGHT')),
                      ('FINAL (new exits)', FINAL, lambda: run_ctx(PP, calm='NO_NIGHT'))):
    VAR = var; t = fn(); t['model'] = name; out.append(t)
    t.to_csv(f"{OUT}oos_aug_{name.split(' (')[0].replace(' ', '_')}_{'new' if var else 'old'}_trades.csv", index=False)
    for bk in ('NY', 'overnight', 'both'):
        x_ = t if bk == 'both' else t[t.book == bk]
        x_ = x_.assign(ent=pd.to_datetime(x_.entry, utc=True)).sort_values('ent'); e = x_.usd.cumsum(); day = x_.groupby('session').usd.sum()
        res.append(dict(model=name, book=bk, trades=len(x_), win=f'{(x_.usd > 0).mean():.0%}' if len(x_) else '-', usd=round(x_.usd.sum()), nq_usd=round(x_.usd.sum() * 10),
                        avg_R=round(x_.R.mean(), 2) if len(x_) else 0, max_dd=round((e.cummax().clip(lower=0) - e).max()) if len(x_) else 0,
                        worst_day=round(day.min()) if len(day) else 0, best_day=round(day.max()) if len(day) else 0, green_days=f'{(day > 0).sum()}/{len(day)}'))
r = pd.DataFrame(res); r.to_csv(OUT + 'oos_aug_summary.csv', index=False)
pd.set_option('display.width', 250); print(r.to_string(index=False))
T = pd.concat(out); T['vix'] = T.session.map(VIX)
print(T.pivot_table(index='session', columns='model', values='usd', aggfunc='sum').round().assign(vix=lambda d: d.index.map(VIX)).to_string())
f = T[T.model == 'FINAL (new exits)']; f['side_'] = np.where(f.side == 1, 'BUY', 'SELL')
print(f.groupby(['book', 'setup', 'side_']).usd.agg(['count', 'sum']).round().to_string())
