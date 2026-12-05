# Weekly EODHD bars for every NYSE/NASDAQ/AMEX common stock (active + delisted) that has an SEC industry code.
import os, sys, json, gzip, requests, pandas as pd, concurrent.futures as cf, time
OUT = sys.argv[1]; os.makedirs(f"{OUT}/weekly", exist_ok=True)
K = os.environ["EODHD_API_KEY"]
R = pd.read_csv(f"{OUT}/universe_sic.csv.gz", dtype=str).fillna("")
codes = R[(R.junk == "False") & (R.sic != "")].code.tolist()
def get(c):
    p = f"{OUT}/weekly/{c}.json.gz"
    if os.path.exists(p): return 0
    for i in range(4):
        try:
            r = requests.get(f"https://eodhd.com/api/eod/{c}.US", params=dict(api_token=K, fmt="json", period="w", **{"from": "1985-01-01"}), timeout=60)
            if r.status_code == 404: j = []
            else: r.raise_for_status(); j = r.json()
            json.dump([[x["date"], x["close"], x["adjusted_close"], x["volume"]] for x in j], gzip.open(p, "wt")); return 1
        except Exception as e:
            time.sleep(2 * (i + 1))
    return -1
done = 0
with cf.ThreadPoolExecutor(12) as ex:
    for k, res in enumerate(ex.map(get, codes)):
        done += res == 1
        if k % 1000 == 0: print(k, len(codes), done, flush=True)
print("finished", len(codes), done, flush=True)
