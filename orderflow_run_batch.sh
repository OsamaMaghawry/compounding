#!/bin/bash
# Run both delta versions (A: reset 9:30 / B: carry from 18:00) at 2- and 5-minute candles on one batch,
# then copy the trades to QQQ/TQQQ.  usage: orderflow_run_batch.sh <batch_tag> <session,session,...>
B=$1; O=$2; D=results/orderflow/nq_flow_1m_$B.csv.gz
for tf in 2 5; do
  MARKET_HOURS=1 TF=$tf DATA=$D ONLY=$O OUT=results/orderflow/mh${tf}_${B}_structure_strategy python3 orderflow_structure_strategy.py > results/orderflow/mh${tf}_${B}_output.txt
  RTH_TRADES=1 TF=$tf DATA=$D ONLY=$O OUT=results/orderflow/pre${tf}_${B}_structure_strategy python3 orderflow_structure_strategy.py > results/orderflow/pre${tf}_${B}_output.txt
  PFX=mh${tf}_ BATCHES=$B TAG=${B}_ HOURS=GLOBEX TF=$tf python3 orderflow_copy_to_etf.py > results/orderflow/mh${tf}_${B}_etf_output.txt 2>&1
  PFX=pre${tf}_ BATCHES=$B TAG=${B}_ HOURS=RTH TF=$tf python3 orderflow_copy_to_etf.py > results/orderflow/pre${tf}_${B}_etf_output.txt 2>&1
done
python3 - "$B" <<'PY'
import sys, pandas as pd
B = sys.argv[1]; rows = []
for v, hrs, name in (('mh', 'GLOBEX', 'A reset'), ('pre', 'RTH', 'B carry')):
    for tf in (2, 5):
        s = pd.read_csv(f'results/orderflow/{v}{tf}_{B}_structure_strategy_summary.csv'); s = s[s.hours == hrs]
        p = pd.read_csv(f'results/orderflow/{v}{tf}_{B}_structure_strategy_price_only.csv'); p = p[p.hours == hrs]
        e = pd.read_csv(f'results/orderflow/{v}{tf}_{B}_etf_copy_summary.csv')
        for _, r in s.iterrows():
            q = e[(e.setup == r.setup) & (e.tp == r.tp)]
            rows.append(dict(version=name, tf=f'{tf}m', setup=r.setup, tp=r.tp, trades=r.trades, nq_pts=r.pts,
                             qqq=q.QQQ_pct.iloc[0] if len(q) else 0, tqqq=q.TQQQ_pct.iloc[0] if len(q) else 0))
        for _, r in p.iterrows():
            rows.append(dict(version=name, tf=f'{tf}m', setup='PRICE_ONLY', tp=r.tp, trades=r.trades, nq_pts=r.pts, qqq=None, tqqq=None))
R = pd.DataFrame(rows); R.to_csv(f'results/orderflow/batch_{B}_all.csv', index=False)
pd.set_option('display.width', 200); pd.set_option('display.max_rows', 200)
for k in ('trades', 'nq_pts', 'tqqq'):
    print(f'\n{k}:'); print(R.pivot_table(index=['setup', 'tp'], columns=['version', 'tf'], values=k, aggfunc='sum').round(2).to_string())
PY
