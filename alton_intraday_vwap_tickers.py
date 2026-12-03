#!/usr/bin/env python3
"""The TQQQ VWAP-reversion rules (2 / 3 SD, long / short / both, exit at VWAP, 2% stop, flat 15:55, 0.02% per side) on 1x
tickers in 2025: SPY, QQQ, VGT, XLK and each Magnificent 7 stock; TQQQ for reference. Sleeve 20% of the portfolio
(SPY / QQQ also at 60% = the same exposure as 20% in a 3x ETF), next to the main strategy (COMBO 1)."""
import os
import numpy as np
import pandas as pd
exec(open("alton_intraday_vwap_ls.py").read().split("ret_main, _ = package(")[0])
M = "/home/user/market-data/eodhd_cache/minutes"


def load_minutes(t):
    fs = [f"{M}/{w}/{t}.csv.gz" for w in ("2025-01-01_2025-11-02", "2025-11-03_2025-12-31", "2025-11-03_2026-02-25",
                                         "2026-02-26_2026-06-20", "2026-06-21_2026-10-13", "2026-10-14_2026-11-27")]
    fs = [f for f in fs if os.path.exists(f)]
    x = pd.concat([pd.read_csv(f) for f in fs]).drop_duplicates("timestamp").sort_values("timestamp")
    x["t"] = pd.to_datetime(x.timestamp, unit="s", utc=True).dt.tz_convert("America/New_York")
    x = x[x.t.dt.year == YEAR]
    x["day"] = x.t.dt.date; x["m"] = x.t.dt.hour * 60 + x.t.dt.minute - 570
    return [(d, b.reset_index(drop=True)) for d, b in x.groupby("day")]


ret_main, _ = package(mix={"SPY": .5, "QQQ": .5, "IVV": 0, "VOO": 0}, mr_size=.50)
ret_main = ret_main[(ret_main.index >= "2025-01-02") & (ret_main.index <= "2025-12-31")]
base = stats(ret_main, "main")
rows = []
for t in ["TQQQ", "SPY", "QQQ", "VGT", "XLK", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA"]:
    groups = load_minutes(t)
    for k in (2, 3):
        for sides, sname in ((("long",), "long"), (("short",), "short"), (("long", "short"), "long+short")):
            tr, dr = [], {}
            for d, b in groups:
                x = run_day_ls(b, k, sides)
                tr += x
                dr[pd.Timestamp(d)] = float(np.prod([1 + y for _, y in x]) - 1) if x else 0.0
            r = np.array([y for _, y in tr]) if tr else np.array([0.0])
            dr = pd.Series(dr).reindex(ret_main.index).fillna(0)
            for size in ((.20, .60) if t in ("SPY", "QQQ") else (.20,)):
                st = stats(ret_main + size * dr, "x")
                rows.append(dict(ticker=t, rule=f"{k} SD {sname}", size=f"{size:.0%}", trades=len(tr),
                                 win_rate=round((r > 0).mean() * 100, 1), avg_trade_pct=round(r.mean() * 100, 3),
                                 profit_factor=round(r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9), 2),
                                 sleeve_own_return=round((np.prod(1 + r) - 1) * 100, 1),
                                 TOTAL_2025=st["total_pct"], vs_main=round(st["total_pct"] - base["total_pct"], 1),
                                 max_dd=st["max_dd_pct"], sharpe=st["sharpe"]))
    print(t, "done", flush=True)
out = pd.DataFrame(rows)
out.to_csv("results/alton/intraday_vwap_tickers_2025.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_rows", 200)
print(f"MAIN alone 2025: {base['total_pct']}% | max DD {base['max_dd_pct']}% | Sharpe {base['sharpe']}")
print(out.to_string(index=False))
