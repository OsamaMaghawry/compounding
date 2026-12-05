"""Prop-firm rule test v2: uses each trade's real worst / best point (MAE / MFE) from 1-min bars.

Locked model: version A, 2-min, 3-candle swings, PULLBACK, 2R target, max risk 50 pts.
Every rule figure is a setting in PLANS; '(?)' marks figures that differ between sources (2026-12).

Engine, per trade (k = $ per point for the size traded):
  - worst point inside the trade = MAE (1-min lows/highs from entry to exit, capped at the stop).
  - Per-position loss cap (IQ Capital: 0.5% of the account): if MAE*k reaches it, the trade is cut
    at -cap (soft breach, counted) even if it would have won later.
  - Max drawdown: breach (account lost) if equity at the worst point touches the floor.
      EOD trailing: floor = highest end-of-day balance - DD.
      Intraday trailing: floor = highest equity seen (incl. best point inside trades) - DD.
    Floor stops trailing at start + lock.
  - Daily loss limit (if any): trading stops for the day once the day's loss reaches it;
    a trade that crosses it is closed at the limit.
Sizing: fixed micros, or risk-based (micros = floor(dollar risk / stop in $ per micro)).
"""
import glob, os, numpy as np, pandas as pd

OUT = 'results/orderflow/propfirm'
MNQ = 2.0
COST = 0.75
DAYS21 = ('2026-09-28 2026-09-29 2026-09-30 2026-10-01 2026-11-02 2026-11-03 2026-11-04 '
          '2026-11-05 2026-11-06 2026-11-09 2026-11-10 2026-11-11 2026-11-12 2026-11-13 '
          '2026-11-16 2026-11-17 2026-11-18 2026-11-19 2026-11-20 2026-11-23 2026-11-24').split()

#            start   DD     DLL    max micros  position cap  lock   trail   consistency
PLANS = {
    # IQ Capital official pricing page (screenshot from user, 2026-12-05). Drawdown type not shown: EOD and intraday both tested.
    'IQ 50K pos-loss mode':  dict(start=50_000, dd=2_000, dll=None, maxm=50, pcap=250, lock=0, cons=0.30),
    'IQ 50K DLL mode':       dict(start=50_000, dd=2_000, dll=1_000, maxm=50, pcap=None, lock=0, cons=0.30),
    'IQ 100K pos-loss mode': dict(start=100_000, dd=3_000, dll=None, maxm=100, pcap=500, lock=0, cons=0.30),
    'IQ 100K DLL mode':      dict(start=100_000, dd=3_000, dll=1_500, maxm=100, pcap=None, lock=0, cons=0.30),
    'Tradeify Lightning 50K':  dict(start=50_000, dd=2_000, dll=1_250, maxm=40, pcap=None, lock=100, cons=0.20),
    'Tradeify Lightning 100K': dict(start=100_000, dd=3_500, dll=2_250, maxm=80, pcap=None, lock=100, cons=0.20),
    'Tradeify Lightning 150K': dict(start=150_000, dd=5_250, dll=3_000, maxm=120, pcap=None, lock=100, cons=0.20),
}
FIXED = [2, 3, 5, 8, 10, 15, 20]
RISKB = [150, 200, 250, 300, 400, 500]          # $ risked per trade (risk-based sizing)


def load_trades():
    fs = sorted(glob.glob('results/orderflow/riskcap/c50_mh2_*_structure_strategy_trades.csv'))
    d = pd.concat([pd.read_csv(f) for f in fs])
    d = d[(d.hours == 'GLOBEX') & (d.setup == 'PULLBACK') & (d.tp == '2R')].copy()
    d['entry'] = pd.to_datetime(d.entry, utc=True)
    d['exit'] = pd.to_datetime(d.exit, utc=True)
    d['day'] = d.entry.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    return d.sort_values('entry').reset_index(drop=True)


def load_bars():
    fs = ['results/orderflow/nq_flow_1m_4days.csv'] + sorted(
        f for f in glob.glob('results/orderflow/nq_flow_1m_nov*.csv.gz') if 'nov25_30' not in f)  # holdout never read
    b = pd.concat([pd.read_csv(f, usecols=['time', 'h', 'l']) for f in fs]).drop_duplicates('time')
    b['t'] = pd.to_datetime(b.time, unit='s', utc=True)
    return b.set_index('t').sort_index()


def add_mae_mfe(d, b):
    mae, mfe = [], []
    for _, x in d.iterrows():
        w = b.loc[x.entry: x.exit + pd.Timedelta(minutes=1)]      # exit bar is a 2-min bar
        if x.side == 1:
            a, f = x.e - w.l.min(), w.h.max() - x.e
        else:
            a, f = w.h.max() - x.e, x.e - w.l.min()
        a = min(max(a, 0), x.risk)                                 # the stop caps the worst point
        if x.pnl < 0: a = x.risk                                   # a loser reached its stop
        f = max(f, 0)
        if x.pnl > 0: f = min(f, x.pnl + COST)                     # a winner exits at its target
        mae.append(a); mfe.append(f)
    d['mae'] = mae; d['mfe'] = mfe
    return d


