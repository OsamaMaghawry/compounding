"""All three strategies (order-flow model + ATR-band long + shooting-star short, ONE position at a time) on the
MFFU 100K Pro, same rules and Monte Carlo as combo_prop_mffu.py:
  eval  : $6K target, $3K EOD trailing (breached intraday if open equity touches the floor), best day <= 50% of profit
  funded: $3K EOD trailing, max 6 MNQ, payout every 14 days (~10 trading days), min $1K, 80%, $3,100 buffer kept
3,000 paths, block bootstrap of all 88 trading days, eval up to 60 days, then 60 funded days (~3 months).
Sizing: order-flow model at $R risk per trade (its MNQ count scaled from the $250 version), scalps at Q MNQ.
'realistic' = 1 tick slippage each side on the scalps and half of the whole system's edge removed."""
import sys, numpy as np, pandas as pd
sys.argv = ['x']; exec(open('combo3.py').read().split("if __name__ == '__main__':")[0])
F = pd.read_csv('results/orderflow/nq_flow_1m_ext2.csv.gz', usecols=['time', 'o', 'h', 'l']).drop_duplicates('time').set_index('time').sort_index()
BB = B.set_index('b5'); ALLS = sorted(B.ses.unique())[1:]
GA = {}; sys.argv = ['x', '2.0']; exec(open('atr_band_test.py').read().split('if __name__')[0], GA)
Lx = GA['run'](ALLS, 'long', True, start=570, end=600)          # long entries/ATR (same rows as L)
L = L.assign(e=Lx.entry.values, atr=Lx.atr.values)
M2 = pd.read_csv('results/orderflow/rejection/vwap_cross/struct_00_trades.csv')
M = M.assign(e=M2.e.values, side=M2.side.values, risk=M2.risk.values)


def mae_row(r):
    a = int(r.t_in.timestamp()); b = int(r.t_out.timestamp()); w = F.loc[a:b - 60]
    if r.strategy == 'ATR-band long':
        return min(max(w.l.min() - r.e, -1.5 * r.atr), r.points, 0)
    if r.strategy == 'Shooting-star short':
        e = BB.o[a]; stopd = max(BB.h[a - 300] + 2 - e, 0); return min(max(e - w.h.max(), -stopd), r.points, 0)
    adverse = (r.e - w.l.min()) if r.side == 1 else (w.h.max() - r.e)
    return -min(max(adverse, 0), r.risk + .75)              # points, per contract


rng = np.random.default_rng(7); N = 3000


def make_days(R, Q, cap, realistic, alone=False):
    X, _ = combine(Q, True, not alone, not alone)
    out = {s: [] for s in ALLS}
    for _, r in X.iterrows():
        if 'mae_p' not in r or pd.isna(r.get('mae_p')): pass
        if r.strategy == 'Order-flow model':
            q = min(max(1, np.floor(r.mnq * R / 250)), cap); k = q / r.mnq
            usd = r.usd * k; mae = MAE[(r.strategy, r.t_in)] * 2 * q
        else:
            q = min(Q, cap); p = r.points - (0.5 if realistic else 0); m = MAE[(r.strategy, r.t_in)] - (0.5 if realistic else 0)
            usd = (p * 2 - 1.5) * q; mae = (m * 2 - 1.5) * q
        out[r.session].append((usd, min(mae, usd)))
    if realistic:
        tot = sum(u for v in out.values() for u, _ in v); nd = sum(1 for v in out.values() if v); cut = 0.5 * tot / nd
        out = {s: ([(u - cut / len(v), m - cut / len(v)) for u, m in v] if v else v) for s, v in out.items()}
    return [out[s] for s in ALLS]


def path(L_):
    o, k = [], rng.integers(len(ALLS))
    while len(o) < L_:
        o.append(k); k = rng.integers(len(ALLS)) if rng.random() < .2 else (k + 1) % len(ALLS)
    return o


def play(D, k):
    day, w = 0., 0.
    for u, m in D[k]: w = min(w, day + m); day += u
    return day, min(w, day)


def sim(ED, FD):
    R_ = []
    for _ in range(N):
        bal, peak, floor, best, res, d = 1e5, 1e5, 97000., 0., 'OPEN', 0
        for k in path(60):
            d += 1; day, w = play(ED, k)
            if bal + w <= floor: res = 'FAIL'; break
            bal += day; best = max(best, day); peak = max(peak, bal); floor = min(peak - 3000, 100100)
            if bal - 1e5 >= 6000 and best <= .5 * (bal - 1e5): res = 'PASS'; break
        if res != 'PASS': R_.append((res, d, 0., False)); continue
        bal, peak, floor, paid, blown, since = 1e5, 1e5, 97000., 0., False, 0
        for k in path(60):
            since += 1; day, w = play(FD, k)
            if bal + w <= floor: blown = True; break
            bal += day; peak = max(peak, bal); floor = min(peak - 3000, 100100); amt = bal - 103100
            if since >= 10 and amt >= 1000: paid += .8 * amt; bal -= amt; since = 0
        R_.append(('PASS', d, paid, blown))
    r = pd.DataFrame(R_, columns=['res', 'days', 'paid', 'blown']); q = r[r.res == 'PASS']
    return dict(pass_pct=round(100 * (r.res == 'PASS').mean()), fail_pct=round(100 * (r.res == 'FAIL').mean()),
                median_days=q.days.median(), funded_blown_pct=round(100 * q.blown.mean()), median_paid_3m=round(q.paid.median()),
                p10_paid=round(q.paid.quantile(.1)), p90_paid=round(q.paid.quantile(.9)), avg_paid_all=round(r.paid.mean()))


if __name__ == '__main__':
    MAE = {}
    for _, r in pd.concat([M, L, S]).iterrows(): MAE[(r.strategy, r.t_in)] = mae_row(r)
    rows = []
    EV = [(250, 2), (375, 2), (375, 3), (500, 3)]; FU = [(250, 1), (250, 2), (375, 2), (375, 3), (500, 3)]
    for realistic in (False, True):
        E = {c: make_days(*c, 60, realistic) for c in EV}; Fd = {c: make_days(*c, 6, realistic) for c in FU}
        for ec in EV:
            for fc in FU:
                r = dict(edge='realistic' if realistic else 'as tested', eval=f'${ec[0]} + {ec[1]} MNQ', funded=f'${fc[0]} + {fc[1]} MNQ', **sim(E[ec], Fd[fc]))
                rows.append(r); print(r, flush=True)
    for realistic in (False, True):
        for ec, fc in (((250, 0), (250, 0)), ((375, 0), (375, 0)), ((375, 0), (500, 0))):
            r = dict(edge='realistic' if realistic else 'as tested', eval=f'order-flow alone ${ec[0]}', funded=f'order-flow alone ${fc[0]}',
                     **sim(make_days(*ec, 60, realistic, True), make_days(*fc, 6, realistic, True)))
            rows.append(r); print(r, flush=True)
    pd.DataFrame(rows).to_csv('results/atr_band/combo3_mffu100k_pro.csv', index=False)
