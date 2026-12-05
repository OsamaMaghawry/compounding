# Runs the real-breadth theme detector: variants chosen on 2003-2014 only, then judged on unseen 2015-2026; timelines; sleeve in the portfolio.
exec(open("theme_breadth.py").read())
os.makedirs("results/themes/breadth", exist_ok=True)
GRID = [dict(b_in=bi, n_hold=n, rs_rule=rr) for bi in (.5, .6, .7) for n in (2, 3, 5) for rr in ("B", "C")]
rows, rets, logs = [], {}, {}
for kw in GRID:
    name = f"breadth>={int(kw['b_in']*100)}% top{kw['n_hold']} RS-{kw['rs_rule']}"
    r, H, log = run(**kw); rets[name] = r; logs[name] = log
    row = dict(variant=name)
    for p, (a, b) in P.items():
        s = stats(r, a, b); row.update({f"{p} {k}": v for k, v in s.items()})
    rows.append(row)
mk = {}
for p, (a, b) in P.items():
    s = stats(mret.fillna(0), a, b); mk.update({f"{p} {k}": v for k, v in s.items()})
rows.append(dict(variant="SPY", **mk))
V = pd.DataFrame(rows); V.to_csv("results/themes/breadth/variants.csv", index=False)
pd.DataFrame(rets).to_csv("results/themes/breadth/weekly_returns.csv")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20)
print(V.sort_values("tune 2003-2014 excess_sharpe", ascending=False).to_string(index=False))
best = V[V.variant != "SPY"].sort_values("tune 2003-2014 excess_sharpe", ascending=False).variant.iloc[0]
print("\nCHOSEN ON TUNE YEARS ONLY:", best)
# timeline of the chosen variant
tl, op = [], {}
for d, g, a in logs[best]:
    if a == "ENTER": op[g] = d
    elif g in op:
        a0 = op.pop(g); seg = TR[g][(TR.index > a0) & (TR.index <= d)].fillna(0); m = mret[(mret.index > a0) & (mret.index <= d)].fillna(0)
        tl.append((gname(g), a0.date(), d.date(), round((d - a0).days / 30.4), round(((1 + seg).prod() - 1) * 100), round(((1 + m).prod() - 1) * 100)))
for g, a0 in op.items():
    seg = TR[g][TR.index > a0].fillna(0); m = mret[mret.index > a0].fillna(0)
    tl.append((gname(g), a0.date(), "open", round((close.index[-1] - a0).days / 30.4), round(((1 + seg).prod() - 1) * 100), round(((1 + m).prod() - 1) * 100)))
tl = pd.DataFrame(tl, columns=["group", "in", "out", "months", "group_pct", "spy_pct"]); tl.to_csv("results/themes/breadth/timeline_chosen.csv", index=False)
t2 = tl[pd.to_datetime(tl["in"]) >= "2003-01-01"]
print(f"\n{len(t2)} holdings since 2003, median {t2.months.median()} months, beat SPY in {(t2.group_pct > t2.spy_pct).mean()*100:.0f}%")
print(t2.sort_values("group_pct", ascending=False).head(15).to_string(index=False))
print(t2.sort_values("group_pct").head(8).to_string(index=False))
print(t2[pd.to_datetime(t2["in"]) >= "2019-01-01"].to_string(index=False))
# crypto check: group 6199 (MARA, RIOT, COIN, MSTR ...)
g = grp.get("MARA"); print("\nMARA group:", g, gname(g))
c = pd.DataFrame(dict(breadth=BR[g], rs_vs_rs40=RS[g] / RS40[g] - 1, members=NN[g]))
print(c[(c.index >= "2017-06-01")].resample("QE").last().round(2).to_string())
# sleeve in the portfolio (weekly)
B = pd.read_csv("results/themes/package_bases_daily.csv", index_col=0, parse_dates=True)
Bw = (1 + B).groupby(B.index.to_period("W-FRI")).prod() - 1; Bw.index = Bw.index.end_time.normalize()
th = rets[best].reindex(Bw.index).fillna(0)
S = {"COMBO 1 now (Alton 90 + sectors 10)": Bw.combo1_now, "Alton 90 + THEME 10": Bw.alton90_nosec + .1 * th,
     "Alton 80 + sectors 10 + THEME 10": Bw.alton80_sec10 + .1 * th, "Alton 80 + THEME 20": Bw.alton80_nosec + .2 * th,
     "Alton 70 + THEME 30": Bw.alton70_nosec + .3 * th, "SPY": Bw.spy}
PP = {"2007-2026": ("2007-01-01", "2026-11-27"), "2007-2014 (tune)": ("2007-01-01", "2014-12-31"), "2015-2026 (test)": ("2015-01-01", "2026-11-27"), "2020-2026": ("2020-01-01", "2026-11-27")}
pk = pd.DataFrame([dict(period=p, setup=n, **stats(r, a, b)) for p, (a, b) in PP.items() for n, r in S.items()])
pk.to_csv("results/themes/breadth/sleeve_in_portfolio.csv", index=False); print(pk.to_string(index=False))
yr = pd.DataFrame({n: r[r.index >= "2007-01-01"].groupby(r[r.index >= "2007-01-01"].index.year).apply(lambda x: (1 + x).prod() - 1) * 100 for n, r in S.items()}).round(1)
yr["THEME sleeve alone"] = (th[th.index >= "2007-01-01"].groupby(th[th.index >= "2007-01-01"].index.year).apply(lambda x: (1 + x).prod() - 1) * 100).round(1)
yr.to_csv("results/themes/breadth/sleeve_by_year.csv"); print(yr.to_string())
