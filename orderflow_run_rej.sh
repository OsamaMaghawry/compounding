#!/bin/bash
# Rejection model variants: ./orderflow_run_rej.sh name "env" ...  -> results/orderflow/rejection/{name}_trades.csv (34 days) and {name}_unseen_trades.csv (Oct 12-15)
D34=2026-09-28,2026-09-29,2026-09-30,2026-10-01,2026-10-02,2026-10-05,2026-10-06,2026-10-07,2026-10-08,2026-10-09,2026-11-02,2026-11-03,2026-11-04,2026-11-05,2026-11-06,2026-11-09,2026-11-10,2026-11-11,2026-11-12,2026-11-13,2026-11-16,2026-11-17,2026-11-18,2026-11-19,2026-11-20,2026-11-23,2026-11-24,2026-11-25,2026-11-27,2026-11-30,2026-12-01,2026-12-02,2026-12-03,2026-12-04
R=results/orderflow/rejection; mkdir -p $R
while [ $# -gt 1 ]; do v=$1; X=$2; shift 2
  env $X ONLY=$D34 OUT=$R/$v python3 ${PY:-orderflow_rejection.py} >/dev/null 2>&1 &
  env $X ONLY=2026-10-12,2026-10-13,2026-10-14,2026-10-15 OUT=$R/${v}_unseen python3 ${PY:-orderflow_rejection.py} >/dev/null 2>&1 &
  while [ $(jobs -r | wc -l) -ge 8 ]; do sleep 0.3; done
done; wait
