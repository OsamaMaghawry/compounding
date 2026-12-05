#!/usr/bin/env python3
"""Theme detector research on the Fama-French 49 industries (daily, 1926-2026; survivorship-free, CRSP).
At each month-end, using data up to that day only:
  theme candidate = beats the market over 3, 6 and 12 months; 6-month relative strength positive at >= 9 of the last 12
  month-ends; 12-month relative-strength line rising smoothly (R2 >= 0.6, positive slope); the EQUAL-weighted industry
  also beats the market over 12 months (breadth); price above its 200-day average; qualifies two month-ends in a row.
  Ranked by 12-month relative strength x R2. Hold the top N (equal weight) from the next day.
Exit: half when 6-month RS < 0 or the equal-weighted breadth fails; all when also below the 200-day average or the
score fails two month-ends running; half trimmed at a blow-off (price > 1.6 x its 200-day average).
Compared with plain momentum (top N industries by 12-month return) and the market. Idle money earns T-bills."""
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


lines = zipfile.ZipFile(f"{Z}/49_Industry_Portfolios_daily_CSV_202609.zip").read("49_Industry_Portfolios_Daily.csv").decode("latin-1").splitlines()
vw_i = next(i for i, l in enumerate(lines) if "Average Value Weighted Returns -- Daily" in l)
ew_i = next(i for i, l in enumerate(lines) if "Average Equal Weighted Returns -- Daily" in l)
VW, EW = read_section(lines, vw_i), read_section(lines, ew_i)
fl = zipfile.ZipFile(f"{Z}/F-F_Research_Data_Factors_daily_CSV_202609.zip").read("F-F_Research_Data_Factors_daily.csv").decode("latin-1").splitlines()
F = read_section(fl, next(i for i, l in enumerate(fl) if l.startswith(",Mkt-RF")) - 1)
MKT, RF = F["Mkt-RF"] + F["RF"], F["RF"]
START = "1988-01-01"
VW, EW, MKT, RF = (x[x.index >= START] for x in (VW, EW, MKT, RF))
PX, PXE, PM = (1 + VW.fillna(0)).cumprod(), (1 + EW.fillna(0)).cumprod(), (1 + MKT).cumprod()
RS = PX.div(PM, axis=0)
RSE = PXE.div(PM, axis=0)
MA200 = PX.rolling(200).mean()
ME = PX.groupby([PX.index.year, PX.index.month]).tail(1).index          # month-end trading days


def r2_slope(y):
    x = np.arange(len(y)); y = np.log(y)
    if np.isnan(y).any():
        return 0.0, 0.0
    b, a = np.polyfit(x, y, 1)
    r2 = 1 - ((y - (a + b * x)) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return r2, b


def snapshot(d):
    i = PX.index.get_loc(d)
    if i < 504:
        return None
    rs = RS.iloc[: i + 1]
    out = pd.DataFrame(index=PX.columns)
    for n, lab in ((63, "r3"), (126, "r6"), (252, "r12")):
        out[lab] = rs.iloc[-1] / rs.iloc[-1 - n] - 1
    out["e12"] = RSE.iloc[i] / RSE.iloc[i - 252] - 1
    out["above200"] = PX.iloc[i] > MA200.iloc[i]
    out["ext"] = PX.iloc[i] / MA200.iloc[i]
    r2s = {c: r2_slope(rs[c].values[-252:]) for c in PX.columns}
    out["r2"] = [r2s[c][0] if r2s[c][1] > 0 else 0.0 for c in PX.columns]
    out["mom12"] = PX.iloc[i] / PX.iloc[i - 252] - 1
    return out


snaps = {d: snapshot(d) for d in ME if snapshot is not None}
snaps = {d: s for d, s in snaps.items() if s is not None}
dates = sorted(snaps)
# persistence: share of the last 12 month-ends with 6-month RS > 0
r6_hist = pd.DataFrame({d: snaps[d]["r6"] for d in dates}).T
persist = (r6_hist > 0).rolling(12).mean()


def theme_ok(d):
    s = snaps[d]
    ok = (s.r3 > 0) & (s.r6 > 0) & (s.r12 > 0) & (persist.loc[d] >= 0.75) & (s.r2 >= 0.6) & (s.e12 > 0) & s.above200
    return ok.fillna(False)


def run_theme(n_hold=1):
    w_by_date, log, held, prev_ok, fail_count = {}, [], {}, None, {}
    for d in dates:
        s, ok = snaps[d], theme_ok(d)
        conf = ok & (prev_ok if prev_ok is not None else ok & False)
        prev_ok = ok
        # manage holdings: weight per holding = 1/n_hold, halves possible
        for c in list(held):
            fail_count[c] = 0 if ok[c] else fail_count.get(c, 0) + 1
            warn = (s.r6[c] < 0) or (s.e12[c] <= 0)
            out_all = (warn and not s.above200[c]) or fail_count[c] >= 2
            if out_all:
                log.append((d, c, "EXIT", held[c])); del held[c]; continue
            if warn and held[c] > 0.5:
                held[c] = 0.5; log.append((d, c, "HALF (weakening)", 0.5))
            if s.ext[c] > 1.6 and held[c] > 0.5:
                held[c] = 0.5; log.append((d, c, "HALF (blow-off)", 0.5))
        cand = s[conf].assign(score=lambda x: x.r12 * x.r2).sort_values("score", ascending=False)
        for c in cand.index:
            if len(held) >= n_hold:
                break
            if c not in held:
                held[c] = 1.0; fail_count[c] = 0; log.append((d, c, "ENTER", 1.0))
        w_by_date[d] = {c: f / n_hold for c, f in held.items()}
    return w_by_date, log


def run_momentum(n_hold=1):
    w = {}
    for d in dates:
        top = snaps[d].mom12.sort_values(ascending=False).index[:n_hold]
        w[d] = {c: 1 / n_hold for c in top}
    return w, []


def daily_returns(w_by_date):
    W = pd.DataFrame(index=VW.index, columns=VW.columns, dtype=float)
    for d, w in w_by_date.items():
        W.loc[d] = 0.0
        for c, x in w.items():
            W.loc[d, c] = x
    W = W.ffill().fillna(0)
    held = W.shift(1).fillna(0)
    ret = (held * VW.fillna(0)).sum(axis=1) + (1 - held.sum(axis=1)) * RF
    return ret, held


def stats(r, a, b):
    r = r[(r.index >= a) & (r.index <= b)]; rf = RF.reindex(r.index)
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    return dict(CAGR=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1), vol=round(r.std() * np.sqrt(252) * 100, 1),
                excess_sharpe=round((r - rf).mean() / r.std() * np.sqrt(252), 2), max_dd=round((eq / eq.cummax() - 1).min() * 100, 1))


