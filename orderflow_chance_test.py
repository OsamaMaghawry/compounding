"""Is the edge real or chance?  For one configuration (env: MARKET_HOURS / RTH_TRADES, TF, MAX_RISK_PTS, SETUP, TP),
run all 21 sessions with the real signals, then N times with random entry signals that keep everything else
the same (same number of signals per day, same stop at the last swing, same risk cap, same exits, same hours):
  R1 random time, random side
  R2 random time, side = current PRICE trend
  R3 random time when price and delta trends agree, side = that trend   (everything except the new-HL/LH timing)
Prints the real result and where it ranks among the random runs (pct of random runs it beats)."""
import os, sys, glob
import numpy as np, pandas as pd
import orderflow_structure_strategy as S
N = int(os.environ.get('N', '500')); SETUP = os.environ.get('SETUP', 'PULLBACK'); TP = os.environ.get('TP', '2R')
SES = ['2026-09-28', '2026-09-29', '2026-09-30', '2026-10-01', '2026-11-02', '2026-11-03', '2026-11-04', '2026-11-05',
       '2026-11-06', '2026-11-09', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-16', '2026-11-17',
       '2026-11-18', '2026-11-19', '2026-11-20', '2026-11-23', '2026-11-24']
fl = [pd.read_csv('results/orderflow/nq_flow_1m_4days.csv')] + [pd.read_csv(f) for f in sorted(glob.glob('results/orderflow/nq_flow_1m_nov*.csv.gz'))]
df = pd.concat(fl).drop_duplicates('time').sort_values('time').reset_index(drop=True)
df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York'); S.df = df
rth = S.RTH_TRADES
D = {}
for s in SES:
    b = S.bars(s); st = S.state(b); sig = S.signals(b, st, SETUP)
    ok = np.ones(len(b), bool)
    ok[:-1] &= ~np.isnan(b.atr.values[:-1]) & (b.sm.values[1:] < S.SLAST)
    if rth: ok[:-1] &= (b.hm.values[1:] >= 570) & (b.hm.values[1:] <= 930)
    ok[-1] = False
    D[s] = (b, st, sig, ok)
real = [t for s in SES for t in S.simulate(D[s][0], D[s][1], D[s][2], TP, rth_only=rth)]
rp = sum(t['pnl'] for t in real)
rng = np.random.default_rng(7); res = {'R1': [], 'R2': [], 'R3': []}
for k in range(N):
    for test in res:
        tot = n = 0
        for s in SES:
            b, st, sig, ok = D[s]; m = int((sig[ok] != 0).sum())   # real signals inside the tradable hours
            if test == 'R3': elig = ok & (st['ptr'] == st['dtr']) & (st['ptr'] != 0)
            elif test == 'R2': elig = ok & (st['ptr'] != 0)
            else: elig = ok
            cand = np.nonzero(elig)[0]
            if m == 0 or len(cand) == 0: continue
            pick = rng.choice(cand, size=min(m, len(cand)), replace=False)
            rs = np.zeros(len(b), int)
            rs[pick] = rng.choice([-1, 1], size=len(pick)) if test == 'R1' else st['ptr'][pick]
            tr = S.simulate(b, st, rs, TP, rth_only=rth); tot += sum(t['pnl'] for t in tr); n += len(tr)
        res[test].append((tot, n))
name = os.environ.get('NAME', '')
out = dict(config=name, swing_min=int(os.environ.get('SWING_MIN', '3')), real_trades=len(real), real_pts=round(rp),
           real_usd_mnq=round(2 * rp))
for test, v in res.items():
    p = np.array([x[0] for x in v]); out[f'{test}_avg_usd'] = round(2 * p.mean()); out[f'{test}_trades'] = round(np.mean([x[1] for x in v]))
    out[f'{test}_real_beats_%'] = round(100 * (rp > p).mean(), 1)
print(pd.Series(out).to_string())
pd.DataFrame([out]).to_csv(f"results/orderflow/robust/chance_{name}_m{out['swing_min']}.csv", index=False)
