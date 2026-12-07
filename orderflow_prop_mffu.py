"""MyFundedFutures added to the four-firm comparison (same Monte Carlo as orderflow_prop_firms4.py).
Rules (third-party summaries, Dec 2026, conflicting - verify):
  MFFU Rapid : challenge $3,000 target, $2,000 EOD trailing, no daily limit, best day <= 50% of profit (2-day min)
               funded: INTRADAY trailing $2,000 (follows the highest open equity, locks at $50,100), buffer: balance must stay
               above $52,100, daily payouts, $500 minimum, no funded consistency, 90% split, max $1,500 per payout (cap assumed)
  MFFU Pro   : challenge as Rapid | funded: EOD trailing until the first payout then fixed at $50,100, payout every
               14 calendar days (~10 trading days), $1,000 minimum, above $52,100 (up to 60% before it - ignored), 80% split, no consistency, cap $2,000 assumed
Intraday trailing needs each trade's best open profit (MFE): computed from 1-min bars; the trade's worst point is
assumed to come AFTER its best (conservative)."""
import numpy as np, pandas as pd
src = open('orderflow_prop_firms4.py').read().split("g['avg'] =")[0]
G = {}; exec(src, G)
T, F = G['T'], G['g']['F'] if 'F' in G['g'] else None
F = pd.read_csv('results/orderflow/nq_flow_1m_ext2.csv.gz', usecols=['time', 'h', 'l']).set_index('time')
mfe = []
for a, b, d, e, q in zip(T.entry, T.exit, T.side, T.e, T.mnq):
    a = int(pd.Timestamp(a).timestamp()); b = int(pd.Timestamp(b).timestamp()) + 120; w = F.loc[a:b - 1]
    mfe.append(max((w.h.max() - e) if d == 1 else (e - w.l.min()), 0) * 2 * q)
T['mfe'] = mfe
ALL, act = G['ALL'], G['act']
DAY = [[(r.usd, r.mae, r.mfe) for r in T[T.session == s].itertuples()] for s in ALL]
avg = np.mean([sum(x[0] for x in DAY[k]) for k in np.where(act)[0]]); rng = np.random.default_rng(11); N = 5000


def idx_path(L):
    ia = np.where(act)[0]; out = []; k = rng.choice(ia)
    while len(out) < L:
        out.append(k); k = rng.choice(ia) if rng.random() < .2 else ia[(np.searchsorted(ia, k) + 1) % len(ia)]
    return out


def run(plan, cut):
    R = []
    for _ in range(N):
        bal, peak, floor, best, res, days = 50000., 50000., 48000., 0., 'OPEN', 0
        for k in idx_path(60):
            days += 1; day, w = 0., 0.
            for usd, mae, _ in DAY[k]: w = min(w, day + mae); day += usd
            if DAY[k]: day -= cut * avg
            if bal + min(w, day) <= floor: res = 'FAIL'; break
            bal += day; best = max(best, day); peak = max(peak, bal); floor = min(peak - 2000, 50100)
            if bal - 50000 >= 3000 and best <= .5 * (bal - 50000) and days >= 2: res = 'PASS'; break
        if res != 'PASS': R.append((res, days, 0, 0, False)); continue
        bal, hi, floor, paid, n, blown, since, fixed = 50000., 50000., 48000., 0., 0, False, 0, False
        for k in idx_path(40):
            since += 1; day = 0.
            for usd, mae, mf in DAY[k]:
                if plan == 'Rapid':                                   # intraday trailing: floor follows the best open equity
                    hi = max(hi, bal + day + mf); floor = max(floor, min(hi - 2000, 50100))
                if bal + day + mae <= floor: blown = True; break
                day += usd
            if blown: break
            if DAY[k]: day -= cut * avg
            bal += day
            if bal <= floor: blown = True; break
            if plan == 'Pro' and not fixed: hi = max(hi, bal); floor = min(hi - 2000, 50100)
            if plan == 'Rapid':
                amt = min(1500, bal - 52100)
                if amt >= 500: paid += .9 * amt; n += 1; bal -= amt
            elif since >= 10:
                amt = min(2000, bal - 52100)
                if amt >= 1000: paid += .8 * amt; n += 1; bal -= amt; since = 0; fixed = True; floor = 50100
        R.append(('PASS', days, paid, n, blown))
    r = pd.DataFrame(R, columns=['res', 'days', 'paid', 'n', 'blown']); p = r[r.res == 'PASS']
    return dict(firm=f'MyFundedFutures {plan}', pass_=f"{(r.res == 'PASS').mean():.0%}", fail=f"{(r.res == 'FAIL').mean():.0%}",
                median_days_to_pass=p.days.median(), funded_blown_in_2m=f'{p.blown.mean():.0%}', median_paid_2m=round(p.paid.median()),
                avg_paid_2m=round(p.paid.mean()), median_payouts=p.n.median())


rows = []
for cut, en in ((0, 'full edge'), (.5, 'half edge (realistic)')):
    for plan in ('Rapid', 'Pro'): r = run(plan, cut); r['edge'] = en; rows.append(r)
M = pd.DataFrame(rows); old = pd.read_csv('results/orderflow/prop_challenge/four_firms.csv')
A = pd.concat([old, M[old.columns]]).sort_values(['edge', 'firm']); A.to_csv('results/orderflow/prop_challenge/five_firms.csv', index=False)
pd.set_option('display.width', 220); print(A.to_string(index=False))
