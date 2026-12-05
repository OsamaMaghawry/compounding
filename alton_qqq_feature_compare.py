# Alton signal with vs without the QQQ/SPY ratio feature: same walk-forward runs (2007-2026), same data and settings.
# Compares the signal (hit rate, switches) and the whole COMBO 1 portfolio built on each signal.
import os, numpy as np, pandas as pd
def load_sig(kind):
    parts = []
    for y in range(2007, 2027):
        s = pd.read_csv(f"results/alton/signal_daily_live_vs_old_wf{y}{kind}.csv"); s["d"] = pd.to_datetime(s.date)
        parts.append(s[s.d.dt.year == y])
    s = pd.concat(parts).sort_values("d")
    return s.rename(columns={"old_signal": "sig", "old_conf": "conf"})[["d", "sig", "conf"]]
SIGS = {k: load_sig(k) for k in ("base", "qqq")}
src = open("alton_boost.py").read().split("MIX = {")[0]
out, yrs, sigstats = [], {}, []
for k, s in SIGS.items():
    ns = {}; ns["SIG_IN"] = s
    exec(src.replace('sig = signals("old", 10)', "sig = SIG_IN"), ns)
    M50 = {"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}
    ret, _ = ns["package"](mix=M50, mr_size=.50)
    bil = ns["bil"]
    for p, (a, b) in {"2007-2026": ("2007-01-03", "2026-12-01"), "2007-2014": ("2007-01-03", "2014-12-31"), "2015-2026": ("2015-01-01", "2026-12-01"), "2020-2026": ("2020-01-01", "2026-12-01")}.items():
        x = ret[(ret.index >= a) & (ret.index <= b)]; f = bil.reindex(x.index).fillna(0); eq = (1 + x).cumprod(); y = len(x) / 252
        out.append(dict(signal=k, period=p, CAGR=round((eq.iloc[-1] ** (1 / y) - 1) * 100, 1), excess_sharpe=round((x - f).mean() / x.std() * np.sqrt(252), 2),
                        max_dd=round((eq / eq.cummax() - 1).min() * 100, 1)))
    yrs[k] = (ret.groupby(ret.index.year).apply(lambda v: (1 + v).prod() - 1) * 100).round(1)
    spy = ns["R"].SPY; fwd = (1 + spy).rolling(10).apply(np.prod, raw=True).shift(-10) - 1
    m = s.set_index("d").join(fwd.rename("fwd"), how="left").dropna()
    hit = ((m.sig == "BUY") == (m.fwd > 0)).mean()
    strong = m[m.conf >= .65]; hit_s = ((strong.sig == "BUY") == (strong.fwd > 0)).mean()
    st_, sw = None, 0
    for r in s.itertuples():
        if st_ is None: st_ = r.sig
        elif r.sig != st_ and r.conf >= .65: st_ = r.sig; sw += 1
    sigstats.append(dict(signal=k, hit_rate_all_days=round(hit * 100, 1), hit_rate_conf65=round(hit_s * 100, 1), days_conf65_pct=round(len(strong) / len(m) * 100),
                         buy_days_pct=round((m.sig == "BUY").mean() * 100), switches=sw, agree_with_other_pct=None))
a, b = SIGS["base"].set_index("d").sig, SIGS["qqq"].set_index("d").sig
for r in sigstats: r["agree_with_other_pct"] = round((a == b.reindex(a.index)).mean() * 100)
os.makedirs("results/alton/qqq_feature", exist_ok=True)
O, Y, S = pd.DataFrame(out), pd.DataFrame(yrs), pd.DataFrame(sigstats)
O.to_csv("results/alton/qqq_feature/portfolio.csv", index=False); Y.to_csv("results/alton/qqq_feature/by_year.csv"); S.to_csv("results/alton/qqq_feature/signal_stats.csv", index=False)
pd.set_option("display.width", 250); print(S.to_string(index=False)); print(O.to_string(index=False)); print(Y.to_string())
