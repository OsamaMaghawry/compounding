# Rebuild of the earlier EGX seasonality backtest (rules from the earlier session), plus the baselines it was missing:
# equal-weight basket of the same stocks, random picks, and a placebo (lowest seasonal score).
#
# Rules reproduced:
#  - universe: the scanner's Google-Drive ticker list (today's list -> survivorship bias, as before); EODHD daily prices
#  - data cleaning: drop zero-volume rows and one-day spikes that snap back next day; a stock whose cycle window still holds
#    an impossible one-day jump (> +-60%) is left out of that cycle (as before; note this uses the window's future prices,
#    applied identically to every strategy and baseline)
#  - signal = the live scanner's (weighted day-of-year seasonality, 21-day expected return > 0, |corr| >= 0.4, opportunity score)
#  - scan on day X, buy top 10 at the NEXT trading day's close, hold 21 trading days, 5% stop on the daily close (sold at that close)
#  - back-to-back cycles: the exit day is the next scan day; median (and range) over the 21 possible start days
#  - options: Jan-Mar pause (cycles whose entry falls in Jan-Mar are skipped, money parked; the 21-day rhythm continues), money market 12%/yr on idle cash,
#    keep stocks that stay in the next top 10 (no sell + rebuy), liquidity 2M EGP (scanner: adjusted price x shares) or
#    10M EGP (actual close x shares), slippage 0/1/2% round trip (half on each side)
import os, sys, json, gzip, time, numpy as np, pandas as pd
D = "/home/user/market-data/egx_daily"
OUT = "results/egx_backtest_rebuild"; os.makedirs(OUT, exist_ok=True)
START, END = "2019-01-01", "2026-12-31"
HOLD, NPICK, STOP_PCT = 21, 10, 5.0
YW = [(3, .30), (5, .20), (7, .15), (10, .15), (15, .10), (20, .10)]
MM_DAILY = 1.12 ** (1 / 245) - 1

def load(c):
    p = f"{D}/{c}.json.gz"
    if not os.path.exists(p): return None
    j = json.load(gzip.open(p, "rt"))
    if not j: return None
    df = pd.DataFrame(j, columns=["d", "c", "a", "v"]); df.index = pd.to_datetime(df.d)
    return df[~df.index.duplicated()].sort_index()

def clean(df):
    n0 = len(df)
    df = df[(df.v > 0) & (df.a > 0) & (df.c > 0)].copy()
    for _ in range(5):                         # one-day spikes that snap back: |move| > 15% and the next day returns within 5%
        a = df.a.values
        if len(a) < 3: break
        r1 = a[1:-1] / a[:-2] - 1; back = a[2:] / a[:-2] - 1
        bad = np.where((np.abs(r1) > .15) & (np.abs(back) < .05))[0] + 1
        if not len(bad): break
        df = df.drop(df.index[bad])
    return df, n0 - len(df)

tick = pd.read_csv(f"{D}/drive_ticker_list.csv").iloc[:, 0].astype(str).str.replace(".CA", "").str.replace(".EGX", "").str.strip().unique()
bench = load("EGX30"); cal = bench.index
P, removed = {}, 0
for c in tick:
    df = load(c)
    if df is None or len(df) < 260: continue
    df, k = clean(df); removed += k; P[c] = df
print(f"stocks {len(P)}, bad rows removed {removed}", flush=True)
codes = sorted(P)
ADJ = pd.DataFrame({c: P[c].a for c in codes}).reindex(cal)
CLS = pd.DataFrame({c: P[c].c for c in codes}).reindex(cal)
VOL = pd.DataFrame({c: P[c].v for c in codes}).reindex(cal)
ADJF = ADJ.ffill()
JUMP = (ADJ / ADJF.shift(1) - 1).abs() > .60
rank_in_year = pd.Series(np.concatenate([np.arange(len(g)) for _, g in pd.Series(cal, index=cal).groupby(cal.year)]), index=cal)

