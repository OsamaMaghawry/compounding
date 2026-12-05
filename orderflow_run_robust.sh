#!/bin/bash
# chance test x swing setting for the main configurations
run() { env $1 SWING_MIN=$2 N=500 NAME=$3 python3 orderflow_chance_test.py > results/orderflow/robust/out_$3_m$2.txt 2>&1; }
for m in 3 2 4 5; do
  run "MARKET_HOURS=1 TF=2 MAX_RISK_PTS=50 SETUP=PULLBACK TP=2R" $m A2_pullback_2R_cap100 &
  run "RTH_TRADES=1 TF=2 MAX_RISK_PTS=50 SETUP=PULLBACK TP=2R" $m B2_pullback_2R_cap100 &
  run "TF=5 MAX_RISK_PTS=50 SETUP=PULLBACK TP=TRAIL" $m Full5_pullback_trail_cap100 &
  run "TF=5 MAX_RISK_PTS=0 SETUP=DELTA_LEAD TP=2R" $m Full5_deltalead_2R_3xATR &
  wait
  run "MARKET_HOURS=1 TF=2 MAX_RISK_PTS=0 SETUP=DELTA_LEAD TP=2R" $m A2_deltalead_2R_3xATR &
  run "MARKET_HOURS=1 TF=2 MAX_RISK_PTS=50 SETUP=PULLBACK TP=DELTA" $m A2_pullback_deltaexit_cap100 &
  wait
done
