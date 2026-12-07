"""Unseen month: the recommended order-flow model (struct_00) on July 2026 (data bought Dec 7, never used to build it).
Same code as orderflow_structure_layer.py, only the data file (July + Aug-Dec) and the session list change.
The model needs ~6 prior sessions of history, so July trading starts Jul 9."""
import os, sys
os.chdir('/home/user/compounding'); sys.path.insert(0, '/home/user/compounding'); sys.argv = ['x']
src = open('orderflow_structure_layer.py').read().split("\nif __name__ == '__main__'")[0]
JUL = ['2026-07-09', '2026-07-10', '2026-07-13', '2026-07-14', '2026-07-15', '2026-07-16', '2026-07-17', '2026-07-20', '2026-07-21',
       '2026-07-22', '2026-07-23', '2026-07-24', '2026-07-27', '2026-07-28', '2026-07-29', '2026-07-30', '2026-07-31', '2026-08-03']
src = src.replace("nq_flow_1m_ext2.csv.gz", "nq_flow_1m_ext3.csv.gz").replace("os.environ['OOS_DAYS'] = ','.join(AUG + SEP + REST)", "os.environ['OOS_DAYS'] = ','.join(JUL)")
exec(src)
PP = {ses: prep(ses) for ses in DAYS}
for P in PP.values(): add_bands(P); structure(P)
CFG = dict(loc=False, cap=False, sexit=False, calm_night=True)
t = run_s(); t['vix'] = t.session.map(VIX)
os.makedirs('results/atr_band/july', exist_ok=True); t.to_csv('results/atr_band/july/orderflow_july_trades.csv', index=False)
print(len(t), 'trades', round(t.usd.sum()), 'win', round((t.usd > 0).mean() * 100), DAYS[:2], len(DAYS))