class S:  # seasonality inputs of one stock (same maths as the live scanner)
    def __init__(s, df):
        s.idx = df.index; s.a = df.a.values
        s.liq_adj = (df.v * df.a).rolling(20, min_periods=1).mean().values
        s.liq_raw = (df.v * df.c).rolling(20, min_periods=1).mean().values
        yr = df.index.year.values; s.years = np.unique(yr)
        pos = np.concatenate([np.arange(n) for n in pd.Series(yr).groupby(yr).size().values]); s.pos = pos
        r = np.full(len(df), np.nan); r[1:] = (s.a[1:] / s.a[:-1] - 1) * 100; s.rr = np.where(np.abs(r) >= 100, np.nan, r)
        M = np.full((len(s.years), 252), np.nan); yi = np.searchsorted(s.years, yr)
        ok = (pos >= 1) & (pos <= 252) & (np.abs(np.nan_to_num(r)) < 100); M[yi[ok], pos[ok] - 1] = r[ok]; s.M = M
    def signal(s, t):
        i = s.idx.searchsorted(t, side="right") - 1
        if i < 0 or (t - s.idx[i]).days > 10 or i + 1 < 252: return None
        Y = t.year; yrs = s.years
        w = np.array([next((wt for m, wt in YW if Y - y <= m), 0.0) for y in yrs]) * (yrs <= Y)
        M = s.M.copy(); cy = np.where(yrs == Y)[0]
        if len(cy): M[cy[0], s.pos[i]:] = np.nan
        W = np.where(np.isnan(M), 0, w[:, None]); tw = W.sum(0)
        seas = np.where(tw > 0, (np.nan_to_num(M) * W).sum(0) / np.where(tw > 0, tw, 1), 0.0)
        cd = rank_in_year.get(t, 0); exp = seas[(cd + np.arange(HOLD)) % 252].sum()
        hist = np.cumsum(seas); rec = s.rr[max(i - 250, 1):i + 1]; rec = np.cumsum(rec[~np.isnan(rec)])
        n = min(len(hist), len(rec))
        corr = abs(np.corrcoef(hist[:n], rec[:n])[0, 1]) if n > 30 else 0.0
        return exp, (0.0 if np.isnan(corr) else corr), s.liq_adj[i], s.liq_raw[i]

# ---------- 1. scan every trading day once (saved, so later tests run fast) ----------
SCANF = f"{OUT}/scans_all_days.csv.gz"
days = cal[(cal >= START) & (cal <= END)]
if os.path.exists(SCANF):
    SC = pd.read_csv(SCANF, parse_dates=["day"])
else:
    t0 = time.time(); SS = {c: S(P[c]) for c in codes}; rows = []
    for k, t in enumerate(days):
        for c, s in SS.items():
            g = s.signal(t)
            if g: rows.append((t, c, g[0], g[1], g[2], g[3]))
        if k % 250 == 0: print("scan", t.date(), round(time.time() - t0), "s", flush=True)
    SC = pd.DataFrame(rows, columns=["day", "code", "exp", "corr", "liq_adj", "liq_raw"])
    SC["score"] = np.where(SC["corr"] > .7, 3, np.where(SC["corr"] > .5, 2, 1)) * SC["corr"] * SC.exp.abs()
    SC.round(5).to_csv(SCANF, index=False)
SCD = {d: g for d, g in SC.groupby("day")}
cidx = {d: i for i, d in enumerate(cal)}
jump_fwd = {}  # stock has a >60% one-day jump within [entry, entry+HOLD]

def window_has_jump(entry_i):
    if entry_i not in jump_fwd:
        jump_fwd[entry_i] = set(JUMP.columns[JUMP.iloc[entry_i:entry_i + HOLD + 1].any().values])
    return jump_fwd[entry_i]

