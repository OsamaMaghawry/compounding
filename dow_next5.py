"""Second out-of-sample check of the Dow-turn test: June 11 (June contract) and June 17, 18, 22, 23 (September contract,
after the roll). June 12-16 files hold only the expiring contract (thin after the roll) and June 19 is the Juneteenth holiday,
so they are skipped. Rules unchanged."""
import os, pandas as pd, structure_5s as S5, structure_dow as SD
P = 'results/structure_5s/nq_5s_2026-06-11_23.csv.gz'
if os.path.exists(P):
    B = pd.read_csv(P); B['ts'] = pd.to_datetime(B.ts, utc=True).dt.tz_convert('America/New_York')
else:   # never mix the two contracts in one build (different prices)
    B = pd.concat([S5.load(['2026-06-10', '2026-06-11']), S5.load(['2026-06-17', '2026-06-18', '2026-06-21', '2026-06-22', '2026-06-23'])])
    B = B.drop(columns=['b']); B.to_csv(P, index=False)
B['gday'] = (B.ts + pd.Timedelta(hours=6)).dt.date.astype(str)
DAYS = ['2026-06-11', '2026-06-17', '2026-06-18', '2026-06-22', '2026-06-23']
out = 'results/structure_5s/dow/next5/'; os.makedirs(out, exist_ok=True); rows = []
for name, kw in [('no filters', {}), ('clear break', dict(pen=.5)), ('bigger structure + clear break', dict(big=True, pen=.5))]:
    allg = []; r = dict(version=name)
    for d in DAYS:
        T = SD.run(B[B.gday == d].reset_index(drop=True), **kw); T.to_csv(out + f'trades_{d}_{name.replace(" ", "_").replace("+", "")}.csv', index=False)
        g = T.groupby('entry').usd.sum() if len(T) else pd.Series(dtype=float); allg += list(g)
        r[d[5:]] = f"{len(g)}/{(g > 0).mean() if len(g) else 0:.0%}/{g.sum():+.0f}"
    s = pd.Series(allg); a = sorted(allg, reverse=True)
    r.update(trades=len(s), win=f'{(s > 0).mean():.0%}', total=round(s.sum()), no_top3=round(sum(a[3:])), avg_win=round(s[s > 0].mean()), avg_loss=round(s[s < 0].mean()))
    rows.append(r)
R = pd.DataFrame(rows); R.to_csv(out + 'summary.csv', index=False); pd.set_option('display.width', 250); print(R.to_string(index=False))
r = B[(B.ts.dt.hour * 60 + B.ts.dt.minute).between(570, 959) & B.gday.isin(DAYS)]
for d, g in r.groupby('gday'): print(d, 'move', round(g.c.iloc[-1] - g.o.iloc[0]), 'range', round(g.h.max() - g.l.min()))
