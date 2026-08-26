#!/bin/bash
set +e
BIN=/Users/tharak/ndnSIM/ns-3/build/src/ndnSIM/examples/ns3.35-ndn-maclarn-simulation-debug
OUT=/Users/tharak/ndnSIM/results/matched_check
CACHE_VALUES="1 10 30 50"
SEEDS="1 2"
LAM_PROPOSED=1.5930
LAM_FRESH=12.2131

CSV="$OUT/ndnsim_side.csv"
echo "C_H,arm,rngRun,lambda,issued,delivered,SAT,mean_delay_s,crashed" > "$CSV"

for ch in $CACHE_VALUES; do
  for arm in proposed fresh; do
    if [ "$arm" = "proposed" ]; then dw=true; lam=$LAM_PROPOSED; else dw=false; lam=$LAM_FRESH; fi
    for seed in $SEEDS; do
      tag="ch${ch}_${arm}_s${seed}"
      dir="$OUT/raw/$tag"
      mkdir -p "$dir"
      pushd "$dir" > /dev/null
      "$BIN" --nProducers=50 --nConsumers=200 --gamma=0.05 --zipfS=0.8 \
              --slotMs=10 --tdSlots=40 --nSlots=2000 \
              --cacheSize=$ch --probeBudget=5 --lambda=$lam \
              --demandWeighted=$dw --rngRun=$seed > run.log 2>&1
      rc=$?
      popd > /dev/null
      crashed="no"
      if [ $rc -ne 0 ]; then crashed="yes"; fi
      issued=$(awk -F'\t' 'NR>1 && $5=="InInterests" && $2>=51 {s+=$8} END{print s+0}' "$dir/rate-trace.txt" 2>/dev/null)
      delivered=$(awk -F'\t' 'NR>1 && $5=="FullDelay"' "$dir/app-delays.txt" 2>/dev/null | wc -l | tr -d ' ')
      meandelay=$(awk -F'\t' 'NR>1 && $5=="FullDelay" {s+=$6; n++} END{if(n>0) print s/n; else print "nan"}' "$dir/app-delays.txt" 2>/dev/null)
      [ -z "$issued" ] && issued=0
      [ -z "$delivered" ] && delivered=0
      [ -z "$meandelay" ] && meandelay="nan"
      sat=$(python3 -c "print($delivered/$issued if $issued>0 else float('nan'))" 2>/dev/null)
      [ -z "$sat" ] && sat="nan"
      row="$ch,$arm,$seed,$lam,$issued,$delivered,$sat,$meandelay,$crashed"
      echo "$row" >> "$CSV"
      echo "$row"
    done
  done
done
