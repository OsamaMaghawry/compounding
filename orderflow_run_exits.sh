#!/bin/bash
# Exit / drawdown / pullback variants on the base model (2-min labels trend, price veto, re-entry after stop).
# usage: ./orderflow_run_exits.sh name "extra env" ...   (34 sessions -> results/orderflow/dpb, unseen Oct 12-15 -> unseen_oct12_15)
BASE="STRUCT_MODE=labels STRUCT_BREAK=close DSB_STOP=atr DSB_SWING_ANY=1 DSB_TRAIL=all DSB_REENTRY=2 DSB_LAST=15:45 TF=2 SWING_TIME=4 DSB_PFILT=veto"
while [ $# -gt 1 ]; do v=$1; X="$BASE $2"; shift 2
  V=$v X="$X" PY=orderflow_delta_break.py ./orderflow_run_dpb.sh
  for w in 2h all; do W=""; [ $w = 2h ] && W="DSB_LAST=11:28 DSB_FLAT=11:30"
    env STRUCT_ANCHOR=open MARKET_HOURS=1 MAX_RISK_PTS=50 DSB_PRICE=0 $X $W DATA=results/orderflow/nq_flow_1m_2026-10.csv.gz \
      ONLY=2026-10-12,2026-10-13,2026-10-14,2026-10-15 OUT=results/orderflow/unseen_oct12_15/${v}__$w python3 orderflow_delta_break.py >/dev/null 2>&1
  done
done
