#!/bin/bash
# Risk-cap test: every version (full day / A reset 9:30 / B carry RTH trades), 2- and 5-min, all 21 sessions,
# max stop distance 25 / 35 / 50 NQ points ($50 / $70 / $100 per MNQ) vs the old 3 x ATR rule (cap 0).
declare -A S=([sep]= [nov3d]=2026-11-02,2026-11-03,2026-11-04 [nov5_9]=2026-11-05,2026-11-06,2026-11-09
              [nov10_12]=2026-11-10,2026-11-11,2026-11-12 [nov13_17]=2026-11-13,2026-11-16,2026-11-17
              [nov18_24]=2026-11-18,2026-11-19,2026-11-20,2026-11-23,2026-11-24)
BS="sep nov3d nov5_9 nov10_12 nov13_17 nov18_24"; R=results/orderflow/riskcap; mkdir -p $R
run() {  # cap ver tf b
  local cap=$1 v=$2 tf=$3 b=$4 D=results/orderflow/nq_flow_1m_$4.csv.gz E=
  [ $b = sep ] && D=results/orderflow/nq_flow_1m_4days.csv
  [ $v = mh ] && E="MARKET_HOURS=1"; [ $v = pre ] && E="RTH_TRADES=1"
  env $E MAX_RISK_PTS=$cap TF=$tf DATA=$D ONLY=${S[$b]} OUT=$R/c${cap}_${v}${tf}_${b}_structure_strategy \
    python3 orderflow_structure_strategy.py > $R/c${cap}_${v}${tf}_${b}_output.txt
}
for cap in 0 25 35 50; do for v in full mh pre; do for tf in 2 5; do for b in $BS; do
  run $cap $v $tf $b & while [ $(jobs -r | wc -l) -ge 6 ]; do sleep 0.2; done
done; done; done; done; wait
for cap in 0 25 35 50; do for v in full mh pre; do for tf in 2 5; do
  case $v in full) H=GLOBEX; M=FULL;; mh) H=GLOBEX; M=RTH;; pre) H=RTH; M=RTH;; esac
  PFX=riskcap/c${cap}_${v}${tf}_ BATCHES=$(echo $BS | tr ' ' ,) TAG=21d_ HOURS=$H MODES=$M TF=$tf \
    python3 orderflow_copy_to_etf.py > $R/c${cap}_${v}${tf}_21d_etf_output.txt 2>&1 &
done; done; done; wait
