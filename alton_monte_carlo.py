#!/usr/bin/env python3
"""Monte Carlo on the 2007-2026 daily returns of the old 10-day Alton signal + mean-reversion add-on.
1) Block bootstrap: 10,000 ten-year paths built from 21-day blocks of history (same blocks for every strategy, so the
   comparison with SPY is paired) -> ranges of yearly return, max drawdown, chance of losses.
2) Parameter robustness: 300 random settings (RSI entry 5-15, exit average 3-7 days, MR size 20-40%, switch 55-75%).
3) Costs: trading cost 2-10 bp per $ traded and margin interest 4-8% a year on exposure above 100%."""
import os
os.environ.setdefault("DATA", "PROXY2001"); os.environ.setdefault("RS_START", "2007-01-03"); os.environ.setdefault("RS_END", "2026-12-01")
import numpy as np
import pandas as pd
exec(open("alton_mr_exit_ma.py").read().split("cfg = {")[0])
rng = np.random.default_rng(42)
SIG = signals("old", 10)


def mr_param(tk, rsi_lvl, exit_ma):
    c = P[tk]
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi2 = (100 - 100 / (1 + up / dn)).values; sma = c.rolling(exit_ma).mean().values; cv = c.values
    pos = np.zeros(len(c)); inpos = False
    for i in range(len(c)):
        if not inpos and rsi2[i] < rsi_lvl:
            inpos = True
        elif inpos and cv[i] > sma[i]:
            inpos = False
        pos[i] = inpos
    pos = pd.Series(pos, index=c.index)
    return pos.shift(1).fillna(0) * R[tk].fillna(0), pos


def build(th=.65, rsi_lvl=10, exit_ma=5, size=.40, cost_bp=0.0, margin_rate=0.0):
    ret, sw, expo = alton(SIG, th)
    idx = ret.index
    (ms, ps), (mq, pq) = mr_param("SPY", rsi_lvl, exit_ma), mr_param("QQQ", rsi_lvl, exit_ma)
    ps, pq, ms, mq = (x.reindex(idx).fillna(0) for x in (ps, pq, ms, mq))
    total = ret + size / 2 * (ms + mq)
    sh_w = pd.Series([.995 * SH_M[d.month] for d in idx], index=idx) * (1 - expo / .995)
    mr_w = size / 2 * (ps + pq)
    turnover = expo.diff().abs().fillna(0) + sh_w.diff().abs().fillna(0) + mr_w.diff().abs().fillna(0)
    total = total - turnover * cost_bp / 1e4 - (expo + sh_w + mr_w - 1).clip(lower=0).shift(1).fillna(0) * margin_rate / 252
    return total[(idx >= START) & (idx <= END)], turnover


