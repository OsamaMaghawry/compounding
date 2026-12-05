"""Three ideas from the September deep-dive, tested on all 63 sessions (base = frozen model + no first 30 min):
1. SHORT-TERM TREND for calm days (VIX < 18) instead of Alton:
   UP if the previous session closed above its own VWAP AND above the close two sessions before it; DOWN = mirror;
   otherwise NEUTRAL (both sides allowed).  Prices before the Sep 15 roll are shifted +297 pts to the Dec contract.
2. ABSORPTION setup (long; short = mirror): over the last 5 two-minute bars the delta is strongly negative
   (<= -2 x the usual size of a 5-bar delta in this session, measured on the previous 60 bars) but price did NOT fall
   (close >= close 5 bars ago) -> sellers are being absorbed by passive buyers -> buy next open,
   stop under the 5-bar low - 0.1 ATR (0.3-1.5 ATR), target the next line >= 1R (max 4R) else 2R, same active exits.
3. NO OVERNIGHT trading when VIX < 18."""
import os
exec(open('orderflow_regime.py').read().rsplit("if __name__ == '__main__'", 1)[0])

# --- 1. short-term trend per session
x = pd.read_csv(FLOW := os.environ['FLOW_DATA'], usecols=['ts', 'c', 'v']); tt = pd.to_datetime(x.ts, utc=True).dt.tz_convert('America/New_York')
x['ses'] = (tt + pd.Timedelta(hours=6)).dt.strftime('%Y-%m-%d'); x['hm'] = tt.dt.hour * 60 + tt.dt.minute
x.loc[tt < pd.Timestamp('2026-09-15 20:00', tz='America/New_York'), 'c'] += 297.0
x = x[pd.to_datetime(x.ses).dt.dayofweek < 5]
sd = x.groupby('ses').apply(lambda g: pd.Series(dict(close=g.c[g.hm <= 960].iloc[-1] if (g.hm <= 960).any() else g.c.iloc[-1],
                                                    vwap=(g.c * g.v).sum() / g.v.sum())))
sd = sd[sd.index.isin(sorted(set(x.ses)))]
STT = {}
for s in DAYS:
    prev = sd[sd.index < s]
    if len(prev) < 3: STT[s] = 0; continue
    p, p2 = prev.iloc[-1], prev.iloc[-3]
    STT[s] = 1 if (p.close > p.vwap and p.close > p2.close) else -1 if (p.close < p.vwap and p.close < p2.close) else 0


# --- 2. absorption setups
def absorb_setups(P):
    b = P['b']; o, h, l, c, w, n = b.o.values, b.h.values, b.l.values, b.c.values, b.atr.values, len(b)
    dl = (b.cc - b.co).values; d5 = pd.Series(dl).rolling(5).sum().values
    sd5 = pd.Series(d5).shift(5).rolling(60, min_periods=20).std().values
    A, SD = P['A'], P['SD']; out, last = [], -99
    for u in range(30, n - 1):
        if not (np.isfinite(sd5[u]) and np.isfinite(w[u]) and np.isfinite(A[u]) and np.isfinite(SD[u])) or u - last < 5: continue
        for d in (1, -1):                                   # d=+1: heavy selling absorbed -> buy
            if d5[u] * d > -2 * sd5[u]: continue
            if (c[u] - c[u - 5]) * d < 0: continue
            ext = l[u - 4:u + 1].min() if d == 1 else h[u - 4:u + 1].max()
            e = o[u + 1]; stop = ext - d * .1 * w[u]; risk = (e - stop) * d
            if not (.3 * w[u] <= risk <= 1.5 * w[u]): continue
            lines = [A[u] + k * SD[u] for k in (-2, -1, 0, 1, 2)]
            ahead = sorted([(y - e) * d for y in lines if (y - e) * d >= risk]); tg = min(ahead[0], 4 * risk) if ahead else 2 * risk
            out.append(dict(setup='ABSORB', i=u + 1, side=d, e=e, stop=stop, risk=risk, atr=w[u], tgt=e + d * tg, conf='absorbed sellers' if d == 1 else 'absorbed buyers'))
            last = u
    return out


_pf = pushfail_setups
def with_absorb(on, only=False):
    globals()['pushfail_setups'] = (lambda P, big: (([] if only else _pf(P, big)) + absorb_setups(P))) if on else _pf
    if only: globals()['knife_setups'] = lambda P: []
_kn = knife_setups


def run_ctx(PP, calm, absorb=False, only_absorb=False, th=18):
    with_absorb(absorb or only_absorb, only_absorb)
    def ok(ses, s):
        if VIX[ses] >= th: return True
        night = not PP[ses]['ny'][s['i']]
        if calm == 'NONE': return True
        if calm == 'NO_NIGHT': return not night
        if calm == 'ALTON': return s['side'] == REG[ses]
        if calm == 'STT': return STT[ses] == 0 or s['side'] == STT[ses]
        if calm == 'STT_NO_NIGHT': return not night and (STT[ses] == 0 or s['side'] == STT[ses])
    t = run3(PP, OPEN=True, FILTER=ok)
    globals()['pushfail_setups'] = _pf; globals()['knife_setups'] = _kn
    t['vix'] = t.session.map(VIX); t['stt'] = t.session.map(STT)
    return t


