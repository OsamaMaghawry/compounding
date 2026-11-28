#!/usr/bin/env python3
"""5 stocks a day, $25,000: exits tuned separately for each opening range length (ORB_LEN env), looking for an
average win >= average loss. Stop at the other side of the range (risk ~ 1x range). Saved data, TTP commission."""
import itertools, os, pickle
import pandas as pd
import orb_backtest as o
exec(open("orb_five_ema.py").read().split("rows = [")[0].replace(
    'CANDS = {m: pickle.load(open(f"/tmp/claude-0/orb_days_p10_{m[0]}_{m[1]}.pkl", "rb")) for m in MONTHS}',
    'CANDS = {m: pickle.load(open(f"/tmp/claude-0/orb_days_v3_{m[0]}_{m[1]}.pkl", "rb")) for m in MONTHS}'))
N = int(os.environ["ORB_LEN"])

TARGETS = [(f"ADR {int(a*100)}%/{int(b*100)}%, trail {int(t*100)}% ADR",
            [(a, .5, "ADR"), (b, .25, "ADR")], [{"type": "ADR", "k": t, "start": "t2"}])
           for (a, b), t in itertools.product([(.25, .5), (.3, .6), (.4, .8), (.5, 1.0)], [.10, .25])]
TARGETS += [(f"{a:g}x / {b:g}x the range, trail 25% ADR", [(a, .5, "R"), (b, .25, "R")], [{"type": "ADR", "k": .25, "start": "t2"}])
            for a, b in [(1, 2), (1.5, 3), (2, 4)]]
TARGETS += [(f"All out at {a:g}x the range", [(a, 1.0, "R")], []) for a in (1, 1.5, 2)]
rows = []
for (tname, tg, tr), be, tx in itertools.product(TARGETS, (1.0, 0.5), ("12:00", "15:55")):
    x = {"be": be, "targets": tg, "trail": tr, "exit_at_m": o.hm(tx)}
    ts = []
    for m in MONTHS:
        o.MIN_PRICE, o.MIN_RVOL = 10.0, 2.0
        ox.ENTRY = {"name": "stop", "or": N, "type": "stop_order"}; ox.ENTRY_MODE = "breakout"
        for c in CANDS[m]:
            c.pop("gap_thru", None)
        t1 = tg[0][0]
        ts += [dict(t, news=None, t1_dist=t1 * (t["adr"] if tg[0][2] == "ADR" else t["R"])) for t in ox.trades(CANDS[m], x, ADR, datr_tab=DATR)]
    ts = [t for t in ts if tu.keep(t, FILT_A, {})]
    r = full(f"{N}-min | {tname} | BE {be:g}x | out {tx}", ts)
    r.update(range=f"{N}-min", targets=tname, be=be, time_exit=tx)
    rows.append(r)
    pd.DataFrame(rows).to_csv(f"{o.OUT_DIR}/winloss_{N}min.csv", index=False)
os.system(f'git add "{o.OUT_DIR}/winloss_{N}min.csv" && git commit -qm "Win/loss exit search, {N}-min range" '
          f'-m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_01UMT8os9rEpqA4E8Br1QE99" && git push -q')
print("ALL DONE")
