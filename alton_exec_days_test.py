#!/usr/bin/env python3
"""COMBO 1, 2007-2026: reversals executed over 1, 2 or 3 trading days, with and without the pause rule."""
import os, subprocess, json
import pandas as pd
res = {}
for n in ("1", "2", "3"):
    for flag in (("0",) if n == "1" else ("0", "1")):
        out = subprocess.run(["python3", "-c", """
import os, json
exec(open('alton_boost.py').read().split('MIX = {')[0])
ret, tot = package(mix={'SPY': .5, 'QQQ': .5, 'IVV': 0, 'VOO': 0}, mr_size=.50)
st = stats(ret, 'x')
_, sw, _ = alton(sig, .65)
st['switches_per_yr'] = round(sw / 20, 1)
print('JSON' + json.dumps({k: (float(v) if hasattr(v, '__float__') else v) for k, v in st.items()}))
"""], capture_output=True, text=True, env=dict(os.environ, EXEC_DAYS=n, PAUSE_RULE=flag))
        line = [l for l in out.stdout.splitlines() if l.startswith("JSON")]
        if not line:
            print(out.stderr[-1500:]); raise SystemExit
        res[f"{n} day{'s' if n != '1' else ''}{' + pause rule' if flag == '1' else ''}"] = json.loads(line[0][4:])
df = pd.DataFrame(res).T
df.to_csv("results/alton/exec_days_2007_2026.csv")
cols = ["total_pct", "CAGR_pct", "vol_pct", "sharpe", "max_dd_pct", "calmar", "switches_per_yr", "2008", "2011", "2015", "2020", "2022", "2025", "2026"]
pd.set_option("display.width", 250)
print(df[cols].to_string())
