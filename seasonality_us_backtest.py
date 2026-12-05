# EGX seasonality rules, copied exactly, tested on US stocks (point-in-time universes, delisted included).
# Rules (egx_seasonality_scanner.py): per stock, average return of each trading day of the year (slot) over past years,
# weighted by age (<=3y 30%, <=5y 20%, <=7y 15%, <=10y 15%, <=15y 10%, <=20y 10%); expected = sum of the next 21 slots
# from today's trading-day number; keep expected > 0 and |corr(seasonal cumulative path, last 252 days' cumulative path)| >= 0.4;
# score = w(corr) * corr * expected (w = 3 if corr > .7, 2 if > .5, else 1); buy top 10; hold 21 trading days; 5% stop on close.
import os, sys, json, gzip, numpy as np, pandas as pd
UNI = sys.argv[1] if len(sys.argv) > 1 else "large"
D = "/home/user/market-data/egx_daily" if UNI == "egx" else "/home/user/market-data/daily_us"
UFILE = {"large": "results/seasonality_us/universe_top500_monthly.csv.gz", "small": "results/seasonality_us/universe_small_monthly.csv.gz", "egx": "results/seasonality_us/universe_egx_all.csv.gz"}[UNI]
LIQ = float(os.environ.get("LIQ", {"large": 5e6, "small": 1e6, "egx": 10e6}[UNI]))            # 20-day average $ traded per day
COST = float(os.environ.get("COST", {"large": 0.001, "small": 0.003, "egx": 0.01}[UNI]))        # round trip
BENCH = {"large": "SPY", "small": "IWM", "egx": "EGX30"}[UNI]
HOLD, NPICK, STOP = 21, 10, 5.0
YW = [(3, .30), (5, .20), (7, .15), (10, .15), (15, .10), (20, .10)]
OUT = f"results/seasonality_us/{UNI}" + os.environ.get("TAG", ""); os.makedirs(OUT, exist_ok=True)

def load(c):
    p = f"{D}/{c}.json.gz"
    if not os.path.exists(p): return None
    j = json.load(gzip.open(p, "rt"))
    if len(j) < 260: return None
    df = pd.DataFrame(j, columns=["d", "c", "a", "v"]); df.index = pd.to_datetime(df.d)
    df = df[~df.index.duplicated()].sort_index(); df = df[df.a > 0]
    return df

spy = load("EGX30" if UNI == "egx" else "SPY"); cal = spy.index[spy.index >= "1995-01-01"]
rank_in_year = pd.Series(cal.groupby(cal.year).__iter__ and 0, index=cal)
rank_in_year = pd.Series(np.concatenate([np.arange(len(g)) for _, g in pd.Series(cal, index=cal).groupby(cal.year)]), index=cal)
U = pd.read_csv(UFILE, parse_dates=["month_end"], dtype={"code": str}, keep_default_na=False); members = U.groupby("month_end").code.apply(set)
codes = sorted(U.code.unique())

class S:  # one stock, precomputed
    def __init__(s, df):
        s.idx = df.index; s.a = df.a.values; s.dv = (df.c * df.v).rolling(20, min_periods=10).mean().values
        yr = df.index.year.values; s.years = np.unique(yr)
        pos = np.concatenate([np.arange(n) for n in pd.Series(yr).groupby(yr).size().values])
        r = np.full(len(df), np.nan); r[1:] = (s.a[1:] / s.a[:-1] - 1) * 100
        r[pos == 0] = np.nan; r[np.abs(r) >= 100] = np.nan        # within-year returns only, like the EGX code
        s.r_all = np.where(np.isnan(r), 0, r); s.pos = pos
        M = np.full((len(s.years), 252), np.nan); yi = np.searchsorted(s.years, yr)
        ok = (pos >= 1) & (pos <= 252); M[yi[ok], pos[ok] - 1] = r[ok]
        s.M = M
        rr = np.full(len(df), np.nan); rr[1:] = (s.a[1:] / s.a[:-1] - 1) * 100; rr[np.abs(rr) >= 100] = np.nan
        s.rr = rr
    def at(s, t):
        i = s.idx.searchsorted(t, side="right") - 1
        return i if i >= 0 and (t - s.idx[i]).days <= 5 else None

