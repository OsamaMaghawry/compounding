"""Delta-trend-first model (the user's rules, Dec 7):
PRIORITY = the trend of the cumulative delta (swing HH/HL = up, LH/LL = down).
TREND (main trade, with the delta):  delta trend UP, price above VWAP, price pulled back and printed a HIGHER LOW (price swing),
  then the bar closes above the previous bar's high with a green delta candle -> buy next open.  Stop under the pull-back low
  - 0.1 ATR.  No target: held until the order flow weakens (delta trend turns / weakness), stop, or the session end.  Short = mirror.
KNIFE (opportunity from mispricing, against the move): price ran >= X ATR (2 / 3 / 4) in one leg, the high is the top of the
  area (nothing higher to the left in the session, equal = ok), THEN price starts to turn - a LOWER HIGH or a break of the last
  swing low - while the delta is getting weak (delta trend no longer up + red delta candle).  Sell next open, stop above the top
  + 0.1 ATR, target VWAP (or 2R if VWAP is closer than 1R).  Long = mirror.
No fixed big-lot counts anywhere.  Same engine as struct_00 (one trade at a time, $250 risk, 0.75 pt cost, no first 30 min,
VIX<18: no overnight, 3 losses = done for the day).  June 8 - Dec 4 2026."""
import os, sys
os.chdir('/home/user/compounding'); sys.path.insert(0, '/home/user/compounding'); sys.argv = ['x']
JUN = ['2026-06-08', '2026-06-09', '2026-06-10', '2026-06-11', '2026-06-12', '2026-06-15', '2026-06-16', '2026-06-17', '2026-06-18',
       '2026-06-22', '2026-06-23', '2026-06-24', '2026-06-25', '2026-06-26', '2026-06-29', '2026-06-30']
exec(open('orderflow_july_oos.py').read().split('\n')[6] + '\n' + open('orderflow_july_oos.py').read().split('\n')[7])
SRC = open('orderflow_structure_layer.py').read().split("\nif __name__ == '__main__'")[0]
SRC = SRC.replace("nq_flow_1m_ext2.csv.gz", "nq_flow_1m_ext4.csv.gz").replace("os.environ['OOS_DAYS'] = ','.join(AUG + SEP + REST)", "os.environ['OOS_DAYS'] = ','.join(JUN + JUL + AUG + SEP + REST)")
exec(SRC)
OUTT = 'results/atr_band/delta_trend/'; os.makedirs(OUTT, exist_ok=True)
_kn_old, _pf_old = knife_setups, _pf0


def trend_setups(P):
    b, st, A = P['b'], P['st'], P['A']; o, h, l, c, co, cc, w, n = b.o.values, b.h.values, b.l.values, b.c.values, b.co.values, b.cc.values, b.atr.values, len(b)
    dtr, HL, LH = st['dtr'], st['pnewHL'], st['pnewLH']; out = []; used = set()
    for u in range(10, n - 1):
        if not (np.isfinite(A[u]) and np.isfinite(w[u])): continue
        for d in (1, -1):
            if dtr[u] != d or (c[u] - A[u]) * d <= 0: continue
            if TX['ptr'] and st['ptr'][u] != d: continue
            sw = HL if d == 1 else LH
            js = [j for j in range(u - 5, u + 1) if sw[j]]
            if not js: continue
            j = js[-1]
            if (j, d) in used: continue
            if not ((c[u] - (h[u - 1] if d == 1 else l[u - 1])) * d > 0 and (cc[u] - co[u]) * d > 0): continue
            pb = l[u - 6:u + 1].min() if d == 1 else h[u - 6:u + 1].max()
            e = o[u + 1]; stop = pb - d * .1 * w[u]; risk = (e - stop) * d
            if not (.3 * w[u] <= risk <= 2 * w[u]): continue
            used.add((j, d))
            out.append(dict(setup='TREND', i=u + 1, side=d, e=e, stop=stop, risk=risk, atr=w[u], tgt=(e + d * TX['tgt'] * risk) if TX['tgt'] else None, conf='delta trend + higher low' if d == 1 else 'delta trend + lower high'))
    return out


KX = dict(mult=3.0, left=True)
TX = dict(tgt=None, ptr=False)


