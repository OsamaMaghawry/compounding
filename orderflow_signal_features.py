"""Context tags for every rejection signal (all known at the signal) -> signals_labelled{TAG}.csv"""
import os, numpy as np, pandas as pd
TAG = os.environ.get('ANAT_TAG', '')
a = pd.read_csv(f'results/orderflow/rejection/anatomy/signals_paths{TAG}.csv')
a['f_trend_agree'] = np.where(a.ptr == a.side, 'price trend WITH trade', np.where(a.ptr == -a.side, 'price trend AGAINST trade', 'no price trend'))
a['f_vwap_side'] = np.where((a.e - a.vwap) * a.side > 0, 'trade on VWAP side (buy above / sell below)', 'trade against VWAP side')
a['f_test'] = np.where(a.ntest == 0, 'first test of the level today', 're-test')
a['f_daymove'] = pd.qcut(a.day_move / a.atr, 3, labels=['day moved AGAINST trade', 'day flat', 'day moved WITH trade'])
a['f_level'] = a.level.map(lambda n: 'vwap/bands' if n.startswith('vw') else 'round' if n.startswith('r100') else 'ma' if n == 'ma'
                           else 'profile' if n in ('ppoc', 'pvah', 'pval', 'onpoc', 'dpoc', 'dvah', 'dval') else 'gex' if n.startswith('gex') else 'highs/lows')
a.to_csv(f'results/orderflow/rejection/anatomy/signals_labelled{TAG}.csv', index=False)
print('labelled', len(a))
