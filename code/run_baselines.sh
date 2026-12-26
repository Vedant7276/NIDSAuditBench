#!/bin/bash
set -e
ROOT="$HOME/Desktop/Desktop/ICTDS 2"
PY="$ROOT/cnn_env/bin/python"
D="$ROOT/Code/data/2018"
P2="$ROOT/research_archive/NIDSAuditBench-Phase2-20261002"
P0="$ROOT/research_archive/NIDSAuditBench-Semantic-20261010"
B="$HOME/nids_audit_bundle_v2"
OUT="$B/results/baselines"; mkdir -p "$OUT"
common=(--mapping-json "$P2/cicids2017_ids2018_mapping_manifest.json" --schema-json "$P2/model_schema_manifest.json" --fault-dir "$P0/fault_configs" --reference "$B/manifests/reference_stats_cicids2017_train.npz")
cd "$HOME/nids_run"
for day in Wednesday-14-02 Thursday-15-02 Friday-16-02; do
  csv=$(ls "$D"/${day}-2018*.csv | head -1)
  echo "=== dev $day"
  "$PY" "$B/code/run_baselines.py" --target-csv "$csv" --tag "$day" --partitions development validation held_out compound natural --output "$OUT/dev_$day.json" "${common[@]}"
done
for item in Friday-02-03:Fri0203 Thursday-01-03:Thu0103; do
  csv=$(ls "$D"/${item%%:*}-2018*.csv | head -1)
  echo "=== held-out ${item##*:}"
  "$PY" "$B/code/run_baselines.py" --target-csv "$csv" --tag "${item##*:}" --partitions heldout_v1 --output "$OUT/heldout_${item##*:}.json" "${common[@]}"
done
echo "done"