class Multi:  # a ticker's history split at impossible jumps (reused tickers / bad data) into separate companies
    def __init__(m, df):
        r = df.a.pct_change().values
        hi, lo = (0.6, -0.5) if UNI == "egx" else (1.0, -0.75)
        brk = np.where((r > hi) | (r < lo))[0]
        cuts = [0] + list(brk) + [len(df)]
        m.segs = [S(df.iloc[a:b]) for a, b in zip(cuts[:-1], cuts[1:]) if b - a >= 60]
    def pick(m, t):
        for s in m.segs:
            i = s.at(t)
            if i is not None and s.idx[-1] >= t: return s, i
        return None, None
stocks = {}
for c in codes:
    df = load(c)
    if df is not None: stocks[c] = Multi(df)
print(UNI, "stocks loaded", len(stocks), flush=True)

def signal(s, i, t):
    if i < 252: return None
    Y = t.year; yrs = s.years; keep = yrs <= Y
    w = np.array([next((wt for m, wt in YW if Y - y <= m), 0.0) for y in yrs])
    M = s.M.copy(); cy = np.where(yrs == Y)[0]
    if len(cy): M[cy[0], s.pos[i]:] = np.nan                     # current year: only returns known at t
    W = np.where(np.isnan(M), 0, w[:, None]) * keep[:, None]
    tw = W.sum(0); seas = np.where(tw > 0, (np.nan_to_num(M) * W).sum(0) / np.where(tw > 0, tw, 1), 0.0)
    cd = rank_in_year.get(t, 0)
    exp = seas[(cd + np.arange(HOLD)) % 252].sum()
    hist = np.cumsum(seas)
    rec = s.rr[i - 251:i + 1]; rec = np.cumsum(rec[~np.isnan(rec)])
    n = min(len(hist), len(rec))
    corr = abs(np.corrcoef(hist[:n], rec[:n])[0, 1]) if n > 30 else 0.0
    corr = 0.0 if np.isnan(corr) else corr
    return exp, corr

def outcome(s, i, t_end_dates):
    p0 = s.a[i]; path = []
    for d in t_end_dates:
        j = max(s.idx.searchsorted(d, side="right") - 1, i)
        path.append(s.a[j] / p0 - 1)
    path = np.array(path); hit = np.where(path * 100 <= -STOP)[0]
    return (path[hit[0]] if len(hit) else path[-1]), path[-1]

starts = [k for k in range(len(cal)) if cal[k] >= pd.Timestamp("2008-01-02")][::HOLD]
rows, picks_log = [], []
for k in starts:
    t = cal[k]; ends = cal[k + 1:k + 1 + HOLD]
    if len(ends) < HOLD: break
    me = members.index[members.index < t]
    if not len(me): continue
    uni = members[me[-1]]
    cand = []
    for c in uni:
        m = stocks.get(c)
        if m is None: continue
        s, i = m.pick(t)
        if s is None or not (s.dv[i] >= LIQ): continue
        sg = signal(s, i, t)
        if sg is None: continue
        r_stop, r_hold = outcome(s, i, ends)
        cand.append((c, sg[0], sg[1], r_stop, r_hold))
    if len(cand) < NPICK * 2: continue
    C = pd.DataFrame(cand, columns=["code", "exp", "corr", "r_stop", "r_hold"])
    C["cw"] = np.where(C["corr"] > .7, 3, np.where(C["corr"] > .5, 2, 1)); C["score"] = C.cw * C["corr"] * C.exp
    egx = C[(C.exp > 0) & (C["corr"] >= 0.4)].nlargest(NPICK, "score")
    exp_only = C[C.exp > 0].nlargest(NPICK, "exp")
    worst = C.nsmallest(NPICK, "exp")
    b = spy if BENCH in ("SPY", "EGX30") else load(BENCH)
    bj = lambda d: b.a.iloc[b.index.searchsorted(d, side="right") - 1]
    rows.append(dict(start=t, end=ends[-1], n_universe=len(C), n_qualified=int(((C.exp > 0) & (C["corr"] >= .4)).sum()),
                     egx=egx.r_stop.sum() / NPICK - COST * len(egx) / NPICK, egx_nostop=egx.r_hold.sum() / NPICK - COST * len(egx) / NPICK,
                     exp_only=exp_only.r_stop.sum() / NPICK - COST, lowest_exp=worst.r_stop.mean() - COST,
                     ew_universe=C.r_hold.mean(), ew_universe_stop=C.r_stop.mean(), bench=bj(ends[-1]) / bj(t) - 1))
    picks_log += [dict(start=t.date(), code=r.code, exp=round(r.exp, 2), corr=round(r.corr, 2), ret_pct=round(r.r_stop * 100, 2)) for r in egx.itertuples()]
    # random 10 baseline: store the pool of stop-returns for this cycle
    rows[-1]["_pool"] = C.r_stop.values
    if len(rows) % 24 == 0: print(t.date(), len(C), flush=True)

