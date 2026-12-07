"""MyFundedFutures with the OFFICIAL 50K rules the user pasted (Dec 2026):
  Pro       : eval $3K target, $2K EOD, no daily limit, best day <= 50%, max 3 contracts (micros 10:1 = 30 MNQ)
              funded: $2K EOD, no daily limit, max 3 contracts with micros 1:1 = 3 MNQ (!), no consistency,
              payout every 14 calendar days (~10 trading days) once the buffer is cleared, $1,000 min, 80%, no per-payout cap
  Rapid EOD : eval $3K target, $2K EOD, $1K daily limit, best day <= 30%, 30 MNQ
              funded: $2K EOD, $1K daily limit, 30 MNQ, no consistency, daily payouts, $500 min, $500 net profit between
              payouts, 90%, no per-payout cap
Buffer not given on the page: assumed $2,100 (keep the balance above $52,100) as reported for 50K.
Daily limit = stop for the day at -$1,000.  Same Monte Carlo as the other firms (VIX>=18 days, block bootstrap, 5,000 paths,
40 funded trading days).  Funded Pro: trades above 3 MNQ are cut to 3 MNQ."""
import numpy as np, pandas as pd
src = open('orderflow_prop_firms4.py').read().split("g['avg'] =")[0]
G = {}; exec(src, G)
T, ALL, act = G['T'], G['ALL'], G['act']
avg = np.mean([T[T.session == s].usd.sum() for s, a in zip(ALL, act) if a]); rng = np.random.default_rng(11); N = 5000
def days(cap):
    out = []
    for s in ALL:
        x = T[T.session == s]; k = np.minimum(x.mnq, cap) / x.mnq if cap else np.ones(len(x))
        out.append(list(zip(x.usd * k, x.mae * k)))
    return out
FULL, CAP3 = days(None), days(3)
SZ = [((np.minimum(T[T.session == s].mnq, 3).sum() / T[T.session == s].mnq.sum()) if (T.session == s).any() else 1) for s in ALL]   # size kept under the 3-MNQ cap


def idx_path(L):
    ia = np.where(act)[0]; out = []; k = rng.choice(ia)
    while len(out) < L:
        out.append(k); k = rng.choice(ia) if rng.random() < .2 else ia[(np.searchsorted(ia, k) + 1) % len(ia)]
    return out


def play(D, k, dll, cut):
    day, w = 0., 0.
    for usd, mae in D[k]:
        if dll and day <= -dll: break
        w = min(w, day + mae)
        if dll and day + mae <= -dll: day = -dll; break
        day += usd
    if D[k]: day -= cut * avg * (SZ[k] if D is CAP3 else 1)
    return day, min(w, day)


def run(plan, cut):
    ev_dll, ev_cons = (None, .5) if plan == 'Pro' else (1000, .3)
    fD, f_dll = (CAP3, None) if plan == 'Pro' else (FULL, 1000)
    R = []
    for _ in range(N):
        bal, peak, floor, best, res, d = 50000., 50000., 48000., 0., 'OPEN', 0
        for k in idx_path(60):
            d += 1; day, w = play(FULL, k, ev_dll, cut)
            if bal + w <= floor: res = 'FAIL'; break
            bal += day; best = max(best, day); peak = max(peak, bal); floor = min(peak - 2000, 50100)
            if bal - 50000 >= 3000 and best <= ev_cons * (bal - 50000): res = 'PASS'; break
        if res != 'PASS': R.append((res, d, 0, 0, False)); continue
        bal, peak, floor, paid, n, blown, since, last = 50000., 50000., 48000., 0., 0, False, 0, 50000.
        for k in idx_path(40):
            since += 1; day, w = play(fD, k, f_dll, cut)
            if bal + w <= floor: blown = True; break
            bal += day; peak = max(peak, bal); floor = min(peak - 2000, 50100)
            amt = bal - 52100
            if plan == 'Pro' and since >= 10 and amt >= 1000: paid += .8 * amt; n += 1; bal -= amt; since = 0
            if plan == 'Rapid EOD' and amt >= 500 and bal - last >= 500: paid += .9 * amt; n += 1; bal -= amt; last = bal
        R.append(('PASS', d, paid, n, blown))
    r = pd.DataFrame(R, columns=['res', 'days', 'paid', 'n', 'blown']); p = r[r.res == 'PASS']
    return dict(firm=f'MFFU {plan} (official rules)', pass_=f"{(r.res == 'PASS').mean():.0%}", fail=f"{(r.res == 'FAIL').mean():.0%}",
                median_days_to_pass=p.days.median(), funded_blown_in_2m=f'{p.blown.mean():.0%}', median_paid_2m=round(p.paid.median()),
                avg_paid_2m=round(p.paid.mean()), median_payouts=p.n.median())


rows = []
for cut, en in ((0, 'full edge'), (.5, 'half edge (realistic)')):
    for plan in ('Pro', 'Rapid EOD'): r = run(plan, cut); r['edge'] = en; rows.append(r)
M = pd.DataFrame(rows); old = pd.read_csv('results/orderflow/prop_challenge/five_firms.csv'); old = old[~old.firm.str.startswith(('MyFundedFutures', 'MFFU'))]
A = pd.concat([old, M[old.columns]]).sort_values(['edge', 'firm']); A.to_csv('results/orderflow/prop_challenge/five_firms.csv', index=False)
pd.set_option('display.width', 220); print(A.to_string(index=False))
