"""MFFU 100K plans with the official rules the user pasted (Dec 2026), same Monte Carlo (VIX>=18 days, block bootstrap,
3,000 paths, challenge then 40 funded trading days).  Risk $250 / $375 / $500 per trade.
  Pro     : eval $6K / $3K EOD, no DLL, best day <= 50% | funded $3K EOD, 6 MNQ max, no consistency, every 14 days (~10 trading days),
            $1K min, 80%, buffer $3,100 (assumed)
  Rapid   : eval $6K / $3K EOD, no DLL, best day <= 50% | funded $3K REAL-TIME trailing (follows best open equity), 80 MNQ, no
            consistency, daily payouts, $500 min, 90%, buffer $3,100 (assumed)
  Builder : eval $6K / $3K EOD, $1,750 DLL, NO consistency | funded $3K EOD, $1,750 DLL, 60 MNQ, best day <= 50% of the profit
            since the last payout, every 2 days, $1K min, max $3,000 per request, 80%, buffer $3,100
Daily loss limit = stop for the day.  Real-time trailing: a trade's worst point assumed AFTER its best (conservative).
Drawdown floors stop trailing at start + $100."""
import numpy as np, pandas as pd
src = open('orderflow_prop_firms4.py').read().split("g['avg'] =")[0]
G = {}; exec(src, G)
T, ALL, act = G['T'], G['ALL'], G['act']
F = pd.read_csv('results/orderflow/nq_flow_1m_ext2.csv.gz', usecols=['time', 'h', 'l']).set_index('time')
T['mfe'] = [max((F.loc[a:b - 1].h.max() - e) if d == 1 else (e - F.loc[a:b - 1].l.min()), 0) * 2 * q for a, b, d, e, q in
            zip([int(pd.Timestamp(x).timestamp()) for x in T.entry], [int(pd.Timestamp(x).timestamp()) + 120 for x in T.exit], T.side, T.e, T.mnq)]
avg = np.mean([T[T.session == s].usd.sum() for s, a in zip(ALL, act) if a]); rng = np.random.default_rng(11); N = 3000


def build(mult, cap):
    D, SZ = [], []
    for s in ALL:
        x = T[T.session == s]; q = np.maximum(1, np.floor(x.mnq * mult)); q = np.minimum(q, cap); k = q / x.mnq
        D.append(list(zip(x.usd * k, x.mae * k, x.mfe * k))); SZ.append(q.sum() / x.mnq.sum() if len(x) else 1)
    return D, SZ


def idx_path(L):
    ia = np.where(act)[0]; out = []; k = rng.choice(ia)
    while len(out) < L:
        out.append(k); k = rng.choice(ia) if rng.random() < .2 else ia[(np.searchsorted(ia, k) + 1) % len(ia)]
    return out


def day_play(D, SZ, k, dll, cut, rt=None):
    """returns day P&L, worst point; rt = [balance, high-water, floor] for real-time trailing (updated in place)"""
    day, w = 0., 0.
    for usd, mae, mfe in D[k]:
        if dll and day <= -dll: break
        if rt is not None:
            rt[1] = max(rt[1], rt[0] + day + mfe); rt[2] = max(rt[2], min(rt[1] - 3000, 100100))
        w = min(w, day + mae)
        if rt is not None and rt[0] + day + mae <= rt[2]: return day + mae, -1e9
        if dll and day + mae <= -dll: day = -dll; break
        day += usd
    if D[k]: day -= cut * avg * SZ[k]
    return day, min(w, day)


PLANS = dict(Pro=dict(edll=None, econs=.5, cap=6, fdll=None, rt=False, every=10, mn=1000, mx=1e9, split=.8, fcons=None),
             Rapid=dict(edll=None, econs=.5, cap=80, fdll=None, rt=True, every=1, mn=500, mx=1e9, split=.9, fcons=None),
             Builder=dict(edll=1750, econs=None, cap=60, fdll=1750, rt=False, every=2, mn=1000, mx=3000, split=.8, fcons=.5))


def run(name, mult, cut):
    p = PLANS[name]; ED, ESZ = build(mult, 80); FD, FSZ = build(mult, p['cap']); R = []
    for _ in range(N):
        bal, peak, floor, best, res, d = 1e5, 1e5, 97000., 0., 'OPEN', 0
        for k in idx_path(60):
            d += 1; day, w = day_play(ED, ESZ, k, p['edll'], cut)
            if bal + w <= floor: res = 'FAIL'; break
            bal += day; best = max(best, day); peak = max(peak, bal); floor = min(peak - 3000, 100100)
            if bal - 1e5 >= 6000 and (p['econs'] is None or best <= p['econs'] * (bal - 1e5)): res = 'PASS'; break
        if res != 'PASS': R.append((res, d, 0, False)); continue
        bal, peak, floor, paid, blown, since, cyc = 1e5, 1e5, 97000., 0., False, 0, []
        for k in idx_path(40):
            since += 1
            if p['rt']:
                rt = [bal, peak, floor]; day, w = day_play(FD, FSZ, k, p['fdll'], cut, rt); peak, floor = rt[1], rt[2]
                if w <= -1e8 or bal + day <= floor: blown = True; break
            else:
                day, w = day_play(FD, FSZ, k, p['fdll'], cut)
                if bal + w <= floor: blown = True; break
            bal += day; cyc.append(day)
            if not p['rt']: peak = max(peak, bal); floor = min(peak - 3000, 100100)
            else: peak = max(peak, bal)
            amt = min(p['mx'], bal - 103100); prof = sum(cyc)
            okc = p['fcons'] is None or (prof > 0 and max(cyc) <= p['fcons'] * prof)
            if since >= p['every'] and amt >= p['mn'] and okc: paid += p['split'] * amt; bal -= amt; since = 0; cyc = []
        R.append(('PASS', d, paid, blown))
    r = pd.DataFrame(R, columns=['res', 'days', 'paid', 'blown']); q = r[r.res == 'PASS']
    return dict(plan=f'MFFU {name} 100K', risk=f'${int(250 * mult)}', pass_=f"{(r.res == 'PASS').mean():.0%}", fail=f"{(r.res == 'FAIL').mean():.0%}",
                median_days_to_pass=q.days.median(), funded_blown_2m=f'{q.blown.mean():.0%}', median_paid_2m=round(q.paid.median()))


rows = []
for cut, en in ((.5, 'half (realistic)'), (0, 'full')):
    for name in PLANS:
        for m in (1, 1.5, 2): r = run(name, m, cut); r['edge'] = en; rows.append(r); print(r, flush=True)
R = pd.DataFrame(rows); R.to_csv('results/orderflow/prop_challenge/mffu_100k_plans.csv', index=False); print(R.to_string(index=False))
