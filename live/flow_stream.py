"""Live data layer of the bot: consumes trades ONE AT A TIME (as a live feed delivers them) and builds
  - 1-minute order-flow bars: o h l c v buy sell hi lo n (hi/lo = highest / lowest running delta inside the minute)
  - big-trade prints: one aggressive order = all records with the same exchange timestamp and side, summed;
    kept when >= 10 contracts (the model uses >= 20), front contract only
This is the same logic as databento_build_flow_bars.py / databento_big_trades.py, but streaming: a minute is closed
when the first trade of a later minute arrives, a print is closed when a trade with a new timestamp arrives.
Replay check: python3 live/flow_stream.py <dbn.zst files...>  -> compares with the backtest's input files."""
import sys, numpy as np, pandas as pd


class FlowBuilder:
    def __init__(self, front_iid=None, big_min=10):
        self.front, self.big_min = front_iid, big_min
        self.bars, self.prints = {}, []          # minute -> bar dict ; closed prints
        self.cur = None                          # minute currently building
        self.grp, self.gts = {}, None            # open print groups at timestamp gts: side -> [size, pv, top, bot]
        self.late = 0                            # trades that arrived after their minute was closed

    def _close_prints(self):
        for side, (sz, pv, top, bot) in self.grp.items():
            if sz >= self.big_min: self.prints.append((self.gts, 1 if side == 'B' else -1, sz, pv / sz, top, bot))
        self.grp = {}

    def on_trade(self, ts_event, price, size, side, iid):
        m = ts_event // 60_000_000_000
        if self.cur is not None and m < self.cur: self.late += 1
        if self.cur is None or m > self.cur: self.cur = m
        b = self.bars.get(m)
        sgn = size if side == 'B' else -size if side == 'A' else 0
        if b is None:
            self.bars[m] = dict(o=price, h=price, l=price, c=price, v=size, buy=size if side == 'B' else 0, sell=size if side == 'A' else 0,
                                run=sgn, hi=max(sgn, 0), lo=min(sgn, 0), n=1, iid=iid)
        else:
            if price > b['h']: b['h'] = price
            if price < b['l']: b['l'] = price
            b['c'] = price; b['v'] += size; b['n'] += 1; b['iid'] = iid
            if side == 'B': b['buy'] += size
            elif side == 'A': b['sell'] += size
            b['run'] += sgn
            if b['run'] > b['hi']: b['hi'] = b['run']
            if b['run'] < b['lo']: b['lo'] = b['run']
        if self.front is not None and iid != self.front or side == 'N': return
        if ts_event != self.gts:
            self._close_prints(); self.gts = ts_event
        g = self.grp.get(side)
        if g is None: self.grp[side] = [size, price * size, price, price]
        else: g[0] += size; g[1] += price * size; g[2] = max(g[2], price); g[3] = min(g[3], price)

    def flush(self):
        self._close_prints()


def replay_file(f):
    import databento as db
    st = db.DBNStore.from_file(f)
    a = st.to_ndarray()
    if not len(a): return None
    ts, px, sz, sd, iid = a['ts_event'].astype(np.int64), a['price'] / 1e9, a['size'].astype(np.int64), a['side'], a['instrument_id']
    vol = pd.Series(sz).groupby(iid).sum(); front = int(vol.idxmax())    # live: the contract you trade
    fb = FlowBuilder(front_iid=front)
    sd = np.char.decode(sd.astype('S1')).tolist()
    for t_, p_, s_, d_, i_ in zip(ts.tolist(), px.tolist(), sz.tolist(), sd, iid.tolist()):   # one trade at a time
        fb.on_trade(t_, p_, s_, d_, i_)
    fb.flush()
    B = pd.DataFrame.from_dict(fb.bars, orient='index'); B.index = B.index * 60; B.index.name = 'time'
    G = pd.DataFrame(fb.prints, columns=['ts_ns', 'dir', 'size', 'px', 'top', 'bot'])
    return B, G, fb.late, len(a)


if __name__ == '__main__':
    import glob, os
    out = sys.argv[1]; files = sys.argv[2:]
    res = []
    for f in files:
        r = replay_file(f)
        if r is None: continue
        B, G, late, n = r
        day = os.path.basename(f)[10:20]
        B.to_pickle(f'{out}/bars_{day}.pkl'); G.to_pickle(f'{out}/prints_{day}.pkl')
        print(day, n, 'trades', len(B), 'minutes', len(G), 'prints', 'late', late, flush=True)
