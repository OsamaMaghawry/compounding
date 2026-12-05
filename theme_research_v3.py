#!/usr/bin/env python3
"""Theme detector v3 - trend states, checked weekly (Fama-French 49 industries; walk-forward, data up to each date only).
START: the industry index (value-weighted) AND its equal-weighted version (stand-in for 'the whole industry's stocks')
are both above their 50-month averages, AND the RS line (industry / market) is in an uptrend - four definitions:
  A: RS above its 200-day average and that average rising (vs 20 days ago)
  B: RS 50-day average above RS 200-day average
  C: RS above its 40-week average on weekly closes
  D: RS made a 12-month high within the last 3 months
confirmed on 2 weekly closes in a row. Ranked by how far RS is above its 200-day average. Top 2 held.
EXIT: half when breadth breaks (equal-weighted RS below its 200-day average) or RS closes a week below its 200-day
average; all when RS is below its 200-day average for 4 weekly closes in a row or RS 50-day crosses below RS 200-day.
Idle money in T-bills. Compared with the market and with v2."""
import io, zipfile
import numpy as np
import pandas as pd

Z = "/home/user/market-data/fama_french"


def read_section(lines, start):
    out = []
    for ln in lines[start + 1:]:
        if not ln.strip():
            break
        out.append(ln)
    df = pd.read_csv(io.StringIO("\n".join(out)), index_col=0)
    df.index = pd.to_datetime(df.index.astype(str), format="%Y%m%d")
    df.columns = [c.strip() for c in df.columns]
    return df.replace([-99.99, -999], np.nan) / 100


L = zipfile.ZipFile(f"{Z}/49_Industry_Portfolios_daily_CSV_202609.zip").read("49_Industry_Portfolios_Daily.csv").decode("latin-1").splitlines()
VW = read_section(L, next(i for i, l in enumerate(L) if "Average Value Weighted Returns -- Daily" in l))
EW = read_section(L, next(i for i, l in enumerate(L) if "Average Equal Weighted Returns -- Daily" in l))
FL = zipfile.ZipFile(f"{Z}/F-F_Research_Data_Factors_daily_CSV_202609.zip").read("F-F_Research_Data_Factors_daily.csv").decode("latin-1").splitlines()
F = read_section(FL, next(i for i, l in enumerate(FL) if l.startswith(",Mkt-RF")) - 1)
S0 = "1982-01-01"                                                   # history for the 50-month averages before 1990
VW, EW, F = VW[VW.index >= S0], EW[EW.index >= S0], F[F.index >= S0]
MKT, RF = F["Mkt-RF"] + F["RF"], F["RF"]
PX, PE, PM = (1 + VW.fillna(0)).cumprod(), (1 + EW.fillna(0)).cumprod(), (1 + MKT).cumprod()
RS, RSE = PX.div(PM, axis=0), PE.div(PM, axis=0)
MA50M_VW, MA50M_EW = PX.rolling(1050).mean(), PE.rolling(1050).mean()   # 50 months ~ 1050 trading days
RS200, RS50, RSE200 = RS.rolling(200).mean(), RS.rolling(50).mean(), RSE.rolling(200).mean()
RS200_rising = RS200 > RS200.shift(20)
RS_hi12 = RS.rolling(252).max()
newhigh_recent = (RS >= RS_hi12 * 0.999).rolling(63).max().astype(bool)
wk = pd.Series(PX.index, index=PX.index)
FRI = wk.groupby([PX.index.isocalendar().year, PX.index.isocalendar().week]).tail(1).index
FRI = FRI[FRI >= "1989-06-01"]
RSW = RS.loc[FRI]; RS40W = RSW.rolling(40).mean()


def trend_ok(variant):
    if variant == "A":
        return (RS > RS200) & RS200_rising
    if variant == "B":
        return RS50 > RS200
    if variant == "C":
        return (RSW > RS40W).reindex(PX.index, method="ffill")
    return newhigh_recent