def pick(scan_day, entry_i, method, liq, rng=None):
    g = SCD.get(scan_day)
    if g is None: return []
    lq = g.liq_raw if liq == "10M" else g.liq_adj
    g = g[lq >= (10e6 if liq == "10M" else 2e6)]
    g = g[~g.code.isin(window_has_jump(entry_i))]
    if method == "season": return g[(g.exp > 0) & (g["corr"] >= .4)].nlargest(NPICK, "score").code.tolist()
    if method == "placebo": return g.nsmallest(NPICK, "exp").code.tolist()
    if method == "random": return list(rng.choice(g.code.values, min(NPICK, len(g)), replace=False))
    if method == "ew": return g.code.tolist()

ADJV = ADJF.values; col = {c: i for i, c in enumerate(codes)}

def sim(first_scan_i, last_i, method="season", pause=None, mm=False, keep=False, liq="2M", stop=True, slip=0.0, seed=0):
    rng = np.random.default_rng(seed)
    cash, pos, trades = 1.0, {}, 0          # pos: code -> [value, stop_ref, last_price]
    eq = []; scan_i = first_scan_i; pending = None; cyc = []
    i = first_scan_i
    def plan(si):
        nonlocal pending
        ei = si + 1
        if ei > last_i: return
        if pause and cal[ei].month in pause:      # paused: skip this cycle (money parked), keep the 21-day rhythm
            pending = ("pause", si + HOLD); return
        pending = ("buy", ei, pick(cal[si], ei, method, liq, rng))
    plan(scan_i); sell_on_scan = False
    start_val = None
    while i <= last_i:
        # mark to market
        for c, p in list(pos.items()):
            px = ADJV[i, col[c]]
            if not np.isnan(px):
                p[0] *= px / p[2]; p[2] = px
                if stop and px <= p[1] * (1 - STOP_PCT / 100):
                    cash += p[0] * (1 - slip / 2); trades += 1; del pos[c]
        if mm and i > first_scan_i: cash *= 1 + MM_DAILY
        # cycle mechanics
        if pending and pending[0] == "pause" and i == pending[1]:
            plan(i)
        elif pending and pending[0] == "buy" and i == pending[1]:
            target = pending[2]
            for c in list(pos):
                if not (keep and c in target): cash += pos[c][0] * (1 - slip / 2); trades += 1; del pos[c]
            V = cash + sum(p[0] for p in pos.values()); n = max(len(target), NPICK) if method != "ew" else max(len(target), 1)
            new = [c for c in target if c not in pos]
            amt = min(V / n, cash / len(new)) if new else 0
            for c in new:
                px = ADJV[i, col[c]]
                if np.isnan(px): continue
                cash -= amt; pos[c] = [amt * (1 - slip / 2), px, px]; trades += 1
            for c in target:
                if c in pos: pos[c][1] = pos[c][2]          # stop reference = this cycle's entry price
            cyc.append((cal[i], V)); exit_i = i + HOLD
            pending = ("scan", exit_i)
        if pending and pending[0] == "scan" and i == pending[1]:
            plan(i)
            if not keep or pending[0] == "pause":       # pause: everything is sold at this exit and parked
                for c in list(pos): cash += pos[c][0] * (1 - slip / 2); trades += 1; del pos[c]
        eq.append(cash + sum(p[0] for p in pos.values()))
        i += 1
    e = pd.Series(eq, index=cal[first_scan_i:last_i + 1])
    return e, trades

