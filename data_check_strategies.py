"""Same strategies, same period (Jul 1 - Dec 4, 2026), two data sources: 1-min bars I built from Databento trades vs
Databento's own 1-min OHLCV bars.  If the bars are equivalent the trades and P&L must (almost) match."""
import os, sys, subprocess, json, pandas as pd
SRC = {'built from trades': 'results/orderflow/nq_flow_1m_ext3.csv.gz', 'Databento 1-min': 'results/atr_band/data_check/db_ohlcv_1m_2026-07_2026-12.csv.gz'}
CODE = r'''
import os, json, numpy as np, pandas as pd
exec(open('atr_band_trend.py').read().rsplit("if __name__ == '__main__':", 1)[0])
out = {}
for K, mode, hrs, f, name in ((2.0, 'touch', (570, 600), 'none', 'ATR 2.0x touch 9:30-10'), (2.5, 'touch', (570, 960), 'none', 'ATR 2.5x touch'),
                              (2.5, 'reclaim', (570, 960), 'VIX < 18', 'ATR 2.5x reclaim VIX<18'), (2.0, 'touch', (570, 960), 'daily > MA50', 'ATR 2.0x touch daily-up')):
    T = run(K, mode, 1.5, 2.0, hrs, FILT[f]); out[name] = [len(T), round(T.usd.sum()), sorted(T.t_in.astype(int).tolist())]
G = {}; exec(open('candle_scalp_test2.py').read().split('rows = []')[0], G)
for hrs, nb, name in (((600, 960), 3, 'Star short 10-16 3-bar'), ((0, 1440), 1, 'Star short all hrs 1-bar')):
    x = G['hold'](-1, 'hi1h', 'star', hrs, nb); x = x[x.ses >= '2026-07-01']; out[name] = [len(x), round(x.usd.sum()), sorted(x.b5.astype(int).tolist())]
print('JSON' + json.dumps(out))
'''
res = {}
for k, p in SRC.items():
    r = subprocess.run([sys.executable, '-W', 'ignore', '-c', CODE], env={**os.environ, 'NQ_1M': p}, capture_output=True, text=True)
    res[k] = json.loads([l for l in r.stdout.splitlines() if l.startswith('JSON')][0][4:])
a, b = res.values(); rows = []
for s in a:
    ta, tb = set(a[s][2]), set(b[s][2])
    rows.append(dict(strategy=s, trades_built=a[s][0], trades_databento=b[s][0], same_entries=len(ta & tb), usd_built=a[s][1], usd_databento=b[s][1]))
R = pd.DataFrame(rows); R.to_csv('results/atr_band/data_check/strategies_both_sources.csv', index=False); print(R.to_string(index=False))
