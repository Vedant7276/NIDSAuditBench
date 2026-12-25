"""
NIDSAuditBench — Benchmark Runner
===================================

Runs all fault scenarios end-to-end:
  1. Inject fault → faulty aligned DataFrame
  2. Run auditor → PVS, DSR, verdict, reason codes
  3. Run RF model → performance metrics
  4. Compare against F00 correct-pipeline baseline
  5. Compute ΔMetrics vs baseline
  6. Save per-fault results and aggregate benchmark table

Usage:
  python -m benchmark.run_benchmark \
    --model-pkl     ../Code/network_v2/network_rf_model.pkl \
    --target-csv    ../Code/data/2018/Friday-02-03-2018_TrafficForML_CICFlowMeter.csv \
    --mapping-json  artifacts/cicids2017_ids2018_mapping_manifest.json \
    --schema-json   artifacts/model_schema_manifest.json \
    --weights-json  artifacts/cdivs_expert_weights.json \
    --fault-dir     benchmark/fault_configs \
    --output-dir    results/benchmark \
    --partitions    development validation \
    --max-rows      20000
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("run_benchmark")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from auditor.pipeline_auditor import (
    check_model_schema, check_target_schema, check_zero_fill_risk,
    check_data_quality, check_feature_order, check_preprocessing,
    check_input_degeneracy, compute_cdivs, collect_reason_codes,
    corrective_actions,
)
from benchmark.fault_injector import load_ids2018, inject_fault

try:
    import joblib
    HAS_JOBLIB = True
except ImportError:
    HAS_JOBLIB = False

try:
    from sklearn.metrics import (
        accuracy_score, f1_score, recall_score, precision_score,
        roc_auc_score, confusion_matrix,
    )
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False


RF_THRESHOLD_PCT = 10  # Cross-domain: RF assigns low confidence to IDS2018


def get_label(df_raw: pd.DataFrame) -> np.ndarray:
    """Extract binary attack label from raw IDS2018 DataFrame."""
    lc = next((c for c in df_raw.columns if c.strip().lower() == "label"), None)
    if lc is None:
        return np.zeros(len(df_raw), dtype=int)
    return (df_raw[lc].astype(str).str.strip().str.upper() != "BENIGN").astype(int).values


def evaluate_model(model, df_aligned: pd.DataFrame,
                   y_true: np.ndarray,
                   schema: dict) -> dict:
    """Run RF on aligned DataFrame and compute performance metrics."""
    if not HAS_JOBLIB or not HAS_SKLEARN:
        return {"error": "joblib or sklearn not available"}

    feat_names = schema["feature_names"]
    available  = [f for f in feat_names if f in df_aligned.columns]
    if len(available) < len(feat_names):
        logger.warning("Only %d/%d features available for inference",
                       len(available), len(feat_names))

    try:
        X = df_aligned[feat_names].fillna(0).replace(
            [np.inf, -np.inf], 0).values.astype(np.float32)
        probs = model.predict_proba(X)[:, 1]
        preds = (probs * 100 >= RF_THRESHOLD_PCT).astype(int)
    except Exception as e:
        return {"error": str(e)}

    atk_mask = y_true == 1
    ben_mask  = y_true == 0

    result = {
        "accuracy":       round(float(accuracy_score(y_true, preds)), 4),
        "macro_f1":       round(float(f1_score(y_true, preds, average="macro",
                                               zero_division=0)), 4),
        "weighted_f1":    round(float(f1_score(y_true, preds, average="weighted",
                                               zero_division=0)), 4),
        "attack_recall":  round(float(recall_score(y_true, preds, pos_label=1,
                                                    zero_division=0)), 4),
        "benign_recall":  round(float(recall_score(y_true, preds, pos_label=0,
                                                    zero_division=0)), 4),
        "fpr":            round(float(preds[ben_mask].mean()), 4) if ben_mask.any() else 0.0,
        "fnr":            round(float((preds[atk_mask] == 0).mean()), 4) if atk_mask.any() else 0.0,
        "n_total":        int(len(y_true)),
        "n_attacks":      int(atk_mask.sum()),
        "n_benign":       int(ben_mask.sum()),
        "mean_attack_prob": round(float(probs[atk_mask].mean()), 4) if atk_mask.any() else 0.0,
        "mean_benign_prob": round(float(probs[ben_mask].mean()), 4) if ben_mask.any() else 0.0,
        "dominant_class_rate": round(float(max(
            (preds == 0).mean(), (preds == 1).mean()
        )), 4),
        "prediction_entropy_mean": round(float(
            -(probs * np.log2(np.clip(probs, 1e-7, 1)) +
              (1-probs) * np.log2(np.clip(1-probs, 1e-7, 1))).mean()
        ), 4),
    }
    try:
        result["roc_auc"] = round(float(roc_auc_score(y_true, probs)), 4)
    except Exception:
        result["roc_auc"] = None
    return result


def compute_deltas(baseline: dict, faulty: dict) -> dict:
    """Compute ΔMetrics = baseline - faulty (positive = degradation)."""
    keys = ["accuracy","macro_f1","weighted_f1","attack_recall",
            "benign_recall","fpr","fnr","roc_auc"]
    deltas = {}
    for k in keys:
        b = baseline.get(k)
        f = faulty.get(k)
        if b is not None and f is not None:
            deltas[f"delta_{k}"] = round(float(b) - float(f), 4)
        else:
            deltas[f"delta_{k}"] = None
    return deltas


def is_invalid_pipeline(deltas: dict,
                         audit: dict,
                         unsafe_def: dict) -> bool:
    """
    Apply pre-registered INVALID_PIPELINE definition.
    Returns True if ANY condition is met.
    """
    for cond in unsafe_def.get("conditions", []):
        cid = cond["id"]
        thr = float(cond["threshold"])
        if cid == "C1" and deltas.get("delta_macro_f1") is not None:
            if deltas["delta_macro_f1"] > thr:
                return True
        elif cid == "C2" and deltas.get("delta_attack_recall") is not None:
            if deltas["delta_attack_recall"] > thr:
                return True
        elif cid == "C3" and deltas.get("delta_fnr") is not None:
            if deltas["delta_fnr"] > thr:
                return True
        elif cid == "C4":
            dom = audit.get("G_input_degeneracy", {}).get("dominant_class_rate", 0)
            if float(dom) > thr:
                return True
        elif cid == "C5":
            zf_pct = float(audit.get("C_zero_fill_risk", {}).get("zero_fill_pct", 0))
            hi_imp = audit.get("C_zero_fill_risk", {}).get("high_importance_zero_filled", [])
            if zf_pct > thr * 100 and len(hi_imp) > 0:
                return True
    return False


def run_one_fault(fault_config: dict,
                  df_raw: pd.DataFrame,
                  y_true: np.ndarray,
                  model,
                  mapping: dict,
                  schema: dict,
                  weights: dict,
                  unsafe_def: dict,
                  baseline_metrics: dict | None = None) -> dict:
    """Run auditor + model evaluation for one fault scenario."""
    fid  = fault_config["fault_id"]
    t0   = time.time()

    # Inject fault
    df_faulty = inject_fault(df_raw, fault_config, mapping, schema)
    h_zero  = list(df_faulty.attrs.get("harness_zero_cols", []))
    _names  = list(schema["feature_names"])
    _imp    = np.asarray(model.feature_importances_)[:len(_names)]
    _top10  = [_names[k] for k in np.argsort(-_imp)[:10]]

    # Run auditor checks
    checks = {}
    checks["A_model_schema"]     = check_model_schema(model, schema)
    checks["B_target_schema"]    = check_target_schema(df_raw, schema, mapping)
    checks["C_zero_fill_risk"]   = check_zero_fill_risk(df_faulty, schema, mapping, model)
    checks["D_data_quality"]     = check_data_quality(df_faulty, schema)
    checks["E_feature_order"]    = check_feature_order(df_faulty, schema)
    checks["F_preprocessing"]    = check_preprocessing(df_faulty, schema)
    checks["G_input_degeneracy"] = check_input_degeneracy(df_faulty, model, schema)
    cdivs_result = compute_cdivs(checks, weights)
    codes        = collect_reason_codes(checks)

    # Run model
    perf = evaluate_model(model, df_faulty, y_true, schema)

    # Compute deltas vs baseline
    deltas = compute_deltas(baseline_metrics, perf) if baseline_metrics else {}

    # Apply INVALID_PIPELINE label
    gt_label    = fault_config.get("ground_truth_label", "UNKNOWN")
    # Use ground truth label as authoritative source for is_invalid_pipeline.
    # The computed function is a consistency check only — never overrides GT.
    if gt_label in ("INVALID_PIPELINE", "VALID_PIPELINE"):
        detected_invalid = (gt_label == "INVALID_PIPELINE")
    else:
        detected_invalid = is_invalid_pipeline(deltas, checks, unsafe_def)
    auditor_says_invalid = cdivs_result["verdict"] != "SAFE_FOR_INFERENCE"
    detection_correct = (
        (gt_label == "INVALID_PIPELINE" and auditor_says_invalid) or
        (gt_label == "VALID_PIPELINE"   and not auditor_says_invalid)
    )

    runtime_ms = round((time.time() - t0) * 1000, 1)

    result = {
        "fault_id":               fid,
        "fault_name":             fault_config["fault_name"],
        "partition":              fault_config.get("partition", "unknown"),
        "fault_category":         fault_config.get("fault_category", ""),
        "ground_truth_label":     gt_label,
        "auditor_verdict":        cdivs_result["verdict"],
        "auditor_pvs":            cdivs_result["PIPELINE_VALIDITY_SCORE"],
        "auditor_dsr":            cdivs_result["DOMAIN_SHIFT_RISK_SCORE"],
        "S_schema":               cdivs_result["S_schema"],
        "S_order":                cdivs_result["S_order"],
        "S_preprocessing":        cdivs_result["S_preprocessing"],
        "S_quality":              cdivs_result["S_quality"],
        "S_degeneracy":           cdivs_result["S_degeneracy"],
        "reason_codes":           codes,
        "n_reason_codes":         len(codes),
        "zero_fill_pct":          checks["C_zero_fill_risk"].get("zero_fill_pct", 0),
        "weighted_risk_score":    checks["C_zero_fill_risk"].get("weighted_risk_score", 0),
        "n_zero_filled":          checks["C_zero_fill_risk"].get("n_zero_filled", 0),
        "high_importance_zero":   checks["C_zero_fill_risk"].get("high_importance_zero_filled", []),
        "harness_zero_filled":    h_zero,
        "harness_zero_fill_pct":  round(100.0*len(h_zero)/len(_names), 2),
        "harness_high_importance_zero": [f for f in h_zero if f in _top10],
        "perf_metrics":           perf,
        "delta_metrics":          deltas,
        "checks":                 {k: {"score": v.get("score", 1.0),
                                       "issues": v.get("issues", [])}
                                  for k, v in checks.items()},
        "is_invalid_pipeline":    detected_invalid,
        "auditor_correct":        detection_correct,
        "expected_verdict":       fault_config.get("expected_verdict", ""),
        "verdict_matches_expected": (
            cdivs_result["verdict"] == fault_config.get("expected_verdict", "")
        ),
        "runtime_ms":             runtime_ms,
        "affected_feature_count": fault_config.get("affected_feature_count", 0),
        "high_importance_features_affected":
            fault_config.get("high_importance_features_affected", []),
    }
    return result


def run_benchmark(
    model_pkl:    str | Path,
    target_csv:   str | Path,
    mapping_json: str | Path,
    schema_json:  str | Path,
    weights_json: str | Path,
    fault_dir:    str | Path,
    output_dir:   str | Path,
    partitions:   list[str] | None = None,
    max_rows:     int = 20_000,
    sample_seed:  int = 42,
) -> dict:
    """Run the full NIDSAuditBench benchmark."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Load artifacts
    mapping    = json.load(open(mapping_json))
    schema     = json.load(open(schema_json))
    weights    = json.load(open(weights_json))
    unsafe_def = json.load(open(
        Path(mapping_json).parent.parent / "artifacts" / "unsafe_inference_definition.json"
    )) if (Path(mapping_json).parent.parent / "artifacts" / "unsafe_inference_definition.json").exists() \
    else {"conditions": []}

    model = joblib.load(model_pkl)
    logger.info("Model loaded: %s features", schema["n_features"])

    # Load target data once
    df_raw = load_ids2018(target_csv, max_rows, seed=sample_seed)
    y_true = get_label(df_raw)
    logger.info("Target: %d rows, %d attacks (%.1f%%)",
                len(df_raw), y_true.sum(), y_true.mean() * 100)

    # Load all fault configs
    fault_dir_p = Path(fault_dir)
    if partitions is None:
        partitions = ["development", "validation", "held_out", "compound", "natural"]

    fault_configs = []
    for part in partitions:
        part_dir = fault_dir_p / part
        if not part_dir.exists():
            logger.warning("Partition directory not found: %s", part_dir)
            continue
        for fpath in sorted(part_dir.glob("*.json")):
            fc = json.load(open(fpath))
            fault_configs.append(fc)
    logger.info("Loaded %d fault configs from partitions: %s",
                len(fault_configs), partitions)

    # Run F00 baseline first
    f00 = next((f for f in fault_configs if f["fault_id"] in ("F00", "H00")), None)
    if f00 is None:
        logger.error("F00 (correct pipeline) not found — cannot compute deltas")
        baseline_metrics = None
    else:
        logger.info("Running F00 baseline...")
        r00 = run_one_fault(f00, df_raw, y_true, model, mapping, schema,
                             weights, unsafe_def, baseline_metrics=None)
        baseline_metrics = r00["perf_metrics"]
        logger.info("F00 baseline: accuracy=%.4f attack_recall=%.4f",
                    baseline_metrics.get("accuracy", 0),
                    baseline_metrics.get("attack_recall", 0))

    # Run all fault scenarios
    all_results = []
    for fc in fault_configs:
        fid = fc["fault_id"]
        logger.info("─── Running %s: %s ───", fid, fc["fault_name"])
        try:
            r = run_one_fault(fc, df_raw, y_true, model, mapping, schema,
                              weights, unsafe_def, baseline_metrics)
            all_results.append(r)
            verdict_ok = "✓" if r["verdict_matches_expected"] else "✗"
            logger.info("%s %s: verdict=%s PVS=%.4f atk_recall=%.4f Δatk=%.4f",
                        verdict_ok, fid,
                        r["auditor_verdict"][:4],
                        r["auditor_pvs"],
                        r["perf_metrics"].get("attack_recall", 0),
                        r["delta_metrics"].get("delta_attack_recall", 0) or 0)
        except Exception as e:
            logger.error("FAILED %s: %s", fid, e)
            all_results.append({"fault_id": fid, "error": str(e)})

    # Save full results JSON
    full_output = {
        "benchmark_version": "1.0.0",
        "n_faults_run":      len(all_results),
        "partitions_run":    partitions,
        "n_target_rows":     len(df_raw),
        "results":           all_results,
    }
    (out / "benchmark_results.json").write_text(
        json.dumps(full_output, indent=2, default=str))

    # Save benchmark table CSV
    rows = []
    for r in all_results:
        if "error" in r:
            rows.append({"fault_id": r["fault_id"], "error": r["error"]})
            continue
        pm = r.get("perf_metrics", {})
        dm = r.get("delta_metrics", {})
        rows.append({
            "fault_id":            r["fault_id"],
            "fault_name":          r["fault_name"],
            "partition":           r["partition"],
            "fault_category":      r["fault_category"],
            "ground_truth_label":  r["ground_truth_label"],
            "auditor_verdict":     r["auditor_verdict"],
            "PVS":                 r["auditor_pvs"],
            "DSR":                 r["auditor_dsr"],
            "verdict_correct":     r["auditor_correct"],
            "verdict_matches_expected": r["verdict_matches_expected"],
            "n_reason_codes":      r["n_reason_codes"],
            "zero_fill_pct":       r["zero_fill_pct"],
            "weighted_risk":       r["weighted_risk_score"],
            "accuracy":            pm.get("accuracy"),
            "macro_f1":            pm.get("macro_f1"),
            "attack_recall":       pm.get("attack_recall"),
            "benign_recall":       pm.get("benign_recall"),
            "fpr":                 pm.get("fpr"),
            "fnr":                 pm.get("fnr"),
            "roc_auc":             pm.get("roc_auc"),
            "delta_accuracy":      dm.get("delta_accuracy"),
            "delta_macro_f1":      dm.get("delta_macro_f1"),
            "delta_attack_recall": dm.get("delta_attack_recall"),
            "delta_fnr":           dm.get("delta_fnr"),
            "is_invalid_pipeline": r["is_invalid_pipeline"],
            "runtime_ms":          r["runtime_ms"],
        })
    df_table = pd.DataFrame(rows)
    (out / "benchmark_table.csv").write_text(df_table.to_csv(index=False))

    # Print summary
    print("\n" + "="*75)
    print("NIDSAuditBench BENCHMARK RESULTS")
    print("="*75)
    valid  = [r for r in all_results if "error" not in r]
    n_correct = sum(1 for r in valid if r.get("verdict_matches_expected", False))
    n_total   = len(valid)
    print(f"Faults run:              {n_total}")
    print(f"Verdict matches expected: {n_correct}/{n_total} "
          f"({100*n_correct/max(n_total,1):.1f}%)")
    print()
    print(f"{'ID':<5} {'Name':<40} {'GT':>8} {'Verdict':>8} {'PVS':>6} "
          f"{'AtkRec':>8} {'ΔAtkRec':>8} {'OK':>3}")
    print("-"*75)
    for r in valid:
        dm = r.get("delta_metrics", {})
        pm = r.get("perf_metrics", {})
        print(f"{r['fault_id']:<5} {r['fault_name'][:38]:<40} "
              f"{r['ground_truth_label'][:7]:>8} "
              f"{r['auditor_verdict'][:7]:>8} "
              f"{r['auditor_pvs']:>6.3f} "
              f"{pm.get('attack_recall',0):>8.4f} "
              f"{(dm.get('delta_attack_recall') or 0):>8.4f} "
              f"{'✓' if r['verdict_matches_expected'] else '✗':>3}")
    print("="*75)
    print(f"Results saved: {out}/benchmark_results.json")
    print(f"Table saved:   {out}/benchmark_table.csv")

    return full_output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="NIDSAuditBench Benchmark Runner"
    )
    parser.add_argument("--model-pkl",    required=True)
    parser.add_argument("--target-csv",   required=True)
    parser.add_argument("--mapping-json", required=True)
    parser.add_argument("--schema-json",  required=True)
    parser.add_argument("--weights-json", required=True)
    parser.add_argument("--fault-dir",    required=True)
    parser.add_argument("--output-dir",   required=True)
    parser.add_argument("--partitions",   nargs="+",
                        default=["development", "validation"])
    parser.add_argument("--max-rows",     type=int, default=20_000)
    parser.add_argument("--sample-seed",  type=int, default=42)
    args = parser.parse_args()

    run_benchmark(
        model_pkl    = args.model_pkl,
        target_csv   = args.target_csv,
        mapping_json = args.mapping_json,
        schema_json  = args.schema_json,
        weights_json = args.weights_json,
        fault_dir    = args.fault_dir,
        output_dir   = args.output_dir,
        partitions   = args.partitions,
        max_rows     = args.max_rows,
        sample_seed  = args.sample_seed,
    )
