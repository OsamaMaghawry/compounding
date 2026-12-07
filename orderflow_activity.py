"""The ORIGINAL order-flow model (struct_00: PUSHFAIL / KNIFE / REVERSE / FLIP, unchanged) + the user's ACTIVITY filter:
a trade is taken only if, at the signal bar, the last 60 minutes' range is >= F x the normal 60-min range at that time of day
(median of the previous 10 sessions), optionally with the last 60 minutes' volume >= 1.5x normal.  Jun 8 - Dec 4 2026."""
import os, sys
os.chdir('/home/user/compounding'); sys.path.insert(0, '/home/user/compounding'); sys.argv = ['x']
JUN = ['2026-06-08', '2026-06-09', '2026-06-10', '2026-06-11', '2026-06-12', '2026-06-15', '2026-06-16', '2026-06-17', '2026-06-18',
       '2026-06-22', '2026-06-23', '2026-06-24', '2026-06-25', '2026-06-26', '2026-06-29', '2026-06-30']
exec(open('orderflow_july_oos.py').read().split('\n')[6] + '\n' + open('orderflow_july_oos.py').read().split('\n')[7])
SRC = open('orderflow_structure_layer.py').read().split("\nif __name__ == '__main__'")[0]
SRC = SRC.replace("nq_flow_1m_ext2.csv.gz", "nq_flow_1m_ext4.csv.gz").replace("os.environ['OOS_DAYS'] = ','.join(AUG + SEP + REST)", "os.environ['OOS_DAYS'] = ','.join(JUN + JUL + AUG + SEP + REST)")
exec(SRC)
from ema_trend_model import bars as _bars
B2 = _bars(2); ACT = B2.set_index('t')[['rng60', 'rng60_n', 'vol60', 'vol60_n']]
OUTA = 'results/atr_band/orderflow_activity/'; os.makedirs(OUTA, exist_ok=True)
MODE = dict(f=None, vol=False)


def active(ses, s):
    if MODE['f'] is None: return True
    t = int(PP[ses]['b'].ts[s['i'] - 1].timestamp())
    if t not in ACT.index: return False
    a = ACT.loc[t]
    ok = a.rng60 >= MODE['f'] * a.rng60_n
    if MODE['vol']: ok = ok and a.vol60 >= 1.5 * a.vol60_n
    return bool(ok)


_ok0 = ok
def ok(ses, s): return _ok0(ses, s) and active(ses, s)


PP = {ses: prep(ses) for ses in DAYS}
for P in PP.values(): add_bands(P); structure(P)
CFG = dict(loc=False, cap=False, sexit=False, calm_night=True)
res = []
for name, f, vol in (('original model (no activity filter)', None, False), ('activity: range >= 1.5x normal', 1.5, False),
                     ('activity: range >= 2x normal', 2.0, False), ('activity: range >= 1.5x + volume >= 1.5x', 1.5, True),
                     ('activity: range >= 2x + volume >= 1.5x', 2.0, True)):
    MODE.update(f=f, vol=vol)
    t = run_s(); t['vix'] = t.session.map(VIX); t.to_csv(OUTA + f'trades_{len(res)}.csv', index=False)
    x = t.assign(ent=pd.to_datetime(t.entry, utc=True)).sort_values('ent'); e = x.usd.cumsum(); mo = x.session.str[:7]
    r = dict(model=name, trades=len(x), win=f'{(x.usd > 0).mean():.0%}', usd=round(x.usd.sum()), max_dd=round((e.cummax().clip(lower=0) - e).max()),
             without_top3=round(x.usd.sum() - x.nlargest(3, 'usd').usd.sum()), months_up=f'{int((x.groupby(mo).usd.sum() > 0).sum())}/7')
    for m in ('06', '07', '08', '09', '10', '11', '12'): r[m] = round(x.usd[mo == f'2026-{m}'].sum())
    res.append(r); print(r, flush=True)
R_ = pd.DataFrame(res); R_.to_csv(OUTA + 'summary.csv', index=False); pd.set_option('display.width', 300); print(R_.to_string(index=False))
