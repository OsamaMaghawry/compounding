"""Four firms, 50K, challenge -> funded, Monte Carlo (block bootstrap of real trading days, VIX>=18 regime, as in
orderflow_prop_montecarlo.py).  Each firm's plan WITHOUT a consistency rule in the challenge.  Rules from third-party
summaries (Dec 2026), several conflicting -> verify before buying.
All: $3,000 target, $2,000 end-of-day trailing drawdown (locks at $50,100), intraday breach fails, 90% split.
  FundedNext Rapid Pro : no daily limit | funded: best day <= 40% of cycle profit, keep $52,100, max $1,200 / payout
  Lucid Pro            : $1,200 daily limit (stop for the day) | funded: 40% consistency, keep $52,100, max $1,500 (cap assumed)
  Tradeify Growth      : $1,250 daily limit (pause) | funded: best day <= 35% since last payout, 5 days >= $150, keep $52,100, max $1,500 (cap assumed)
  Tradeify Select Flex : challenge HAS 40% consistency | funded: no consistency, 5 days >= $150, 50% of profit, max $2,500
  IQ Capital Core      : $1,000 daily limit (stop for the day) | funded: 30% consistency, keep $52,100, max $1,500
Funded phase = 40 trading days after the pass (about 2 months).  Paths: 5,000.  Edge: full, and half (realistic)."""
import numpy as np, pandas as pd
src = open('orderflow_prop_montecarlo.py').read().split('def sim(')[0]
g = {}; exec(src, g)
T, ALL, act, H = g['T'], g['ALL'], g['act'], g['H']
# per day: list of (usd, mae) so daily limits can stop the day
DAY = [[(r.usd, r.mae) for r in T[T.session == s].itertuples()] for s in ALL]
rng = np.random.default_rng(11); N = 5000
FIRMS = {'FundedNext Rapid Pro': dict(dll=None, ccons=None, fcons=.40, wins=0, keep=52100, cap=1200, flex=False),
         'Lucid Pro': dict(dll=1200, ccons=None, fcons=.40, wins=0, keep=52100, cap=1500, flex=False),
         'Tradeify Growth': dict(dll=1250, ccons=None, fcons=.35, wins=5, keep=52100, cap=1500, flex=False),
         'Tradeify Select Flex': dict(dll=None, ccons=.40, fcons=None, wins=5, keep=50000, cap=2500, flex=True),
         'IQ Capital Core': dict(dll=1000, ccons=None, fcons=.30, wins=0, keep=52100, cap=1500, flex=False)}


def play(k, f, cut):
    """one day: returns (day P&L, worst intraday) with the daily limit applied"""
    day, worst = 0.0, 0.0
    for usd, mae in DAY[k]:
        if f['dll'] and day <= -f['dll']: break
        worst = min(worst, day + mae)
        if f['dll'] and day + mae <= -f['dll']: day = -f['dll']; break
        day += usd
    if len(DAY[k]): day -= cut * g['avg']
    return day, min(worst, day)


def idx_path(L):
    ia = np.where(act)[0]; out = []; k = rng.choice(ia)
    while len(out) < L:
        out.append(k); k = rng.choice(ia) if rng.random() < .2 else ia[(np.searchsorted(ia, k) + 1) % len(ia)]
    return out


def run(f, cut):
    R = []
    for _ in range(N):
        bal, peak, floor, best, res, days = 50000., 50000., 48000., 0., 'OPEN', 0
        for k in idx_path(H):
            days += 1; d, w = play(k, f, cut)
            if bal + w <= floor: res = 'FAIL'; break
            bal += d; best = max(best, d); peak = max(peak, bal); floor = min(peak - 2000, 50100)
            prof = bal - 50000
            if prof >= 3000 and (f['ccons'] is None or best <= f['ccons'] * prof): res = 'PASS'; break
        if res != 'PASS': R.append((res, days, 0, 0, False)); continue
        bal, peak, floor, cyc, paid, n, blown = 50000., 50000., 48000., [], 0., 0, False      # funded starts fresh at 50K
        for k in idx_path(40):
            d, w = play(k, f, cut)
            if bal + w <= floor: blown = True; break
            bal += d; cyc.append(d); peak = max(peak, bal); floor = min(peak - 2000, 50100); prof = sum(cyc)
            okw = sum(x >= 150 for x in cyc) >= f['wins'] if f['wins'] else len(cyc) >= 5
            okc = f['fcons'] is None or (prof > 0 and max(cyc) <= f['fcons'] * prof)
            amt = min(f['cap'], .5 * prof) if f['flex'] else min(f['cap'], bal - f['keep'])
            if okw and okc and prof > 0 and amt >= 250 and bal - amt > floor:
                paid += .9 * amt; n += 1; bal -= amt; cyc = []
        R.append(('PASS', days, paid, n, blown))
    r = pd.DataFrame(R, columns=['res', 'days', 'paid', 'n', 'blown']); p = r[r.res == 'PASS']
    return dict(pass_=f"{(r.res == 'PASS').mean():.0%}", fail=f"{(r.res == 'FAIL').mean():.0%}", median_days_to_pass=p.days.median(),
                funded_blown_in_2m=f'{p.blown.mean():.0%}', median_paid_2m=round(p.paid.median()), avg_paid_2m=round(p.paid.mean()),
                median_payouts=p.n.median())


g['avg'] = np.mean([sum(u for u, _ in DAY[k]) for k in np.where(act)[0]])
rows = []
for cut, en in ((0, 'full edge'), (.5, 'half edge (realistic)')):
    for nm, f in FIRMS.items(): r = run(f, cut); r.update(firm=nm, edge=en); rows.append(r); print(r, flush=True)
R = pd.DataFrame(rows)[['edge', 'firm', 'pass_', 'fail', 'median_days_to_pass', 'funded_blown_in_2m', 'median_paid_2m', 'avg_paid_2m', 'median_payouts']]
R.to_csv('results/orderflow/prop_challenge/four_firms.csv', index=False); pd.set_option('display.width', 220); print(R.to_string(index=False))
