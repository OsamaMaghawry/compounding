#!/usr/bin/env python3
"""Continuous 2020-01-02 .. 2026-12-01 run of the Alton strategy (walk-forward signals, year files joined), risk figures
and alpha vs SPY, and a 20% mean-reversion sleeve.
Mean reversion (on SPY, daily closes): buy when RSI(2) < 10 (optionally only when SPY > its 200-day average), sell when
SPY closes above its 5-day average; otherwise cash. Portfolio = 80% Alton + 20% sleeve (rebalanced daily).
Positions are set at each day's close (as in the Alton backtests); costs and margin interest not counted, cash earns 0."""
import gzip, json, os
import numpy as np
import pandas as pd

W = {"SPY": .50, "QQQ": .25, "IVV": .15, "VOO": .10}
SH_M = {1: 0, 2: 0, 3: .10, 4: .10, 5: .25, 6: .25, 7: .20, 8: .25, 9: .30, 10: .15, 11: 0, 12: 0}
px = lambda t: (lambda d: d.set_index(pd.to_datetime(d.date)).adjusted_close)(pd.DataFrame(json.load(gzip.open(
    f"/home/user/market-data/eodhd_cache/json/eod_{t}.US_{os.environ.get('DATA', '2014-01-01')}_2026-12-02.json.gz"))))
P = pd.DataFrame({t: px(t) for t in list(W) + ["SH"]})
R = P.pct_change()
START, END = os.environ.get("RS_START", "2020-01-02"), os.environ.get("RS_END", "2026-12-01")
YEARS = range(int(START[:4]), int(END[:4]) + 1)


def signals(model, h):
    parts = []
    for y in YEARS:
        f = f"results/alton/signal_daily_live_vs_old{'' if h == 10 else f'_h{h}'}_wf{y}{'old' if model == 'old' else ''}.csv"
        if not os.path.exists(f):
            f = f.replace(f"_wf{y}.csv", f"_wf{y}old.csv")                 # live 10-day kept in the same file as the old model
        s = pd.read_csv(f); s["d"] = pd.to_datetime(s.date)
        parts.append(s[(s.d.dt.year == y)])
    s = pd.concat(parts).sort_values("d")
    return s.rename(columns={f"{model}_signal": "sig", f"{model}_conf": "conf"})[["d", "sig", "conf"]]


PAUSE_RULE = os.environ.get("PAUSE_RULE", "0") == "1"   # flip during days 1-3: pause until the same strong signal twice


EXEC_DAYS = int(os.environ.get("EXEC_DAYS", "3"))         # trading days a reversal is spread over


def alton(s, th):
    N = EXEC_DAYS
    direction, day, st, prog, rows, sw = None, N, 0.0, 0.0, [], 0
    paused, last = False, None
    for r in s.itertuples():
        strong = r.conf >= th
        if direction is None:
            direction, prog = r.sig, (100.0 if r.sig == "BUY" else 0.0)
        elif PAUSE_RULE and paused:
            if strong and last == r.sig:
                paused, last = False, None
                if r.sig != direction:
                    st, direction, day, sw = prog, r.sig, 1, sw + 1
                else:
                    day = min(day + 1, N)
            else:
                last = r.sig if strong else None
        elif r.sig != direction and strong and PAUSE_RULE and day < N:
            paused, last = True, r.sig
        elif r.sig != direction and strong:
            st, direction, day, sw = prog, r.sig, 1, sw + 1
        elif r.sig == direction and day < N:
            day += 1
        prog = st + ((100.0 if direction == "BUY" else 0.0) - st) * min(day, N) / N
        w = {t: .995 * prog / 100 * x for t, x in W.items()}
        w["SH"] = .995 * SH_M[r.d.month] * (1 - prog / 100)
        rows.append(dict(date=r.d, **w))
    df = pd.DataFrame(rows).set_index("date")
    ret = (df.shift(1).fillna(0) * R.reindex(df.index)[df.columns].fillna(0)).sum(axis=1)
    expo = df[list(W)].sum(axis=1)
    return ret, sw, expo


def mean_reversion(trend_filter, tk="SPY"):
    c = P[tk]
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi2 = 100 - 100 / (1 + up / dn)
    sma5, sma200 = c.rolling(5).mean(), c.rolling(200).mean()
    pos, inpos, trades = [], False, 0
    for t in c.index:
        if not inpos and rsi2[t] < 10 and (not trend_filter or c[t] > sma200[t]):
            inpos, trades = True, trades + 1
        elif inpos and c[t] > sma5[t]:
            inpos = False
        pos.append(1.0 if inpos else 0.0)
    pos = pd.Series(pos, index=c.index)
    return (pos.shift(1).fillna(0) * R[tk].fillna(0)), pos, trades