R = pd.DataFrame(rows).set_index("start")
rng = np.random.default_rng(7)
rand = np.array([[rng.choice(p, NPICK, replace=False).mean() - COST for p in R._pool] for _ in range(500)])  # 500 random portfolios
R = R.drop(columns="_pool")
R.to_csv(f"{OUT}/cycles.csv"); pd.DataFrame(picks_log).to_csv(f"{OUT}/picks.csv", index=False)
rf = pd.read_csv("results/themes/rf_weekly.csv", index_col=0, parse_dates=True).rf
rfc = pd.Series([(1 + rf[(rf.index > a) & (rf.index <= b)]).prod() - 1 for a, b in zip(R.index, R.end)], index=R.index)
def st(x, mask=None):
    x = pd.Series(x, index=R.index); f = rfc
    if mask is not None: x, f = x[mask], f[mask]
    eq = (1 + x).cumprod(); yrs = (x.index[-1] - x.index[0]).days / 365.25 + HOLD / 252
    return dict(CAGR=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1), vol=round(x.std() * np.sqrt(252 / HOLD) * 100, 1),
                excess_sharpe=round((x - f).mean() / x.std() * np.sqrt(252 / HOLD), 2), max_dd=round((eq / eq.cummax() - 1).min() * 100, 1),
                win_vs_bench=round((x > R.bench[x.index]).mean() * 100))
cols = {"EGX rules (10 stocks, 5% stop)": "egx", "EGX rules, no stop": "egx_nostop", "Expected return only (no corr filter)": "exp_only",
        "LOWEST expected return 10 (placebo)": "lowest_exp", "Equal-weight universe": "ew_universe", f"{BENCH}": "bench"}
PER = {"2008-2026": None, "2008-2016": R.index < "2017-01-01", "2017-2026": R.index >= "2017-01-01", "2020-2026": R.index >= "2020-01-01"}
out = []
for p, m in PER.items():
    for n, c in cols.items(): out.append(dict(period=p, strategy=n, **st(R[c], m)))
    rs = [st(rand[i], m) for i in range(500)]
    out.append(dict(period=p, strategy="Random 10 (median of 500)", **{k: float(np.median([r[k] for r in rs])) for k in rs[0]}))
    egx_cagr = st(R.egx, m)["CAGR"]; out[-1]["egx_beats_pct_of_random"] = round(np.mean([r["CAGR"] < egx_cagr for r in rs]) * 100)
O = pd.DataFrame(out); O.to_csv(f"{OUT}/summary.csv", index=False)
yr = pd.DataFrame({n: (1 + R[c]).groupby(R.index.year).prod() - 1 for n, c in cols.items()}).mul(100).round(1)
yr.to_csv(f"{OUT}/by_year.csv")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20)
print(O.to_string(index=False)); print(yr.to_string())
print("avg universe", R.n_universe.mean().round(), "avg qualified", R.n_qualified.mean().round())
