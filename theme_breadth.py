# Theme detector with REAL breadth: share of an industry's actual stocks above their 50-month average.
# Stocks: every NYSE/NASDAQ/AMEX common stock in EODHD (active + delisted) matched to an SEC industry (SIC) code.
# Weekly. Tune 2003-2014, test 2015-2026 (stock data with delisted names starts ~1998; 50-month MA needs ~4 years).
import os, glob, json, gzip, numpy as np, pandas as pd
D = os.environ.get("BREADTH_DIR", "/home/user/market-data/breadth")
CACHE = os.environ.get("BREADTH_CACHE", "/tmp/claude-0/-home-user/a6daeb83-9561-50fc-9e73-d08f3cf375ea/scratchpad/breadth_wide.pkl")
MIN_PRICE, MIN_DVOL_W = 3.0, 5e6        # eligible: price >= $3 and median weekly $ volume (10 wks) >= $5M (~$1M a day)
MA_W, MIN_HIST_W = 217, 104             # 50 months ~ 217 weeks; a stock needs 2 years of history to count in breadth
MIN_MEMBERS, GROUP_MIN_EVER = 8, 25

def load():
    if os.path.exists(CACHE): return pd.read_pickle(CACHE)
    cl, ad, vo = {}, {}, {}
    for p in glob.glob(f"{D}/weekly/*.json.gz"):
        j = json.load(gzip.open(p, "rt"))
        if len(j) < 10: continue
        c = os.path.basename(p)[:-8]
        df = pd.DataFrame(j, columns=["d", "c", "a", "v"]); df["d"] = pd.to_datetime(df.d).dt.to_period("W-FRI").dt.end_time.dt.normalize()
        df = df.drop_duplicates("d", keep="last").set_index("d")
        cl[c], ad[c], vo[c] = df.c, df.a, df.v
    W = dict(close=pd.DataFrame(cl), adj=pd.DataFrame(ad), vol=pd.DataFrame(vo)); pd.to_pickle(W, CACHE); return W

W = load(); close, adj, vol = W["close"].sort_index(), W["adj"].sort_index(), W["vol"].sort_index()
close = close[close.index <= "2026-11-27"]; adj = adj.reindex(close.index); vol = vol.reindex(close.index)
U = pd.read_csv(f"{D}/universe_sic.csv.gz", dtype=str).fillna("").set_index("code")
sic = U.sic.reindex(close.columns)
# groups: 4-digit SIC if it ever had >= 25 stocks, else 3-digit, else 2-digit
n4 = sic.value_counts(); s3 = sic.str[:3]; n3 = s3.value_counts()
grp = pd.Series([s if n4[s] >= GROUP_MIN_EVER else (s[:3] if n3[s[:3]] >= GROUP_MIN_EVER else s[:2]) for s in sic], index=sic.index)
desc = U.groupby("sic").sic_desc.first()
def gname(g):
    if len(g) == 4: return f"{g} {desc.get(g, '')}"
    sub = sic[grp == g].value_counts().index[:2]; return f"{g}x " + " / ".join(desc.get(s, s) for s in sub)

ret = adj.pct_change(fill_method=None).clip(-0.9, 3.0)
dvol = (close * vol).rolling(10, min_periods=5).median()
elig = (close >= MIN_PRICE) & (dvol >= MIN_DVOL_W)
el_prev = elig.shift(1, fill_value=False)
ma = adj.rolling(MA_W, min_periods=MIN_HIST_W).mean()
above = (adj > ma) & ma.notna()
spy = pd.Series({pd.Timestamp(x[0]): x[2] for x in json.load(gzip.open(f"{D}/SPY_weekly.json.gz", "rt"))})
spy.index = spy.index.to_period("W-FRI").end_time.normalize(); spy = spy[~spy.index.duplicated(keep="last")].reindex(close.index).ffill()
mret = spy.pct_change()
ff = pd.read_csv(os.environ.get("RF_FILE", "/home/user/compounding/results/themes/rf_weekly.csv"), index_col=0, parse_dates=True).iloc[:, 0] if os.path.exists("/home/user/compounding/results/themes/rf_weekly.csv") else None
rf = ff.reindex(close.index).fillna(0) if ff is not None else pd.Series(0.0, index=close.index)

