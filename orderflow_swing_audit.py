"""Audit of the swing rule: (1) hand-made candle sequences with the expected answer,
(2) look-ahead test: signals computed bar by bar on data cut at that bar must equal the full-day signals."""
import os, numpy as np, pandas as pd
from orderflow_structure import zigzag, structure

def run(seq, start=100.0):
    """seq of (colour, high_step, low_step) -> o,h,l,c arrays. 'G' green, 'R' red, 'D' doji."""
    o, h, l, c = [], [], [], []; p = start
    for col, mv in seq:
        op = p; cl = p + mv if col != 'D' else p
        o.append(op); c.append(cl); h.append(max(op, cl) + 0.25); l.append(min(op, cl) - 0.25); p = cl
    return [np.array(v) for v in (o, h, l, c)]

cases = {
 '4 up, 3 down -> swing HIGH confirmed on the 3rd red': [('G', 1)] * 4 + [('R', -1)] * 3,
 '4 up, only 2 down -> nothing confirmed yet': [('G', 1)] * 4 + [('R', -1)] * 2,
 '4 up, 2 down, 1 up (no new high), 1 down -> HIGH confirmed (bounce does not reset count)':
     [('G', 1)] * 4 + [('R', -1)] * 2 + [('G', 0.5)] + [('R', -1)],
 '4 up, 2 down, new high, 2 down -> NOT confirmed (new high restarts the count)':
     [('G', 1)] * 4 + [('R', -1)] * 2 + [('G', 3)] + [('R', -1)] * 2,
 '4 up, 3 down, 3 up -> HIGH then LOW confirmed': [('G', 1)] * 4 + [('R', -1)] * 3 + [('G', 1)] * 3,
 'doji candles count for neither side': [('G', 1)] * 4 + [('R', -1), ('D', 0), ('D', 0), ('R', -1)],
}
print('(1) hand-made sequences  [bar index of the extreme, bar where it was confirmed, H/L]')
for name, seq in cases.items():
    o, h, l, c = run(seq)
    sw = [(int(e), int(cf), k) for e, cf, px, k in zigzag(o, h, l, c)]
    print(f'  {name}\n      -> {sw}')

# (2) look-ahead test on real days
os.environ.update(MARKET_HOURS='1', TF='2', MAX_RISK_PTS='50')
import orderflow_structure_strategy as S
bad = 0; checked = 0
for ses, f in (('2026-11-13', 'nq_flow_1m_nov13_17.csv.gz'), ('2026-11-02', 'nq_flow_1m_nov3d.csv.gz')):
    S.df = pd.read_csv(f'results/orderflow/{f}'); S.df['ts'] = pd.to_datetime(S.df.ts, utc=True).dt.tz_convert('America/New_York')
    b = S.bars(ses); full = S.signals(b, S.state(b), 'PULLBACK')
    fst = S.state(b)
    for t in range(20, len(b)):
        bt = b.iloc[:t + 1].reset_index(drop=True); st = S.state(bt)
        s = S.signals(bt, st, 'PULLBACK')[t]
        same = s == full[t] and st['ptr'][t] == fst['ptr'][t] and st['dtr'][t] == fst['dtr'][t] and \
               np.nan_to_num(st['pL'][t]) == np.nan_to_num(fst['pL'][t]) and np.nan_to_num(st['pH'][t]) == np.nan_to_num(fst['pH'][t])
        bad += not same; checked += 1
print(f'\n(2) look-ahead test: {checked} bars re-computed with only the data known at that bar; mismatches = {bad}')
