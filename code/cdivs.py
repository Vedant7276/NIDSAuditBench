"""
NIDSAuditBench — CDIVS Score Module
=====================================

Computes:
  - PIPELINE_VALIDITY_SCORE (PVS): predicts whether pipeline is safe for inference
  - DOMAIN_SHIFT_RISK_SCORE (DSR): quantifies valid domain shift (not a fault)

Two weight strategies:
  1. Expert-defined (cdivs_expert_weights.json) — used for held-out evaluation
  2. Data-driven (fitted on validation faults F09-F13) — reported alongside

Usage (standalone):
  python -m auditor.cdivs \
    --audit-json results/audit_run_001/audit_report.json \
    --weights-json artifacts/cdivs_expert_weights.json \
    --output-json results/audit_run_001/cdivs_report.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


CDIVS_VERSION = "1.0.0"


def compute_pvs(
    S_schema:        float,
    S_order:         float,
    S_preprocessing: float,
    S_quality:       float,
    S_degeneracy:    float,
    weights:         dict,
) -> float:
    """Compute Pipeline Validity Score from sub-scores and weights."""
    pw = weights["pvs_weights"]
    pvs = (
        pw["w_schema"]        * float(S_schema)
      + pw["w_order"]         * float(S_order)
      + pw["w_preprocessing"] * float(S_preprocessing)
      + pw["w_quality"]       * float(S_quality)
      + pw["w_degeneracy"]    * float(S_degeneracy)
    )
    return round(min(1.0, max(0.0, pvs)), 4)


def pvs_verdict(pvs: float, thresholds: dict) -> str:
    """Convert PVS to verdict string."""
    if pvs >= thresholds["SAFE_FOR_INFERENCE"]:
        return "SAFE_FOR_INFERENCE"
    elif pvs >= thresholds["CAUTION_REVIEW_REQUIRED"]:
        return "CAUTION_REVIEW_REQUIRED"
    return "UNSAFE_DO_NOT_INTERPRET_RESULTS"


def dsr_label(dsr: float, thresholds: dict) -> str:
    """Convert DSR to risk label."""
    if dsr <= (1.0 - thresholds["LOW"]):
        return "LOW"
    elif dsr <= (1.0 - thresholds["MODERATE"]):
        return "MODERATE"
    return "HIGH"


def compute_cdivs_from_audit(audit: dict, weights: dict) -> dict:
    """
    Compute CDIVS from a full audit report dict.
    Returns the CDIVS report dict.
    """
    checks = audit.get("checks", {})

    # Extract sub-scores from audit checks
    S_schema_a  = checks.get("A_model_schema",   {}).get("score", 1.0)
    S_schema_b  = checks.get("B_target_schema",  {}).get("score", 1.0)
    S_schema_c  = checks.get("C_zero_fill_risk", {}).get("score", 1.0)
    S_schema    = round((float(S_schema_a) + float(S_schema_b) + float(S_schema_c)) / 3.0, 4)

    S_order         = round(float(checks.get("E_feature_order",   {}).get("score", 1.0)), 4)
    S_preprocessing = round(float(checks.get("F_preprocessing",   {}).get("score", 1.0)), 4)
    S_quality       = round(float(checks.get("D_data_quality",    {}).get("score", 1.0)), 4)
    S_degeneracy    = round(float(checks.get("G_input_degeneracy",{}).get("score", 1.0)), 4)

    # DSR from distribution shift (reported separately, NOT in PVS)
    dsr_raw = float(checks.get("F_preprocessing", {}).get("dsr_distribution_shift", 0.0))
    DSR     = round(min(1.0, max(0.0, dsr_raw)), 4)

    pvs = compute_pvs(S_schema, S_order, S_preprocessing, S_quality, S_degeneracy, weights)
    verdict  = pvs_verdict(pvs, weights["pvs_thresholds"])
    dsr_lbl  = dsr_label(DSR, weights["dsr_thresholds"])

    # Collect all reason codes from checks
    reason_codes = []
    for check_result in checks.values():
        if isinstance(check_result, dict):
            for issue in check_result.get("issues", []):
                reason_codes.append(issue.get("code", "UNKNOWN"))

    # Zero-fill specifics for unsafe inference condition C5
    zf_info = checks.get("C_zero_fill_risk", {})
    zf_pct  = float(zf_info.get("zero_fill_pct", 0.0))
    hi_imp  = zf_info.get("high_importance_zero_filled", [])
    c5_triggered = (zf_pct > 30.0 and len(hi_imp) > 0)

    # Unsafe inference pre-registered condition check
    unsafe_conditions_triggered = []
    if pvs < weights["pvs_thresholds"]["CAUTION_REVIEW_REQUIRED"]:
        unsafe_conditions_triggered.append("PVS_BELOW_CAUTION")
    if checks.get("G_input_degeneracy", {}).get("prediction_collapse_detected", False):
        unsafe_conditions_triggered.append("C4_PREDICTION_COLLAPSE")
    if c5_triggered:
        unsafe_conditions_triggered.append("C5_ZERO_FILL_HIGH_IMPORTANCE")

    report = {
        "cdivs_version":  CDIVS_VERSION,
        "audit_id":       audit.get("audit_id", ""),
        "timestamp":      audit.get("timestamp", ""),
        "sub_scores": {
            "S_schema":        S_schema,
            "S_schema_detail": {
                "A_model_schema":  round(float(S_schema_a), 4),
                "B_target_schema": round(float(S_schema_b), 4),
                "C_zero_fill":     round(float(S_schema_c), 4),
            },
            "S_order":         S_order,
            "S_preprocessing": S_preprocessing,
            "S_quality":       S_quality,
            "S_degeneracy":    S_degeneracy,
        },
        "weights_used":               weights["pvs_weights"],
        "PIPELINE_VALIDITY_SCORE":    pvs,
        "DOMAIN_SHIFT_RISK_SCORE":    DSR,
        "DOMAIN_SHIFT_RISK_LABEL":    dsr_lbl,
        "verdict":                    verdict,
        "reason_codes":               reason_codes,
        "unsafe_conditions_triggered":unsafe_conditions_triggered,
        "zero_fill_pct":              round(zf_pct, 2),
        "high_importance_zero_filled":hi_imp,
        "c5_triggered":               c5_triggered,
        "note": (
            "PIPELINE_VALIDITY_SCORE (PVS) assesses whether the pipeline "
            "is structurally valid for inference. "
            "DOMAIN_SHIFT_RISK_SCORE (DSR) quantifies legitimate domain shift — "
            "a high DSR is not a pipeline fault."
        ),
    }
    return report


def fit_datadriven_weights(
    fault_results: list[dict],
    target_metric: str = "delta_attack_recall",
) -> dict:
    """
    Fit data-driven CDIVS weights on validation fault results (F09-F13).

    fault_results: list of dicts, each containing:
      - sub_scores: {S_schema, S_order, S_preprocessing, S_quality, S_degeneracy}
      - delta_attack_recall: float (degradation vs F00 baseline)
      - delta_macro_f1: float

    Returns weight dict in same format as expert weights.
    """
    try:
        import numpy as np
        from sklearn.linear_model import Ridge
    except ImportError:
        raise ImportError("numpy and scikit-learn required for data-driven weights")

    if len(fault_results) < 3:
        raise ValueError(
            f"Need at least 3 fault results to fit data-driven weights, "
            f"got {len(fault_results)}. Use validation faults F09-F13."
        )

    X_rows, y_rows = [], []
    for r in fault_results:
        ss = r.get("sub_scores", {})
        X_rows.append([
            ss.get("S_schema",        1.0),
            ss.get("S_order",         1.0),
            ss.get("S_preprocessing", 1.0),
            ss.get("S_quality",       1.0),
            ss.get("S_degeneracy",    1.0),
        ])
        y_rows.append(float(r.get(target_metric, 0.0)))

    X = np.array(X_rows)
    y = np.array(y_rows)

    # Ridge regression — coefficients become weights
    reg = Ridge(alpha=1.0, fit_intercept=False, positive=True)
    reg.fit(X, y)
    coefs = reg.coef_
    total = coefs.sum()
    if total <= 0:
        # Fall back to equal weights
        coefs = np.ones(5) / 5.0
        total = 1.0

    normalised = coefs / total
    keys = ["w_schema","w_order","w_preprocessing","w_quality","w_degeneracy"]
    fitted_weights = {k: round(float(v), 4) for k, v in zip(keys, normalised)}
    fitted_weights["fitted_on"] = target_metric
    fitted_weights["n_samples"] = len(fault_results)
    fitted_weights["ridge_alpha"] = 1.0

    return {
        "weight_set_id":    "datadriven_v1",
        "pvs_weights":      fitted_weights,
        "dsr_weights":      {"w_distribution": 1.00},
        "pvs_thresholds":   {"SAFE_FOR_INFERENCE": 0.80,
                             "CAUTION_REVIEW_REQUIRED": 0.50,
                             "UNSAFE_DO_NOT_INTERPRET_RESULTS": 0.00},
        "dsr_thresholds":   {"LOW": 0.70, "MODERATE": 0.40, "HIGH": 0.00},
        "frozen_for_held_out_eval": False,
        "description": (
            f"Data-driven weights fitted on validation faults F09-F13 "
            f"using Ridge regression predicting {target_metric}."
        ),
    }


def ablation_study(
    fault_results: list[dict],
    expert_weights: dict,
    target_metric:  str = "delta_attack_recall",
) -> list[dict]:
    """
    Leave-one-out CDIVS ablation.
    For each sub-score, set its weight to 0 and redistribute to remaining.
    Measures AUROC for predicting INVALID_PIPELINE label.
    """
    try:
        import numpy as np
        from sklearn.metrics import roc_auc_score
    except ImportError:
        raise ImportError("numpy and scikit-learn required for ablation study")

    component_keys = ["w_schema","w_order","w_preprocessing","w_quality","w_degeneracy"]
    score_keys     = ["S_schema","S_order","S_preprocessing","S_quality","S_degeneracy"]

    # Compute PVS and binary label for each fault
    pvs_list, labels = [], []
    for r in fault_results:
        pvs = compute_pvs(
            r["sub_scores"]["S_schema"],
            r["sub_scores"]["S_order"],
            r["sub_scores"]["S_preprocessing"],
            r["sub_scores"]["S_quality"],
            r["sub_scores"]["S_degeneracy"],
            expert_weights,
        )
        pvs_list.append(pvs)
        labels.append(int(r.get("is_invalid_pipeline", 0)))

    results = []
    # Full model
    try:
        auroc_full = round(float(roc_auc_score(labels, [-p for p in pvs_list])), 4)
    except Exception:
        auroc_full = None
    results.append({"ablation": "full_model", "removed": None, "auroc": auroc_full})

    # Leave-one-out
    for i, (wk, sk) in enumerate(zip(component_keys, score_keys)):
        # Set weight to 0, redistribute equally to others
        loo_weights = dict(expert_weights["pvs_weights"])
        removed_w = loo_weights[wk]
        loo_weights[wk] = 0.0
        remaining = [k for k in component_keys if k != wk]
        add_each  = removed_w / max(len(remaining), 1)
        for rk in remaining:
            loo_weights[rk] = round(loo_weights[rk] + add_each, 4)

        loo_weight_dict = dict(expert_weights)
        loo_weight_dict["pvs_weights"] = loo_weights

        pvs_loo = [
            compute_pvs(
                r["sub_scores"]["S_schema"],
                r["sub_scores"]["S_order"],
                r["sub_scores"]["S_preprocessing"],
                r["sub_scores"]["S_quality"],
                r["sub_scores"]["S_degeneracy"],
                loo_weight_dict,
            )
            for r in fault_results
        ]
        try:
            auroc_loo = round(float(roc_auc_score(labels, [-p for p in pvs_loo])), 4)
        except Exception:
            auroc_loo = None
        results.append({
            "ablation": f"remove_{sk}",
            "removed":  sk,
            "auroc":    auroc_loo,
            "auroc_drop": round((auroc_full or 0) - (auroc_loo or 0), 4) if auroc_full else None,
        })

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NIDSAuditBench CDIVS Score Module")
    parser.add_argument("--audit-json",   required=True)
    parser.add_argument("--weights-json", required=True)
    parser.add_argument("--output-json",  required=True)
    args = parser.parse_args()

    audit   = json.load(open(args.audit_json))
    weights = json.load(open(args.weights_json))
    report  = compute_cdivs_from_audit(audit, weights)

    Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output_json, "w") as f:
        json.dump(report, f, indent=2)

    print(f"PVS={report['PIPELINE_VALIDITY_SCORE']}  "
          f"DSR={report['DOMAIN_SHIFT_RISK_SCORE']}  "
          f"Verdict={report['verdict']}")