def stats(e, trades):
    r = e.pct_change().dropna(); yrs = (e.index[-1] - e.index[0]).days / 365.25
    return dict(total=(e.iloc[-1] / e.iloc[0] - 1) * 100, cagr=((e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1) * 100,
                maxdd=((e / e.cummax()) - 1).min() * 100, sharpe=r.mean() / r.std() * np.sqrt(245) if r.std() > 0 else 0,
                trades_yr=trades / yrs)

def run(period, label, n_seeds=1, **kw):
    a, b = period; idx = np.where((cal >= a) & (cal <= b))[0]; first, last = idx[0], idx[-1]
    res, eqs = [], []
    for off in range(HOLD):
        for sd in range(n_seeds):
            e, tr = sim(first + off, last, seed=sd * 100 + off, **kw); res.append(stats(e, tr)); eqs.append(e)
    R = pd.DataFrame(res)
    def yret(e):
        ye = e.resample("YE").last(); prev = ye.shift(1); prev.iloc[0] = e.iloc[0]
        x = (ye / prev - 1) * 100; x.index = x.index.year; return x
    yearly = pd.DataFrame([yret(e) for e in eqs]).median()
    row = dict(label=label, period=f"{a[:4]}-{b[:4]}", total_med=R.total.median(), total_min=R.total.min(), total_max=R.total.max(),
               cagr_med=R.cagr.median(), maxdd_med=R.maxdd.median(), maxdd_worst=R.maxdd.min(), sharpe_med=R.sharpe.median(),
               trades_yr=R.trades_yr.median(), **{f"y{y}": v for y, v in yearly.items()})
    return row, eqs

if __name__ == "__main__":
    FULL, P1, P2 = ("2019-01-01", "2026-12-31"), ("2019-01-01", "2023-12-31"), ("2024-01-01", "2026-12-31")
    rows = []
    def add(r): rows.append(r[0]); print({k: (round(v, 1) if isinstance(v, float) else v) for k, v in r[0].items() if not k.startswith("y")}, flush=True)
    # A. the earlier main table (no keep, 2M scanner liquidity): pause x MM x slippage, three periods
    for per in (P1, P2, FULL):
        for pz in (None, (1, 2, 3)):
            for mm in (False, True):
                for sl in (0.0, 0.02):
                    add(run(per, f"A season pause={'JanMar' if pz else 'none'} MM={mm} slip={sl:.0%}", pause=pz, mm=mm, slip=sl))
    # B. the earlier final table: Jan-Mar pause + MM, keep x liquidity x stop x slippage (full period)
    for kp in (False, True):
        for lq in ("2M", "10M"):
            for st in (True, False):
                for sl in (0.0, 0.01, 0.02):
                    add(run(FULL, f"B season keep={kp} liq={lq} stop={'5%' if st else 'none'} slip={sl:.0%}", pause=(1, 2, 3), mm=True, keep=kp, liq=lq, stop=st, slip=sl))
    # C. NEW baselines, same rules as the best version (pause + MM + keep + 10M + 5% stop) and the plain version
    for name, kw in [("best (pause+MM+keep+10M+stop)", dict(pause=(1, 2, 3), mm=True, keep=True, liq="10M", stop=True)),
                     ("plain (10M, stop, no pause/MM/keep)", dict(liq="10M", stop=True))]:
        for sl in (0.0, 0.01, 0.02):
            for m, ns in (("season", 1), ("placebo", 1), ("random", 5), ("ew", 1)):
                add(run(FULL, f"C {name} {m} slip={sl:.0%}", n_seeds=ns, method=m, slip=sl, **kw))
    # D. NEW: hold every liquid stock, equal weight, no stop, no pause (rolled every 21 days, only changes trade), 1% slippage
    for sl in (0.0, 0.01):
        add(run(FULL, f"D EW all liquid (10M), keep, no stop slip={sl:.0%}", method="ew", keep=True, liq="10M", stop=False, slip=sl))
    eb = bench.a[(bench.index >= FULL[0])]; rows.append(dict(label="EGX30 buy & hold", period="2019-2026", total_med=(eb.iloc[-1] / eb.iloc[0] - 1) * 100,
                cagr_med=((eb.iloc[-1] / eb.iloc[0]) ** (365.25 / (eb.index[-1] - eb.index[0]).days) - 1) * 100, maxdd_med=((eb / eb.cummax()) - 1).min() * 100))
    pd.DataFrame(rows).round(2).to_csv(f"{OUT}/all_results.csv", index=False)
    print("done", flush=True)
