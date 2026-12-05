"""Fade rule (day moved against the trade + trade goes back toward VWAP, zone of 3+ level kinds, delta confirms) with
runner and next-level targets.  Stop 1.5 ATR from entry; constant $ risk per trade (MNQ = floor($risk / stop$), min 1);
one trade at a time; 3 losses -> day over.  ANAT_TAG='' = NY session 9:30-16:00, '_full' = full Globex 18:00-17:00.
Exits (ATR = 2-min ATR at the signal):
  T1        : target 1 ATR
  RUN_DELTA : half off at 1 ATR, the rest stays until the delta trend turns against (2-min close); stop unchanged
  RUN_DELTA_BE : same, stop to breakeven after the half
  RUN_TRAIL : half off at 1 ATR, the rest trails 1.5 ATR behind the best price
  NEXT      : whole position to the next level in the trade's direction (>= 0.5 ATR away; capped 4 ATR; none -> 1 ATR)
  VWAP      : whole position to VWAP (fade trades point at it; min 0.75, max 4 ATR)
  HALF_NEXT : half at 1 ATR, the rest at the next level (min 1.5 ATR) or the delta flip, whichever first"""
import os, sys, numpy as np, pandas as pd
sys.argv = ['x']
exec(open('orderflow_exit_design.py').read().split('rows = []')[0])
L = pd.read_csv(f'results/orderflow/rejection/anatomy/signals_labelled{TAG}.csv')
assert len(L) == len(a), (len(L), len(a))
a = a.assign(**{c: L[c].values for c in L.columns if c.startswith('f_')})
m = ((a.f_daymove == 'day moved AGAINST trade') & (a.f_vwap_side == 'trade against VWAP side')).values
KS = 1.5


def exit_path(j, how):
    hi, lo, cl, lvl, fl, cst, nl, vd = P[j]
    n = len(cl); stop = -KS; q = 1.0; part = 0.0; best = -9
    tgt = {'T1': 1.0, 'NEXT': min(nl, 4) if np.isfinite(nl) else 1.0,
           'VWAP': min(max(vd, 0.75), 4) if np.isfinite(vd) else 1.0}.get(how)
    nxt = max(nl, 1.5) if np.isfinite(nl) else np.inf
    for i in range(n):
        if lo[i] <= stop: return part + q * stop, i, 'stop'
        if tgt is not None and hi[i] >= tgt: return tgt, i, 'target'
        if how.startswith('RUN') or how == 'HALF_NEXT':
            if q == 1 and hi[i] >= 1:
                part, q = 0.5, 0.5
                if how == 'RUN_DELTA_BE': stop = 0.0
            if q == 0.5:
                best = max(best, hi[i])
                if how == 'RUN_TRAIL': stop = max(stop, best - 1.5)
                if how == 'HALF_NEXT' and hi[i] >= nxt: return part + q * nxt, i, 'next level'
                if how in ('RUN_DELTA', 'RUN_DELTA_BE', 'HALF_NEXT') and i >= fl: return part + q * cl[i], i, 'delta turned'
    return part + q * cl[-1], n - 1, 'session end'


def trade(how, risk_usd=250, day_n=3):
    rows = []
    for ses, g in a[m].groupby('session'):
        busy = None; nloss = 0
        for j, x in g.sort_values('entry').iterrows():
            if nloss >= day_n: break
            if busy is not None and x.entry <= busy: continue
            r_atr, i, why = exit_path(j, how)
            stop_pts = KS * x.atr; q = max(1, int(risk_usd // (stop_pts * 2)))
            pts = r_atr * x.atr - 0.75
            rows.append(dict(session=ses, entry=x.entry, minutes=i + 1, side=x.side, e=x.e, atr=round(x.atr, 1), mnq=q, pts=round(pts, 2),
                             usd=round(pts * 2 * q, 2), R=round(pts / stop_pts, 3), why=why, level=x.level, part=x.part, period=x.period))
            busy = x.entry + pd.Timedelta(minutes=i + 1); nloss += pts < 0
    return pd.DataFrame(rows)


if __name__ == '__main__':
    out, curves = [], {}
    per = ['Sep 28-Oct 9', 'Oct 12-15', 'Oct 16-30', 'Nov', 'Dec 1-4']
    for how in ('T1', 'RUN_DELTA', 'RUN_DELTA_BE', 'RUN_TRAIL', 'NEXT', 'VWAP', 'HALF_NEXT'):
        t = trade(how); g = t.groupby('session').usd.sum(); c = g.cumsum()
        row = dict(exit=how, trades=len(t), win=f'{(t.usd > 0).mean():.0%}', avg_R=round(t.R.mean(), 3), usd=round(t.usd.sum()),
                   avg_win=round(t.usd[t.usd > 0].mean()), avg_loss=round(t.usd[t.usd < 0].mean()), avg_minutes=round(t.minutes.mean()),
                   days_pos=f'{(g > 0).sum()}/{len(g)}', worst_day=round(g.min()), max_dd=round((c.cummax().clip(lower=0) - c).max()))
        for p in per: row[p] = round(t[t.period == p].usd.sum())
        if TAG:
            for pt in ('overnight / outside NY', 'NY 9:30-16:00'):
                row[f'{pt.split()[0]} trades'] = int((t.part == pt).sum()); row[f'{pt.split()[0]} $'] = round(t[t.part == pt].usd.sum())
        out.append(row); curves[how] = t
        t.to_csv(f'results/orderflow/rejection/anatomy/runner{TAG}_{how}_trades.csv', index=False)
    r = pd.DataFrame(out); r.to_csv(f'results/orderflow/rejection/anatomy/runner{TAG}_summary.csv', index=False)
    pd.set_option('display.width', 320); print(r.to_string(index=False))
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(13, 6))
    for k, t in curves.items():
        t = t.sort_values('entry'); ax.plot(pd.to_datetime(t.entry, utc=True), t.usd.cumsum(), drawstyle='steps-post', lw=1.6, label=f'{k} ({len(t)} trades, ${t.usd.sum():,.0f})')
    ax.axhline(0, color='#888', lw=.8); ax.set_ylabel('$ (MNQ, $250 risk per trade)'); ax.grid(alpha=.2); ax.legend(fontsize=9)
    ax.set_title(f'Fade rejections, stop 1.5 ATR: runner and next-level exits ({"full Globex session 18:00-17:00" if TAG else "NY session 9:30-16:00"}, 49 days)')
    fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(f'results/orderflow/rejection/anatomy/runner{TAG}_equity.png', dpi=110)
