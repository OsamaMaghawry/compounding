"""Would the order-flow model pass a 50K prop challenge?  Start the challenge on EVERY session we have (Aug 11 - Dec 4,
73 sessions) and trade the model's real trade list forward until the account hits the target (pass) or the drawdown
floor (fail), or the data runs out (open).
Intraday: each trade's worst open loss (from 1-min highs/lows between entry and exit, at full size) is added to the day's
closed P&L, so an intraday breach of the floor fails the account even if the trade later recovers.
Rules (50K, from third-party summaries of the firms' pages, Dec 2026 - verify before buying):
  FN Legacy : target $3,000, $2,000 end-of-day trailing max loss, no daily limit, best day <= 40% of profit
  FN Flex   : target $2,500, $1,500 end-of-day trailing max loss, no daily limit, best day <= 40% of profit
  FN RapidPro: target $3,000, $2,000 end-of-day trailing max loss, no consistency in the challenge
  Lucid Flex: target $3,000, $2,000 EOD trailing (locks at $50,100), no daily limit, best day <= 50% of profit
  Lucid Pro : target $3,000, $2,000 EOD trailing (locks at $50,100), $1,200 daily loss limit (soft: stop for the day), no consistency
If the target is reached but the consistency rule is not met, the account keeps trading until it is.
Trade lists: the recommended model (struct_00: no first 30 min, calm days no overnight), and the same trades on VIX >= 18 days only.
Size: the model's $250 risk per trade (in MNQ), and 2x ($500 risk)."""
import numpy as np, pandas as pd
OUT = 'results/orderflow/prop_challenge/'; import os; os.makedirs(OUT, exist_ok=True)
T = pd.read_csv('results/orderflow/rejection/vwap_cross/struct_00_trades.csv')
F = pd.read_csv('results/orderflow/nq_flow_1m_ext2.csv.gz', usecols=['time', 'h', 'l']).set_index('time')
ent = np.array([int(pd.Timestamp(x).timestamp()) for x in T.entry]); ex = np.array([int(pd.Timestamp(x).timestamp()) for x in T.exit]) + 120
mae = []
for a, b, d, e, q, r in zip(ent, ex, T.side, T.e, T.mnq, T.risk):
    w = F.loc[a:b - 1]
    worst = (e - w.l.min()) if d == 1 else (w.h.max() - e)
    mae.append(-min(max(worst, 0), r + .75) * 2 * q)                   # cannot lose more than the stop (+ cost) on one trade
T['mae'] = mae
SES = sorted(T.session.unique()); ALL = [l.strip() for l in open('live/replay_out/sessions.txt')]
RULES = {'FN Legacy': dict(tgt=3000, mll=2000, lock=None, dll=None, cons=.40), 'FN Flex': dict(tgt=2500, mll=1500, lock=None, dll=None, cons=.40),
         'FN Rapid Pro': dict(tgt=3000, mll=2000, lock=None, dll=None, cons=None), 'Lucid Flex': dict(tgt=3000, mll=2000, lock=50100, dll=None, cons=.50),
         'Lucid Pro': dict(tgt=3000, mll=2000, lock=50100, dll=1200, cons=None)}


def challenge(tr, start, rule, k):
    bal, floor, peak_eod, days, best, prof = 50000.0, 50000.0 - rule['mll'], 50000.0, 0, 0.0, 0.0
    for s in [x for x in ALL if x >= start]:
        days += 1; day = 0.0
        for _, t in tr[tr.session == s].iterrows():
            if rule['dll'] and day <= -rule['dll']: break               # daily loss limit: done for the day
            low = bal + day + t.mae * k                                 # worst open equity during the trade
            if low <= floor: return 'FAIL', days, s
            if rule['dll'] and day + t.mae * k <= -rule['dll']:          # DLL hit intraday: flattened at the limit
                day = -rule['dll']; break
            day += t.usd * k
        bal += day; best = max(best, day)
        if bal <= floor: return 'FAIL', days, s
        peak_eod = max(peak_eod, bal); floor = peak_eod - rule['mll']
        if rule['lock']: floor = min(floor, rule['lock'])                 # Lucid: the floor stops trailing at $50,100
        prof = bal - 50000
        if prof >= rule['tgt'] and (rule['cons'] is None or best <= rule['cons'] * prof): return 'PASS', days, s
    return 'OPEN', days, None


res, ex_rows = [], []
for tname, tr in (('recommended model', T), ('VIX>=18 days only', T[T.vix >= 18])):
    for k, kn in ((1, '$250 risk'), (2, '$500 risk')):
        for rn, rule in RULES.items():
            out = [challenge(tr, s, rule, k) for s in ALL]
            o = pd.DataFrame(out, columns=['result', 'days', 'end']); o['start'] = ALL
            done = o[o.result != 'OPEN']
            res.append(dict(trades=tname, size=kn, rules=rn, starts=len(o), passed=int((o.result == 'PASS').sum()), failed=int((o.result == 'FAIL').sum()),
                            still_open=int((o.result == 'OPEN').sum()), pass_rate_decided=f"{(done.result == 'PASS').mean():.0%}" if len(done) else '-',
                            median_days_to_pass=o.days[o.result == 'PASS'].median(), median_days_to_fail=o.days[o.result == 'FAIL'].median()))
            o['trades'], o['size'], o['rules'] = tname, kn, rn; ex_rows.append(o)
R = pd.DataFrame(res); R.to_csv(OUT + 'summary.csv', index=False)
E = pd.concat(ex_rows); E.to_csv(OUT + 'all_starts.csv', index=False)
pd.set_option('display.width', 250); print(R.to_string(index=False))
rng = np.random.default_rng(7); pick = sorted(rng.choice(ALL[:-10], 6, replace=False))
print('\nrandom starts:', pick)
print(E[E.start.isin(pick) & (E['size'] == '$250 risk')].pivot_table(index=['trades', 'start'], columns='rules', values=['result', 'days'], aggfunc='first').to_string())
