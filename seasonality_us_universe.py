# Point-in-time (arg 'small': Russell 2000 stand-in = ranks 1001-3000) US large-cap universe: the 500 stocks with the highest median weekly $ volume (13 weeks) at each month end.
# Survivorship-free: built from all NYSE/NASDAQ/AMEX common stocks incl. delisted (market-data/breadth/weekly).
import glob, json, gzip, os, pandas as pd
D = "/home/user/market-data/breadth"
dv = {}
for p in glob.glob(f"{D}/weekly/*.json.gz"):
    j = json.load(gzip.open(p, "rt"))
    if len(j) < 13: continue
    df = pd.DataFrame(j, columns=["d", "c", "a", "v"]); df.index = pd.to_datetime(df.d)
    dv[os.path.basename(p)[:-8]] = (df.c * df.v).where(df.c >= 5).resample("ME").last()
DV = pd.DataFrame(dv).sort_index()
DV = DV.rolling(3, min_periods=2).median()
import sys
SMALL = len(sys.argv) > 1 and sys.argv[1] == "small"
rk = DV.rank(axis=1, ascending=False)
top = ((rk > 1000) & (rk <= 3000) & (DV >= 5e6)) if SMALL else (rk <= 500)   # small: ranks 1001-3000, >= ~$1M a day
mem = top[top.index >= "2006-12-31"].stack(); mem = mem[mem].reset_index(); mem.columns = ["month_end", "code", "in"]
mem[["month_end", "code"]].to_csv(("results/seasonality_us/universe_small_monthly.csv.gz" if SMALL else "results/seasonality_us/universe_top500_monthly.csv.gz"), index=False)
print(mem.groupby("month_end").size().describe()); print("ever members since 2007:", mem.code.nunique())
