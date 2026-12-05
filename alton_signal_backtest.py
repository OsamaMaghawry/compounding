#!/usr/bin/env python3
"""Walk-forward replay of the Alton model signal (live version) over the last year.
For each trading day D: data up to D (D's close stands in for the live price at ~12:40-13:50 ET), features exactly as
alton_rs_model.generate_model_signal, the model is trained ONLY on days whose 10-day result was known on D
(RandomForest 100 trees, the same 70% random split, random_state=42), then predicts day D.
The cycle rule: BUY/SELL switches only when the new signal has >= 65% confidence. Reports the switch days (day 1 of
each cycle) and draws SPY with the arrows. The old (10-day delayed) prediction is kept in the CSV for comparison.
Data: EODHD daily (market-data repo)."""
import gzip, json, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

TICKERS = ["SPY", "VIXY", "TLT", "GLD", "IBIT", "SH", "VGSH", "IEF", "HYG", "CPER"] + (["QQQ"] if os.environ.get("EXTRA") == "QQQ" else [])
START, END, WARMUP = (os.environ.get("BT_START", "2025-12-01"), os.environ.get("BT_END", "2026-12-01"),
                      os.environ.get("BT_WARMUP", "2025-10-01"))
MIN_CONF = 0.65
OUT = "results/alton"
H = int(os.environ.get("HORIZON", "10"))          # forecast horizon in trading days (the live code uses 10)
SFX = ("" if H == 10 else f"_h{H}") + os.environ.get("TAG", "")


def load(t):
    d = pd.DataFrame(json.load(gzip.open(f"/home/user/market-data/eodhd_cache/json/eod_{t}.US_{os.environ.get('DATA', '2020-11-01')}_2026-12-02.json.gz")))
    d.index = pd.to_datetime(d.date)
    f = d.adjusted_close / d.close                                       # yfinance auto_adjust=True equivalent
    return pd.DataFrame({f"{t}_Close": d.adjusted_close, f"{t}_High": d.high * f, f"{t}_Low": d.low * f,
                         f"{t}_Open": d.open * f, f"Volume_{t}": d.volume})


RAW = pd.concat([load(t) for t in TICKERS], axis=1).sort_index()
SEASONS = [((5, 13), (8, 14)), ((10, 3), (11, 25)), ((3, 3), (4, 28))]
FEATS = ["SPY_Momentum", "SPY_TLT_Ratio", "Copper_Gold_Ratio", "VIX_Change", "Yield_Spread", "Credit_Spread", "day_of_week",
         "is_weekend", "month", "quarter", "sin_day_of_year", "cos_day_of_year", "season_1", "season_2", "season_3"] \
        + (["QQQ_SPY_Ratio"] if os.environ.get("EXTRA") == "QQQ" else [])   # test: Nasdaq/S&P risk-on gauge


def features(df):
    df = df.copy()
    df["SPY_Momentum"] = df["SPY_Close"] / df["SPY_Close"].rolling(50).mean() - 1
    df["SPY_TLT_Ratio"] = df["SPY_Close"] / df["TLT_Close"].rolling(50).mean() - 1
    df["Copper_Gold_Ratio"] = df["CPER_Close"] / df["GLD_Close"].rolling(50).mean() - 1
    df["VIX_Change"] = df["VIXY_Close"] / df["VIXY_Close"].rolling(50).mean() - 1
    df["Yield_Spread"] = (df["IEF_Close"] - df["VGSH_Close"]) / (df["IEF_Close"] - df["VGSH_Close"]).rolling(50).mean() - 1
    df["Credit_Spread"] = (df["IEF_Close"] - df["HYG_Close"]) / (df["IEF_Close"] - df["HYG_Close"]).rolling(50).mean() - 1
    if "QQQ_Close" in df:
        q = df["QQQ_Close"] / df["SPY_Close"]; df["QQQ_SPY_Ratio"] = q / q.rolling(50).mean() - 1
    df["day_of_week"] = df.index.dayofweek
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["month"] = df.index.month
    df["quarter"] = df.index.quarter
    doy = df.index.dayofyear
    df["sin_day_of_year"] = np.sin(2 * np.pi * doy / 365)
    df["cos_day_of_year"] = np.cos(2 * np.pi * doy / 365)
    for i, (s, e) in enumerate(SEASONS, 1):
        df[f"season_{i}"] = [int(pd.Timestamp(d.year, *s) <= d <= pd.Timestamp(d.year, *e)) for d in df.index]
    df["SPY_Fwd_Return"] = df["SPY_Close"].pct_change(H).shift(-H)
    return df


def predict(train, x):
    y = (train["SPY_Fwd_Return"] > 0).astype(int)
    X_tr, _, y_tr, _ = train_test_split(train[FEATS], y, test_size=0.3, random_state=42)
    m = RandomForestClassifier(n_estimators=100, random_state=42).fit(X_tr, y_tr)
    p = m.predict_proba(x[FEATS])[0]
    return ("BUY" if m.classes_[np.argmax(p)] == 1 else "SELL"), float(p.max())


