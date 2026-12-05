# Theme detector v3-C made tradable: each Fama-French industry is mapped to an ETF; an industry can only be picked on dates
# when its ETF exists; returns come from the ETF (adjusted close), with trading costs. Then tested as a sleeve of COMBO 1.
import os, json, gzip, numpy as np, pandas as pd
exec(open("theme_research_v3.py").read().split('\nP = {"tune')[0])
J = "/home/user/market-data/eodhd_cache/json"
MAP = {  # FF industry -> ETF (None = no ETF that tracks it; the industry is then skipped)
    "Agric": "MOO", "Food": "PBJ", "Soda": "PBJ", "Beer": "PBJ", "Smoke": None, "Toys": None, "Fun": "PEJ", "Books": None,
    "Hshld": "XLP", "Clths": "XRT", "Hlth": "XHS", "MedEq": "IHI", "Drugs": "XPH", "Chems": "XLB", "Rubbr": None, "Txtls": None,
    "BldMt": "XHB", "Cnstr": "PKB", "Steel": "SLX", "FabPr": None, "Mach": "XLI", "ElcEq": None, "Autos": None, "Aero": "ITA",
    "Ships": None, "Guns": "ITA", "Gold": "GDX", "Mines": "XME", "Coal": "KOL", "Oil": "XOP", "Util": "XLU", "Telcm": "IYZ",
    "PerSv": None, "BusSv": None, "Hardw": "IYW", "Softw": "IGV", "Chips": "SMH", "LabEq": None, "Paper": "WOOD", "Boxes": None,
    "Trans": "IYT", "Whlsl": None, "Rtail": "XRT", "Meals": None, "Banks": "KBE", "Insur": "KIE", "RlEst": "IYR", "Fin": "XLF", "Other": None}
COST = 0.001   # per unit of weight traded (spread + commission on liquid ETFs)

def etf(t):
    j = json.load(gzip.open(f"{J}/eod_{t}.US_2001-01-01_2026-12-02.json.gz", "rt"))
    s = pd.Series({pd.Timestamp(x["date"]): x["adjusted_close"] for x in j}); return s[~s.index.duplicated()]
ETF = {t: etf(t) for t in set(v for v in MAP.values() if v)} | {"XME": etf("XME")}
E = pd.DataFrame(ETF).reindex(PX.index)
ER = pd.DataFrame({c: E[MAP[c]].pct_change(fill_method=None) for c in PX.columns if MAP.get(c)})
coal_after = E["KOL"].last_valid_index()
ER.loc[ER.index > coal_after, "Coal"] = E["XME"].pct_change(fill_method=None)[ER.index > coal_after]   # coal ETF closed 2020 -> XME
avail = pd.DataFrame(False, index=PX.index, columns=PX.columns)
for c in ER.columns:
    s = E[MAP[c]] if c != "Coal" else E["KOL"].combine_first(E["XME"].where(E.index > coal_after))
    avail[c] = s.notna().rolling(20).sum() >= 20

def run_tradable(tradable_only=True, use_etf=True, n_hold=2):
    base = (PX > MA50M_VW) & (PE > MA50M_EW)
    start_ok = (base & trend_ok("C")).fillna(False)
    if tradable_only: start_ok &= avail
    score = RS / RS200 - 1
    held, w_by, log, prev, below = {}, {}, [], None, {}
    for d in FRI:
        ok = start_ok.loc[d]; conf = ok & prev if prev is not None else ok & False; prev = ok
        for c in list(held):
            rs_below = RS.loc[d, c] < RS200.loc[d, c]; below[c] = below.get(c, 0) + 1 if rs_below else 0
            if below[c] >= 4 or RS50.loc[d, c] < RS200.loc[d, c]: log.append((d, c, "EXIT")); del held[c]; continue
            if held[c] > .5 and (RSE.loc[d, c] < RSE200.loc[d, c] or rs_below): held[c] = .5; log.append((d, c, "HALF"))
        for c in score.loc[d][conf].sort_values(ascending=False).index:
            if len(held) >= n_hold: break
            if c not in held: held[c] = 1.0; below[c] = 0; log.append((d, c, "ENTER"))
        w_by[d] = {c: x / n_hold for c, x in held.items()}
    W = pd.DataFrame(0.0, index=PX.index, columns=PX.columns)
    for d, w in w_by.items():
        for c, x in w.items(): W.loc[d, c] = x
    mask = pd.Series(False, index=PX.index); mask.loc[list(w_by)] = True
    W = W.where(mask, np.nan).ffill().fillna(0); h = W.shift(1).fillna(0)
    R = ER.reindex(columns=PX.columns).fillna(0) if use_etf else VW.fillna(0)
    ret = (h * R).sum(axis=1) + (1 - h.sum(axis=1)) * RF - h.diff().abs().sum(axis=1).fillna(0) * COST
    return ret, h, log

