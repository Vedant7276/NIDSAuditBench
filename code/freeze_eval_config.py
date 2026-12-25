"""
NIDSAuditBench — Freeze Evaluation Configuration
==================================================

Writes frozen_eval_config.json before held-out evaluation.
This file must be written and hashed BEFORE any held-out
test data is read.

After freezing: held-out evaluation may proceed exactly once.

Usage:
  python3 experiments/freeze_eval_config.py \
    --weights-json artifacts/cdivs_expert_weights.json \
    --output-dir   artifacts
"""

from __future__ import annotations
import argparse, json, hashlib
from pathlib import Path
import datetime


def freeze_eval_config(
    weights_json: str | Path,
    output_dir:   str | Path,
) -> dict:
    weights = json.load(open(weights_json))
    out     = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    config = {
        "frozen_at":        datetime.datetime.utcnow().isoformat() + "Z",
        "version":          "1.0.0",
        "description": (
            "Frozen evaluation configuration for NIDSAuditBench. "
            "Written before held-out evaluation. "
            "Must not be modified after creation."
        ),

        # CDIVS weights (expert-defined, frozen)
        "pvs_weights": weights["pvs_weights"],
        "dsr_weights": weights["dsr_weights"],

        # PVS verdict thresholds
        "pvs_thresholds":  weights["pvs_thresholds"],
        "dsr_thresholds":  weights["dsr_thresholds"],

        # Conformal prediction
        "conformal_alpha":     0.10,
        "conformal_protocol":  "CP-A",  # source-only for final evaluation

        # Selective automation (B7)
        "b7_conf_threshold":      0.60,
        "b7_entropy_threshold":   0.80,
        "b7_pvs_threshold":       0.80,

        # RF threshold (cross-domain)
        "rf_threshold_pct":       10,

        # Pre-registered unsafe inference definition
        "unsafe_conditions": {
            "C1_delta_macro_f1_gt":      0.15,
            "C2_delta_attack_recall_gt": 0.20,
            "C3_delta_fnr_gt":           0.20,
            "C4_dominant_class_rate_gt": 0.95,
            "C5_zero_fill_pct_gt":       0.30,
        },

        # Evaluation data
        "target_file":       "Thursday-15-02-2018_TrafficForML_CICFlowMeter.csv",
        "max_rows":          20000,
        "random_seed":       42,

        # Partition protocol
        "development_faults":  ["F00","F01","F02","F03","F04","F05","F06","F07","F08"],
        "validation_faults":   ["F09","F10","F11","F12","F13"],
        "held_out_faults":     ["F14","F15","F16","F17","F18","F19","F20"],
        "natural_faults":      ["N01","N02","N03"],

        # Leakage prevention
        "held_out_evaluation_allowed":  True,
        "held_out_evaluation_run_once": False,
        "note": (
            "Set held_out_evaluation_run_once=True after running held-out evaluation. "
            "Do not modify any other field after creation."
        ),
    }

    # Hash the config
    config_hash = hashlib.sha256(
        json.dumps(config, sort_keys=True).encode()
    ).hexdigest()
    config["config_sha256"] = config_hash

    config_path = out / "frozen_eval_config.json"
    config_path.write_text(json.dumps(config, indent=2))

    print(f"Frozen eval config written: {config_path}")
    print(f"SHA256: {config_hash}")
    print(f"Frozen at: {config['frozen_at']}")
    print()
    print("Key frozen parameters:")
    print(f"  PVS weights:         {config['pvs_weights']}")
    print(f"  PVS thresholds:      {config['pvs_thresholds']}")
    print(f"  Conformal alpha:     {config['conformal_alpha']}")
    print(f"  RF threshold:        {config['rf_threshold_pct']}%")
    print(f"  B7 PVS threshold:    {config['b7_pvs_threshold']}")
    print()
    print("Held-out faults: F14-F20 + N01-N03")
    print("These have NEVER been seen during auditor design or CDIVS tuning.")

    # Update reproducibility metadata
    repro_path = out / "reproducibility_metadata.json"
    if repro_path.exists():
        repro = json.load(open(repro_path))
        repro["frozen_eval_config_written"] = True
        repro["frozen_eval_config_sha256"]  = config_hash
        repro["frozen_eval_config_timestamp"] = config["frozen_at"]
        repro["artifacts"]["frozen_eval_config.json"] = config_hash
        repro_path.write_text(json.dumps(repro, indent=2))
        print(f"Reproducibility metadata updated.")

    return config


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Freeze evaluation configuration")
    parser.add_argument("--weights-json", required=True)
    parser.add_argument("--output-dir",   required=True)
    args = parser.parse_args()
    freeze_eval_config(args.weights_json, args.output_dir)
