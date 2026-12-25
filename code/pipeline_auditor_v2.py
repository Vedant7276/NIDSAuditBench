"""
NIDSAuditBench — Pipeline Integrity Auditor
============================================

Runs BEFORE model inference. Produces:
  - JSON report (machine-readable)
  - Markdown report (human-readable)
  - CSV summary (one-row)

Checks A–H as specified in the NIDSAuditBench research plan.

Usage:
  python -m auditor.pipeline_auditor \
    --model-pkl path/to/rf.pkl \
    --target-csv path/to/target.csv \
    --mapping-json artifacts/cicids2017_ids2018_mapping_manifest.json \
    --schema-json  artifacts/model_schema_manifest.json \
    --weights-json artifacts/cdivs_expert_weights.json \
    --output-dir   results/audit_run_001
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import time
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("pipeline_auditor")

try:
    import joblib
    HAS_JOBLIB = True
except ImportError:
    HAS_JOBLIB = False

AUDITOR_VERSION = "1.0.0"

VERDICTS = {
    "SAFE":    "SAFE_FOR_INFERENCE",
    "CAUTION": "CAUTION_REVIEW_REQUIRED",
    "UNSAFE":  "UNSAFE_DO_NOT_INTERPRET_RESULTS",
}


# ══════════════════════════════════════════════════════════════════════════════
# SECTION A — Model Schema Integrity
# ══════════════════════════════════════════════════════════════════════════════

def check_model_schema(model, schema: dict) -> dict:
    """Check A: model schema integrity."""
    result = {"check": "A_model_schema", "issues": [], "score": 1.0}
    expected_features = schema["feature_names"]
    expected_hash     = schema["feature_order_hash_sha256"]
    expected_n        = schema["n_features"]

    # A1: feature_names_in_ present
    if not hasattr(model, "feature_names_in_"):
        result["issues"].append({
            "code": "A1_NO_FEATURE_NAMES_IN",
            "severity": "WARNING",
            "detail": "Model lacks feature_names_in_ — cannot verify feature order from model object"
        })
        result["score"] -= 0.10
    else:
        actual_names = list(model.feature_names_in_)
        actual_n     = len(actual_names)
        actual_hash  = hashlib.sha256(json.dumps(actual_names).encode()).hexdigest()

        # A2: feature count
        if actual_n != expected_n:
            result["issues"].append({
                "code": "A2_FEATURE_COUNT_MISMATCH",
                "severity": "CRITICAL",
                "detail": f"Model has {actual_n} features; schema expects {expected_n}"
            })
            result["score"] -= 0.50

        # A3: feature order hash
        if actual_hash != expected_hash:
            result["issues"].append({
                "code": "A3_FEATURE_ORDER_HASH_MISMATCH",
                "severity": "CRITICAL",
                "detail": f"Feature order hash mismatch. "
                           f"Expected: {expected_hash[:16]}... "
                           f"Actual: {actual_hash[:16]}..."
            })
            result["score"] -= 0.40

        # A4: duplicate feature names
        dupes = [n for n in actual_names if actual_names.count(n) > 1]
        if dupes:
            result["issues"].append({
                "code": "A4_DUPLICATE_FEATURE_NAMES",
                "severity": "WARNING",
                "detail": f"Duplicate feature names: {list(set(dupes))}"
            })
            result["score"] -= 0.10

        result["actual_feature_count"] = actual_n
        result["feature_order_hash_actual"]   = actual_hash
        result["feature_order_hash_expected"] = expected_hash
        result["feature_order_hash_match"]    = (actual_hash == expected_hash)

    result["score"] = round(max(0.0, result["score"]), 4)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# SECTION B — Target Schema Integrity
# ══════════════════════════════════════════════════════════════════════════════

def check_target_schema(df_target: pd.DataFrame,
                         schema: dict,
                         mapping: dict) -> dict:
    """Check B: target schema integrity and column mapping."""
    result = {"check": "B_target_schema", "issues": [], "score": 1.0}
    expected_features = schema["feature_names"]
    entries           = {e["source_feature"]: e
                         for e in mapping.get("mapping_entries", [])}

    original_cols    = list(df_target.columns)
    norm_cols        = [c.strip().lower() for c in original_cols]
    result["original_columns"]   = original_cols
    result["n_original_columns"] = len(original_cols)

    # B1: build rename map and check coverage
    rename_map   = {}
    missing      = []
    ambiguous    = []
    for feat in expected_features:
        entry = entries.get(feat, {})
        mtype = entry.get("mapping_type", "missing")
        tgt   = entry.get("target_feature")

        if mtype == "exact":
            if feat in original_cols:
                rename_map[feat] = feat
            else:
                missing.append(feat)
        elif mtype in ("renamed", "renamed_duplicate"):
            if tgt and tgt in original_cols:
                rename_map[tgt] = feat
            else:
                missing.append(feat)
        else:
            missing.append(feat)

    # B2: duplicate target mappings (two source features → same target column)
    target_vals = list(rename_map.keys())
    dup_targets = [t for t in target_vals if target_vals.count(t) > 1]
    if dup_targets:
        result["issues"].append({
            "code": "B2_AMBIGUOUS_MAPPING",
            "severity": "WARNING",
            "detail": f"Multiple source features map to same target column: {list(set(dup_targets))}"
        })
        result["score"] -= 0.10

    n_mapped  = len(expected_features) - len(missing)
    coverage  = round(n_mapped / len(expected_features) * 100, 2)
    result["rename_map"]            = rename_map
    result["missing_from_target"]   = missing
    result["n_missing"]             = len(missing)
    result["n_mapped"]              = n_mapped
    result["coverage_pct"]          = coverage
    result["extra_in_target"]       = [c for c in original_cols
                                        if c not in rename_map]

    if missing:
        sev = "CRITICAL" if len(missing) > 10 else "WARNING"
        result["issues"].append({
            "code": "B3_MISSING_REQUIRED_FEATURES",
            "severity": sev,
            "detail": f"{len(missing)}/{len(expected_features)} required features "
                      f"not found in target: {missing[:10]}{'...' if len(missing)>10 else ''}"
        })
        result["score"] -= min(0.60, len(missing) / len(expected_features))

    result["score"] = round(max(0.0, result["score"]), 4)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# SECTION C — Zero-Fill Risk
# ══════════════════════════════════════════════════════════════════════════════

def check_zero_fill_risk(df_aligned: pd.DataFrame,
                          schema: dict,
                          mapping: dict,
                          model) -> dict:
    """Check C: zero-fill risk assessment with RF importance weighting."""
    result = {"check": "C_zero_fill_risk", "issues": [], "score": 1.0}
    expected_features = schema["feature_names"]
    entries = {e["source_feature"]: e for e in mapping.get("mapping_entries", [])}

    # Get RF feature importances if available
    importances = {}
    if HAS_JOBLIB and hasattr(model, "feature_importances_"):
        imp = model.feature_importances_
        if hasattr(model, "feature_names_in_"):
            for i, name in enumerate(model.feature_names_in_):
                importances[name] = float(imp[i])
        else:
            for i, name in enumerate(expected_features):
                if i < len(imp):
                    importances[name] = float(imp[i])

    # Identify zero-filled features — flag ALL all-zero features regardless of mapping type
    zero_filled = []
    for feat in expected_features:
        if feat in df_aligned.columns:
            col = df_aligned[feat].replace([np.inf, -np.inf], np.nan).fillna(0)
            if col.nunique() <= 1 and col.eq(0).all():
                zero_filled.append(feat)
        else:
            zero_filled.append(feat)

    # Weighted risk by importance
    weighted_risk = 0.0
    high_importance_zero = []
    total_importance = sum(importances.values()) if importances else 1.0

    # Top-10 by importance
    top10 = sorted(importances.items(), key=lambda x: -x[1])[:10] if importances else []
    top10_names = {n for n, _ in top10}

    for feat in zero_filled:
        imp_val = importances.get(feat, 0.0)
        weighted_risk += imp_val / max(total_importance, 1e-9)
        if feat in top10_names:
            high_importance_zero.append(feat)

    result["zero_filled_features"]          = zero_filled
    result["n_zero_filled"]                 = len(zero_filled)
    result["zero_fill_pct"]                 = round(len(zero_filled)/len(expected_features)*100, 2)
    result["weighted_risk_score"]           = round(weighted_risk, 4)
    result["high_importance_zero_filled"]   = high_importance_zero

    if len(zero_filled) > 0:
        sev = "CRITICAL" if high_importance_zero else "WARNING"
        result["issues"].append({
            "code": "C1_ZERO_FILL_DETECTED",
            "severity": sev,
            "detail": (f"{len(zero_filled)} features zero-filled "
                       f"({result['zero_fill_pct']}%). "
                       f"Weighted importance risk: {result['weighted_risk_score']:.4f}. "
                       f"High-importance affected: {high_importance_zero}")
        })
        base_penalty = (weighted_risk * 0.5
                        + (len(zero_filled) / len(expected_features)) * 0.5)
        critical_mult = 1.5 if high_importance_zero else 1.0
        total_penalty = min(0.95, base_penalty * critical_mult)
        result["score"] -= total_penalty

    result["score"] = round(max(0.0, result["score"]), 4)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# SECTION D — Data Quality Integrity
# ══════════════════════════════════════════════════════════════════════════════

def check_data_quality(df_aligned: pd.DataFrame, schema: dict) -> dict:
    """Check D: data quality — NaN, Inf, constant, duplicate, type integrity."""
    result = {"check": "D_data_quality", "issues": [], "score": 1.0}
    expected_features = schema["feature_names"]
    numeric_cols = [f for f in expected_features if f in df_aligned.columns]
    df_num = df_aligned[numeric_cols]
    n_rows = len(df_aligned)

    # D1: NaN
    nan_count = int(df_num.isna().sum().sum())
    nan_rate  = round(nan_count / max(n_rows * len(numeric_cols), 1), 6)
    result["nan_count"] = nan_count
    result["nan_rate"]  = nan_rate
    if nan_rate > 0.01:
        result["issues"].append({"code":"D1_HIGH_NAN_RATE","severity":"WARNING",
                                  "detail":f"NaN rate={nan_rate:.4f}"})
        result["score"] -= min(0.50, nan_rate * 8)

    # D2: Inf
    inf_count = int(np.isinf(df_num.values.astype(float)).sum())
    inf_rate  = round(inf_count / max(n_rows * len(numeric_cols), 1), 6)
    result["inf_count"] = inf_count
    result["inf_rate"]  = inf_rate
    if inf_count > 0:
        result["issues"].append({"code":"D2_INF_VALUES","severity":"CRITICAL",
                                  "detail":f"Inf count={inf_count}"})
        result["score"] -= min(0.40, inf_rate * 15)

    # D3: Constant / zero-variance features (zero and non-zero constants)
    const_feats = [c for c in numeric_cols if df_num[c].nunique() <= 1]
    near_const  = [c for c in numeric_cols
                   if c not in const_feats
                   and df_num[c].std() < max(1e-6 * abs(df_num[c].mean()), 1e-9)
                   and df_num[c].nunique() <= 3]
    all_const = list(set(const_feats + near_const))
    result["constant_features"] = all_const
    if all_const:
        result["issues"].append({"code":"D3_CONSTANT_FEATURES","severity":"WARNING",
                                  "detail":f"{len(all_const)} constant/near-constant features: {all_const[:5]}"})
        result["score"] -= min(0.35, len(all_const) / max(len(numeric_cols), 1) * 3)

    # D4: Duplicate rows
    dup_rate = round(df_aligned.duplicated().mean(), 4)
    result["duplicate_row_rate"] = dup_rate
    if dup_rate > 0.10:
        result["issues"].append({"code":"D4_HIGH_DUPLICATE_RATE","severity":"WARNING",
                                  "detail":f"Duplicate row rate={dup_rate:.4f}"})
        result["score"] -= min(0.10, dup_rate * 0.5)

    result["n_rows"] = n_rows
    result["score"]  = round(max(0.0, result["score"]), 4)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# SECTION E — Feature Order Integrity
# ══════════════════════════════════════════════════════════════════════════════

def check_feature_order(df_aligned: pd.DataFrame, schema: dict) -> dict:
    """Check E: exact feature order verification."""
    result = {"check": "E_feature_order", "issues": [], "score": 1.0}
    expected = schema["feature_names"]
    expected_hash = schema["feature_order_hash_sha256"]
    actual_cols = list(df_aligned.columns)

    # Compare order of features that are present in both
    present = [f for f in expected if f in actual_cols]
    actual_order_of_present = [c for c in actual_cols if c in set(expected)]

    actual_hash = hashlib.sha256(json.dumps(actual_cols).encode()).hexdigest()
    result["actual_column_order_hash"] = actual_hash

    # E1: Check if present features are in correct relative order
    order_correct = (present == actual_order_of_present)
    result["order_match"] = order_correct

    if not order_correct:
        # Check for alphabetical ordering (accidental sort)
        alpha_sorted = sorted(present)
        if present == alpha_sorted:
            result["issues"].append({
                "code": "E1_ALPHABETICAL_ORDER_DETECTED",
                "severity": "CRITICAL",
                "detail": "Columns appear to be alphabetically sorted — "
                          "model expects specific non-alphabetical order"
            })
        else:
            result["issues"].append({
                "code": "E2_FEATURE_ORDER_MISMATCH",
                "severity": "CRITICAL",
                "detail": "Feature order does not match expected model order. "
                          "RF splits are position-dependent via feature_names_in_."
            })
        result["score"] -= 0.80

    result["score"] = round(max(0.0, result["score"]), 4)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# SECTION F — Scaling / Preprocessing Integrity
# ══════════════════════════════════════════════════════════════════════════════

def check_preprocessing(df_aligned: pd.DataFrame,
                         schema: dict,
                         scaler=None,
                         source_stats: dict | None = None) -> dict:
    """Check F: scaling and preprocessing compatibility."""
    result = {"check": "F_preprocessing", "issues": [], "score": 1.0}
    expected_features = schema["feature_names"]
    numeric_cols = [f for f in expected_features if f in df_aligned.columns]

    # F1: Scaler presence
    if scaler is None:
        result["scaler_type"] = "none_provided"
        result["scaler_fitted_on"] = "unknown"
        result["issues"].append({
            "code": "F1_NO_SCALER_PROVIDED",
            "severity": "INFO",
            "detail": "No scaler artifact provided. RF is scale-invariant but "
                      "DANN and AE components require source-fitted StandardScaler."
        })
        result["score"] -= 0.05
    else:
        result["scaler_type"] = type(scaler).__name__
        result["scaler_fitted_on"] = getattr(scaler, "_fitted_on", "unknown")

    # F2: Distribution shift per feature
    if source_stats and numeric_cols:
        shift_summaries = []
        shift_scores = []
        for feat in numeric_cols[:20]:  # sample top 20
            if feat not in source_stats:
                continue
            src = source_stats[feat]
            col = df_aligned[feat].replace([np.inf, -np.inf], np.nan).dropna()
            if len(col) == 0:
                continue
            tgt_mean = float(col.mean())
            tgt_std  = float(col.std()) + 1e-9
            src_mean = src.get("mean", tgt_mean)
            src_std  = src.get("std", tgt_std) + 1e-9
            z_shift  = abs(tgt_mean - src_mean) / src_std
            std_ratio= tgt_std / src_std
            shift_summaries.append({
                "feature":     feat,
                "src_mean":    round(src_mean, 4),
                "tgt_mean":    round(tgt_mean, 4),
                "mean_shift_z":round(z_shift, 4),
                "std_ratio":   round(std_ratio, 4),
            })
            shift_scores.append(min(1.0, z_shift / 5.0))

        result["per_feature_shift_sample"] = shift_summaries
        agg_shift = round(float(np.mean(shift_scores)) if shift_scores else 0.0, 4)
        result["aggregate_distribution_shift"] = agg_shift
        # Distribution shift is reported as DSR, not penalised in PVS
        result["dsr_distribution_shift"] = agg_shift

    result["score"] = round(max(0.0, result["score"]), 4)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# SECTION G — Input Degeneracy
# ══════════════════════════════════════════════════════════════════════════════

def check_input_degeneracy(df_aligned: pd.DataFrame,
                            model,
                            schema: dict) -> dict:
    """Check G: input and prediction degeneracy."""
    result = {"check": "G_input_degeneracy", "issues": [], "score": 1.0}
    expected_features = schema["feature_names"]
    numeric_cols = [f for f in expected_features if f in df_aligned.columns]
    df_num = df_aligned[numeric_cols].fillna(0).replace([np.inf, -np.inf], 0)
    n_rows = len(df_num)

    # G1: Unique input ratio
    n_unique = len(df_num.drop_duplicates())
    unique_ratio = round(n_unique / max(n_rows, 1), 4)
    result["unique_input_ratio"] = unique_ratio
    if unique_ratio < 0.10:
        result["issues"].append({
            "code": "G1_LOW_UNIQUE_INPUT_RATIO",
            "severity": "WARNING",
            "detail": f"Only {unique_ratio:.2%} unique input vectors — "
                      "possible degenerate/collapsed input data"
        })
        result["score"] -= 0.20

    # G2: Feature variance collapse
    variances = df_num.var()
    zero_var_feats = list(variances[variances < 1e-10].index)
    result["zero_variance_features"] = zero_var_feats
    if len(zero_var_feats) > 10:
        result["issues"].append({
            "code": "G2_FEATURE_VARIANCE_COLLAPSE",
            "severity": "CRITICAL",
            "detail": f"{len(zero_var_feats)} features have near-zero variance "
                      f"post-preprocessing: {zero_var_feats[:5]}"
        })
        result["score"] -= min(0.40, len(zero_var_feats) / len(numeric_cols))

    # G3: Prediction collapse (run model if available)
    result["prediction_collapse_detected"] = False
    result["probability_collapse_detected"] = False
    if HAS_JOBLIB and hasattr(model, "predict_proba") and len(df_num) > 0:
        try:
            sample = df_num.head(min(5000, len(df_num)))
            X = sample[expected_features].values if all(
                f in sample.columns for f in expected_features) else sample.values
            probs = model.predict_proba(X)[:, 1]
            preds = (probs * 100 >= schema.get("rf_decision_threshold_pct", 70)).astype(int)

            dominant_class_rate = float(max(
                (preds == 0).mean(), (preds == 1).mean()
            ))
            result["dominant_class_rate"] = round(dominant_class_rate, 4)
            result["mean_attack_probability"] = round(float(probs.mean()), 4)
            result["std_attack_probability"]  = round(float(probs.std()),  4)

            if dominant_class_rate > 0.95:
                result["prediction_collapse_detected"] = True
                result["issues"].append({
                    "code": "G3_PREDICTION_COLLAPSE",
                    "severity": "CRITICAL",
                    "detail": f"Prediction collapse: {dominant_class_rate:.1%} "
                              f"of flows receive the same prediction"
                })
                result["score"] -= 0.40

            if probs.std() < 0.01:
                result["probability_collapse_detected"] = True
                result["issues"].append({
                    "code": "G4_PROBABILITY_COLLAPSE",
                    "severity": "CRITICAL",
                    "detail": f"Probability collapse: std={probs.std():.6f} — "
                              f"model outputs near-constant attack probability"
                })
                result["score"] -= 0.30

        except Exception as e:
            result["prediction_check_error"] = str(e)

    result["score"] = round(max(0.0, result["score"]), 4)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# SECTION H — CDIVS and Final Verdict
# ══════════════════════════════════════════════════════════════════════════════

def compute_cdivs(checks: dict, weights: dict) -> dict:
    """Compute PIPELINE_VALIDITY_SCORE and DOMAIN_SHIFT_RISK_SCORE."""
    pw = weights["pvs_weights"]
    dw = weights["dsr_weights"]

    S_schema       = checks.get("A_model_schema",   {}).get("score", 1.0)
    S_target       = checks.get("B_target_schema",  {}).get("score", 1.0)
    S_zero         = checks.get("C_zero_fill_risk", {}).get("score", 1.0)
    # Zero-fill dominates schema score: w_A=0.20, w_B=0.10, w_C=0.70
    S_schema_combined = (0.20 * float(S_schema)
                       + 0.10 * float(S_target)
                       + 0.70 * float(S_zero))

    S_order        = checks.get("E_feature_order",  {}).get("score", 1.0)
    S_preprocessing= checks.get("F_preprocessing",  {}).get("score", 1.0)
    S_quality      = checks.get("D_data_quality",   {}).get("score", 1.0)
    S_degeneracy   = checks.get("G_input_degeneracy",{}).get("score", 1.0)

    # Distribution shift is DSR only
    dsr_raw = checks.get("F_preprocessing", {}).get("dsr_distribution_shift", 0.0)
    S_distribution = 1.0 - float(dsr_raw)

    PVS = (pw["w_schema"]        * S_schema_combined
         + pw["w_order"]         * S_order
         + pw["w_preprocessing"] * S_preprocessing
         + pw["w_quality"]       * S_quality
         + pw["w_degeneracy"]    * S_degeneracy)

    DSR = float(dsr_raw)  # 0=no shift, 1=maximum shift

    pvs_thresholds = weights["pvs_thresholds"]
    if PVS >= pvs_thresholds["SAFE_FOR_INFERENCE"]:
        verdict = VERDICTS["SAFE"]
    elif PVS >= pvs_thresholds["CAUTION_REVIEW_REQUIRED"]:
        verdict = VERDICTS["CAUTION"]
    else:
        verdict = VERDICTS["UNSAFE"]

    # C5 hard override: zero-fill >30% AND high-importance feature affected → UNSAFE
    zf_info = checks.get("C_zero_fill_risk", {})
    zf_pct  = float(zf_info.get("zero_fill_pct", 0.0))
    hi_imp  = zf_info.get("high_importance_zero_filled", [])
    if zf_pct > 30.0 and len(hi_imp) > 0:
        verdict = VERDICTS["UNSAFE"]

    # Note: C4 prediction collapse is captured in S_degeneracy, not a hard override.

    dsr_thresholds = weights["dsr_thresholds"]
    if DSR <= (1 - dsr_thresholds["LOW"]):
        dsr_label = "LOW"
    elif DSR <= (1 - dsr_thresholds["MODERATE"]):
        dsr_label = "MODERATE"
    else:
        dsr_label = "HIGH"

    return {
        "S_schema":        round(S_schema_combined, 4),
        "S_order":         round(S_order, 4),
        "S_preprocessing": round(S_preprocessing, 4),
        "S_quality":       round(S_quality, 4),
        "S_degeneracy":    round(S_degeneracy, 4),
        "PIPELINE_VALIDITY_SCORE": round(PVS, 4),
        "DOMAIN_SHIFT_RISK_SCORE": round(DSR, 4),
        "DOMAIN_SHIFT_RISK_LABEL": dsr_label,
        "verdict":         verdict,
        "weights_used":    pw,
    }


def collect_reason_codes(checks: dict) -> list[str]:
    codes = []
    for check_result in checks.values():
        if isinstance(check_result, dict):
            for issue in check_result.get("issues", []):
                codes.append(issue["code"])
    return codes


def corrective_actions(reason_codes: list[str]) -> list[str]:
    actions = []
    mapping = {
        "A3_FEATURE_ORDER_HASH_MISMATCH":
            "Verify model was saved and loaded with the same scikit-learn version.",
        "B3_MISSING_REQUIRED_FEATURES":
            "Apply the column mapping manifest (cicids2017_ids2018_mapping_manifest.json) "
            "to rename target columns before inference.",
        "C1_ZERO_FILL_DETECTED":
            "Run the column mapping step. Confirm all 78 source features have "
            "a corresponding column in the target dataset.",
        "D1_HIGH_NAN_RATE":
            "Impute NaN values using source-domain training medians before inference.",
        "D2_INF_VALUES":
            "Replace Inf values with column maximum or source-domain cap before inference.",
        "D3_CONSTANT_FEATURES":
            "Check CICFlowMeter extraction parameters. Constant features may indicate "
            "capture-level issues (e.g., all flows same duration).",
        "E1_ALPHABETICAL_ORDER_DETECTED":
            "Do not sort columns. Preserve the exact feature order from the model schema manifest.",
        "E2_FEATURE_ORDER_MISMATCH":
            "Reorder columns to match the exact expected order in model_schema_manifest.json.",
        "F1_NO_SCALER_PROVIDED":
            "Provide the source-domain fitted StandardScaler for DANN/AE components. "
            "RF inference does not require scaling.",
        "G3_PREDICTION_COLLAPSE":
            "Prediction collapse indicates severe input corruption. "
            "Do not interpret results. Fix pipeline first.",
        "G4_PROBABILITY_COLLAPSE":
            "All flows receive near-identical attack probability. "
            "This indicates feature-level collapse (e.g., all-zero inputs).",
    }
    for code in reason_codes:
        if code in mapping:
            actions.append(f"[{code}] {mapping[code]}")
    if not actions:
        actions.append("No corrective actions required — pipeline appears valid.")
    return actions


# ══════════════════════════════════════════════════════════════════════════════
# REPORT GENERATION
# ══════════════════════════════════════════════════════════════════════════════

def generate_markdown_report(full_report: dict) -> str:
    cdivs   = full_report["cdivs"]
    verdict = cdivs["verdict"]
    pvs     = cdivs["PIPELINE_VALIDITY_SCORE"]
    dsr     = cdivs["DOMAIN_SHIFT_RISK_SCORE"]
    codes   = full_report["reason_codes"]
    actions = full_report["recommended_actions"]

    emoji = {"SAFE_FOR_INFERENCE": "✅",
             "CAUTION_REVIEW_REQUIRED": "⚠️",
             "UNSAFE_DO_NOT_INTERPRET_RESULTS": "🚫"}.get(verdict, "❓")

    lines = [
        "# NIDSAuditBench — Pipeline Integrity Audit Report",
        f"**Auditor version:** {full_report['auditor_version']}  ",
        f"**Timestamp:** {full_report['timestamp']}  ",
        f"**Source dataset:** {full_report['source_dataset']}  ",
        f"**Target dataset:** {full_report['target_dataset']}  ",
        f"**Runtime:** {full_report['runtime_ms']} ms  ",
        "",
        "---",
        "",
        f"## {emoji} Verdict: `{verdict}`",
        "",
        "| Score | Value |",
        "|-------|-------|",
        f"| Pipeline Validity Score (PVS) | **{pvs:.4f}** |",
        f"| Domain Shift Risk Score (DSR) | {dsr:.4f} |",
        f"| Domain Shift Risk Label | {cdivs['DOMAIN_SHIFT_RISK_LABEL']} |",
        "",
        "## CDIVS Component Scores",
        "",
        "| Component | Score | Weight |",
        "|-----------|-------|--------|",
        f"| S_schema (mapping + zero-fill) | {cdivs['S_schema']:.4f} | {cdivs['weights_used']['w_schema']} |",
        f"| S_order (feature order)        | {cdivs['S_order']:.4f} | {cdivs['weights_used']['w_order']} |",
        f"| S_preprocessing (scaler)       | {cdivs['S_preprocessing']:.4f} | {cdivs['weights_used']['w_preprocessing']} |",
        f"| S_quality (NaN/Inf/constant)   | {cdivs['S_quality']:.4f} | {cdivs['weights_used']['w_quality']} |",
        f"| S_degeneracy (collapse)        | {cdivs['S_degeneracy']:.4f} | {cdivs['weights_used']['w_degeneracy']} |",
        "",
        "## Reason Codes",
        "",
    ]
    if codes:
        for c in codes:
            lines.append(f"- `{c}`")
    else:
        lines.append("- None")

    lines += ["", "## Recommended Corrective Actions", ""]
    for a in actions:
        lines.append(f"- {a}")

    lines += ["", "---",
              "*This report was generated by the NIDSAuditBench Pipeline Integrity Auditor.*",
              "*It is a pre-inference validity assessment only.*",
              "*It does not guarantee model correctness on the target domain.*"]
    return "\n".join(lines)


def generate_csv_row(full_report: dict) -> str:
    cdivs = full_report["cdivs"]
    cols = [
        "audit_id","timestamp","source_dataset","target_dataset",
        "n_target_rows","PVS","DSR","DSR_label","verdict",
        "S_schema","S_order","S_preprocessing","S_quality","S_degeneracy",
        "n_reason_codes","runtime_ms"
    ]
    vals = [
        full_report.get("audit_id",""),
        full_report.get("timestamp",""),
        full_report.get("source_dataset",""),
        full_report.get("target_dataset",""),
        full_report.get("n_target_rows",""),
        cdivs["PIPELINE_VALIDITY_SCORE"],
        cdivs["DOMAIN_SHIFT_RISK_SCORE"],
        cdivs["DOMAIN_SHIFT_RISK_LABEL"],
        cdivs["verdict"],
        cdivs["S_schema"],
        cdivs["S_order"],
        cdivs["S_preprocessing"],
        cdivs["S_quality"],
        cdivs["S_degeneracy"],
        len(full_report.get("reason_codes",[])),
        full_report.get("runtime_ms",""),
    ]
    header = ",".join(cols)
    row    = ",".join(str(v) for v in vals)
    return f"{header}\n{row}"


# ══════════════════════════════════════════════════════════════════════════════
# MAIN AUDITOR FUNCTION
# ══════════════════════════════════════════════════════════════════════════════

def run_audit(
    model_pkl:    str | Path,
    target_csv:   str | Path,
    mapping_json: str | Path,
    schema_json:  str | Path,
    weights_json: str | Path,
    output_dir:   str | Path,
    scaler_pkl:   str | Path | None = None,
    source_stats_json: str | Path | None = None,
    source_dataset: str = "CICIDS2017",
    target_dataset: str = "CSE-CIC-IDS2018",
    max_rows: int = 50_000,
) -> dict:
    t_start = time.time()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    import uuid, datetime
    audit_id  = str(uuid.uuid4())[:8]
    timestamp = datetime.datetime.utcnow().isoformat() + "Z"

    logger.info("=== NIDSAuditBench Pipeline Auditor v%s ===", AUDITOR_VERSION)
    logger.info("Audit ID: %s", audit_id)

    # Load artifacts
    schema  = json.load(open(schema_json))
    mapping = json.load(open(mapping_json))
    weights = json.load(open(weights_json))

    if not HAS_JOBLIB:
        raise ImportError("joblib required: pip install joblib")
    model = joblib.load(model_pkl)
    logger.info("Model loaded: %s features", schema["n_features"])

    scaler = joblib.load(scaler_pkl) if scaler_pkl and Path(scaler_pkl).exists() else None
    source_stats = json.load(open(source_stats_json)) if source_stats_json and \
                   Path(source_stats_json).exists() else None

    # Load target data
    df_raw = pd.read_csv(target_csv, low_memory=False, nrows=max_rows,
                          encoding="utf-8", encoding_errors="replace")
    df_raw.columns = df_raw.columns.str.strip()
    n_rows = len(df_raw)
    logger.info("Target data: %d rows, %d columns", n_rows, len(df_raw.columns))

    # Build aligned DataFrame using mapping
    entries = {e["source_feature"]: e for e in mapping.get("mapping_entries", [])}
    rev_map = {}
    for entry in mapping.get("mapping_entries", []):
        tgt = entry.get("target_feature")
        src = entry["source_feature"]
        if tgt and tgt != src and tgt in df_raw.columns:
            rev_map[tgt] = src

    df_renamed = df_raw.rename(columns=rev_map)
    # Build aligned with all 78 features
    df_aligned = pd.DataFrame(index=df_renamed.index)
    for feat in schema["feature_names"]:
        if feat in df_renamed.columns:
            df_aligned[feat] = pd.to_numeric(df_renamed[feat], errors="coerce")
        else:
            df_aligned[feat] = 0.0  # zero-fill

    logger.info("Feature alignment complete: %d columns", len(df_aligned.columns))

    # Run checks A–G
    checks = {}
    checks["A_model_schema"]    = check_model_schema(model, schema)
    checks["B_target_schema"]   = check_target_schema(df_raw, schema, mapping)
    checks["C_zero_fill_risk"]  = check_zero_fill_risk(df_aligned, schema, mapping, model)
    checks["D_data_quality"]    = check_data_quality(df_aligned, schema)
    checks["E_feature_order"]   = check_feature_order(df_aligned, schema)
    checks["F_preprocessing"]   = check_preprocessing(df_aligned, schema, scaler, source_stats)
    checks["G_input_degeneracy"]= check_input_degeneracy(df_aligned, model, schema)

    for k, v in checks.items():
        logger.info("%s: score=%.4f issues=%d", k, v.get("score",0), len(v.get("issues",[])))

    # Compute CDIVS
    cdivs_result = compute_cdivs(checks, weights)
    reason_codes = collect_reason_codes(checks)
    actions      = corrective_actions(reason_codes)

    runtime_ms = round((time.time() - t_start) * 1000, 1)

    full_report = {
        "auditor_version":  AUDITOR_VERSION,
        "audit_id":         audit_id,
        "timestamp":        timestamp,
        "source_dataset":   source_dataset,
        "target_dataset":   target_dataset,
        "n_target_rows":    n_rows,
        "checks":           checks,
        "cdivs":            cdivs_result,
        "reason_codes":     reason_codes,
        "recommended_actions": actions,
        "runtime_ms":       runtime_ms,
    }

    # Save outputs
    (out / "audit_report.json").write_text(json.dumps(full_report, indent=2, default=str))
    (out / "audit_report.md").write_text(generate_markdown_report(full_report))
    (out / "audit_report.csv").write_text(generate_csv_row(full_report))
    logger.info("Reports saved to %s", out)
    logger.info("Verdict: %s  PVS=%.4f  DSR=%.4f  runtime=%sms",
                cdivs_result["verdict"],
                cdivs_result["PIPELINE_VALIDITY_SCORE"],
                cdivs_result["DOMAIN_SHIFT_RISK_SCORE"],
                runtime_ms)

    return full_report


# ══════════════════════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="NIDSAuditBench Pipeline Integrity Auditor"
    )
    parser.add_argument("--model-pkl",      required=True)
    parser.add_argument("--target-csv",     required=True)
    parser.add_argument("--mapping-json",   required=True)
    parser.add_argument("--schema-json",    required=True)
    parser.add_argument("--weights-json",   required=True)
    parser.add_argument("--output-dir",     required=True)
    parser.add_argument("--scaler-pkl",     default=None)
    parser.add_argument("--source-stats",   default=None)
    parser.add_argument("--source-dataset", default="CICIDS2017")
    parser.add_argument("--target-dataset", default="CSE-CIC-IDS2018")
    parser.add_argument("--max-rows",       type=int, default=50_000)
    args = parser.parse_args()

    run_audit(
        model_pkl=args.model_pkl,
        target_csv=args.target_csv,
        mapping_json=args.mapping_json,
        schema_json=args.schema_json,
        weights_json=args.weights_json,
        output_dir=args.output_dir,
        scaler_pkl=args.scaler_pkl,
        source_stats_json=args.source_stats,
        source_dataset=args.source_dataset,
        target_dataset=args.target_dataset,
        max_rows=args.max_rows,
    )
