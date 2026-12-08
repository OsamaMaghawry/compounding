"""Fair-price fade, CHALLENGE version (user, Dec 8): only the session opens (TOKYO / LONDON / NY, first 90 min) and the news
releases that came IN LINE with the forecast (results/fair_price/news_calendar.csv).  Surprises are not traded.
Goal = pass the challenge: high win rate, bank profits early, no single day carrying the result (consistency).
Entry = fair_price.py: stretch >= K ATR from the fair price, then a 1-min candle turns back with its delta -> next open.
Stop beyond the stretch extreme + 0.25 ATR; trade only if the full way back to fair pays >= 1 x risk.
EXITS (profit taking)
  fair      : all out at the fair price (the old exit)
  frac:f    : all out after f of the way back to fair (0.5 / 0.75)
  R:x       : all out at x R (0.5 / 0.75 / 1.0)
  scale:f   : half out after f of the way back, stop to breakeven, the rest to fair
Tuning = Jun 1 - Oct 23 2026 (Tokyo 20:00 ET).  Check = Nov 2 - Dec 4 2026 (Tokyo 19:00 ET), not used for any choice."""
import itertools, os, sys, numpy as np, pandas as pd
os.environ.setdefault('CAL', '1')
import fair_price as FP
OUT = 'results/fair_price/challenge/'; os.makedirs(OUT, exist_ok=True)
o, h, l, c, dl, atr, ts, TPV, V = FP.o, FP.h, FP.l, FP.c, FP.dl, FP.atr, FP.ts, FP.TPV, FP.V


def run(W, fair, K, ex, maxn=1, entry='turn', buf=.25, min_rr=1.0, cap=None):
    rows = []
    mode, par = (ex.split(':') + [None])[:2]; par = float(par) if par else None
    for name, i0, L in W:
        a = atr[i0]
        if not np.isfinite(a): continue
        fp = o[i0] if fair == 'open' else TPV[max(0, i0 - 60):i0].sum() / max(V[i0 - 60:i0].sum(), 1)
        end, tend = min(i0 + L, len(o) - 1), min(i0 + L + 60, len(o) - 1)
        cd = np.cumsum(dl[i0:tend + 1]); u = i0; n = 0
        while u < end and n < maxn:
            sig = None
            for d in (-1, 1):
                ext = fp - d * K * a
                if not ((h[u] >= ext) if d == -1 else (l[u] <= ext)): continue
                turn = ((c[u] < o[u]) if d == -1 else (c[u] > o[u])) and dl[u] * d > 0
                if entry == 'div' and turn:
                    k_ = i0 + int(np.argmax(h[i0:u + 1]) if d == -1 else np.argmin(l[i0:u + 1]))
                    if k_ > i0: turn = (cd[k_ - i0] < cd[:k_ - i0].max()) if d == -1 else (cd[k_ - i0] > cd[:k_ - i0].min())
                if turn and u + 1 < tend: sig = (d, o[u + 1], u + 1); break
            if sig is None: u += 1; continue
            d, e, ei = sig
            X = h[i0:ei + 1].max() if d == -1 else l[i0:ei + 1].min()
            rew = (fp - e) * d; st = X - d * buf * a; risk = (e - st) * d
            if cap and risk > cap * a: u = ei + 1; continue
            if rew <= .2 * a or risk <= 0 or rew < min_rr * risk: u = ei + 1; continue
            if mode == 'fair': legs = [(1.0, fp)]
            elif mode == 'frac': legs = [(1.0, e + d * par * rew)]
            elif mode == 'R': legs = [(1.0, e + d * par * risk)]
            else: legs = [(.5, e + d * par * rew), (.5, fp)]
            got = 0.0; left = 1.0; stop = st; why = []; v = tend
            for v in range(ei, tend + 1):
                if (h[v] >= stop) if d == -1 else (l[v] <= stop):              # stop first if both in one bar (conservative)
                    px = stop if (o[v] - stop) * d > 0 or v == ei else o[v]; got += left * (px - e) * d
                    why.append('BE' if stop == e else 'stop'); left = 0; break
                for k_, (sz, tp) in enumerate(list(legs)):
                    if (l[v] <= tp) if d == -1 else (h[v] >= tp):
                        px = tp if (o[v] - tp) * d < 0 or v == ei else o[v]; got += sz * (px - e) * d; left -= sz; legs.remove((sz, tp)); why.append('tp')
                        if mode == 'scale': stop = e
                if left <= 1e-9: break
            if left > 1e-9: got += left * (c[v] - e) * d; why.append('time')
            R = (got - FP.COST) / risk
            rows.append(dict(session=name, day=str(ts[i0].date()), entry=ts[ei], exit=ts[v], side=d, e=e, fair=fp, stop=st, risk=risk, R=R, usd=R * FP.RISK, why='+'.join(why)))
            n += 1; u = v + 1
    return pd.DataFrame(rows)


def stats(t, months):
    if not len(t): return dict(trades=0)
    t = t.sort_values('entry'); e = t.usd.cumsum(); dd = (e.cummax().clip(lower=0) - e).max(); tot = t.usd.sum()
    byday = t.groupby(t.entry.dt.date).usd.sum(); mo = t.entry.dt.strftime('%m')
    r = dict(trades=len(t), win=round((t.R > 0).mean() * 100), avgR=round(t.R.mean(), 2), usd=round(tot), max_dd=round(dd), ret_dd=round(tot / max(dd, 1), 2),
             pf=round(t.usd[t.usd > 0].sum() / max(-t.usd[t.usd < 0].sum(), 1), 2), best_day=f'{byday.max() / tot:.0%}' if tot > 0 else '-',
             win_days=f'{(byday > 0).mean():.0%}', without_top3=round(tot - t.nlargest(3, 'usd').usd.sum()))
    for m in months: r[m] = round(t.usd[mo == m].sum())
    for s in ('TOKYO', 'LONDON', 'NY', 'NEWS_INLINE'):
        z = t[t.session == s]; r[s] = f'{len(z)}/{round(z.R.gt(0).mean() * 100) if len(z) else 0}%/{round(z.usd.sum()):+}'
    return r


SESSIONS = {'all4': ('TOKYO', 'LONDON', 'NY', 'NEWS_INLINE'), 'TK+NY+news': ('TOKYO', 'NY', 'NEWS_INLINE'), 'TK+news': ('TOKYO', 'NEWS_INLINE')}
EXITS = ['fair', 'frac:0.5', 'frac:0.75', 'R:0.5', 'R:0.75', 'R:1.0', 'scale:0.5']

if __name__ == '__main__':
    tag = os.environ.get('TAG', 'tune'); months = ('06', '07', '08', '09', '10') if tag == 'tune' else ('11', '12')
    W = FP.windows(); res = []
    for (sn, ss), fair, K, entry, ex, mx in itertools.product(SESSIONS.items(), ('open', 'pre60'), (1.5, 2.0), ('turn', 'div'), EXITS, (1, 2)):
        t = run([w for w in W if w[0] in ss], fair, K, ex, mx, entry)
        r = dict(sessions=sn, fair=fair, K=K, entry=entry, exit=ex, per_window=mx); r.update(stats(t, months)); res.append(r)
    R_ = pd.DataFrame(res); R_.to_csv(OUT + f'grid_{tag}.csv', index=False); pd.set_option('display.width', 300)
    print(R_.groupby('exit')[['win', 'usd', 'max_dd', 'ret_dd']].median())
    print(R_.groupby('sessions')[['win', 'usd', 'max_dd', 'ret_dd']].median())
    print(R_[R_.win >= 55].sort_values('ret_dd', ascending=False).head(20).to_string(index=False))
