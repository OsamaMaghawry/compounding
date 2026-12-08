"""Big-trade 'bubbles' per 5-second bar: aggressive sweeps (same timestamp + side, summed) of >= 30 NQ contracts."""
import databento as db, pandas as pd, numpy as np
SRC = '/home/user/market-data/databento/GLBX_NQ_trades/2026-06/'; OUT = 'results/structure_5s/big_trades_30.csv.gz'
def build(days=('2026-05-31', '2026-06-01', '2026-06-02', '2026-06-03'), size=30):
    fs = [f'{SRC}NQ_trades_{d}.dbn.zst' for d in days]; import os
    t = pd.concat([db.DBNStore.from_file(f).to_df(price_type='float', pretty_ts=True, map_symbols=False).reset_index() for f in fs if os.path.exists(f)])
    a = t.groupby(['ts_event', 'side'])['size'].sum().reset_index(); a = a[a['size'] >= size]
    a['b'] = a.ts_event.dt.floor('5s')
    g = a.pivot_table(index='b', columns='side', values='size', aggfunc='sum', fill_value=0)
    g = g.rename(columns={'B': 'bigb', 'A': 'bigs'}).reset_index(); g['ts'] = g.b.dt.tz_convert('America/New_York')
    g[['ts', 'bigb', 'bigs']].to_csv(OUT, index=False); return g
if __name__ == '__main__': print(build().tail())
