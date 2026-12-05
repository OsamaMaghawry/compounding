"""Dump per-2-min-bar cumulative delta + delta trend for one source (env DATA), all 28 sessions."""
import os, pandas as pd
import orderflow_structure_strategy as S
DAYS = ('2026-09-28 2026-09-29 2026-09-30 2026-10-01 2026-11-02 2026-11-03 2026-11-04 2026-11-05 2026-11-06 2026-11-09 '
        '2026-11-10 2026-11-11 2026-11-12 2026-11-13 2026-11-16 2026-11-17 2026-11-18 2026-11-19 2026-11-20 2026-11-23 '
        '2026-11-24 2026-11-25 2026-11-27 2026-11-30 2026-12-01 2026-12-02 2026-12-03 2026-12-04').split()
out = []
for d in DAYS:
    b = S.bars(d); st = S.state(b)
    x = pd.DataFrame(dict(session=d, ts=b.ts, cc=b.cc, dtr=st['dtr'], dnewHL=st['dnewHL'], dnewLH=st['dnewLH']))
    out.append(x)
pd.concat(out).to_csv(os.environ['OUT'], index=False)