G = {}
for g, cols in grp.groupby(grp).groups.items():
    cols = list(cols); e = el_prev[cols]; r = ret[cols].where(e)
    n_el = e.sum(axis=1)
    ew = r.mean(axis=1).where(n_el >= MIN_MEMBERS)                      # equal-weight index of all eligible members
    dv = dvol[cols].shift(1).where(e)
    top = dv.rank(axis=1, ascending=False) <= 10                        # tradable: 10 most liquid members, equal weight
    tr = r.where(top).mean(axis=1).where(n_el >= MIN_MEMBERS)
    hist_ok = elig[cols] & ma[cols].notna()
    br = (above[cols] & hist_ok).sum(axis=1) / hist_ok.sum(axis=1).replace(0, np.nan)
    br = br.where(hist_ok.sum(axis=1) >= MIN_MEMBERS)
    G[g] = dict(ew=ew, tr=tr, br=br, n=n_el)
EW = pd.DataFrame({g: v["ew"] for g, v in G.items()}); TR = pd.DataFrame({g: v["tr"] for g, v in G.items()})
BR = pd.DataFrame({g: v["br"] for g, v in G.items()}); NN = pd.DataFrame({g: v["n"] for g, v in G.items()})
LVL = (1 + EW.fillna(0)).cumprod().where(EW.notna().cummax())
LMA = LVL.rolling(MA_W, min_periods=MA_W).mean()
RS = LVL.div((1 + mret.fillna(0)).cumprod(), axis=0)
RS40, RS10 = RS.rolling(40, min_periods=40).mean(), RS.rolling(10, min_periods=10).mean()

def run(b_in=.60, b_half=.50, b_out=.40, n_hold=2, rs_rule="C", need_px=True, confirm=2):
    trend = (RS > RS40) if rs_rule == "C" else (RS10 > RS40)
    ok = (BR >= b_in) & trend & (NN >= MIN_MEMBERS)
    if need_px: ok &= LVL > LMA
    ok = ok.rolling(confirm).sum() >= confirm
    score = (RS / RS40 - 1)
    held, below = {}, {}; H = pd.DataFrame(0.0, index=close.index, columns=EW.columns); log = []
    for t, d in enumerate(close.index):
        for g in list(held):
            weak = (RS.at[d, g] < RS40.at[d, g]) if pd.notna(RS40.at[d, g]) else True
            below[g] = below.get(g, 0) + 1 if weak else 0
            b = BR.at[d, g]; full_exit = below[g] >= 4 or (pd.notna(b) and b < b_out) or pd.isna(EW.at[d, g]) or (need_px and LVL.at[d, g] < LMA.at[d, g])
            if rs_rule == "B" and RS10.at[d, g] < RS40.at[d, g]: full_exit = True
            if full_exit: held.pop(g); below.pop(g, None); log.append((d, g, "EXIT")); continue
            held[g] = 0.5 if (weak or (pd.notna(b) and b < b_half)) else 1.0
        cand = score.loc[d][ok.loc[d].fillna(False)].dropna().sort_values(ascending=False)
        for g in cand.index:
            if len(held) >= n_hold: break
            if g not in held: held[g] = 1.0; below[g] = 0; log.append((d, g, "ENTER"))
        for g, w in held.items(): H.at[d, g] = w / n_hold
    Hs = H.shift(1).fillna(0)
    r = (Hs * TR.fillna(0)).sum(axis=1) + (1 - Hs.sum(axis=1)) * rf
    return r, Hs, log

def stats(r, a, b):
    r = r[(r.index >= a) & (r.index <= b)]; f = rf.reindex(r.index); eq = (1 + r).cumprod(); y = len(r) / 52.18
    return dict(CAGR=round((eq.iloc[-1] ** (1 / y) - 1) * 100, 1), excess_sharpe=round((r - f).mean() / r.std() * np.sqrt(52.18), 2),
                max_dd=round((eq / eq.cummax() - 1).min() * 100, 1))
P = {"tune 2003-2014": ("2003-01-01", "2014-12-31"), "test 2015-2026": ("2015-01-01", "2026-11-27"), "all 2003-2026": ("2003-01-01", "2026-11-27")}
