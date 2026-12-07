"""KNIFE redefined (the user's rule): a knife short is taken only at the TOP of the move - the 3-bar high must be the highest
price of the area (last N 2-min bars), i.e. extremely overbought; mirror for longs (the lowest low of the area).
Variant 'price+delta': the cumulative delta must also be at its extreme of the area (within the top 25% of its range for a
short: buyers exhausted at the high), so a knife is never taken after price and delta have already corrected.
Everything else (struct_00: PUSHFAIL, REVERSE, sizes, exits, VIX, no first 30 min) is unchanged.  Jun 8 - Dec 4 2026."""
import os, sys
os.chdir('/home/user/compounding'); sys.path.insert(0, '/home/user/compounding'); sys.argv = ['x']
JUN = ['2026-06-08', '2026-06-09', '2026-06-10', '2026-06-11', '2026-06-12', '2026-06-15', '2026-06-16', '2026-06-17', '2026-06-18',
       '2026-06-22', '2026-06-23', '2026-06-24', '2026-06-25', '2026-06-26', '2026-06-29', '2026-06-30']
exec(open('orderflow_july_oos.py').read().split('\n')[6] + '\n' + open('orderflow_july_oos.py').read().split('\n')[7])
SRC = open('orderflow_structure_layer.py').read().split("\nif __name__ == '__main__'")[0]
SRC = SRC.replace("nq_flow_1m_ext2.csv.gz", "nq_flow_1m_ext4.csv.gz").replace("os.environ['OOS_DAYS'] = ','.join(AUG + SEP + REST)", "os.environ['OOS_DAYS'] = ','.join(JUN + JUL + AUG + SEP + REST)")
exec(SRC)
OUT2 = 'results/atr_band/knife_true/v2_'; os.makedirs('results/atr_band/knife_true/', exist_ok=True)
_kn_base = knife_setups
MODE = dict(n=0, delta=False, tol=0.0)


def is_top(P, s):
    b = P['b']; t = s['i'] - 1; d = s['side']; N = MODE['n']; a = max(0, t - N + 1)
    h, l, ch, cl = b.h.values, b.l.values, b.ch.values, b.cl.values
    s3 = slice(t - 2, t + 1)
    tol = MODE['tol'] * s['atr']; a = 0 if N >= 9999 else a              # N >= 9999: everything to the left in the session
    if d == -1: ok = h[s3].max() >= h[a:t + 1].max() - tol        # nothing to the LEFT higher than the knife high (equal = double top ok)
    else: ok = l[s3].min() <= l[a:t + 1].min() + tol
    if ok and MODE['delta']:
        hi, lo = ch[a:t + 1].max(), cl[a:t + 1].min(); rg = max(hi - lo, 1e-9)
        ok = (ch[s3].max() >= hi - .25 * rg) if d == -1 else (cl[s3].min() <= lo + .25 * rg)
    return ok


def knife_setups(P):
    out = _kn_base(P)
    return out if MODE['n'] == 0 else [s for s in out if is_top(P, s)]


PP = {ses: prep(ses) for ses in DAYS}
for P in PP.values(): add_bands(P); structure(P)
CFG = dict(loc=False, cap=False, sexit=False, calm_night=True)
MON = [('Jun', '2026-06'), ('Jul', '2026-07'), ('Aug', '2026-08'), ('Sep', '2026-09'), ('Oct', '2026-10'), ('Nov', '2026-11'), ('Dec', '2026-12')]
res = []
for name, n, dl, tol in (('current model (old knife)', 0, False, 0), ('left empty/equal: 60 min', 30, False, .25), ('left empty/equal: 2 hours', 60, False, .25),
                         ('left empty/equal: whole session', 9999, False, .25), ('left empty/equal: 2 hours + delta extreme', 60, True, .25),
                         ('left empty/equal: whole session + delta extreme', 9999, True, .25)):
    MODE.update(n=n, delta=dl, tol=tol)
    t = run_s(); t['vix'] = t.session.map(VIX); t.to_csv(OUT2 + f'trades_{len(res)}.csv', index=False)
    x = t.assign(ent=pd.to_datetime(t.entry, utc=True)).sort_values('ent'); e = x.usd.cumsum(); k = x[x.setup == 'KNIFE']
    r = dict(model=name, trades=len(x), win=f'{(x.usd > 0).mean():.0%}', usd=round(x.usd.sum()), max_dd=round((e.cummax().clip(lower=0) - e).max()),
             knife_n=len(k), knife_usd=round(k.usd.sum()), knife_win=f'{(k.usd > 0).mean():.0%}' if len(k) else '-')
    for m, p in MON: r[m] = round(x.usd[x.session.str.startswith(p)].sum())
    res.append(r); print(r, flush=True)
R_ = pd.DataFrame(res); R_.to_csv(OUT2 + 'summary.csv', index=False); pd.set_option('display.width', 300); print(R_.to_string(index=False))
# which old knives fail the new rule (60-min extreme + delta extreme)
MODE.update(n=60, delta=False, tol=.25); old = pd.read_csv(OUT2 + 'trades_0.csv'); old = old[old.setup == 'KNIFE'].copy()
def chk(r):
    P = PP[r.session]; i = int(np.nonzero((P['b'].ts == pd.Timestamp(r.entry)).values)[0][0]); return is_top(P, dict(i=i, side=int(r.side)))
old['true_knife'] = old.apply(chk, axis=1); old.to_csv(OUT2 + 'old_knives_checked.csv', index=False)
print('old knives', len(old), 'pass', int(old.true_knife.sum()), 'usd pass', round(old.usd[old.true_knife].sum()), 'usd fail', round(old.usd[~old.true_knife].sum()))