PERIODS = {"tune 1990-2010": ("1990-01-01", "2010-12-31"), "test 2011-2026": ("2011-01-01", "2026-09-30"), "all 1990-2026": ("1990-01-01", "2026-09-30")}
rows, logs = [], {}
for name, fn, n in (("THEME top 1", run_theme, 1), ("THEME top 2", run_theme, 2), ("Momentum top 1", run_momentum, 1), ("Momentum top 2", run_momentum, 2)):
    w, log = fn(n)
    r, held = daily_returns(w)
    if log:
        logs[name] = log
    for p, (a, b) in PERIODS.items():
        st = stats(r, a, b)
        inv = held.sum(axis=1); inv = inv[(inv.index >= a) & (inv.index <= b)]
        rows.append(dict(strategy=name, period=p, invested_pct=round(inv.mean() * 100), **st))
for p, (a, b) in PERIODS.items():
    rows.append(dict(strategy="Market", period=p, invested_pct=100, **stats(MKT, a, b)))
out = pd.DataFrame(rows)
out.to_csv("results/themes/theme_vs_momentum.csv", index=False)
pd.set_option("display.width", 220)
print(out.pivot_table(index="strategy", columns="period", values=["CAGR", "excess_sharpe", "max_dd"]).round(2).to_string())
print("\nTime invested (%):", out[out.period == "all 1990-2026"].set_index("strategy").invested_pct.to_dict())
lg = pd.DataFrame(logs["THEME top 2"], columns=["date", "industry", "action", "weight"])
lg.to_csv("results/themes/theme_top2_log.csv", index=False)
# compact timeline: entry -> exit per industry
tl, open_ = [], {}
for d, c, a, x in logs["THEME top 2"]:
    if a == "ENTER":
        open_[c] = d
    elif a == "EXIT" and c in open_:
        a0 = open_.pop(c)
        rr = PX[c].loc[d] / PX[c].loc[a0] - 1; rm = PM.loc[d] / PM.loc[a0] - 1
        tl.append((c, a0.date(), d.date(), round(rr * 100), round(rm * 100)))
for c, a0 in open_.items():
    tl.append((c, a0.date(), "open", round((PX[c].iloc[-1] / PX[c].loc[a0] - 1) * 100), round((PM.iloc[-1] / PM.loc[a0] - 1) * 100)))
tl = pd.DataFrame(tl, columns=["industry", "in", "out", "industry_return_pct", "market_return_pct"])
tl.to_csv("results/themes/theme_top2_timeline.csv", index=False)
print("\nTHEME top 2 - every holding (in -> out):")
print(tl.to_string(index=False))
