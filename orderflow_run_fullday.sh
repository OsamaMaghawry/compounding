#!/bin/bash
# Full Globex day: structure and delta from the 18:00 open (no reset), entries 18:00-16:30 ET, flat 16:55.
# NQ results = 'GLOBEX' rows.  ETF copy (FULL mode): only trades entered 04:00-19:55 ET can be copied
# (QQQ/TQQQ don't trade 20:00-04:00); cost per side 1/1.5 bp in 9:30-16:00, 4/6 bp outside.
declare -A S=([sep]= [nov3d]=2026-11-02,2026-11-03,2026-11-04 [nov5_9]=2026-11-05,2026-11-06,2026-11-09
              [nov10_12]=2026-11-10,2026-11-11,2026-11-12 [nov13_17]=2026-11-13,2026-11-16,2026-11-17)
for tf in 2 5; do
  for b in sep nov3d nov5_9 nov10_12 nov13_17; do
    if [ $b = sep ]; then D=results/orderflow/nq_flow_1m_4days.csv; else D=results/orderflow/nq_flow_1m_$b.csv.gz; fi
    TF=$tf DATA=$D ONLY=${S[$b]} OUT=results/orderflow/full${tf}_${b}_structure_strategy \
      python3 orderflow_structure_strategy.py > results/orderflow/full${tf}_${b}_output.txt &
  done; wait
  PFX=full${tf}_ BATCHES=sep,nov3d,nov5_9,nov10_12,nov13_17 TAG=16d_ HOURS=GLOBEX MODES=FULL TF=$tf \
    python3 orderflow_copy_to_etf.py > results/orderflow/full${tf}_16d_etf_output.txt 2>&1
done
