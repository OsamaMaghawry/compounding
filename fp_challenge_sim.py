"""Challenge simulation (MFFU 100K Pro evaluation, rules from third-party guides Dec 2026):
target +$6,000, end-of-day trailing max loss $3,000 (level = best end-of-day balance - 3,000, capped at the start balance),
consistency: best day <= 50% of total profit (if not, keep trading until it is), min 2 trading days.
Trades = fair-price structure model (pre60 fair, 2 ATR, price + cum-delta structure, stop above the lower high, 1.5R),
Tokyo + London 03:00 (HALF risk) + NY + in-line news, Jun 1 - Dec 4 2026.  Results in R -> $ at each risk size.
A) every historical start day, run forward through the real trade sequence
B) 20,000 bootstrap challenges drawing whole trading days (with and without trades) at random"""
import numpy as np, pandas as pd
OUT = 'results/fair_price/structure/challenge_sizing/'
T = pd.concat([pd.read_csv(f'results/fair_price/structure/trades_{p}_pre60_lh.csv') for p in ('tune', 'check')])
T = T[T.session.isin(['TOKYO', 'LONDON', 'NY', 'NEWS_INLINE'])].copy()
T['entry'] = pd.to_datetime(T.entry, utc=True).dt.tz_convert('America/New_York'); T = T.sort_values('entry')
T['w'] = np.where(T.session == 'LONDON', .5, 1.0); T['Rw'] = T.R * T.w
T['tday'] = (T.entry + pd.Timedelta(hours=6)).dt.date                        # trading day (evening session belongs to the next day)
days = pd.bdate_range('2026-06-01', '2026-12-04').date
days = [d for d in days if not (pd.Timestamp('2026-10-24').date() <= d <= pd.Timestamp('2026-11-01').date())]   # untested week
DAYTR = {d: list(T[T.tday == d].Rw.values) for d in days}


def challenge(seq_days, risk, cap=None):
    bal, peak_eod, best, tdays = 0.0, 0.0, 0.0, 0
    for k, d in enumerate(seq_days):
        trs = DAYTR[d]
        if not trs: continue
        tdays += 1; day = 0.0
        floor = min(peak_eod - 3000, 0)
        for r in trs:
            day += r * risk
            if bal + day <= floor: return 'fail', k + 1, tdays
        bal += day; best = max(best, day); peak_eod = max(peak_eod, bal)
        if bal >= 6000 and best <= .5 * bal and tdays >= 2: return 'pass', k + 1, tdays
    return 'open', len(seq_days), tdays


rows = []; rng = np.random.default_rng(7)
for risk in (250, 375, 500, 625, 750, 1000):
    hist = [challenge(days[i:], risk) for i in range(len(days))]
    H = pd.DataFrame(hist, columns=['res', 'cal_days', 'trade_days']); done = H[H.res != 'open']
    boot = [challenge(list(rng.choice(days, 260)), risk) for _ in range(20000)]
    B = pd.DataFrame(boot, columns=['res', 'cal_days', 'trade_days'])
    rows.append(dict(risk=risk, risk_london=risk / 2,
                     hist_starts_resolved=len(done), hist_pass=f'{(done.res == "pass").mean():.0%}' if len(done) else '-',
                     hist_median_weeks_to_pass=round(done[done.res == 'pass'].cal_days.median() / 5, 1) if (done.res == 'pass').any() else None,
                     boot_pass=f'{(B.res == "pass").mean():.0%}', boot_fail=f'{(B.res == "fail").mean():.0%}',
                     boot_weeks_to_pass_median=round(B[B.res == 'pass'].cal_days.median() / 5, 1),
                     boot_weeks_to_pass_p80=round(B[B.res == 'pass'].cal_days.quantile(.8) / 5, 1),
                     worst_drawdown_hist=round(((T.Rw * risk).cumsum().cummax().clip(lower=0) - (T.Rw * risk).cumsum()).max()),
                     losing_streak_R=None))
R = pd.DataFrame(rows)
# longest losing streak and worst day in R
s = (T.Rw < 0).astype(int); streak = (s.groupby((s != s.shift()).cumsum()).cumsum()).max()
R['losing_streak_trades'] = streak; R['worst_day_$'] = (T.groupby('tday').Rw.sum().min() * R.risk).round()
R = R.drop(columns=['losing_streak_R']); R.to_csv(OUT + 'sizing.csv', index=False)
pd.set_option('display.width', 250); print(R.to_string(index=False))
print('trades', len(T), 'trade days', T.tday.nunique(), 'of', len(days), 'business days;  avg R/trade', round(T.Rw.mean(), 3))
