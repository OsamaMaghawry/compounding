"""Combined ATR-band long + shooting-star short on the MFFU 100K Pro (official rules pasted by the user):
  eval  : $6K target, $3K EOD trailing drawdown (breached intraday if equity touches the floor), best day <= 50% of profit
  funded: $3K EOD trailing, max 6 MNQ, payout every 14 days (~10 trading days), min $1K, 80% split, keep a $3,100 buffer
Floors stop trailing at start + $100.  Monte Carlo: 3,000 paths, block bootstrap of ALL 88 trading days (no VIX filter,
mean block 5 days), eval up to 60 days, then 60 funded trading days (~3 months).  Each trade's worst open loss (MAE) from
1-min bars.  'as tested' = the backtest trades; 'realistic' = 1 tick slippage each side + half the edge removed."""
import sys, numpy as np, pandas as pd
d1 = pd.read_csv('results/orderflow/nq_flow_1m_ext2.csv.gz', usecols=['time', 'o', 'h', 'l']).drop_duplicates('time').set_index('time').sort_index()
C = pd.read_csv('results/atr_band/combo_trades.csv')
C['t_in'] = pd.to_datetime(C.t_in, utc=True); C['t_out'] = pd.to_datetime(C.t_out, utc=True)
ti = C.t_in.map(lambda x: int(x.timestamp())); to = C.t_out.map(lambda x: int(x.timestamp()))
# entry prices: long from the ATR test, short = open of the entry bar
sys.argv = ['x', '2.0']; G = {}; exec(open('atr_band_test.py').read().split("if __name__")[0], G)
L = G['run'](sorted(G['B'].ses.unique())[1:], 'long', True, start=570, end=600)
le = dict(zip(pd.to_datetime('2026-' + L.entry_time, format='%Y-%m-%d %H:%M').dt.tz_localize('America/New_York').map(lambda x: int(x.timestamp())), L.entry))
la = dict(zip(le.keys(), L.atr))
BB = G['B'].set_index('b5')
M = []
for a, b, s, p in zip(ti, to, C.strategy, C.points):
    w = d1.loc[a:b - 60]
    if s.startswith('ATR'):
        e = le[a]; stopd = 1.5 * la[a]; worst = max(w.l.min() - e, -stopd)
    else:
        e = BB.o[a]; stopd = BB.h[a - 300] + 2 - e; worst = max(e - w.h.max(), -max(stopd, 0))
    M.append(min(worst, p, 0))
C['mae_pts'] = M
ALL = sorted(G['B'].ses.unique())[1:]
DAYS = {s: list(zip(C.points[C.session == s], C.mae_pts[C.session == s])) for s in ALL}
rng = np.random.default_rng(7); N = 3000
avg_pts = C.points.sum() / len(ALL)                     # average points per calendar trading day


def path(L):
    out, k = [], rng.integers(len(ALL))
    while len(out) < L:
        out.append(ALL[k]); k = rng.integers(len(ALL)) if rng.random() < .2 else (k + 1) % len(ALL)
    return out


def day_play(s, q, realistic):
    day, worst = 0., 0.
    tr = DAYS[s]
    for p, m in tr:
        if realistic: p -= 0.5; m -= 0.5
        worst = min(worst, day + (m * 2 - 1.5) * q)
        day += (p * 2 - 1.5) * q
    if realistic and tr: day -= 0.5 * avg_pts * 2 * q * len(ALL) / sum(1 for x in ALL if DAYS[x])
    return day, min(worst, day)


def sim(qe, qf, realistic):
    R = []
    for _ in range(N):
        bal, peak, floor, best, res, d = 1e5, 1e5, 97000., 0., 'OPEN', 0
        for s in path(60):
            d += 1; day, w = day_play(s, qe, realistic)
            if bal + w <= floor: res = 'FAIL'; break
            bal += day; best = max(best, day); peak = max(peak, bal); floor = min(peak - 3000, 100100)
            if bal - 1e5 >= 6000 and best <= .5 * (bal - 1e5): res = 'PASS'; break
        if res != 'PASS': R.append((res, d, 0., False, 0)); continue
        bal, peak, floor, paid, blown, since, npay = 1e5, 1e5, 97000., 0., False, 0, 0
        for s in path(60):
            since += 1; day, w = day_play(s, qf, realistic)
            if bal + w <= floor: blown = True; break
            bal += day; peak = max(peak, bal); floor = min(peak - 3000, 100100)
            amt = bal - 103100
            if since >= 10 and amt >= 1000: paid += .8 * amt; bal -= amt; since = 0; npay += 1
        R.append(('PASS', d, paid, blown, npay))
    r = pd.DataFrame(R, columns=['res', 'days', 'paid', 'blown', 'npay']); q = r[r.res == 'PASS']
    return dict(pass_pct=round(100 * (r.res == 'PASS').mean()), fail_pct=round(100 * (r.res == 'FAIL').mean()),
                not_done_60d_pct=round(100 * (r.res == 'OPEN').mean()), median_days_to_pass=q.days.median(),
                funded_blown_3m_pct=round(100 * q.blown.mean()), median_paid_3m=round(q.paid.median()), p10_paid=round(q.paid.quantile(.1)),
                p90_paid=round(q.paid.quantile(.9)), avg_paid_incl_failures=round(r.paid.mean()))


if __name__ == '__main__':
    print('trades', len(C), 'days', len(ALL), 'avg $/day per MNQ', round(avg_pts * 2, 1), 'worst MAE pts', round(C.mae_pts.min(), 1))
    rows = []
    for realistic in (False, True):
        for qe in (2, 3, 4, 5, 6, 8):
            for qf in (2, 3, 4, 5, 6):
                if qf > qe: continue
                r = dict(edge='realistic' if realistic else 'as tested', eval_mnq=qe, funded_mnq=qf, **sim(qe, qf, realistic))
                rows.append(r); print(r, flush=True)
    pd.DataFrame(rows).to_csv('results/atr_band/combo_mffu100k_pro.csv', index=False)
