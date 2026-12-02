#!/usr/bin/env python3
"""Year-by-year (2020-2026) Alton strategy for the OLD model (features ~H days late = H-day momentum) and the LIVE model,
forecast 10/15/20 days, switch at 65% / 50%, five SH hedge versions. Current ETF allocation (SPY 50 / QQQ 25 / IVV 15 /
VOO 10, 99.5% when fully in), 3-day execution, cash earns 0, margin cost not counted.
Writes results/alton/walkforward_hedge_2020_2026.csv (+ _long)."""
import gzip, json, os
import pandas as pd
ALLOCS = {"SPY50/QQQ25/IVV15/VOO10": {"SPY": .50, "QQQ": .25, "IVV": .15, "VOO": .10},
          "SPY85/QQQ15": {"SPY": .85, "QQQ": .15, "IVV": 0.0, "VOO": 0.0}}
W = ALLOCS["SPY50/QQQ25/IVV15/VOO10"]
SH_M = {1: 0, 2: 0, 3: .10, 4: .10, 5: .25, 6: .25, 7: .20, 8: .25, 9: .30, 10: .15, 11: 0, 12: 0}
px = lambda t: (lambda d: d.set_index(pd.to_datetime(d.date)).adjusted_close)(pd.DataFrame(json.load(gzip.open(
    f"/home/user/market-data/eodhd_cache/json/eod_{t}.US_2014-01-01_2026-12-02.json.gz"))))
R = pd.DataFrame({t: px(t) for t in list(W) + ["SH"]}).pct_change()
HEDGES = {"no SH": ("none", None), "calendar, SELL only": ("sell", None), "calendar, all year": ("all", None),
          "25%, SELL only": ("sell", .25), "25%, all year": ("all", .25)}
YEARS = range(2020, 2027)


def run(sig, col, th, how, flat, start, end, W):
    direction, day, st, prog, rows = None, 3, 0.0, 0.0, []
    for r in sig.itertuples():
        sg, cf = getattr(r, f"{col}_signal"), getattr(r, f"{col}_conf")
        if direction is None:
            direction, prog = sg, (100.0 if sg == "BUY" else 0.0)
        elif sg != direction and cf >= th:
            st, direction, day = prog, sg, 1
        elif day < 3:
            day += 1
        prog = st + ((100.0 if direction == "BUY" else 0.0) - st) * min(day, 3) / 3
        w = {t: .995 * prog / 100 * x for t, x in W.items()}
        m = flat if flat is not None else SH_M[r.d.month]
        w["SH"] = 0.0 if how == "none" else .995 * m * ((1 - prog / 100) if how == "sell" else 1.0)
        rows.append(dict(date=r.d, **w))
    df = pd.DataFrame(rows).set_index("date")
    ret = (df.shift(1).fillna(0) * R.reindex(df.index)[df.columns].fillna(0)).sum(axis=1)
    y = ret[(ret.index >= start) & (ret.index <= end)]
    eq = (1 + y).cumprod()
    return (eq.iloc[-1] - 1) * 100, (eq / eq.cummax() - 1).min() * 100


rows = []
for y in YEARS:
    start, end = f"{y}-01-02", ("2026-12-01" if y == 2026 else f"{y}-12-31")
    for an, W in ALLOCS.items():
        b = (1 + (R[list(W)] * pd.Series(W)).sum(axis=1)[(R.index >= start) & (R.index <= end)] * .995).cumprod()
        rows.append(dict(alloc=an, model="buy & hold", horizon="-", switch="-", hedge="-", year=y, ret=(b.iloc[-1] - 1) * 100,
                         dd=(b / b.cummax() - 1).min() * 100))
    for model, col in (("OLD", "old"), ("LIVE", "live")):
        for h in (10, 15, 20):
            f = f"results/alton/signal_daily_live_vs_old{'' if h == 10 else f'_h{h}'}_wf{y}{'old' if model == 'OLD' else ''}.csv"
            if not os.path.exists(f):
                continue
            sig = pd.read_csv(f); sig["d"] = pd.to_datetime(sig.date)
            for an, W in ALLOCS.items():
                for th in (0.65, 0.50):
                    for hname, (how, flat) in HEDGES.items():
                        r_, dd = run(sig, col, th, how, flat, start, end, W)
                        rows.append(dict(alloc=an, model=model, horizon=h, switch=f"{th:.0%}", hedge=hname, year=y, ret=r_, dd=dd))
df = pd.DataFrame(rows)
df.to_csv("results/alton/walkforward_hedge_2020_2026_long.csv", index=False)
key = ["alloc", "model", "horizon", "switch", "hedge"]
piv = df.pivot_table(index=key, columns="year", values="ret").round(1)
n = df.groupby(key).year.count()
piv["total %"] = df.groupby(key).ret.apply(lambda s: ((1 + s / 100).prod() - 1) * 100).where(n == len(YEARS)).round(1)
piv["worst DD %"] = df.groupby(key).dd.min().round(1)
bh = df[df.model == "buy & hold"].set_index(["alloc", "year"]).ret
piv["years > hold"] = df.assign(b=df.ret > [bh[(a, y)] for a, y in zip(df.alloc, df.year)]).groupby(key).b.sum()
piv = piv.sort_values("total %", ascending=False)
piv.to_csv("results/alton/walkforward_hedge_2020_2026.csv")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(piv.to_string())
