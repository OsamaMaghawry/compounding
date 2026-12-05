"""Big aggressive trades (the 'bubbles'): Databento NQ trades, every aggressive order of >= 10 contracts.
One aggressive order that sweeps several prices shows up as several trade records with the same ts_event and side:
they are summed into one print (size = total contracts, px = volume-weighted price, top/bottom = the sweep's range).
side +1 = aggressive BUYER (lifted the offer), -1 = aggressive SELLER (hit the bid).  Front contract only (the
instrument with the most volume that day)."""
import glob, numpy as np, pandas as pd, databento as db
out = []
for f in sorted(glob.glob('/home/user/market-data/databento/GLBX_NQ_trades/*/NQ_trades_*.dbn.zst')):
    t = db.DBNStore.from_file(f).to_df(price_type='float', pretty_ts=True, map_symbols=False).reset_index()
    if t.empty: continue
    iid = t.groupby('instrument_id')['size'].sum().idxmax(); t = t[(t.instrument_id == iid) & (t.side != 'N')]
    t['pv'] = t.price * t['size']
    g = t.groupby(['ts_event', 'side']).agg(size=('size', 'sum'), pv=('pv', 'sum'), top=('price', 'max'), bot=('price', 'min')).reset_index()
    g = g[g['size'] >= 10]
    g['px'] = g.pv / g['size']; g['dir'] = np.where(g.side == 'B', 1, -1)
    out.append(g[['ts_event', 'dir', 'size', 'px', 'top', 'bot']])
    print(f.split('_')[-1], len(g))
B = pd.concat(out).sort_values('ts_event').drop_duplicates(['ts_event', 'dir'])
B['time'] = (B.ts_event.astype('int64') // 10**9)
B.to_csv('results/orderflow/nq_big_trades_10plus.csv.gz', index=False)
print(len(B), B.ts_event.min(), B.ts_event.max())
