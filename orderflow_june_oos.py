"""Unseen month: the recommended order-flow model (struct_00) on June 2026 (data bought Dec 7, never used to build it).
Same code as orderflow_structure_layer.py, only the data file (July + Aug-Dec) and the session list change.
The model needs ~5 prior sessions of history, so June trading starts Jun 8 (Jun 19 holiday half-day skipped)."""
import os, sys
os.chdir('/home/user/compounding'); sys.path.insert(0, '/home/user/compounding'); sys.argv = ['x']
src = open('orderflow_structure_layer.py').read().split("\nif __name__ == '__main__'")[0]
JUL = ['2026-06-08', '2026-06-09', '2026-06-10', '2026-06-11', '2026-06-12', '2026-06-15', '2026-06-16', '2026-06-17', '2026-06-18',
       '2026-06-22', '2026-06-23', '2026-06-24', '2026-06-25', '2026-06-26', '2026-06-29', '2026-06-30']
src = src.replace("nq_flow_1m_ext2.csv.gz", "nq_flow_1m_ext4.csv.gz").replace("os.environ['OOS_DAYS'] = ','.join(AUG + SEP + REST)", "os.environ['OOS_DAYS'] = ','.join(JUL)")
exec(src)
PP = {ses: prep(ses) for ses in DAYS}
for P in PP.values(): add_bands(P); structure(P)
CFG = dict(loc=False, cap=False, sexit=False, calm_night=True)
t = run_s(); t['vix'] = t.session.map(VIX)
os.makedirs('results/atr_band/june', exist_ok=True); t.to_csv('results/atr_band/june/orderflow_june_trades.csv', index=False)
print(len(t), 'trades', round(t.usd.sum()), 'win', round((t.usd > 0).mean() * 100), DAYS[:2], len(DAYS))
