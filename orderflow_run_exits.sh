#!/bin/bash
# structure exits x N1 entry, PULLBACK 2R, $100/MNQ cap, versions A/B at 2 and 5 min
for v in A B; do for tf in 2 5; do for ex in none E1 E2 E3 E1+E3; do for n1 in 0 1; do
  E="MARKET_HOURS=1"; [ $v = B ] && E="RTH_TRADES=1"
  X=$ex; [ $ex = none ] && X=
  env $E TF=$tf MAX_RISK_PTS=50 STRUCT_EXIT=$X ENTRY_N1=$n1 NAME=${v}${tf}_${ex}_N1${n1} python3 orderflow_exit_test.py &
  while [ $(jobs -r | wc -l) -ge 4 ]; do sleep 0.3; done
done; done; done; done; wait
