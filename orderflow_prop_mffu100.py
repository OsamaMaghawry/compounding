"""MFFU Pro 100K (official rules the user pasted) vs Pro 50K, same Monte Carlo.
100K: eval $6K target, $3K EOD, no daily limit, best day <= 50%, 6 contracts (60 MNQ); funded $3K EOD, 6 contracts micros 1:1
= 6 MNQ, no consistency, payout every 14 days, $1,000 min, 80%.  Buffer not shown: assumed $3,100 (keep > $103,100).
Risk per trade $250 / $375 / $500 (trades scaled; funded size capped at 6 MNQ)."""
import numpy as np, pandas as pd
src = open('orderflow_prop_firms4.py').read().split("g['avg'] =")[0]
G = {}; exec(src, G)
T, ALL, act = G['T'], G['ALL'], G['act']
avg = np.mean([T[T.session == s].usd.sum() for s, a in zip(ALL, act) if a]); rng = np.random.default_rng(11); N = 5000


def build(mult, cap):
    D, SZ = [], []
    for s in ALL:
        x = T[T.session == s]; q = np.maximum(1, np.floor(x.mnq * mult)); qc = np.minimum(q, cap) if cap else q
        k = qc / x.mnq; D.append(list(zip(x.usd * k, x.mae * k))); SZ.append(qc.sum() / x.mnq.sum() if len(x) else 1)
    return D, SZ


def idx_path(L):
    ia = np.where(act)[0]; out = []; k = rng.choice(ia)
    while len(out) < L:
        out.append(k); k = rng.choice(ia) if rng.random() < .2 else ia[(np.searchsorted(ia, k) + 1) % len(ia)]
    return out


def play(D, SZ, k, cut):
    day, w = 0., 0.
    for usd, mae in D[k]: w = min(w, day + mae); day += usd
    if D[k]: day -= cut * avg * SZ[k]
    return day, min(w, day)


def run(size, mult, cut):
    st, tgt, mll, cap = (50000, 3000, 2000, 3) if size == 50 else (100000, 6000, 3000, 6)
    ED, ESZ = build(mult, None); FD, FSZ = build(mult, cap); R = []
    for _ in range(N):
        bal, peak, floor, best, res, d = st, st, st - mll, 0., 'OPEN', 0
        for k in idx_path(60):
            d += 1; day, w = play(ED, ESZ, k, cut)
            if bal + w <= floor: res = 'FAIL'; break
            bal += day; best = max(best, day); peak = max(peak, bal); floor = min(peak - mll, st + 100)
            if bal - st >= tgt and best <= .5 * (bal - st): res = 'PASS'; break
        if res != 'PASS': R.append((res, d, 0, False)); continue
        bal, peak, floor, paid, blown, since = st, st, st - mll, 0., False, 0
        for k in idx_path(40):
            since += 1; day, w = play(FD, FSZ, k, cut)
            if bal + w <= floor: blown = True; break
            bal += day; peak = max(peak, bal); floor = min(peak - mll, st + 100); amt = bal - (st + mll + 100)
            if since >= 10 and amt >= 1000: paid += .8 * amt; bal -= amt; since = 0
        R.append(('PASS', d, paid, blown))
    r = pd.DataFrame(R, columns=['res', 'days', 'paid', 'blown']); p = r[r.res == 'PASS']
    return dict(account=f'MFFU Pro {size}K', risk=f'${int(250 * mult)}', pass_=f"{(r.res == 'PASS').mean():.0%}", fail=f"{(r.res == 'FAIL').mean():.0%}",
                median_days_to_pass=p.days.median(), funded_blown_2m=f'{p.blown.mean():.0%}', median_paid_2m=round(p.paid.median()))


rows = []
for cut, en in ((0, 'full'), (.5, 'half (realistic)')):
    for size, m in ((50, 1), (100, 1), (100, 1.5), (100, 2)): r = run(size, m, cut); r['edge'] = en; rows.append(r)
R = pd.DataFrame(rows); R.to_csv('results/orderflow/prop_challenge/mffu_pro_50_vs_100.csv', index=False); print(R.to_string(index=False))