def replay(T, P, size, days, trail='eod'):
    """size: ('fixed', micros) or ('risk', dollars). Returns dict."""
    start, dd, dll, pcap, lock = P['start'], P['dd'], P['dll'], P['pcap'], P['lock']
    bal = peak = start
    floor = start - dd
    daily, soft, dll_days, ntr = [], 0, 0, 0
    for day in days:
        dp = 0.0
        for r, p, a, f in T.get(day, ()):
            m = size[1] if size[0] == 'fixed' else int(size[1] // (r * MNQ))
            m = min(m, P['maxm'])
            if m < 1: continue
            k = MNQ * m; ntr += 1
            worst = a * k
            res = p * k
            if pcap and worst >= pcap:
                worst, res = pcap, -pcap; soft += 1
            if bal + dp - worst <= floor:
                return dict(breached=True, day=day, end=floor, daily=daily + [floor - bal], soft=soft,
                            dll_days=dll_days, n=ntr)
            if dll and dp - worst <= -dll:      # the dip reached the daily limit: closed there, day over
                dp = -dll; dll_days += 1
                break
            if trail == 'intraday':
                peak = max(peak, bal + dp + f * k)
                floor = min(max(floor, peak - dd), start + lock)
            dp += res
            if trail == 'intraday':
                peak = max(peak, bal + dp)
                floor = min(max(floor, peak - dd), start + lock)
        bal += dp
        daily.append(dp)
        peak = max(peak, bal)
        floor = min(max(floor, peak - dd), start + lock)
    return dict(breached=False, day='', end=bal, daily=daily, soft=soft, dll_days=dll_days, n=ntr)


def maxdd(dl):
    c = np.concatenate([[0], np.cumsum(dl)])
    return float((np.maximum.accumulate(c) - c).max())


def run(nruns=1500, seed=11):
    d = add_mae_mfe(load_trades(), load_bars())
    os.makedirs(OUT, exist_ok=True)
    d[['entry', 'exit', 'day', 'side', 'e', 'risk', 'pnl', 'mae', 'mfe']].to_csv(f'{OUT}/trades_A_mae_mfe.csv', index=False)
    T = {k: list(zip(g.risk, g.pnl, g.mae, g.mfe)) for k, g in d.groupby('day')}
    rng = np.random.default_rng(seed)
    orders = [list(rng.choice(DAYS21, len(DAYS21), replace=True)) for _ in range(nruns)]
    rows = []
    for name, P in PLANS.items():
        sizes = [('fixed', m) for m in FIXED if m <= P['maxm']] + [('risk', x) for x in RISKB]
        for sz in sizes:
            r = replay(T, P, sz, DAYS21)
            ri = replay(T, P, sz, DAYS21, 'intraday')
            dl = np.array(r['daily']); prof = r['end'] - P['start']
            best = dl.max()
            sh = [replay(T, P, sz, o) for o in orders]
            shi = [replay(T, P, sz, o, 'intraday') for o in orders[:500]]
            ends = np.array([s['end'] - P['start'] for s in sh])
            rows.append(dict(
                plan=name, sizing=('%d micros' % sz[1]) if sz[0] == 'fixed' else ('risk $%d/trade' % sz[1]),
                trades=r['n'], profit=round(prof), breached=r['breached'], breach_day=r['day'],
                worst_day=round(dl.min()), best_day=round(best),
                best_day_share=round(best / prof, 2) if prof > 0 and not r['breached'] else np.nan,
                consistency_ok=bool(prof > 0 and not r['breached'] and best / prof <= P['cons']),
                pos_cap_cuts=r['soft'], dll_days=r['dll_days'],
                dd_used=round(maxdd(dl) / P['dd'], 2),
                breach_pct=round(100 * np.mean([s['breached'] for s in sh]), 1),
                breach_pct_intraday=round(100 * np.mean([s['breached'] for s in shi]), 1),
                intraday_real_order=('breached ' + ri['day']) if ri['breached'] else round(ri['end'] - P['start']),
                median_profit=round(float(np.median(ends))),
                p10_profit=round(float(np.percentile(ends, 10))),
            ))
    return d, pd.DataFrame(rows)


if __name__ == '__main__':
    d, s = run()
    s.to_csv(f'{OUT}/propfirm_compare.csv', index=False)
    pd.set_option('display.width', 300); pd.set_option('display.max_rows', 200)
    print(d[['day', 'risk', 'pnl', 'mae', 'mfe']].describe().round(1).to_string())
    print('winners whose dip >= stop/2:', int(((d.pnl > 0) & (d.mae >= d.risk / 2)).sum()), 'of', int((d.pnl > 0).sum()))
    print(s.to_string(index=False))
