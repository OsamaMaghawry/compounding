"""Overnight (Globex 18:00-9:30) rejection rule vs the NY fade rule.
Finding from the full-session anatomy: overnight, fading back toward VWAP loses (-0.15 to -0.21 R per signal) while
trading in the VWAP-side direction (buy above / sell below) after the day pulled back against it is positive.
Overnight rule: zone 3+ rejection, delta confirms, price on VWAP side of the trade, Globex day move against the trade.
NY rule: the fade (from the NY-only run).  Both: stop 1.5 ATR, $250 risk, 3 losses -> stop, one trade at a time."""
import os, sys, numpy as np, pandas as pd
os.environ['ANAT_TAG'] = '_full'; os.environ['MARKET_HOURS'] = '0'
exec(open('orderflow_fade_runner.py').read().split("if __name__")[0])
D = 'results/orderflow/rejection/anatomy/'
ov = ~a.part.str.startswith('NY').values
m_on = ov & (a.f_vwap_side.str.startswith('trade on')).values & (a.f_daymove == 'day moved AGAINST trade').values
res, curves = [], {}
for how in ('T1', 'RUN_TRAIL', 'NEXT', 'HALF_NEXT'):
    m = m_on; t = trade(how); t['book'] = 'overnight'
    t.to_csv(f'{D}overnight_{how}_trades.csv', index=False)
    ny = pd.read_csv(f'{D}runner_{how}_trades.csv'); ny['book'] = 'NY fade'
    for name, x in (('overnight', t), ('NY fade', ny), ('both', pd.concat([t, ny]))):
        g = x.groupby('session').usd.sum(); c = g.sort_index().cumsum()
        r = dict(book=name, exit=how, trades=len(x), win=f'{(x.usd > 0).mean():.0%}', avg_R=round(x.R.mean(), 3), usd=round(x.usd.sum()),
                 days_pos=f'{(g > 0).sum()}/{len(g)}', max_dd=round((c.cummax().clip(lower=0) - c).max()))
        for p in ('Sep 28-Oct 9', 'Oct 12-15', 'Oct 16-30', 'Nov', 'Dec 1-4'): r[p] = round(x[x.period == p].usd.sum())
        res.append(r)
    curves[how] = (t, ny)
r = pd.DataFrame(res); r.to_csv(f'{D}overnight_vs_ny_summary.csv', index=False)
pd.set_option('display.width', 250); print(r.to_string(index=False))
