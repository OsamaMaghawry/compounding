"""Monte Carlo: start a 50K challenge today (VIX ~21) - probability of passing and how many trading days.
Method: stationary block bootstrap of WHOLE trading days (Politis-Romano, mean block 5 days), so winning/losing streaks
and each day's intraday worst point (closed P&L + worst open loss of each trade) are kept together.
Days drawn from the model's real sessions (recommended model, struct_00), 3 regimes:
  ACTIVE : only sessions with VIX >= 18 (today's regime persists)
  MIXED  : VIX >= 18 days for the first 15 days, then all days (volatility may fade)
  ALL    : every session we have (no regime knowledge)
Rules: $3,000 target, $2,000 end-of-day trailing drawdown (locks at $50,100), intraday breach fails, no consistency
(FN Rapid Pro / Lucid Pro).  Size: the model's $250 risk per trade, and $500.  20,000 paths, max 60 trading days."""
import numpy as np, pandas as pd
T = pd.read_csv('results/orderflow/rejection/vwap_cross/struct_00_trades.csv')
F = pd.read_csv('results/orderflow/nq_flow_1m_ext2.csv.gz', usecols=['time', 'h', 'l']).set_index('time')
mae = []
for a, b, d, e, q, r in zip(T.entry, T.exit, T.side, T.e, T.mnq, T.risk):
    a = int(pd.Timestamp(a).timestamp()); b = int(pd.Timestamp(b).timestamp()) + 120; w = F.loc[a:b - 1]
    mae.append(-min(max((e - w.l.min()) if d == 1 else (w.h.max() - e), 0), r + .75) * 2 * q)
T['mae'] = mae
ALL = [l.strip() for l in open('live/replay_out/sessions.txt')]
vix = pd.read_csv('results/orderflow/rejection/vix_2026.csv'); VIX = {s: float(vix[vix.date < s].close.iloc[-1]) for s in ALL}
pnl, worst = [], []
for s in ALL:
    cum, w = 0.0, 0.0
    for _, t in T[T.session == s].iterrows(): w = min(w, cum + t.mae); cum += t.usd
    pnl.append(cum); worst.append(w)
pnl, worst = np.array(pnl), np.array(worst); act = np.array([VIX[s] >= 18 for s in ALL])
rng = np.random.default_rng(42); N, H = 20000, 60


def path_idx(pool):
    out = []; k = rng.choice(pool)
    while len(out) < H:
        out.append(k)
        k = rng.choice(pool) if rng.random() < 1 / 5 else pool[(np.searchsorted(pool, k) + 1) % len(pool)]
    return out


def sim(regime, mult):
    ia, il = np.where(act)[0], np.arange(len(ALL)); res = []
    for _ in range(N):
        idx = path_idx(ia) if regime in ('ACTIVE', 'MIXED') else path_idx(il)
        if regime == 'MIXED': idx = idx[:15] + path_idx(il)[:H - 15]
        bal, peak, floor, out = 50000., 50000., 48000., ('OPEN', H)
        for dday, k in enumerate(idx, 1):
            if bal + worst[k] * mult <= floor: out = ('FAIL', dday); break
            bal += pnl[k] * mult; peak = max(peak, bal); floor = min(peak - 2000, 50100)
            if bal - 50000 >= 3000: out = ('PASS', dday); break
        res.append(out)
    r = pd.DataFrame(res, columns=['res', 'days']); p = r[r.res == 'PASS'].days
    return dict(regime=regime, risk=f'${250 * mult}', pass_=f"{(r.res == 'PASS').mean():.0%}", fail=f"{(r.res == 'FAIL').mean():.0%}",
                not_done_60d=f"{(r.res == 'OPEN').mean():.0%}", pass_by_10d=f'{(p <= 10).sum() / N:.0%}', pass_by_20d=f'{(p <= 20).sum() / N:.0%}',
                median_days=p.median(), days_p25_p75=f'{p.quantile(.25):.0f}-{p.quantile(.75):.0f}')


print('sessions', len(ALL), 'VIX>=18 sessions', act.sum(), '| active-day avg $', round(pnl[act].mean()), 'calm-day avg $', round(pnl[~act].mean()))
R = pd.DataFrame([sim(g, m) for g in ('ACTIVE', 'MIXED', 'ALL') for m in (1, 2)])
R.to_csv('results/orderflow/prop_challenge/montecarlo.csv', index=False); pd.set_option('display.width', 200); print(R.to_string(index=False))
# which active days carry the result
a = pd.Series(pnl[act], index=np.array(ALL)[act]); print('active days by month $:', a.groupby(a.index.str[:7]).agg(['count', 'sum']).round().to_dict())
