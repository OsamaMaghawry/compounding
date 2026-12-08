"""Out-of-sample check of the Dow-turn test on 5 new days (June 4, 5, 8, 9, 10), rules fixed from June 1-3."""
import os, pandas as pd, structure_5s as S5, structure_dow as SD
P = 'results/structure_5s/nq_5s_2026-06-04_10.csv.gz'
if os.path.exists(P):
    B = pd.read_csv(P); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
else:
    B = S5.load(['2026-06-03', '2026-06-04', '2026-06-05', '2026-06-07', '2026-06-08', '2026-06-09', '2026-06-10'])
    B = B.drop(columns=['b']); B.to_csv(P, index=False)
B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str)
DAYS = ['2026-06-04', '2026-06-05', '2026-06-08', '2026-06-09', '2026-06-10']
out = 'results/structure_5s/dow/new5/'; os.makedirs(out, exist_ok=True); rows = []
for name, kw in [('no filters', {}), ('clear break', dict(pen=.5)), ('bigger structure + clear break (best on June 1-3)', dict(big=True, pen=.5))]:
    allg = []; r = dict(version=name)
    for d in DAYS:
        T = SD.run(B[B.gday == d].reset_index(drop=True), **kw)
        if 'big=True' in str(kw) or kw.get('big'): T.to_csv(out + f'trades_{d}.csv', index=False)
        g = T.groupby('entry').usd.sum() if len(T) else pd.Series(dtype=float); allg += list(g)
        r[d[5:]] = f"{len(g)}/{(g > 0).mean() if len(g) else 0:.0%}/{g.sum():+.0f}"
    s = pd.Series(allg); a = sorted(allg, reverse=True)
    r.update(trades=len(s), win=f'{(s > 0).mean():.0%}', total=round(s.sum()), no_top3=round(sum(a[3:])), avg_win=round(s[s > 0].mean()), avg_loss=round(s[s < 0].mean()))
    rows.append(r)
R = pd.DataFrame(rows); R.to_csv(out + 'summary.csv', index=False); pd.set_option('display.width', 250); print(R.to_string(index=False))
