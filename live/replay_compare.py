"""Compare the bar-by-bar replay (live/replay_out/*.pkl) with the backtest trade list (struct_00 = recommended model)."""
import glob, pickle, pandas as pd, numpy as np
B = pd.read_csv('results/orderflow/rejection/vwap_cross/struct_00_trades.csv')
B['ient'] = [int(pd.Timestamp(x).timestamp()) for x in B.entry]
rows, ents = [], []
for f in sorted(glob.glob('live/replay_out/2026-*.pkl')):
    seen, final, ev = pickle.load(open(f, 'rb')); rows += list(final.values()); ents += ev
L = pd.DataFrame(rows); E = pd.DataFrame(ents)
key = ['session', 'ient', 'side', 'setup']
m = B.merge(L, on=key, how='outer', suffixes=('_bt', '_live'), indicator=True)
cols = ['e', 'stop', 'tgt', 'risk', 'mnq', 'pts', 'usd', 'why', 'exit']
same = m._merge == 'both'
diff = {c: int((m.loc[same, c + '_bt'].astype(str) != m.loc[same, c + '_live'].astype(str)).sum()) for c in cols}
late = int((~E.on_time).sum()) if len(E) else 0
phantom = len(set(map(tuple, E[['session', 'side', 'setup', 'e']].values)) - set(map(tuple, B[['session', 'side', 'setup', 'e']].values)))
out = dict(sessions=len(glob.glob('live/replay_out/2026-*.pkl')), backtest_trades=len(B), live_trades=len(L),
           matched=int(same.sum()), only_backtest=int((m._merge == 'left_only').sum()), only_live=int((m._merge == 'right_only').sum()),
           entries_not_on_time=late, phantom_entries=phantom, backtest_usd=round(B.usd.sum(), 2), live_usd=round(L.usd.sum(), 2) if len(L) else 0, **{'diff_' + k: v for k, v in diff.items()})
print(pd.Series(out).to_string())
pd.DataFrame([out]).to_csv('results/orderflow/live_replay/replay_vs_backtest.csv', index=False)
L.sort_values(['session', 'ient']).drop(columns=['ient', 'iex']).to_csv('results/orderflow/live_replay/replay_trades.csv', index=False)
E.to_csv('results/orderflow/live_replay/replay_entry_events.csv', index=False)
if (m._merge != 'both').any(): print(m[m._merge != 'both'][key + ['_merge']].to_string())
