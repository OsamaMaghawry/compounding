#!/bin/bash
# Delta-only signals; stop = price swing when price follows, else ATR until price makes a swing.
declare -A S=([sep]=2026-09-28,2026-09-29,2026-09-30,2026-10-01 [nov3d]=2026-11-02,2026-11-03,2026-11-04 [nov5_9]=2026-11-05,2026-11-06,2026-11-09 [nov10_12]=2026-11-10,2026-11-11,2026-11-12 [nov13_17]=2026-11-13,2026-11-16,2026-11-17 [nov18_24]=2026-11-18,2026-11-19,2026-11-20,2026-11-23,2026-11-24 [nov25_30]=2026-11-25,2026-11-27,2026-11-30 [dec1_4]=2026-12-01,2026-12-02,2026-12-03,2026-12-04)
R=results/orderflow/dsb3; mkdir -p $R
for k_ in 1 1.5 2; do for tr in once all; do v=atr${k_}_${tr}; for k in "${!S[@]}"; do
  D=results/orderflow/nq_flow_1m_$k.csv.gz; [ $k = sep ] && D=results/orderflow/nq_flow_1m_4days.csv
  env STRUCT_ANCHOR=open MARKET_HOURS=1 TF=2 DSB_PRICE=0 MAX_RISK_PTS=50 DSB_STOP=atr DSB_ATRK=$k_ DSB_TRAIL=$tr \
    DATA=$D ONLY=${S[$k]} OUT=$R/${v}_$k python3 orderflow_delta_break.py > $R/${v}_${k}_output.txt 2>&1 &
  while [ $(jobs -r | wc -l) -ge 8 ]; do sleep 0.3; done
done; done; done; wait
