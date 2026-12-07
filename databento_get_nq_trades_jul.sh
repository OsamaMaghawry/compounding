#!/bin/bash
# Download NQ (front contract, NQ.v.0) trades from Databento GLBX.MDP3, one UTC day per file.
# Auth is injected by the session's network proxy (no key in this script).
OUT=/home/user/market-data/databento/GLBX_NQ_trades/2026-07
for d in $(seq 0 33); do
  s=$(date -u -d "2026-07-01 + $d day" +%F); e=$(date -u -d "$s + 1 day" +%F)
  f=$OUT/NQ_trades_$s.dbn.zst
  [ -s "$f" ] && continue
  for i in 1 2 3 4; do
    code=$(curl -s -o "$f.part" -w "%{http_code}" -G https://hist.databento.com/v0/timeseries.get_range \
      -d dataset=GLBX.MDP3 -d symbols=NQ.v.0 -d stype_in=continuous -d schema=trades \
      -d start=$s -d end=$e -d encoding=dbn -d compression=zstd)
    if [ "$code" = "200" ]; then mv "$f.part" "$f"; echo "$s ok $(du -h "$f" | cut -f1)"; break; fi
    echo "$s http $code (try $i)"; head -c 300 "$f.part"; echo; rm -f "$f.part"; sleep $((i*10))
  done
done
echo DONE