def run(variant, n_hold=2):
    base = (PX > MA50M_VW) & (PE > MA50M_EW)
    start_ok = (base & trend_ok(variant)).fillna(False)
    score = RS / RS200 - 1
    held, w_by, log, prev, below = {}, {}, [], None, {}
    for d in FRI:
        ok = start_ok.loc[d]
        conf = ok & prev if prev is not None else ok & False
        prev = ok
        for c in list(held):
            rs_below = RS.loc[d, c] < RS200.loc[d, c]
            below[c] = below.get(c, 0) + 1 if rs_below else 0
            if below[c] >= 4 or RS50.loc[d, c] < RS200.loc[d, c]:
                log.append((d, c, "EXIT")); del held[c]; continue
            if held[c] > .5 and (RSE.loc[d, c] < RSE200.loc[d, c] or rs_below):
                held[c] = .5; log.append((d, c, "HALF"))
        cand = score.loc[d][conf].sort_values(ascending=False)
        for c in cand.index:
            if len(held) >= n_hold:
                break
            if c not in held:
                held[c] = 1.0; below[c] = 0; log.append((d, c, "ENTER"))
        w_by[d] = {c: x / n_hold for c, x in held.items()}
    W = pd.DataFrame(0.0, index=PX.index, columns=PX.columns)
    for d, w in w_by.items():
        for c, x in w.items():
            W.loc[d, c] = x
    mask = pd.Series(False, index=PX.index); mask.loc[list(w_by)] = True
    W = W.where(mask, np.nan).ffill().fillna(0)
    h = W.shift(1).fillna(0)
    ret = (h * VW.fillna(0)).sum(axis=1) + (1 - h.sum(axis=1)) * RF
    return ret, h, log


def stats(r, a, b):
    r = r[(r.index >= a) & (r.index <= b)]; rf = RF.reindex(r.index)
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    return dict(CAGR=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1), excess_sharpe=round((r - rf).mean() / r.std() * np.sqrt(252), 2),
                max_dd=round((eq / eq.cummax() - 1).min() * 100, 1))


P = {"tune 1990-2010": ("1990-01-01", "2010-12-31"), "test 2011-2026": ("2011-01-01", "2026-09-30"), "all 1990-2026": ("1990-01-01", "2026-09-30")}
rows, logs, rets = [], {}, {}
for v in "ABCD":
    r, h, log = run(v)
    rets[f"v3-{v}"] = r; logs[v] = log
    for p, (a, b) in P.items():
        inv = h.sum(axis=1); inv = inv[(inv.index >= a) & (inv.index <= b)]
        rows.append(dict(strategy=f"THEME v3-{v}", period=p, invested_pct=round(inv.mean() * 100), **stats(r, a, b)))
for p, (a, b) in P.items():
    rows.append(dict(strategy="Market", period=p, invested_pct=100, **stats(MKT, a, b)))
v2 = pd.read_csv("results/themes/theme_v2_vs_others.csv"); v2 = v2[v2.strategy == "THEME v2 top 2"]
out = pd.concat([pd.DataFrame(rows), v2[["strategy", "period", "invested_pct", "CAGR", "excess_sharpe", "max_dd"]]])
out.to_csv("results/themes/theme_v3_variants.csv", index=False)
pd.DataFrame(rets).to_csv("results/themes/theme_v3_daily_returns.csv")
pd.set_option("display.width", 230)
print(out.pivot_table(index="strategy", columns="period", values=["CAGR", "excess_sharpe", "max_dd"]).round(2).to_string())
print(out[out.period == "all 1990-2026"][["strategy", "invested_pct"]].to_string(index=False))
for v in "ABCD":
    tl, op = [], {}
    for d, c, a in logs[v]:
        if a == "ENTER":
            op[c] = d
        elif a == "EXIT" and c in op:
            a0 = op.pop(c); tl.append((c, a0.date(), d.date(), round((d - a0).days / 30.4), round((PX[c].loc[d] / PX[c].loc[a0] - 1) * 100), round((PM.loc[d] / PM.loc[a0] - 1) * 100)))
    for c, a0 in op.items():
        tl.append((c, a0.date(), "open", round((PX.index[-1] - a0).days / 30.4), round((PX[c].iloc[-1] / PX[c].loc[a0] - 1) * 100), round((PM.iloc[-1] / PM.loc[a0] - 1) * 100)))
    tl = pd.DataFrame(tl, columns=["industry", "in", "out", "months", "industry_pct", "market_pct"])
    tl.to_csv(f"results/themes/theme_v3{v}_timeline.csv", index=False)
    print(f"\nv3-{v}: {len(tl)} holdings, median {tl.months.median()} months, beat the market in {(tl.industry_pct > tl.market_pct).mean()*100:.0f}% of holdings")
