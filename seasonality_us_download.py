# Daily EODHD bars (from 1995) for every stock that was ever in the point-in-time top-500 universe.
import os, json, gzip, requests, pandas as pd, concurrent.futures as cf, time
OUT = "/home/user/market-data/daily_us"; os.makedirs(OUT, exist_ok=True)
K = os.environ["EODHD_API_KEY"]
import sys
UNI = sys.argv[1] if len(sys.argv) > 1 else "results/seasonality_us/universe_top500_monthly.csv.gz"
codes = sorted(pd.read_csv(UNI).code.unique().tolist()) + ["SPY", "RSP", "IWM", "IJR"]
def get(c):
    p = f"{OUT}/{c}.json.gz"
    if os.path.exists(p): return 0
    for i in range(4):
        try:
            r = requests.get(f"https://eodhd.com/api/eod/{c}.US", params=dict(api_token=K, fmt="json", **{"from": "1995-01-01"}), timeout=90)
            j = [] if r.status_code == 404 else (r.raise_for_status() or r.json())
            json.dump([[x["date"], x["close"], x["adjusted_close"], x["volume"]] for x in j], gzip.open(p, "wt")); return 1
        except Exception:
            time.sleep(2 * (i + 1))
    return -1
with cf.ThreadPoolExecutor(10) as ex:
    res = list(ex.map(get, codes))
print("finished", len(codes), sum(x == 1 for x in res), "failed", sum(x == -1 for x in res), flush=True)
