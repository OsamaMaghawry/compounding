#!/usr/bin/env python3
"""COMBO 1 (Alton 50 SPY / 50 QQQ, old 10-day signal 65%, calendar SH, sectors top 3 10%, MR 50%, cash in T-bills),
2007-2026, with and without the pause rule (a flip during days 1-3 pauses until the same strong signal comes twice).
Both versions step the cycle only on days with a signal in the cycle's own direction, as the live code does."""
import os, subprocess, json
import pandas as pd
res = {}
for flag in ("0", "1"):
    out = subprocess.run(["python3", "-c", f"""
import os, json
os.environ['PAUSE_RULE'] = '{flag}'
exec(open('alton_boost.py').read().split('MIX = {{')[0])
ret, tot = package(mix={{'SPY': .5, 'QQQ': .5, 'IVV': 0, 'VOO': 0}}, mr_size=.50)
st = stats(ret, 'x')
_, sw, _ = alton(sig, .65)
st['switches_per_yr'] = round(sw / 20, 1)
print('JSON' + json.dumps({{k: (float(v) if hasattr(v, '__float__') else v) for k, v in st.items()}}))
"""], capture_output=True, text=True, env=dict(os.environ))
    line = [l for l in out.stdout.splitlines() if l.startswith("JSON")]
    if not line:
        print(out.stderr[-2000:]); raise SystemExit
    res["with pause rule" if flag == "1" else "no pause (same-day reversal)"] = json.loads(line[0][4:])
df = pd.DataFrame(res).T
df.to_csv("results/alton/pause_rule_2007_2026.csv")
cols = ["total_pct", "CAGR_pct", "vol_pct", "sharpe", "max_dd_pct", "calmar", "switches_per_yr", "2008", "2011", "2015", "2018", "2020", "2022", "2025", "2026"]
pd.set_option("display.width", 250)
print(df[cols].to_string())