def path_stats(r):
    eq = np.cumprod(1 + r, axis=1)
    cagr = eq[:, -1] ** (252 / r.shape[1]) - 1
    dd = (eq / np.maximum.accumulate(eq, axis=1) - 1).min(axis=1)
    yearly = (1 + r[:, : (r.shape[1] // 252) * 252].reshape(r.shape[0], -1, 252)).prod(axis=2) - 1
    return cagr, dd, yearly


strategies = {"Main + MR 40%": build(size=.40)[0], "Main + MR 30%": build(size=.30)[0], "Main model alone": build(size=0)[0]}
idx = strategies["Main + MR 40%"].index
strategies["Buy & hold Alton ETFs"] = ((R[list(W)] * pd.Series(W)).sum(axis=1) * .995).reindex(idx).fillna(0)
strategies["SPY"] = R.SPY.reindex(idx).fillna(0)
X = np.vstack([s.values for s in strategies.values()])          # strategies x days

# 1) paired block bootstrap
N, L, B = 10000, 2520, 21
starts = rng.integers(0, X.shape[1] - B, size=(N, L // B))
cols = (starts[:, :, None] + np.arange(B)[None, None, :]).reshape(N, -1)
res, cag = [], {}
for i, name in enumerate(strategies):
    r = X[i][cols]
    cagr, dd, yearly = path_stats(r)
    cag[name] = cagr
    res.append(dict(strategy=name, cagr_p5=np.percentile(cagr, 5) * 100, cagr_p25=np.percentile(cagr, 25) * 100,
                    cagr_median=np.median(cagr) * 100, cagr_p75=np.percentile(cagr, 75) * 100, cagr_p95=np.percentile(cagr, 95) * 100,
                    maxdd_median=np.median(dd) * 100, maxdd_p5_worst=np.percentile(dd, 5) * 100,
                    p_dd_worse_20=(dd < -.20).mean() * 100, p_dd_worse_30=(dd < -.30).mean() * 100,
                    p_dd_worse_40=(dd < -.40).mean() * 100, p_10yr_loss=(cagr < 0).mean() * 100,
                    p_losing_year=(yearly < 0).mean() * 100, p_year_worse_10=(yearly < -.10).mean() * 100))
for name in list(strategies)[:3]:
    res[list(strategies).index(name)]["p_beats_SPY_10yr"] = (cag[name] > cag["SPY"]).mean() * 100
boot = pd.DataFrame(res).round(1)
boot.to_csv("results/alton/monte_carlo_bootstrap.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30)
print("1) BOOTSTRAP - 10,000 ten-year paths (21-day blocks, 2007-2026 history)")
print(boot.to_string(index=False))

# 2) parameter robustness
rows = []
for k in range(300):
    p = dict(th=rng.uniform(.55, .75), rsi_lvl=rng.uniform(5, 15), exit_ma=int(rng.integers(3, 8)), size=rng.uniform(.2, .4))
    r = build(**p)[0]
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    rows.append(dict(**p, cagr=(eq.iloc[-1] ** (1 / yrs) - 1) * 100, max_dd=(eq / eq.cummax() - 1).min() * 100,
                     sharpe=r.mean() / r.std() * np.sqrt(252)))
par = pd.DataFrame(rows)
par.to_csv("results/alton/monte_carlo_parameters.csv", index=False)
spy = strategies["SPY"]; spy_sh = spy.mean() / spy.std() * np.sqrt(252)
spy_dd = ((1 + spy).cumprod() / (1 + spy).cumprod().cummax() - 1).min() * 100
print("\n2) PARAMETERS - 300 random settings")
print(par[["cagr", "max_dd", "sharpe"]].describe(percentiles=[.05, .25, .5, .75, .95]).round(2).to_string())
print(f"settings with Sharpe above SPY ({spy_sh:.2f}): {(par.sharpe > spy_sh).mean()*100:.0f}% | max DD better than SPY ({spy_dd:.0f}%): "
      f"{(par.max_dd > spy_dd).mean()*100:.0f}% | max DD better than -25%: {(par.max_dd > -25).mean()*100:.0f}%")
print("correlation of each setting with CAGR:", par[["th", "rsi_lvl", "exit_ma", "size"]].corrwith(par.cagr).round(2).to_dict())

# 3) costs
rows = []
for cb, mrate in ((0, 0), (2, .04), (5, .06), (10, .08)):
    r, to = build(size=.40, cost_bp=cb, margin_rate=mrate)
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    rows.append(dict(cost_bp_per_side=cb, margin_rate_pct=mrate * 100, cagr=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 2),
                     total_pct=round((eq.iloc[-1] - 1) * 100, 1), max_dd=round((eq / eq.cummax() - 1).min() * 100, 1),
                     turnover_per_yr=round(to[(to.index >= START)].sum() / yrs, 1)))
cst = pd.DataFrame(rows)
cst.to_csv("results/alton/monte_carlo_costs.csv", index=False)
print("\n3) COSTS - Main + MR 40%, 2007-2026")
print(cst.to_string(index=False))
