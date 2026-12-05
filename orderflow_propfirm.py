"""Day-by-day results and a prop-firm rule check for the locked order-flow model.

Locked model: version A (delta reset 9:30), 2-min candles, 3-candle swings, PULLBACK,
2R target, stop beyond last swing, max risk 50 pts (= $100 per MNQ, $1,000 per NQ).
Trades are replayed in time order on a funded account at a fixed size.

Rules (Tradeify Lightning = instant funding). Figures marked (?) differ between
sources as of 2026-12; change them here if Tradeify's dashboard says otherwise.
  - Max drawdown is end-of-day trailing: floor = highest END-OF-DAY balance - DD.
    Breach if equity at ANY moment (open trade included) touches the floor.
    We assume the worst point of every trade is its full stop (conservative).
    Floor stops trailing at start + $100 (?).
  - Daily loss limit is soft: hit it and the account is closed for the day (no breach).
    We assume the worst point is the stop, so a trade whose stop would cross the
    daily limit is still taken but trading stops once the limit is reached.
  - Max size in micros (10 MNQ = 1 NQ).
  - Consistency for payout: best day <= 20% of total profit (first payout).
"""
import glob, numpy as np, pandas as pd

OUT = 'results/orderflow/propfirm'
COST_PTS = 0.0           # pnl in the trade files is already net of 0.75 pt cost
MNQ = 2.0                # $ per point per micro

PLANS = {   # name: (start, trailing DD, daily loss limit, max micros)
    'Lightning 50K':  (50_000, 2_000, 1_250, 40),
    'Lightning 100K': (100_000, 3_500, 2_250, 80),     # post-Nov-23-2026 figures (?)
    'Lightning 150K': (150_000, 5_250, 3_000, 120),    # DD 5,000-5,250 / DLL 3,000-3,750 (?)
}
LOCK_ABOVE = 100
CONSIST = 0.20
SIZES = [2, 5, 10, 15, 20, 30, 40, 60, 80, 120]   # micros


def load(prefix='c50_mh2'):
    fs = sorted(glob.glob(f'results/orderflow/riskcap/{prefix}_*_structure_strategy_trades.csv'))
    d = pd.concat([pd.read_csv(f) for f in fs])
    d = d[(d.hours == 'GLOBEX') & (d.setup == 'PULLBACK') & (d.tp == '2R')].copy()
    d['entry'] = pd.to_datetime(d.entry, utc=True).dt.tz_convert('America/New_York')
    d['day'] = d.entry.dt.strftime('%Y-%m-%d')
    return d.sort_values('entry').reset_index(drop=True)


def all_days():
    """The 21 tested sessions (same list as orderflow_run_riskcap.sh), so no-trade days count."""
    return set(('2026-09-28 2026-09-29 2026-09-30 2026-10-01 2026-11-02 2026-11-03 2026-11-04 '
                '2026-11-05 2026-11-06 2026-11-09 2026-11-10 2026-11-11 2026-11-12 2026-11-13 '
                '2026-11-16 2026-11-17 2026-11-18 2026-11-19 2026-11-20 2026-11-23 2026-11-24').split())


def by_day(d, days):
    g = d.groupby('day')
    t = pd.DataFrame({
        'trades': g.size(), 'wins': g.pnl.apply(lambda s: (s > 0).sum()),
        'pts': g.pnl.sum().round(2), 'worst_trade_pts': g.pnl.min().round(2),
        'max_risk_pts': g.risk.max().round(2),
    })
    # worst intraday point per day: cumulative closed P&L minus the open trade's full stop
    lows = {}
    for day, s in g:
        cum, low = 0.0, 0.0
        for r, p in zip(s.risk, s.pnl):
            low = min(low, cum - r)
            cum += p
            low = min(low, cum)
        lows[day] = low
    t['worst_intraday_pts'] = pd.Series(lows).round(2)
    t = t.reindex(sorted(set(t.index) | days)).fillna(0)
    t['usd_1mnq'] = t.pts * MNQ
    t['usd_1nq'] = t.pts * MNQ * 10
    t['cum_usd_1mnq'] = t.usd_1mnq.cumsum()
    return t