if __name__ == '__main__':
    PP = {ses: prep(ses) for ses in DAYS}
    for P in PP.values(): add_bands(P)
    print('short-term trend, September:', {k: STT[k] for k in DAYS if k <= '2026-10-01'})
    print('short-term trend, Oct-Dec  :', ''.join({1: '+', -1: '-', 0: '.'}[STT[k]] for k in DAYS if k > '2026-10-01'))
    ph = {'Sep 8-11 range': ('2026-09-08', '2026-09-11'), 'Sep 18-24 rally': ('2026-09-18', '2026-09-24'), 'Sep 25-Oct 1 chop': ('2026-09-25', '2026-10-01')}
    res = []
    for name, kw in (('base (no calm rule)', dict(calm='NONE')), ('calm: only with Alton', dict(calm='ALTON')),
                     ('calm: no overnight', dict(calm='NO_NIGHT')), ('calm: only with short-term trend', dict(calm='STT')),
                     ('calm: short-term trend + no overnight', dict(calm='STT_NO_NIGHT')),
                     ('ABSORPTION alone', dict(calm='NONE', only_absorb=True)), ('base + ABSORPTION', dict(calm='NONE', absorb=True)),
                     ('calm: STT + no overnight + ABSORPTION', dict(calm='STT_NO_NIGHT', absorb=True))):
        t = run_ctx(PP, **kw); t.to_csv(f'{OUT}ctx_{name.replace(" ", "_").replace(":", "").replace("+", "plus")}_trades.csv', index=False)
        x_ = t.assign(ent=pd.to_datetime(t.entry, utc=True)).sort_values('ent'); e = x_.usd.cumsum()
        g = lambda a, b_: round(x_.usd[(x_.session >= a) & (x_.session <= b_)].sum())
        r = dict(model=name, trades=len(x_), win=f'{(x_.usd > 0).mean():.0%}', usd=round(x_.usd.sum()), nq_usd=round(x_.usd.sum() * 10),
                 max_dd=round((e.cummax().clip(lower=0) - e).max()), ny=round(x_.usd[x_.book == 'NY'].sum()), overnight=round(x_.usd[x_.book == 'overnight'].sum()),
                 calm_days=round(x_.usd[x_.vix < 18].sum()), sep=g('2026-09-01', '2026-10-01'), **{k: g(*v) for k, v in ph.items()},
                 oct=g('2026-10-02', '2026-10-31'), nov=g('2026-11-01', '2026-11-30'), dec=g('2026-12-01', '2026-12-31'))
        if 'ABSORB' in set(t.setup): r['absorb_trades'] = int((t.setup == 'ABSORB').sum()); r['absorb_usd'] = round(t.usd[t.setup == 'ABSORB'].sum())
        res.append(r)
    r = pd.DataFrame(res); r.to_csv(OUT + 'context_summary.csv', index=False)
    pd.set_option('display.width', 330); print(r.to_string(index=False))


# --- 2b. absorption as a VETO instead of a setup: don't sell into absorbed selling (don't buy into absorbed buying)
def absorb_flags(P):
    b = P['b']; c = b.c.values; dl = (b.cc - b.co).values; d5 = pd.Series(dl).rolling(5).sum().values
    sd5 = pd.Series(d5).shift(5).rolling(60, min_periods=20).std().values
    up = np.nan_to_num(d5 <= -2 * sd5) & (c >= np.r_[np.full(5, np.nan), c[:-5]])     # sellers absorbed -> bullish
    dn = np.nan_to_num(d5 >= 2 * sd5) & (c <= np.r_[np.full(5, np.nan), c[:-5]])      # buyers absorbed -> bearish
    return up, dn


def run_veto(PP, calm_no_night=True, th=18, look=10):
    F = {s: absorb_flags(P) for s, P in PP.items()}
    def ok(ses, s):
        if calm_no_night and VIX[ses] < th and not PP[ses]['ny'][s['i']]: return False
        up, dn = F[ses]; k = s['i'] - 1; win = slice(max(0, k - look + 1), k + 1)
        if s['side'] == -1 and up[win].any(): return False
        if s['side'] == 1 and dn[win].any(): return False
        return True
    t = run3(PP, OPEN=True, FILTER=ok); t['vix'] = t.session.map(VIX); return t


if __name__ == '__main__':
    res = []
    for name, kw in (('absorption veto', dict(calm_no_night=False)), ('calm: no overnight + absorption veto', dict(calm_no_night=True))):
        t = run_veto(PP, **kw); t.to_csv(f'{OUT}ctx_{name.replace(" ", "_").replace(":", "").replace("+", "plus")}_trades.csv', index=False)
        x_ = t.assign(ent=pd.to_datetime(t.entry, utc=True)).sort_values('ent'); e = x_.usd.cumsum()
        g = lambda a, b_: round(x_.usd[(x_.session >= a) & (x_.session <= b_)].sum())
        res.append(dict(model=name, trades=len(x_), win=f'{(x_.usd > 0).mean():.0%}', usd=round(x_.usd.sum()), nq_usd=round(x_.usd.sum() * 10),
                        max_dd=round((e.cummax().clip(lower=0) - e).max()), ny=round(x_.usd[x_.book == 'NY'].sum()), overnight=round(x_.usd[x_.book == 'overnight'].sum()),
                        calm_days=round(x_.usd[x_.vix < 18].sum()), sep=g('2026-09-01', '2026-10-01'), **{k: g(*v) for k, v in ph.items()},
                        oct=g('2026-10-02', '2026-10-31'), nov=g('2026-11-01', '2026-11-30'), dec=g('2026-12-01', '2026-12-31')))
    r2 = pd.DataFrame(res); pd.concat([r, r2]).to_csv(OUT + 'context_summary.csv', index=False); print(r2.to_string(index=False))
