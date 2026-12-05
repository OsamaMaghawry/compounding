#!/bin/bash
# Trade only the first 1 or 2 hours (entries 9:30-10:30 / 9:30-11:30); hold to the delta exit vs flat at window end.
declare -A S=([sep]=2026-09-28,2026-09-29,2026-09-30,2026-10-01 [nov3d]=2026-11-02,2026-11-03,2026-11-04 [nov5_9]=2026-11-05,2026-11-06,2026-11-09 [nov10_12]=2026-11-10,2026-11-11,2026-11-12 [nov13_17]=2026-11-13,2026-11-16,2026-11-17 [nov18_24]=2026-11-18,2026-11-19,2026-11-20,2026-11-23,2026-11-24 [nov25_30]=2026-11-25,2026-11-27,2026-11-30 [dec1_4]=2026-12-01,2026-12-02,2026-12-03,2026-12-04)
declare -A M=([veto]="DSB_PRICE=1" [deltaATR]="DSB_PRICE=0 DSB_STOP=atr DSB_ATRK=1 DSB_TRAIL=once")
declare -A W=([1h_hold]="DSB_LAST=10:30" [1h_flat]="DSB_LAST=10:28 DSB_FLAT=10:30" [2h_hold]="DSB_LAST=11:30" [2h_flat]="DSB_LAST=11:28 DSB_FLAT=11:30" [allday]="")
R=results/orderflow/dsb4; mkdir -p $R
for m in "${!M[@]}"; do for w in "${!W[@]}"; do for k in "${!S[@]}"; do
  D=results/orderflow/nq_flow_1m_$k.csv.gz; [ $k = sep ] && D=results/orderflow/nq_flow_1m_4days.csv
  env STRUCT_ANCHOR=open MARKET_HOURS=1 TF=2 MAX_RISK_PTS=50 ${M[$m]} ${W[$w]} DATA=$D ONLY=${S[$k]} OUT=$R/${m}__${w}__$k \
    python3 orderflow_delta_break.py > $R/${m}__${w}__${k}_output.txt 2>&1 &
  while [ $(jobs -r | wc -l) -ge 8 ]; do sleep 0.3; done
done; done; done; wait
