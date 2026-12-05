# Risk-on / risk-off tilt for Alton's ETF part: the QQQ/SPY ratio trend decides the QQQ vs SPY split (base 50/50).
# Checked weekly (Friday close), applied from the next trading day; 0.05% cost on the money moved between SPY and QQQ.
# Tune 2007-2014, judge on unseen 2015-2026. MR, sectors, SH hedge and cash unchanged (COMBO 1 otherwise).
exec(open("alton_boost.py").read().split("MIX = {")[0])
import numpy as np, pandas as pd
SIG = os.environ.get("SIGFILE")
if SIG:   # optional: a different Alton signal (e.g. with the QQQ/SPY feature)
    pass
px = (1 + R[["SPY", "QQQ"]].fillna(0)).cumprod()
ratio = px.QQQ / px.SPY
fri = ratio.index[ratio.index.to_series().dt.dayofweek == 4]
def state(kind):
    if kind.startswith("ma"):
        n = int(kind[2:]); on = ratio > ratio.rolling(n).mean()
    elif kind == "x50_200":
        on = ratio.rolling(50).mean() > ratio.rolling(200).mean()
    elif kind == "mom63":
        on = ratio / ratio.shift(63) > 1
    s = on.where(on.index.isin(fri)).ffill().shift(1)          # decided Friday close, used from the next day
    return s.reindex(idx).ffill().fillna(True).astype(bool)
def pkg(q_on=.5, q_off=.5, kind="ma50", mr_size=.50, cost=.0005):
    on = state(kind)
    q = pd.Series(np.where(on, q_on, q_off), index=idx)
    wt = {"SPY": .90 * .995 * e * (1 - q), "QQQ": .90 * .995 * e * q, "SH": .90 * sh_base}
    mr_w = {"SPY": mr_size / 2 * ps, "QQQ": mr_size / 2 * pq}
    total = sum(wt.values()) + .10 + mr_w["SPY"] + mr_w["QQQ"]
    cash = 1 - total
    ret = sum(wt[t].shift(1).fillna(0) * r(t) for t in wt) + .10 * sec3 + sum(mr_w[t].shift(1).fillna(0) * r(t) for t in mr_w)
    c = cash.shift(1).fillna(0); ret = ret + c.clip(lower=0) * bil + c.clip(upper=0) * (bil + .005 / 252)
    moved = (q.diff().abs().fillna(0) * .90 * .995 * e).shift(1).fillna(0); ret = ret - moved * cost * 2   # only the tilt's own SPY<->QQQ switches
    return ret, on
def st(x, name, a, b):
    x = x[(x.index >= a) & (x.index <= b)]; f = bil.reindex(x.index).fillna(0); eq = (1 + x).cumprod(); y = len(x) / 252
    return dict(setup=name, CAGR=round((eq.iloc[-1] ** (1 / y) - 1) * 100, 1), vol=round(x.std() * np.sqrt(252) * 100, 1),
                excess_sharpe=round((x - f).mean() / x.std() * np.sqrt(252), 2), max_dd=round((eq / eq.cummax() - 1).min() * 100, 1))
P = {"tune 2007-2014": ("2007-01-03", "2014-12-31"), "test 2015-2026": ("2015-01-01", "2026-12-01"), "all 2007-2026": ("2007-01-03", "2026-12-01")}
rows, rets = [], {}
base, _ = pkg()
rets["COMBO 1 (50/50 fixed)"] = base
for kind in ("ma50", "ma100", "ma200", "x50_200", "mom63"):
    for q_on, q_off in ((.65, .35), (.8, .2), (1.0, 0.0), (.5, .2), (.7, .5)):
        x, on = pkg(q_on, q_off, kind); rets[f"{kind} on {int(q_on*100)}% QQQ / off {int(q_off*100)}% QQQ"] = x
for n, x in rets.items():
    row = dict(setup=n)
    for p, (a, b) in P.items():
        s = st(x, n, a, b); row.update({f"{p} {k}": v for k, v in s.items() if k != "setup"})
    rows.append(row)
for n, t in (("SPY", "SPY"), ("QQQ", "QQQ")):
    row = dict(setup=n)
    for p, (a, b) in P.items():
        s = st(r(t), n, a, b); row.update({f"{p} {k}": v for k, v in s.items() if k != "setup"})
    rows.append(row)
O = pd.DataFrame(rows); os.makedirs("results/alton/qqq_tilt", exist_ok=True); O.to_csv("results/alton/qqq_tilt/tilt_variants.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 20)
cols = ["setup"] + [c for c in O.columns if "CAGR" in c or "sharpe" in c or "max_dd" in c]
print(O.sort_values("tune 2007-2014 excess_sharpe", ascending=False)[cols].to_string(index=False))
best = O[~O.setup.isin(["SPY", "QQQ", "COMBO 1 (50/50 fixed)"])].sort_values("tune 2007-2014 excess_sharpe", ascending=False).setup.iloc[0]
print("\nCHOSEN ON 2007-2014 ONLY:", best)
yr = pd.DataFrame({n: rets[n].groupby(rets[n].index.year).apply(lambda v: (1 + v).prod() - 1) * 100 for n in ["COMBO 1 (50/50 fixed)", best]}).round(1)
_, on = pkg(kind=best.split()[0]); yr["% of days risk-on"] = (on.groupby(on.index.year).mean() * 100).round()
yr.to_csv("results/alton/qqq_tilt/best_by_year.csv"); print(yr.to_string())
