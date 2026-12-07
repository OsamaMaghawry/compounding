"""EMA trend model - RUNNER exits (ride the whole trend) and drawdown control.  Entries = ema_trend_model.py (price + delta EMAs
agree, VWAP / hit-hard location, pull-back to the EMA, activity filter), 2-minute bars, Jun 8 - Dec 4 2026, NY 10:00-15:58.
Results in R (1R = $250 risk, fractional size so every trade risks exactly $250; 0.75 pt cost per contract included).
EXITS
  2R        : all out at 2R (the old exit, for comparison)
  run:X     : no target, the whole position rides until rule X ends the trend
  split:X   : half out at 2R, stop on the other half moves to breakeven, that half rides until rule X
  rules X   : cross = price fast EMA crosses back under the slow EMA
              both  = price AND delta fast EMAs both cross back (trend over on both)
              slow  = a bar closes back under the slow EMA
              ch3   = trailing stop 3 ATR under the highest high since entry (chandelier)
DRAWDOWN CONTROL
  stop cap  : skip the trade if the stop is wider than 1.5 ATR (vs 3 ATR before)
  day limit : stop trading for the day after 2 losing trades"""
import itertools, os, numpy as np, pandas as pd
from ema_trend_model import bars, ema, TEST
OUT = 'results/atr_band/ema_runner/'
END = 958; os.makedirs(OUT, exist_ok=True)


def run(B, fast, slow, loc, pb, act, ex, cap, daylim):
    rows = []
    for day, S in B[B.day.isin(TEST)].groupby('day'):
        S = S.reset_index(drop=True)
        o, h, l, c, A, w, cd, hm = S.o.values, S.h.values, S.l.values, S.c.values, S.vwap.values, S.atr.values, S.cd.values, S.hm.values
        pf, ps = ema(S.c, fast).values, ema(S.c, slow).values; df, ds = ema(S.cd, fast).values, ema(S.cd, slow).values
        f = {'r1.5': 1.5, 'r2': 2.0, 'r2+v': 2.0}[act]; ok_act = S.rng60.values >= f * S.rng60_n.values
        if act == 'r2+v': ok_act &= S.vol60.values >= 1.5 * S.vol60_n.values
        pe = pf if pb == 'fast' else ps
        n = len(S); u = 0; losses = 0
        while u < n - 1:
            if daylim and losses >= 2: break
            if not (600 <= hm[u] < 958) or not np.isfinite(w[u]): u += 1; continue
            sig = 0
            for d in (1, -1):
                if not ((pf[u] - ps[u]) * d > 0 and (df[u] - ds[u]) * d > 0 and ok_act[u]): continue
                above = (c[u] - A[u]) * d > 0 and cd[u] * d > 0
                deep = (S.lo60.values[u] <= A[u] - 3 * w[u]) if d == 1 else (S.hi60.values[u] >= A[u] + 3 * w[u])
                lok = {'above': above, 'deep3': deep, 'above|deep3': above or deep}[loc]
                touch = (l[u] <= pe[u] and c[u] > pe[u]) if d == 1 else (h[u] >= pe[u] and c[u] < pe[u])
                if lok and touch: sig = d; break
            if not sig: u += 1; continue
            d = sig; i = u + 1; e = o[i]
            stop0 = (l[max(0, u - 2):u + 1].min() - .1 * w[u]) if d == 1 else (h[max(0, u - 2):u + 1].max() + .1 * w[u])
            risk = (e - stop0) * d
            if not (.3 * w[u] <= risk <= cap * w[u]): u += 1; continue
            mode, rule = (ex.split(':') + [''])[:2]
            legs = {'T': .5, 'R': .5} if mode == 'split' else {'R': 1.0} if mode == 'run' else {'T': 1.0}
            stop = stop0; tgt = e + d * 2 * risk; got = 0.0; ext = e; v = i; why = []
            while legs and v < n:
                if (l[v] <= stop) if d == 1 else (h[v] >= stop):
                    px = stop if (o[v] - stop) * d > 0 else o[v]
                    for k_ in list(legs): got += legs.pop(k_) * (px - e) * d
                    why.append('stop' if (px - e) * d < 0 else 'trail/BE'); break
                if 'T' in legs and ((h[v] >= tgt) if d == 1 else (l[v] <= tgt)):
                    px = tgt if (tgt - o[v]) * d > 0 else o[v]; got += legs.pop('T') * (px - e) * d; why.append('2R')
                    if mode == 'split': stop = e if (stop - e) * d < 0 else stop
                    if not legs: break
                ext = max(ext, h[v]) if d == 1 else min(ext, l[v])
                if rule.startswith('ch') or rule == 'tight':
                    if rule == 'tight':                      # tightens as the trend matures (profit in R)
                        gain = (ext - e) * d / risk; m_ = 1.5 if gain < 2 else 1.0 if gain < 4 else .6
                    else: m_ = float(rule[2:])
                    ns = ext - d * m_ * w[v]
                    if (ns - stop) * d > 0: stop = ns
                end = hm[v] >= END or v == n - 1
                trend_over = {'cross': (pf[v] - ps[v]) * d < 0, 'both': (pf[v] - ps[v]) * d < 0 and (df[v] - ds[v]) * d < 0,
                              'slow': (c[v] - ps[v]) * d < 0}.get(rule, False)
                if 'R' in legs and (trend_over or end) and v + 1 < n and not end:
                    got += legs.pop('R') * (o[v + 1] - e) * d; why.append('trend over'); v += 1
                    if not legs: break
                if end:
                    for k_ in list(legs): got += legs.pop(k_) * (c[v] - e) * d
                    why.append('session end'); break
                v += 1
            v = min(v, n - 1)
            R = (got - .75) / risk
            rows.append(dict(day=day, entry=S.ts[i], exit=S.ts[v], side=d, e=e, stop=stop0, risk=risk, R=R, usd=R * 250, why='+'.join(why),
                             mins=(S.ts[v] - S.ts[i]).total_seconds() / 60))
            losses += R < 0; u = v + 1
    return pd.DataFrame(rows)


