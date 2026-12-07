"""Tighter trailing stops for the EMA-trend runner (user, Dec 7: 3 ATR is too wide; 1.5 ATR at most, and the trail should get
closer as the trend matures).  Trails: 0.5 / 1.0 / 1.5 ATR fixed, and 'tight' = 1.5 ATR until +2R, 1.0 ATR until +4R, 0.6 ATR after.
Full runner and split (half at 2R).  Also: hold the runner to 16:58 instead of 15:58.  Stop cap 1.5 ATR."""
import itertools, pandas as pd
import ema_runner as M
B = M.bars(2); res = []
for (fast, slow), loc, pb, act, ex, dl, end in itertools.product(((3, 9), (5, 20)), ('above', 'deep3', 'above|deep3'), ('fast', 'slow'), ('r2', 'r2+v'),
                                                                 ('run:ch0.5', 'run:ch1.0', 'run:ch1.5', 'run:tight', 'split:ch0.5', 'split:ch1.0', 'split:ch1.5', 'split:tight', 'run:ch3', 'run:both'),
                                                                 (False, True), (958, 1018)):
    M.END = end
    t = M.run(B, fast, slow, loc, pb, act, ex, 1.5, dl)
    r = dict(ema=f'{fast}/{slow}', loc=loc, pullback=pb, activity=act, exit=ex, day_limit=dl, flat=('15:58' if end == 958 else '16:58')); r.update(M.stats(t)); res.append(r)
R_ = pd.DataFrame(res); R_.to_csv(M.OUT + 'trail_grid.csv', index=False); pd.set_option('display.width', 340)
print(R_.sort_values('ret_dd', ascending=False).head(20).to_string(index=False))
print(R_.sort_values('without_top3', ascending=False).head(10).to_string(index=False))
for col in ('exit', 'flat', 'activity', 'day_limit'): print(R_.groupby(col)[['usd', 'max_dd', 'ret_dd', 'without_top3']].median().round(2))