def knife2_setups(P):
    b, st, A = P['b'], P['st'], P['A']; o, h, l, c, co, cc, w, n = b.o.values, b.h.values, b.l.values, b.c.values, b.co.values, b.cc.values, b.atr.values, len(b)
    dtr, HL, LH = st['dtr'], st['pnewHL'], st['pnewLH']; out = []; used = set()
    for u in range(20, n - 1):
        if not (np.isfinite(A[u]) and np.isfinite(w[u])): continue
        for d in (-1, 1):                                   # d = trade side; the run went the other way
            seg = slice(u - 10, u + 1)
            k = u - 10 + (int(np.argmax(h[seg])) if d == -1 else int(np.argmin(l[seg]))); X = h[k] if d == -1 else l[k]
            if k >= u or (k, d) in used: continue
            a0 = max(0, k - 40); S0 = l[a0:k + 1].min() if d == -1 else h[a0:k + 1].max()
            if abs(X - S0) < KX['mult'] * w[u]: continue                                          # the run: >= X ATR in one leg
            if KX['left'] and ((h[:k].max() > X + .25 * w[u]) if d == -1 else (l[:k].min() < X - .25 * w[u])): continue   # top of the area
            brk = (u - k > 1) and ((c[u] < l[k + 1:u].min()) if d == -1 else (c[u] > h[k + 1:u].max()))
            turn = bool(np.any((LH if d == -1 else HL)[k + 1:u + 1])) or brk
            weak = dtr[u] != -d and (cc[u] - co[u]) * d > 0                                        # delta no longer with the run + candle turned
            if not (turn and weak): continue
            e = o[u + 1]; stop = X - d * .1 * w[u]; risk = (stop - e) * -d
            if not (.3 * w[u] <= risk <= 2.5 * w[u]): continue
            tg = (A[u] - e) * d; tgt = A[u] if tg >= risk else e + d * 2 * risk
            used.add((k, d))
            out.append(dict(setup='KNIFE2', i=u + 1, side=d, e=e, stop=stop, risk=risk, atr=w[u], tgt=tgt, conf=f'{abs(X - S0) / w[u]:.1f} ATR run, turn + delta weak'))
    return out


USE = dict(trend=True, knife=True, pf='none')


def knife_setups(P):
    return (trend_setups(P) if USE['trend'] else []) + (knife2_setups(P) if USE['knife'] else [])


def pushfail_setups(P, big=100):
    if USE['pf'] == 'none': return []
    out = _pf_old(P, big)
    if USE['pf'] == 'with': out = [s for s in out if P['st']['dtr'][s['i'] - 1] == s['side']]
    return out


def stats(t, name):
    x = t.assign(ent=pd.to_datetime(t.entry, utc=True)).sort_values('ent'); e = x.usd.cumsum()
    r = dict(model=name, trades=len(x), win=f'{(x.usd > 0).mean():.0%}' if len(x) else '-', usd=round(x.usd.sum()), max_dd=round((e.cummax().clip(lower=0) - e).max()) if len(x) else 0)
    for m, p in (('Jun', '2026-06'), ('Jul', '2026-07'), ('Aug', '2026-08'), ('Sep', '2026-09'), ('Oct', '2026-10'), ('Nov', '2026-11'), ('Dec', '2026-12')):
        r[m] = round(x.usd[x.session.str.startswith(p)].sum())
    for sname in ('TREND', 'KNIFE2', 'PUSHFAIL'):
        z = x[x.setup == sname]
        if len(z): r[sname] = f'{len(z)} / {round(z.usd.sum()):+}'
    return r


if __name__ == '__main__':
    PP = {ses: prep(ses) for ses in DAYS}
    for P in PP.values(): add_bands(P); structure(P)
    CFG = dict(loc=False, cap=False, sexit=False, calm_night=True)
    runs = [('TREND only (with the delta)', dict(trend=True, knife=False, pf='none'), 3.0),
            ('TREND only, target 2R', dict(trend=True, knife=False, pf='none', tx=dict(tgt=2.0, ptr=False)), 3.0),
            ('TREND only, price trend also up, target 2R', dict(trend=True, knife=False, pf='none', tx=dict(tgt=2.0, ptr=True)), 3.0),
            ('KNIFE only, run >= 2 ATR', dict(trend=False, knife=True, pf='none'), 2.0),
            ('KNIFE only, run >= 3 ATR', dict(trend=False, knife=True, pf='none'), 3.0),
            ('KNIFE only, run >= 4 ATR', dict(trend=False, knife=True, pf='none'), 4.0),
            ('TREND + KNIFE 3 ATR', dict(trend=True, knife=True, pf='none'), 3.0),
            ('TREND + KNIFE 3 ATR + PUSHFAIL with delta only', dict(trend=True, knife=True, pf='with'), 3.0),
            ('PUSHFAIL with delta only', dict(trend=False, knife=False, pf='with'), 3.0)]
    res = []
    for name, u_, mult in runs:
        TX.update(u_.pop('tx', dict(tgt=None, ptr=False))); USE.update(u_); KX['mult'] = mult
        t = run_s(); t['vix'] = t.session.map(VIX); t.to_csv(OUTT + f'trades_{len(res)}.csv', index=False)
        r = stats(t, name); res.append(r); print(r, flush=True)
    base = pd.read_csv('results/atr_band/knife_true/trades_0.csv'); res.insert(0, stats(base, 'current model (struct_00)'))
    R_ = pd.DataFrame(res).fillna(''); R_.to_csv(OUTT + 'summary.csv', index=False); pd.set_option('display.width', 320); print(R_.to_string(index=False))