rows = []
days = RAW.index[(RAW.index >= WARMUP) & (RAW.index <= END)]
for D in days:
    hist = RAW[(RAW.index <= D) & (RAW.index > D - pd.DateOffset(years=5))]        # what yfinance period="5y" gives on D
    df = features(hist)
    df.loc[df.index[-H:], "SPY_Fwd_Return"] = np.nan                               # not known on D
    check = [c for c in df.columns if c != "SPY_Fwd_Return" and not (os.environ.get("NO_IBIT_CHECK") and "IBIT" in c)]
    complete = df.dropna(subset=check)
    train = complete[complete["SPY_Fwd_Return"].notna()]
    if os.environ.get("SKIP_LIVE"):
        live_sig, live_conf = predict(train, train.iloc[[-1]])                      # only the old model is wanted
    else:
        live_sig, live_conf = predict(train, complete.iloc[[-1]])                   # NEW: today's row
    old_sig, old_conf = (live_sig, live_conf) if (os.environ.get("SKIP_OLD") or os.environ.get("SKIP_LIVE")) else predict(train, train.iloc[[-1]])  # OLD: row ~10 days back
    rows.append({"date": D.date().isoformat(), "spy": round(float(RAW.loc[D, "SPY_Close"]), 2),
                 "live_signal": live_sig, "live_conf": round(live_conf, 3),
                 "old_signal": old_sig, "old_conf": round(old_conf, 3), "old_features_date": train.index[-1].date().isoformat()})
sig = pd.DataFrame(rows)


def cycles(col, conf):
    state, out = None, []
    for r in sig.itertuples():
        s, c = getattr(r, col), getattr(r, conf)
        if state is None:
            state = s
            out.append((r.date, s, c, "start"))
        elif s != state and c >= MIN_CONF:
            state = s
            out.append((r.date, s, c, "switch"))
    return out


sig.to_csv(f"{OUT}/signal_daily_live_vs_old{SFX}.csv", index=False)
for label, col, conf in (("live", "live_signal", "live_conf"), ("old", "old_signal", "old_conf")):
    ev = cycles(col, conf)
    tab = pd.DataFrame(ev, columns=["date", "signal", "confidence", "kind"])
    tab["spy"] = [sig.set_index("date").loc[d, "spy"] for d in tab.date]
    tab["spy_next_switch"] = list(tab.spy[1:]) + [sig.spy.iloc[-1]]
    tab["spy_move_pct_until_next"] = ((tab.spy_next_switch / tab.spy - 1) * 100).round(2)
    tab["trading_days_held"] = [((sig.date >= a) & (sig.date < b)).sum() for a, b in zip(tab.date, list(tab.date[1:]) + ["9999"])]
    tab.to_csv(f"{OUT}/signal_switches_{label}{SFX}.csv", index=False)
    print(f"\n{label.upper()} switches:\n{tab.to_string(index=False)}")

# chart: SPY last year with the live switch arrows
ev = [e for e in cycles("live_signal", "live_conf")]
s = sig[sig.date >= START].copy(); s["d"] = pd.to_datetime(s.date)
fig, ax = plt.subplots(figsize=(15, 7), dpi=140)
ax.plot(s.d, s.spy, color="#1f3b57", linewidth=1.4, label="SPY (S&P 500 ETF, dividend-adjusted close)")
state = next((e[1] for e in reversed(ev) if e[0] < START), None)
bounds = [START] + [e[0] for e in ev if e[0] >= START] + [s.date.iloc[-1]]
states = [state] + [e[1] for e in ev if e[0] >= START]
for (a, b), st in zip(zip(bounds[:-1], bounds[1:]), states):
    if st:
        ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color="#2e7d32" if st == "BUY" else "#c62828", alpha=0.07, lw=0)
lo, hi = s.spy.min(), s.spy.max()
for d, side, c, kind in ev:
    if d < START:
        continue
    p = s.set_index("date").loc[d, "spy"]
    if side == "BUY":
        ax.annotate("", xy=(pd.Timestamp(d), p), xytext=(pd.Timestamp(d), p - (hi - lo) * 0.09),
                    arrowprops=dict(arrowstyle="-|>", color="#2e7d32", lw=2.2, mutation_scale=18))
        ax.text(pd.Timestamp(d), p - (hi - lo) * 0.11, f"BUY\n{pd.Timestamp(d):%b %d}\n{c:.0%}", ha="center", va="top",
                fontsize=8, color="#2e7d32", fontweight="bold")
    else:
        ax.annotate("", xy=(pd.Timestamp(d), p), xytext=(pd.Timestamp(d), p + (hi - lo) * 0.09),
                    arrowprops=dict(arrowstyle="-|>", color="#c62828", lw=2.2, mutation_scale=18))
        ax.text(pd.Timestamp(d), p + (hi - lo) * 0.11, f"SELL\n{pd.Timestamp(d):%b %d}\n{c:.0%}", ha="center", va="bottom",
                fontsize=8, color="#c62828", fontweight="bold")
ax.set_ylim(lo - (hi - lo) * 0.3, hi + (hi - lo) * 0.3)
ax.set_title("Alton model - live signal, walk-forward (trained only on what was known each day): day-1 switches at >= 65% "
             f"confidence\nGreen shade = in a BUY cycle, red = in a SELL cycle. {START} to {END}, {H}-day forecast", fontsize=11, loc="left")
ax.grid(alpha=0.3); ax.legend(loc="upper left", frameon=False)
plt.tight_layout(); plt.savefig(f"{OUT}/alton_live_signal_spy{SFX}.png"); print("chart saved")