def replay(d, plan, micros, order=None):
    """Replay days in order. A losing trade is assumed to have run to its full stop
    (that is what the loss is); a winning trade is assumed NOT to have touched its stop
    (its true worst point inside the trade is not in these files)."""
    start, dd, dll, maxm = plan
    if micros > maxm: return None
    k = MNQ * micros
    bal = peak_eod = start
    floor = start - dd
    days = order if order is not None else sorted(d.day.unique())
    daily, stopped_days = [], 0
    for day in days:
        day_pnl = 0.0
        for r, p in DAYTR.get(day, ()):
            if p < 0:
                low = bal + day_pnl - r * k            # the stop price was reached
                if low <= floor:                       # max drawdown breached -> account gone
                    return dict(breached=True, breach_day=day, end=floor,
                                daily=daily + [floor - bal], stopped=stopped_days)
                if day_pnl - r * k <= -dll:            # daily limit: liquidated at the limit
                    day_pnl = -dll; stopped_days += 1; break
            day_pnl += p * k
        bal += day_pnl
        daily.append(day_pnl)
        peak_eod = max(peak_eod, bal)
        floor = min(max(floor, peak_eod - dd), start + LOCK_ABOVE)
    return dict(breached=False, breach_day='', end=bal, daily=daily, stopped=stopped_days)


def summary(d, nruns=2000, seed=7):
    days = sorted(d.day.unique()) if not len(ALLDAYS) else sorted(ALLDAYS)
    rng = np.random.default_rng(seed)
    rows = []
    for name, plan in PLANS.items():
        for m in SIZES:
            r = replay(d, plan, m, days)
            if r is None: continue
            dl = np.array(r['daily'])
            prof = dl.sum()
            best = dl.max() if len(dl) else 0
            # bootstrap: shuffle the real days (with replacement), same number of days
            br, ends = 0, []
            for _ in range(nruns):
                o = list(rng.choice(days, len(days), replace=True))
                rr = replay(d, plan, m, o)
                br += rr['breached']; ends.append(rr['end'] - plan[0])
            rows.append(dict(
                plan=name, micros=m, minis_equiv=m / 10, risk_per_trade_max=50 * MNQ * m,
                risk_per_trade_avg=round(d.risk.mean() * MNQ * m),
                profit=round(r['end'] - plan[0]), breached=r['breached'], breach_day=r['breach_day'],
                worst_day=round(dl.min()), best_day=round(best),
                best_day_share=round(best / prof, 2) if (prof > 0 and not r['breached']) else np.nan,
                passes_20pct=bool(not r['breached'] and prof > 0 and best / prof <= CONSIST),
                dll_hit_days=r['stopped'],
                worst_day_vs_dll=round(-dl.min() / plan[2], 2),
                maxdd_vs_limit=round(maxdd(dl) / plan[1], 2),
                shuffled_breach_pct=round(100 * br / nruns, 1),
                shuffled_median_profit=round(float(np.median(ends))),
                shuffled_p10_profit=round(float(np.percentile(ends, 10))),
            ))
    return pd.DataFrame(rows)


def maxdd(dl):
    c = np.concatenate([[0], np.cumsum(dl)])
    return float((np.maximum.accumulate(c) - c).max())


if __name__ == '__main__':
    import os
    os.makedirs(OUT, exist_ok=True)
    d = load()
    ALLDAYS = all_days()
    DAYTR = {k: list(zip(g.risk, g.pnl)) for k, g in d.groupby('day')}
    t = by_day(d, ALLDAYS)
    t.to_csv(f'{OUT}/by_day_A.csv')
    print(t.to_string())
    print('TOTAL', t.trades.sum(), 'trades', t.pts.sum(), 'pts', t.usd_1mnq.sum(), '$/MNQ', 'days', len(t))
    s = summary(d)
    s.to_csv(f'{OUT}/tradeify_lightning.csv', index=False)
    pd.set_option('display.width', 250)
    print(s.to_string(index=False))
