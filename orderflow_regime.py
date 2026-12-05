"""Market context filters for the order-flow model, all 63 sessions (Sep 8 - Dec 4; roll week Sep 14-17 skipped).
Built on the frozen model + 'no first 30 min' (the one v2 rule that held up on unseen September).
ALTON regime for a session = Alton's direction known BEFORE it opens: the last daily signal with confidence >= 65%
  (Alton's own 65% switch rule), from the previous trading day's close.
  WITH      : only trades in the regime direction (all setups)
  WITH_HALF : with-regime trades at $250 risk, against-regime trades at $125
  REJ_WITH  : rejection (failed push) + follow-ons only with the regime; falling knife both ways
VIX = previous trading day's VIX close.  Calm market = VIX under 17 or under 20 (both shown, not tuned):
  VIXLONG : calm -> longs only        VIXOFF : calm -> no trading        VIXREG : calm -> only with Alton"""
import os
os.environ.setdefault('FLOW_DATA', 'results/orderflow/nq_flow_1m_ext.csv.gz')
SEP = ['2026-09-08', '2026-09-09', '2026-09-10', '2026-09-11', '2026-09-18', '2026-09-21', '2026-09-22', '2026-09-23', '2026-09-24',
       '2026-09-25', '2026-09-28', '2026-09-29', '2026-09-30', '2026-10-01']
exec(open('orderflow_v2.py').read().rsplit("if __name__", 1)[0])
if not os.environ.get('OOS_DAYS'): DAYS = SEP + [d for d in DAYS if d > '2026-10-01']

a = pd.read_csv('results/orderflow/rejection/alton_regime_2026.csv')
a['dir'] = np.where(a.conf >= .65, np.where(a.sig == 'BUY', 1, -1), np.nan); a['dir'] = a.dir.ffill()
REG = {s: int(a[a.d < s].dir.dropna().iloc[-1]) if a[a.d < s].dir.notna().any() else 0 for s in DAYS}
v = pd.read_csv('results/orderflow/rejection/vix_2026.csv')
VIX = {s: float(v[v.date < s].close.iloc[-1]) for s in DAYS}


def run_reg(PP, mode, OPEN=True):
    def ok(ses, x):
        r, vx = REG[ses], VIX[ses]
        if mode in ('NONE', 'WITH_HALF'): return True
        if mode == 'WITH': return x['side'] == r
        if mode == 'REJ_WITH': return x['setup'] == 'KNIFE' or x['side'] == r
        if mode.startswith('VIXLONG'): return vx >= float(mode[7:]) or x['side'] == 1
        if mode.startswith('VIXOFF'): return vx >= float(mode[6:])
        if mode.startswith('VIXREG'): return vx >= float(mode[6:]) or x['side'] == r
    t = run3(PP, OPEN=OPEN, FILTER=ok)
    t['regime'] = t.session.map(lambda s: 'BUY' if REG[s] == 1 else 'SELL'); t['vix'] = t.session.map(VIX)
    if mode == 'WITH_HALF':
        agst = t.side != t.session.map(REG); q = np.maximum(1, np.floor(np.where(agst, 125, 250) / (t.risk * 2)))
        t['mnq'] = q; t['usd'] = (t.pts * 2 * q).round(2)
    return t


if __name__ == '__main__':
    PP = {ses: prep(ses) for ses in DAYS}
    for P in PP.values(): add_bands(P)
    res = []
    for name, mode, opn in (('frozen model', 'NONE', False), ('frozen + no first 30 min', 'NONE', True), ('+ Alton: with regime only', 'WITH', True),
                            ('+ Alton: against regime at half risk', 'WITH_HALF', True), ('+ Alton: rejection with regime, knife both ways', 'REJ_WITH', True),
                            ('+ VIX<17: longs only', 'VIXLONG17', True), ('+ VIX<20: longs only', 'VIXLONG20', True),
                            ('+ VIX<17: no trading', 'VIXOFF17', True), ('+ VIX<20: no trading', 'VIXOFF20', True),
                            ('+ VIX<17: only with Alton', 'VIXREG17', True), ('+ VIX<20: only with Alton', 'VIXREG20', True)):
        t = run_reg(PP, mode, opn); t.to_csv(f'{OUT}regime_{mode}_{int(opn)}_trades.csv', index=False)
        for bk in ('NY', 'overnight', 'both'):
            x = t if bk == 'both' else t[t.book == bk]
            x = x.assign(ent=pd.to_datetime(x.entry, utc=True)).sort_values('ent'); e = x.usd.cumsum()
            m = lambda p: round(x.usd[x.session.str.startswith(p)].sum())
            res.append(dict(model=name, book=bk, trades=len(x), win=f'{(x.usd > 0).mean():.0%}', usd=round(x.usd.sum()), nq_usd=round(x.usd.sum() * 10),
                            max_dd=round((e.cummax().clip(lower=0) - e).max()), sep_unseen=round(x.usd[x.session < '2026-10-02'].sum()),
                            oct=round(x.usd[(x.session >= '2026-10-02') & (x.session < '2026-11-01')].sum()), nov=m('2026-11'), dec=m('2026-12'),
                            alton_BUY_days=round(x.usd[x.regime == 'BUY'].sum()), alton_SELL_days=round(x.usd[x.regime == 'SELL'].sum()),
                            vix_lt17=round(x.usd[x.vix < 17].sum()), vix_17_20=round(x.usd[(x.vix >= 17) & (x.vix < 20)].sum()), vix_ge20=round(x.usd[x.vix >= 20].sum())))
    r = pd.DataFrame(res); r.to_csv(OUT + 'regime_summary.csv', index=False)
    pd.set_option('display.width', 320); print(r.to_string(index=False))
    t = run_reg(PP, 'NONE', True); t['side_'] = np.where(t.side == 1, 'BUY', 'SELL')
    t['vixb'] = pd.cut(t.vix, [0, 17, 20, 99], labels=['<17', '17-20', '>=20'])
    print(t.pivot_table(index=['regime', 'side_'], columns='vixb', values='usd', aggfunc=['count', 'sum'], observed=False).round())
