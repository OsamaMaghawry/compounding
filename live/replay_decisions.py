"""Bar-by-bar decision replay of the recommended order-flow model (no look-ahead check).

At every 2-min bar close of a session the live bot only knows: all 1-min flow bars up to that close, the big-trade
prints up to that close, and (at the first tick of the next bar) that bar's opening price.  This script feeds the
exact model code (the same functions the backtest uses) with ONLY that data, bar after bar, and records what the bot
would do at that moment: open a trade at the next open, or close the open trade.  Trades are rebuilt from those
decisions and compared with the backtest (results/orderflow/rejection/vwap_cross/struct_00_trades.csv, 162 trades).
A trade that shows up in the backtest but was not visible at its entry bar = look-ahead; a trade the bot would have
taken that the backtest does not have = phantom.  Both must be zero."""
import os, sys, time, pickle
os.chdir('/home/user/compounding'); sys.path.insert(0, '/home/user/compounding')
ARGS = list(sys.argv)
SRC = open('orderflow_structure_layer.py').read().split("\nif __name__ == '__main__'")[0]
exec(SRC)
import functools
CFG = dict(loc=False, cap=False, sexit=False, calm_night=True)      # = 'recommended now' = struct_00
FULLDF, FULLBIG = S.df.copy(), BIG.copy()
# live fix: flip_setup scanned bars up to n-3 (fine on full-day data, but live the newest closed bar is n-2,
# so a FLIP would be seen one bar late).  Live, scan up to the newest closed bar.
_fs = ('def flip_setup' + open('orderflow_knife_manage.py').read().split('def flip_setup')[1].split('\ndef ')[0]).replace('min(n - 2, k + 40)', 'min(n - 1, k + 40)'); assert 'n - 1, k + 40' in _fs
exec(_fs)
# the 'at least 30 bars' guard only skips short sessions in the backtest; live, the session is short at its start
_src = inspect.getsource(R.simulate).split('    tests = []')[0].replace('    if len(b) < 30: return [], b\n', '') + '    return names, L, b, st\n'
assert 'len(b) < 30' not in _src
_ns = {}; exec(_src.replace('def simulate', 'def levels'), R.__dict__, _ns); LEV = _ns['levels']

_prof = R.profile
_memo = {}
def _profile_memo(x):
    if len(x) == 0: return {}
    k = (int(x.time.iloc[0]), int(x.time.iloc[-1]), len(x))
    if k not in _memo: _memo[k] = _prof(x)
    return _memo[k]
R.profile = _profile_memo


def session_steps(ses):
    """full-data bars of the session (only used to know WHEN the bars close and the next bar's first 1-min row)"""
    S.df = FULLDF; b = S.bars(ses)
    return b


def view(ses, t_end, nxt):
    """the bot's view at the close of the bar ending at t_end: real 1-min rows < t_end + one stub row = next open"""
    sub = FULLDF[(FULLDF.time >= t_end - 8 * 86400) & (FULLDF.time < t_end)]
    if nxt is not None:
        st = nxt.copy(); st['h'] = st['l'] = st['c'] = st['o']; st['v'] = st['buy'] = st['sell'] = 0; st['hi'] = st['lo'] = 0
        sub = pd.concat([sub, st.to_frame().T.astype(sub.dtypes.to_dict())], ignore_index=True)
    S.df = sub.reset_index(drop=True)
    globals()['BIG'] = FULLBIG[FULLBIG.time < t_end]
    P = prep(ses); add_bands(P)
    globals()['PP'] = {ses: P}
    return run_s()


def replay(ses):
    b = session_steps(ses); n = len(b)
    tt = np.array([int(x.timestamp()) for x in b.ts]); ends = tt + 120
    seen, final, events = {}, {}, []
    for t in range(16, n):
        t_end = int(ends[t]) if t < n - 1 else int(ends[t]) + 3600
        nx = FULLDF[(FULLDF.time >= t_end)]
        nxt = nx.iloc[0] if (t < n - 1 and len(nx)) else None
        if t < n - 1:                                               # bars of the view: 0..t real, t+1 = stub (next open)
            assert int(nxt.time) // 120 * 120 == tt[t + 1], (ses, t)
        T = view(ses, t_end, nxt)
        if not len(T): continue
        T['ient'] = [int(pd.Timestamp(x).timestamp()) for x in T.entry]; T['iex'] = [int(pd.Timestamp(x).timestamp()) for x in T.exit]
        last_real = tt[t]
        for _, r in T.iterrows():
            key = (r.session, r.ient, r.side, r.setup)
            if r.ient > last_real + 120: continue
            if key not in seen:                                     # the bot opens this trade now
                seen[key] = t; events.append(dict(session=ses, step=b.ts[t], what='ENTER', setup=r.setup, side=r.side, e=r.e, stop=r.stop, tgt=r.tgt, mnq=r.mnq,
                                                  on_time=r.ient == (tt[t + 1] if t < n - 1 else -1)))
            if r.iex <= last_real and key not in final:             # the bot closes it now (exit bar is a real bar)
                final[key] = r.to_dict(); final[key]['exit_decided_at'] = str(b.ts[t]); final[key]['entry_seen_at'] = str(b.ts[seen[key]])
    return seen, final, events


if __name__ == '__main__':
    ses = ARGS[1]
    t0 = time.time(); seen, final, events = replay(ses)
    pickle.dump((seen, final, events), open(f'live/replay_out/{ses}.pkl', 'wb'))
    print(ses, len(final), 'trades', round(time.time() - t0), 's', flush=True)
