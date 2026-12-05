#!/bin/bash
# Delta trend + entry variants, all 34 sessions, first 2h and all day.
#   usage: V=name X="extra env" PY=orderflow_delta_pullback.py ./orderflow_run_dpb.sh
declare -A S=([sep]=2026-09-28,2026-09-29,2026-09-30,2026-10-01 [nov3d]=2026-11-02,2026-11-03,2026-11-04 [nov5_9]=2026-11-05,2026-11-06,2026-11-09 [nov10_12]=2026-11-10,2026-11-11,2026-11-12 [nov13_17]=2026-11-13,2026-11-16,2026-11-17 [nov18_24]=2026-11-18,2026-11-19,2026-11-20,2026-11-23,2026-11-24 [nov25_30]=2026-11-25,2026-11-27,2026-11-30 [dec1_4]=2026-12-01,2026-12-02,2026-12-03,2026-12-04 [2026-10]=2026-10-02,2026-10-05,2026-10-06,2026-10-07,2026-10-08,2026-10-09)
declare -A W=([2h]="DSB_LAST=11:28 DSB_FLAT=11:30" [all]="")
R=results/orderflow/dpb; mkdir -p $R; PY=${PY:-orderflow_delta_pullback.py}
for w in "${!W[@]}"; do for k in "${!S[@]}"; do
  D=results/orderflow/nq_flow_1m_$k.csv.gz; [ $k = sep ] && D=results/orderflow/nq_flow_1m_4days.csv
  env STRUCT_MODE=confirm STRUCT_ANCHOR=open STRUCT_BREAK=close MARKET_HOURS=1 MAX_RISK_PTS=50 DSB_PRICE=0 $X ${W[$w]} DATA=$D ONLY=${S[$k]} OUT=$R/${V}__${w}__$k \
    python3 $PY > /dev/null 2>&1 &
  while [ $(jobs -r | wc -l) -ge 8 ]; do sleep 0.3; done
done; done; wait
