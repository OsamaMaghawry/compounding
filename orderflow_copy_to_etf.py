"""Copy the NQ structure-strategy trades onto QQQ and TQQQ.

For every NQ trade (all setups / exit methods, 10 sessions):
  entry  : ETF bought/sold at the open of the same minute NQ entered (5-min bar open).
  exits  : each NQ fill (partial targets, stops, closes) is copied in the same fraction:
           - stop / target fills: the first minute inside that 5-min bar where NQ traded
             through the fill price; ETF exits at that minute's close.
           - bar-close exits (delta flip, session end): ETF close of the bar's last minute.
Hours:
  RTH  : copied only if the entry is 9:30-15:55; anything still open at 16:00 closes at
         the 15:59 close.  Cost per side: QQQ 1 bp, TQQQ 1.5 bp.
  EXT  : entry 04:00-19:55 (extended hours); open at 20:00 closes at 19:59.
         Cost per side: QQQ 4 bp, TQQQ 6 bp (thin pre/post-market spreads).
Results are in % of the position (no leverage beyond TQQQ's own 3x).
"""
import numpy as np, pandas as pd

import os
PFX = os.environ.get('PFX', '')            # 'mh_' = market-hours-only strategy runs
SRC = ('structure_strategy', 'nov3d_structure_strategy', 'nov5_9_structure_strategy') if not PFX else \
      tuple(f'{PFX}{p}_structure_strategy' for p in ('sep', 'nov3d', 'nov5_9'))
if os.environ.get('BATCHES'):
    SRC = tuple(f'{PFX}{p}_structure_strategy' for p in os.environ['BATCHES'].split(','))
def _read(f):
    try: return pd.read_csv(f'results/orderflow/{f}_trades.csv')
    except pd.errors.EmptyDataError: return None        # no trades in that batch
TR = pd.concat([x for x in map(_read, SRC) if x is not None], ignore_index=True)
TR = TR[TR.hours == os.environ.get('HOURS', 'GLOBEX')]          # the RTH filter is applied below on the ETF side
import glob
nq = pd.concat([pd.read_csv(f) for f in ['results/orderflow/nq_flow_1m_4days.csv'] +
                sorted(glob.glob('results/orderflow/nq_flow_1m_nov*.csv.gz'))]).drop_duplicates('time')
nq = nq.set_index('time').sort_index()
ETF = {}
for sym in ('QQQ', 'TQQQ'):
    x = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f'/home/user/market-data/intraday_1m/{sym}_1m_*.csv.gz'))])
    ETF[sym] = x.drop_duplicates('Timestamp').set_index('Timestamp').sort_index()
TF = int(os.environ.get('TF', '5'))       # NQ candle size the trades were made on
COST = {('RTH', 'QQQ'): 1e-4, ('RTH', 'TQQQ'): 1.5e-4, ('EXT', 'QQQ'): 4e-4, ('EXT', 'TQQQ'): 6e-4}


def et_minutes(ts):
    return ts.hour * 60 + ts.minute


def copy_trade(row, sym, mode):
    e_ts = pd.Timestamp(row.entry); d = row.side
    lo, hi = (570, 955) if mode == 'RTH' else (240, 1195)
    side_cost = lambda ts: COST[('RTH' if 570 <= et_minutes(ts) < 960 else 'EXT', sym)] if mode == 'FULL' else COST[(mode, sym)]
    if not (lo <= et_minutes(e_ts) <= hi): return None
    close_min = 959 if mode == 'RTH' else 1199
    cost = side_cost(e_ts); last_exit = e_ts
    px = ETF[sym]; t0 = int(e_ts.timestamp())
    if t0 not in px.index: return None
    entry = px.loc[t0, 'Open']
    day_end = int(e_ts.normalize().timestamp()) + close_min * 60
    pnl, nq_pct = 0.0, 0.0
    for f in row.fills.split(';'):
        _, bts, q, fpx, kind = f.split('|'); q = float(q); fpx = float(fpx)
        bt = int(pd.Timestamp(bts).timestamp())
        if kind == 'close':
            m = bt + (TF - 1) * 60
        else:
            m = None
            for k in range(TF):
                tt = bt + k * 60
                if tt in nq.index and nq.loc[tt, 'l'] <= fpx <= nq.loc[tt, 'h']: m = tt; break
                if tt in nq.index and ((d == 1 and kind == 'stop' and nq.loc[tt, 'l'] <= fpx) or
                                       (d == -1 and kind == 'stop' and nq.loc[tt, 'h'] >= fpx)): m = tt; break
            if m is None: m = bt
        m = min(m, day_end)
        sub = px.loc[:m]
        if sub.empty: return None
        xp = sub.Close.iloc[-1]
        last_exit = pd.Timestamp(sub.index[-1], unit='s', tz='UTC').tz_convert('America/New_York')
        pnl += q * d * (xp / entry - 1)
        nq_pct += q * d * (fpx / row.e - 1)
    pnl -= cost + side_cost(last_exit)
    return pnl, nq_pct


rows, trades = [], []
MODES = tuple(os.environ['MODES'].split(',')) if os.environ.get('MODES') else (('RTH',) if PFX else ('RTH', 'EXT'))
for mode in MODES:
    for (setup, tp), g in TR.groupby(['setup', 'tp']):
        res = {'QQQ': [], 'TQQQ': []}; nqp = []
        for _, r in g.iterrows():
            a = copy_trade(r, 'QQQ', mode); b = copy_trade(r, 'TQQQ', mode)
            if a is None or b is None: continue
            res['QQQ'].append(a[0]); res['TQQQ'].append(b[0]); nqp.append(a[1] - 2 * 0.75 / 2 / r.e)
            trades.append(dict(mode=mode, setup=setup, tp=tp, entry=r.entry, side=r.side,
                               nq_pct=a[1], qqq_pct=a[0], tqqq_pct=b[0]))
        n = len(nqp)
        f = lambda v: round(100 * np.sum(v), 2) if n else 0.0
        w = lambda v: round(np.mean(np.array(v) > 0), 2) if n else np.nan
        rows.append(dict(hours=mode, setup=setup, tp=tp, trades=n, NQ_pct=f(nqp), QQQ_pct=f(res['QQQ']),
                         TQQQ_pct=f(res['TQQQ']), QQQ_win=w(res['QQQ']), TQQQ_win=w(res['TQQQ'])))
R = pd.DataFrame(rows)
R.to_csv(f'results/orderflow/{PFX}{os.environ.get("TAG", "")}etf_copy_summary.csv', index=False)
pd.DataFrame(trades).to_csv(f'results/orderflow/{PFX}{os.environ.get("TAG", "")}etf_copy_trades.csv', index=False)
pd.set_option('display.width', 200)
print(R.to_string(index=False))
T = pd.DataFrame(trades)
print('\ncorrelation of per-trade % (NQ vs QQQ):', round(T.nq_pct.corr(T.qqq_pct), 3),
      ' TQQQ/QQQ ratio:', round((T.tqqq_pct / T.qqq_pct).replace([np.inf, -np.inf], np.nan).median(), 2))
