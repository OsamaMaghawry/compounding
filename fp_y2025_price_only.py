import sys, pandas as pd
sys.path.insert(0, '.')
import fp_structure as S
W = [w for w in S.windows() if w[0] in ('TOKYO', 'LONDON', 'NY')]
print('windows', pd.Series([w[0] for w in W]).value_counts().to_dict(), file=sys.stderr)
t = S.run(W, 'pre60', 2.0, 2, 'none', 'lh')
for k, kw in {'base': {}, 'half_after_1R': dict(move_at=1.0), 'be_after_1R': dict(move_at=1.0, move_frac=0.0)}.items(): t['R_' + k] = S.manage(t, **kw)
t.to_csv(sys.argv[1], index=False)
