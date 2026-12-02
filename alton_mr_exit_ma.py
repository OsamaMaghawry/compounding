#!/usr/bin/env python3
"""Mean-reversion add-on (10% SPY + 10% QQQ, RSI(2) < 10 entry, no trend filter) with the exit moving average at 5, 9 or
21 days, on top of the Alton strategies. Same assumptions as alton_risk_mr.py."""
import pandas as pd
src = open("alton_risk_mr.py").read().split("rows = []")[0]
exec(src)


def mr(tk, exit_ma):
    c = P[tk]
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi2 = 100 - 100 / (1 + up / dn)
    sma = c.rolling(exit_ma).mean()
    pos, inpos, trades = [], False, 0
    for t in c.index:
        if not inpos and rsi2[t] < 10:
            inpos, trades = True, trades + 1
        elif inpos and c[t] > sma[t]:
            inpos = False
        pos.append(1.0 if inpos else 0.0)
    pos = pd.Series(pos, index=c.index)
    return pos.shift(1).fillna(0) * R[tk].fillna(0), pos, trades


cfg = {"OLD 10d 65% calendar SH": ("old", 10, .65), "LIVE 15d 50% calendar SH": ("live", 15, .50),
       "LIVE 10d 50% calendar SH": ("live", 10, .50)}
rows = []
alt = {name: alton(signals(m_, h), th) for name, (m_, h, th) in cfg.items()}
for ma in (5, 9, 21):
    (ms, ps, ns), (mq, pq, nq) = mr("SPY", ma), mr("QQQ", ma)
    st = stats(0.5 * ms + 0.5 * mq, f"MR alone, exit {ma}-day MA (50/50 SPY/QQQ)")
    st["in_market_pct"] = round(((ps + pq) / 2)[(ps.index >= START) & (ps.index <= END)].mean() * 100)
    st["switches_per_yr"] = round((ns + nq) / 2 / 7, 1)
    rows.append(st)
    for name, (ret, sw, expo) in alt.items():
        idx = ret.index
        add = 0.10 * ms.reindex(idx).fillna(0) + 0.10 * mq.reindex(idx).fillna(0)
        mr_w = 0.10 * ps.reindex(idx).fillna(0) + 0.10 * pq.reindex(idx).fillna(0)
        sh_w = pd.Series([.995 * SH_M[d.month] for d in idx], index=idx) * (1 - expo / .995)
        on = mr_w > 0
        st = stats(ret + add, f"{name} + MR add-on, exit {ma}-day MA")
        st["in_market_pct"] = round(on.mean() * 100)            # here: % of days the MR add-on holds something
        st["switches_per_yr"] = round(((expo + sh_w + mr_w) > 1.0001)[on].mean() * 100)   # here: % of MR days needing margin
        rows.append(st)
out = pd.DataFrame(rows)
out.to_csv(f"results/alton/mr_exit_ma_{START[:4]}_{END[:4]}.csv", index=False)
pd.set_option("display.width", 300)
print(out[["strategy", "2020", "2021", "2022", "2023", "2024", "2025", "2026", "total_pct", "CAGR_pct", "vol_pct", "sharpe",
           "max_dd_pct", "calmar", "beta", "alpha_pct_yr", "in_market_pct", "switches_per_yr"]].to_string(index=False))
