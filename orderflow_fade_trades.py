"""Tradeable version of the fade rule: one trade at a time, signals in time order, constant $ risk per trade.
Rule: day moved against the trade AND trade goes back toward VWAP (buy below / sell above), at a zone of 4+ level kinds
or a round 100, delta trend confirms (the rejection model's signal).  Stop KS x ATR, target KT x ATR (2-min ATR at the
signal), flat 15:55.  Contracts (MNQ, $2/pt) = floor(RISK$ / (stop pts x 2)), at least 1 -> fewer contracts when
volatility is high.  3 losses in a day -> stop for the day."""
import os, sys, numpy as np, pandas as pd
sys.argv = ['x']
exec(open('orderflow_exit_design.py').read().split('rows = []')[0])
L = pd.read_csv('results/orderflow/rejection/anatomy/signals_labelled.csv')
a = a.assign(**{c: L[c].values for c in L.columns if c.startswith('f_')})
fade = (a.f_daymove == 'day moved AGAINST trade') & (a.f_vwap_side == 'trade against VWAP side')
strong = (a.zone >= 4) | (a.f_level == 'round')
m = (fade & strong).values if os.environ.get('FADE_FILTER', 'strong') == 'strong' else fade.values      # loose: any 3+ zone


def path_exit(j, ks, kt):
    hi, lo, cl, lvl, fl, cst = P[j]
    for i in range(len(cl)):
        if lo[i] <= -ks: return -ks, i
        if hi[i] >= kt: return kt, i
    return cl[-1], len(cl) - 1


def trade(ks, kt, risk_usd, day_n=3):
    rows = []
    for ses, g in a[m].groupby('session'):
        busy_until = None; nloss = 0
        for j, x in g.sort_values('entry').iterrows():
            if nloss >= day_n: break
            if busy_until is not None and x.entry <= busy_until: continue
            r_atr, i = path_exit(j, ks, kt)
            stop_pts = ks * x.atr; q = max(1, int(risk_usd // (stop_pts * 2)))
            pts = r_atr * x.atr - 0.75
            rows.append(dict(session=ses, entry=x.entry, exit=x.entry + pd.Timedelta(minutes=i + 1), side=x.side, e=x.e, atr=x.atr,
                             stop_pts=round(stop_pts, 1), mnq=q, pts=round(pts, 2), usd=round(pts * 2 * q, 2), R=round(pts / stop_pts, 3),
                             level=x.level, zone=x.zone, period=x.period))
            busy_until = x.entry + pd.Timedelta(minutes=i + 1); nloss += pts < 0
    return pd.DataFrame(rows)


if __name__ == '__main__':
    out, curves = [], {}
    for ks, kt in ((1.5, 1), (2, 1), (2, 1.5), (1.5, 0.75)):
        for risk in (150, 250):
            t = trade(ks, kt, risk)
            g = t.groupby('session').usd.sum(); c = g.cumsum()
            row = dict(stop_atr=ks, target_atr=kt, risk_per_trade=risk, trades=len(t), win=f'{(t.usd > 0).mean():.0%}', avg_R=round(t.R.mean(), 3),
                       usd_total=round(t.usd.sum()), days_traded=len(g), days_pos=f'{(g > 0).sum()}/{len(g)}', worst_day=round(g.min()),
                       max_dd=round((c.cummax().clip(lower=0) - c).max()), avg_mnq=round(t.mnq.mean(), 1))
            for p in ['Sep 28-Oct 9', 'Oct 12-15', 'Oct 16-30', 'Nov', 'Dec 1-4']:
                row[p] = round(t[t.period == p].usd.sum())
            out.append(row)
            t.to_csv(f'results/orderflow/rejection/anatomy/fade_{os.environ.get("FADE_FILTER", "strong")}_trades_s{ks}_t{kt}_r{risk}.csv', index=False)
            if risk == 250: curves[f'stop {ks} ATR, target {kt} ATR'] = t
    r = pd.DataFrame(out); r.to_csv(f'results/orderflow/rejection/anatomy/fade_{os.environ.get("FADE_FILTER", "strong")}_summary.csv', index=False)
    pd.set_option('display.width', 300); print(r.to_string(index=False))
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(13, 6))
    for k, t in curves.items():
        t = t.sort_values('entry'); ax.plot(pd.to_datetime(t.entry, utc=True), t.usd.cumsum(), drawstyle='steps-post', lw=1.6, label=f'{k} ({len(t)} trades)')
    ax.axvspan(pd.Timestamp('2026-10-16', tz='UTC'), pd.Timestamp('2026-10-31', tz='UTC'), color='#ffd54f', alpha=.25, label='Oct 16-30 (the days that broke the old model)')
    ax.axhline(0, color='#888', lw=.8); ax.set_ylabel('$ (MNQ, $250 risk per trade)'); ax.grid(alpha=.2); ax.legend(fontsize=9)
    ax.set_title(('Fade rejections at strong zones (4+ kinds or round 100)' if os.environ.get('FADE_FILTER', 'strong') == 'strong' else 'Fade rejections at any 3+ zone') + ', delta confirms; stops and targets in ATR, constant $ risk: equity over time (49 days)')
    fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(f'results/orderflow/rejection/anatomy/fade_{os.environ.get("FADE_FILTER", "strong")}_equity.png', dpi=110)