A, B = "2007-01-03", "2026-09-30"
def st(r, name, a=A, b=B):
    r = r[(r.index >= a) & (r.index <= b)]; f = RF.reindex(r.index).fillna(0); eq = (1 + r).cumprod(); y = len(r) / 252
    return dict(strategy=name, CAGR=round((eq.iloc[-1] ** (1 / y) - 1) * 100, 1), vol=round(r.std() * np.sqrt(252) * 100, 1),
                excess_sharpe=round((r - f).mean() / r.std() * np.sqrt(252), 2), max_dd=round((eq / eq.cummax() - 1).min() * 100, 1))
os.makedirs("results/themes/etf", exist_ok=True)
v0, _, _ = run("C")
v1, _, _ = run_tradable(True, False)
v2, h2, log2 = run_tradable(True, True)
alone = [st(v0, "v3-C all 49 industries, index returns (research)"), st(v1, "v3-C ETF-able industries only, index returns"),
         st(v2, "v3-C ETF-able industries, ETF returns + costs (TRADABLE)"), st(MKT, "Market")]
for a, b in (("2007-01-03", "2014-12-31"), ("2015-01-01", B), ("2020-01-01", B)):
    alone += [dict(st(v2, "TRADABLE", a, b), period=f"{a[:4]}-{b[:4]}"), dict(st(MKT, "Market", a, b), period=f"{a[:4]}-{b[:4]}")]
print(pd.DataFrame(alone).to_string(index=False))
# timeline with ETF returns
tl, op = [], {}
for d, c, a in log2:
    if a == "ENTER": op[c] = d
    elif a == "EXIT" and c in op:
        a0 = op.pop(c); seg = (h2.index > a0) & (h2.index <= d)
        tl.append((c, MAP[c], a0.date(), d.date(), round(((1 + ER[c][seg].fillna(0)).prod() - 1) * 100), round(((1 + VW[c][seg].fillna(0)).prod() - 1) * 100), round(((1 + MKT[seg]).prod() - 1) * 100)))
for c, a0 in op.items():
    seg = h2.index > a0
    tl.append((c, MAP[c], a0.date(), "open", round(((1 + ER[c][seg].fillna(0)).prod() - 1) * 100), round(((1 + VW[c][seg].fillna(0)).prod() - 1) * 100), round(((1 + MKT[seg]).prod() - 1) * 100)))
tl = pd.DataFrame(tl, columns=["industry", "etf", "in", "out", "etf_pct", "industry_index_pct", "market_pct"])
tl = tl[pd.to_datetime(tl["in"]) >= "2006-06-01"]; tl.to_csv("results/themes/etf/timeline_tradable.csv", index=False)
print(tl.to_string(index=False))
# sleeve in the portfolio
Bd = pd.read_csv("results/themes/package_bases_daily.csv", index_col=0, parse_dates=True)
th = v2.reindex(Bd.index).fillna(0); th0 = v0.reindex(Bd.index).fillna(0)
S = {"COMBO 1 now (Alton 90 + sectors 10)": Bd.combo1_now,
     "Alton 90 + THEME 10 (ETF)": Bd.alton90_nosec + .1 * th, "Alton 80 + sectors 10 + THEME 10 (ETF)": Bd.alton80_sec10 + .1 * th,
     "Alton 80 + THEME 20 (ETF)": Bd.alton80_nosec + .2 * th, "Alton 80 + THEME 20 (research index, for reference)": Bd.alton80_nosec + .2 * th0,
     "SPY": Bd.spy}
pk = []
for p, (a, b) in {"2007-2026": (A, B), "2007-2014": (A, "2014-12-31"), "2015-2026": ("2015-01-01", B), "2020-2026": ("2020-01-01", B)}.items():
    for n, r in S.items():
        r = r[(r.index >= a) & (r.index <= b)]; f = bil.reindex(r.index).fillna(0) if 'bil' in dir() else RF.reindex(r.index).fillna(0)
        eq = (1 + r).cumprod(); y = len(r) / 252
        pk.append(dict(period=p, setup=n, CAGR=round((eq.iloc[-1] ** (1 / y) - 1) * 100, 1), excess_sharpe=round((r - f).mean() / r.std() * np.sqrt(252), 2),
                       max_dd=round((eq / eq.cummax() - 1).min() * 100, 1)))
pk = pd.DataFrame(pk); pk.to_csv("results/themes/etf/sleeve_in_portfolio.csv", index=False); print(pk.to_string(index=False))
yr = pd.DataFrame({n: r[(r.index >= A) & (r.index <= B)].groupby(r[(r.index >= A) & (r.index <= B)].index.year).apply(lambda x: (1 + x).prod() - 1) * 100 for n, r in S.items()}).round(1)
yr["THEME sleeve alone (ETF)"] = (v2[(v2.index >= A)].groupby(v2[(v2.index >= A)].index.year).apply(lambda x: (1 + x).prod() - 1) * 100).round(1)
yr.to_csv("results/themes/etf/sleeve_by_year.csv"); print(yr.to_string())
pd.DataFrame(alone).to_csv("results/themes/etf/sleeve_alone.csv", index=False)
pd.DataFrame({"theme_etf": v2, "theme_research": v0}).to_csv("results/themes/etf/theme_daily_returns.csv")
