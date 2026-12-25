#!/bin/bash
# usage: bash run_heldout.sh baseline|full
set -e
STAGE=$1
ROOT="$HOME/Desktop/Desktop/ICTDS 2"
PY="$ROOT/cnn_env/bin/python"
M="$ROOT/Code/network_v2/network_rf_model.pkl"
D="$ROOT/Code/data/2018"
P2="$ROOT/research_archive/NIDSAuditBench-Phase2-20261002"
P0="$ROOT/research_archive/NIDSAuditBench-Semantic-20261010"
OUT="$HOME/nids_heldout_out"
H00DIR="$HOME/nids_heldout_h00cfg"
mkdir -p "$OUT" "$H00DIR/heldout_h00"
cp "$P0"/fault_configs/heldout_v1/H00_*.json "$H00DIR/heldout_h00/"
FILES=("Friday-02-03-2018_TrafficForML_CICFlowMeter.csv:Fri0203" "Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv:Thu0103")

run() {  # rundir faultdir partition seed outname csv
  (cd "$1" && "$PY" -m auditor.run_benchmark --model-pkl "$M" --target-csv "$D/$6" \
    --mapping-json "$P2/cicids2017_ids2018_mapping_manifest.json" \
    --schema-json "$P2/model_schema_manifest.json" \
    --weights-json "$P2/cdivs_expert_weights.json" \
    --fault-dir "$2" --output-dir "$OUT/$5" --partitions "$3" \
    --max-rows 20000 --sample-seed "$4" 2>&1 | tail -2)
}

for item in "${FILES[@]}"; do
  csv="${item%%:*}"; tag="${item##*:}"
  if [ "$STAGE" = "baseline" ]; then
    echo "=== baseline $tag"
    run "$HOME/nids_run" "$H00DIR" heldout_h00 42 "baseline_$tag" "$csv"
  elif [ "$STAGE" = "full" ]; then
    for ver in v1 v2; do
      if [ "$ver" = "v1" ]; then rd="$HOME/nids_run"; else rd="$HOME/nids_run_v2"; fi
      echo "=== full $ver $tag"
      run "$rd" "$P0/fault_configs" heldout_v1 42 "${ver}_$tag" "$csv"
      for seed in 43 44; do
        echo "=== H09 $ver $tag seed $seed"
        run "$rd" "$H00DIR" heldout_h00 "$seed" "${ver}_${tag}_s$seed" "$csv"
      done
    done
  else
    echo "usage: bash run_heldout.sh baseline|full"; exit 1
  fi
done
echo "done: $STAGE"