def stats(ret, name, expo=None, switches=None):
    r = ret[(ret.index >= START) & (ret.index <= END)]
    spy = R.SPY.reindex(r.index).fillna(0)
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    vol = r.std() * np.sqrt(252)
    down = r[r < 0].std() * np.sqrt(252)
    dd = (eq / eq.cummax() - 1)
    beta = np.cov(r, spy)[0, 1] / spy.var()
    alpha = (r.mean() - beta * spy.mean()) * 252
    m = (1 + r).resample("ME").prod() - 1
    yearly = {y: round(((1 + r[r.index.year == y]).prod() - 1) * 100, 1) for y in YEARS}
    return dict(strategy=name, **{str(y): v for y, v in yearly.items()},
                total_pct=round((eq.iloc[-1] - 1) * 100, 1), CAGR_pct=round(cagr * 100, 1), vol_pct=round(vol * 100, 1),
                sharpe=round(r.mean() / r.std() * np.sqrt(252), 2), sortino=round(r.mean() * 252 / down, 2),
                max_dd_pct=round(dd.min() * 100, 1), max_dd_date=dd.idxmin().date().isoformat(),
                calmar=round(cagr / -dd.min(), 2), beta=round(beta, 2), alpha_pct_yr=round(alpha * 100, 1),
                worst_month_pct=round(m.min() * 100, 1), pos_months_pct=round((m > 0).mean() * 100),
                in_market_pct=None if expo is None else round(expo.reindex(r.index).mean() * 100),
                switches_per_yr=None if switches is None else round(switches / yrs, 1))


rows = []
bh = (R[list(W)] * pd.Series(W)).sum(axis=1) * .995
rows.append(stats(bh, "Buy & hold Alton ETFs", pd.Series(.995, index=R.index)))
rows.append(stats(R.SPY.fillna(0), "SPY alone"))
cfg = {"OLD 10d 65% calendar SH": ("old", 10, .65), "LIVE 15d 50% calendar SH": ("live", 15, .50),
       "LIVE 10d 50% calendar SH": ("live", 10, .50)}
mr = {"MR RSI2 (no filter)": mean_reversion(False), "MR RSI2 + 200-day filter": mean_reversion(True)}
for k, (ret, pos, n) in mr.items():
    st = stats(ret, f"{k} - sleeve alone (100%)", pos)
    st["switches_per_yr"] = round(n / 7, 1)
    rows.append(st)
for name, (m_, h, th) in cfg.items():
    ret, sw, expo = alton(signals(m_, h), th)
    rows.append(stats(ret, name, expo, sw))
    for k, (mret, _, _) in mr.items():
        rows.append(stats(0.8 * ret + 0.2 * mret.reindex(ret.index).fillna(0), f"{name} 80% + {k} 20%"))
out = pd.DataFrame(rows)
out.to_csv(f"results/alton/risk_alpha_mean_reversion_{START[:4]}_{END[:4]}.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 40)
print(out.to_string(index=False))


# ---- 10% SPY + 10% QQQ mean reversion: as an ADD-ON on top of Alton, and as a 20% sleeve taken from Alton ----
rows2 = []
for filt, fname in ((False, "no filter"), (True, "200-day filter")):
    ms, ps, _ = mean_reversion(filt, "SPY"); mq, pq, _ = mean_reversion(filt, "QQQ")
    for name, (m_, h, th) in cfg.items():
        ret, sw, expo = alton(signals(m_, h), th)
        idx = ret.index
        add = 0.10 * ms.reindex(idx).fillna(0) + 0.10 * mq.reindex(idx).fillna(0)
        rows2.append(stats(ret + add, f"{name} + MR 10% SPY / 10% QQQ ADD-ON ({fname})"))
        rows2.append(stats(0.8 * ret + add, f"{name} 80% + MR 10% SPY / 10% QQQ sleeve ({fname})"))
        # how often the add-on fits in Alton's spare cash: Alton ETFs + SH + MR <= 100%
        mr_w = (0.10 * ps.reindex(idx).fillna(0) + 0.10 * pq.reindex(idx).fillna(0))
        sh_w = pd.Series([.995 * SH_M[d.month] for d in idx], index=idx) * (1 - expo / .995)
        on = mr_w > 0
        fits = (expo + sh_w + mr_w <= 1.0001)[on]
        print(f"{name} | MR {fname}: MR holds something on {on.mean()*100:.0f}% of days; on those days Alton is "
              f"in SELL / mostly cash {(expo[on] < 0.5).mean()*100:.0f}% of the time; fits in spare cash "
              f"{fits.mean()*100:.0f}%, needs margin {100 - fits.mean()*100:.0f}% (avg margin then "
              f"{((expo + sh_w + mr_w - 1)[on & ~(expo + sh_w + mr_w <= 1.0001)]).mean()*100:.0f}% of equity)")
out2 = pd.DataFrame(rows2)
pd.concat([out, out2]).to_csv(f"results/alton/risk_alpha_mean_reversion_{START[:4]}_{END[:4]}.csv", index=False)
print(out2[["strategy", "2020", "2021", "2022", "2023", "2024", "2025", "2026", "total_pct", "CAGR_pct", "vol_pct", "sharpe",
            "max_dd_pct", "calmar", "beta", "alpha_pct_yr"]].to_string(index=False))