def stats(t):
    if not len(t): return dict(trades=0)
    t = t.sort_values('entry'); e = t.usd.cumsum(); mo = t.day.str[:7]; dd = (e.cummax().clip(lower=0) - e).max()
    r = dict(trades=len(t), win=f'{(t.R > 0).mean():.0%}', usd=round(t.usd.sum()), max_dd=round(dd), ret_dd=round(t.usd.sum() / max(dd, 1), 2),
             avg_win_R=round(t.R[t.R > 0].mean(), 2), without_top3=round(t.usd.sum() - t.nlargest(3, 'usd').usd.sum()), best_R=round(t.R.max(), 1), months_up=f'{int((t.groupby(mo).usd.sum() > 0).sum())}/7')
    for m in ('06', '07', '08', '09', '10', '11', '12'): r[m] = round(t.usd[mo == f'2026-{m}'].sum())
    return r


if __name__ == '__main__':
    B = bars(2); res = []
    EX = ['2R', 'run:cross', 'run:both', 'run:slow', 'run:ch3', 'split:cross', 'split:both', 'split:slow', 'split:ch3']
    for (fast, slow), loc, pb, act, ex, cap, dl in itertools.product(((3, 9), (5, 20)), ('above', 'deep3', 'above|deep3'), ('fast', 'slow'),
                                                                   ('r1.5', 'r2', 'r2+v'), EX, (3.0, 1.5), (False, True)):
        t = run(B, fast, slow, loc, pb, act, ex, cap, dl)
        r = dict(ema=f'{fast}/{slow}', loc=loc, pullback=pb, activity=act, exit=ex, stop_cap=cap, day_limit=dl); r.update(stats(t)); res.append(r)
        if len(res) % 100 == 0: pd.DataFrame(res).to_csv(OUT + 'grid.csv', index=False); print(len(res), flush=True)
    R_ = pd.DataFrame(res); R_.to_csv(OUT + 'grid.csv', index=False)
    pd.set_option('display.width', 330)
    print(R_.sort_values('ret_dd', ascending=False).head(25).to_string(index=False))
    for col in ('exit', 'stop_cap', 'day_limit', 'activity'): print(R_.groupby(col)[['usd', 'max_dd', 'ret_dd']].median().round(2))
