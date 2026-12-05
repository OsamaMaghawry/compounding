# Theme v3-C as a sleeve of the whole COMBO 1 portfolio, 2007-2026: sizes, replace vs add to sectors, year by year.
exec(open("alton_boost.py").read().split("MIX = {")[0])
import numpy as np, pandas as pd
th = pd.read_csv("results/themes/theme_v3_daily_returns.csv", index_col=0, parse_dates=True)
M50 = {"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}
END = "2026-09-30"
def pkg(theme=0.0, sectors=0.10, alton=None, v="v3-C"):
    alton = alton if alton is not None else 1 - theme - sectors
    base, _ = package(mix=M50, mr_size=.50, sector_share=sectors, alton_share=alton)
    return base + theme * th[v].reindex(base.index).fillna(0)
def st(r, name, a="2007-01-03", b=END):
    r = r[(r.index >= a) & (r.index <= b)]; bb = bil.reindex(r.index).fillna(0); eq = (1 + r).cumprod(); yrs = len(r) / 252
    return dict(strategy=name, CAGR=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1), vol=round(r.std() * np.sqrt(252) * 100, 1),
                excess_sharpe=round((r - bb).mean() / r.std() * np.sqrt(252), 2), max_dd=round((eq / eq.cummax() - 1).min() * 100, 1),
                total=round((eq.iloc[-1] - 1) * 100))
spy = R.SPY.reindex(idx).fillna(0)
S = {"COMBO 1 now (Alton 90 + sectors 10)": pkg(),
     "Alton 90 + THEME 10 (replace sectors)": pkg(theme=.10, sectors=0),
     "Alton 80 + sectors 10 + THEME 10": pkg(theme=.10, sectors=.10),
     "Alton 80 + THEME 20": pkg(theme=.20, sectors=0),
     "Alton 70 + THEME 30": pkg(theme=.30, sectors=0),
     "Alton 90 + sectors 10 + THEME 10 on top (110%)": pkg(theme=.10, sectors=.10, alton=.90),
     "SPY buy & hold": spy}
P = {"2007-2026": ("2007-01-03", END), "2007-2010": ("2007-01-03", "2010-12-31"), "2011-2026 (test years)": ("2011-01-01", END),
     "2015-2019": ("2015-01-01", "2019-12-31"), "2020-2026": ("2020-01-01", END)}
rows = [dict(period=p, **st(r, n, a, b)) for p, (a, b) in P.items() for n, r in S.items()]
out = pd.DataFrame(rows); out.to_csv("results/themes/theme_v3C_sleeve_periods.csv", index=False)
yr = pd.DataFrame({n: r[(r.index >= "2007-01-03") & (r.index <= END)].groupby(r[(r.index >= "2007-01-03") & (r.index <= END)].index.year).apply(lambda x: (1 + x).prod() - 1) * 100
                   for n, r in S.items()}).round(1)
yr.to_csv("results/themes/theme_v3C_sleeve_by_year.csv")
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30)
print(out.to_string(index=False)); print(yr.to_string())
