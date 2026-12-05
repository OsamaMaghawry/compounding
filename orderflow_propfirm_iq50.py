"""IQ Capital 50K (both risk modes): lowest-breach sizing, incl. a cushion ladder
(risk $A per trade until profit >= $X, then $B). Uses orderflow_propfirm2 engine and real MAE/MFE."""
import numpy as np, pandas as pd, orderflow_propfirm2 as P2

d = P2.add_mae_mfe(P2.load_trades(), P2.load_bars())
T = {k: list(zip(g.risk, g.pnl, g.mae, g.mfe)) for k, g in d.groupby('day')}
rng = np.random.default_rng(5)
N = 3000
orders = [list(rng.choice(P2.DAYS21, 21, replace=True)) for _ in range(N)]
orders40 = [list(rng.choice(P2.DAYS21, 40, replace=True)) for _ in range(N)]   # ~2 months

def replay(P, a, b, x, days, trail):
    start, dd, dll, pcap = P['start'], P['dd'], P['dll'], P['pcap']
    bal = peak = start; floor = start - dd; daily = []
    for day in days:
        dp = 0.0
        for r, p, mae, mfe in T.get(day, ()):
            usd = a if bal + dp - start < x else b
            m = min(int(usd // (r * 2)), P['maxm'])
            if m < 1: continue
            k = 2 * m; worst = mae * k; res = p * k
            if pcap and worst >= pcap: worst, res = pcap, -pcap
            if bal + dp - worst <= floor: return True, floor - start, daily
            if dll and dp - worst <= -dll: dp = -dll; break
            if trail == 'intraday':
                peak = max(peak, bal + dp + mfe * k); floor = min(max(floor, peak - dd), start)
            dp += res
        bal += dp; daily.append(dp); peak = max(peak, bal); floor = min(max(floor, peak - dd), start)
    return False, bal - start, daily

rows = []
for mode in ['IQ 50K pos-loss mode', 'IQ 50K DLL mode']:
    P = P2.PLANS[mode]
    for a, b, x in [(100,100,0),(150,150,0),(200,200,0),(250,250,0),(100,250,1000),(150,250,1000),(150,250,2000),(100,200,1000)]:
        real = replay(P, a, b, x, P2.DAYS21, 'eod')
        row = dict(mode=mode.replace('IQ 50K ',''), sizing=f'${a}' if a == b else f'${a} -> ${b} after +${x}',
                   profit_21d=round(real[1]), worst_day=round(min(real[2])) if real[2] else 0)
        for tag, ords in [('21d', orders), ('40d', orders40)]:
            for tr in ['eod', 'intraday']:
                res = [replay(P, a, b, x, o, tr) for o in ords]
                row[f'breach_{tag}_{tr}%'] = round(100*np.mean([r[0] for r in res]), 1)
            row[f'p10_{tag}'] = round(float(np.percentile([r[1] for r in res], 10)))
            row[f'median_{tag}'] = round(float(np.median([r[1] for r in res])))
        rows.append(row)
s = pd.DataFrame(rows); s.to_csv('results/orderflow/propfirm/iq50k_low_risk.csv', index=False)
pd.set_option('display.width', 250); print(s.to_string(index=False))
