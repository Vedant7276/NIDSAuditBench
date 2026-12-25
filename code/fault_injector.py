"""
NIDSAuditBench — Fault Injector
================================

Creates faulty target DataFrames from real IDS2018 CSV data
according to fault configuration files (F00–F20, N01–N03).

Each fault is deterministic (fixed random_seed) and reproducible.

Usage:
  python -m benchmark.fault_injector \
    --target-csv  path/to/ids2018.csv \
    --fault-config benchmark/fault_configs/development/F01_renamed_columns_no_mapping.json \
    --mapping-json artifacts/cicids2017_ids2018_mapping_manifest.json \
    --schema-json  artifacts/model_schema_manifest.json \
    --output-csv   results/development/F01_injected.csv
"""

from __future__ import annotations

import argparse
import json
import logging
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("fault_injector")

INJECTOR_VERSION = "1.0.0"


def load_ids2018(csv_path: str | Path,
                 max_rows: int = 50_000,
                 seed: int = 42,
                 stratified: bool = True) -> pd.DataFrame:
    """Seeded random (stratified) sample of the whole file; drops stray header rows."""
    df = pd.read_csv(csv_path, low_memory=False,
                     encoding="utf-8", encoding_errors="replace")
    df.columns = df.columns.str.strip()
    lc = next((c for c in df.columns if c.lower() == "label"), None)
    if lc is not None:
        df = df[df[lc].astype(str).str.strip().str.lower() != "label"]
        lab = df[lc].astype(str).str.strip().str.upper()
        if stratified:
            ben, atk = df[lab == "BENIGN"], df[lab != "BENIGN"]
            half = max_rows // 2
            nb = min(half, len(ben))
            df = pd.concat([ben.sample(n=nb, random_state=seed),
                            atk.sample(n=min(max_rows - nb, len(atk)), random_state=seed)])
            df = df.sample(frac=1.0, random_state=seed)
        elif len(df) > max_rows:
            df = df.sample(n=max_rows, random_state=seed)
    elif len(df) > max_rows:
        df = df.sample(n=max_rows, random_state=seed)
    df = df.reset_index(drop=True)
    logger.info("Loaded %d rows, %d columns from %s (seed=%d, stratified=%s)",
                len(df), len(df.columns), Path(csv_path).name, seed, stratified)
    return df


def apply_mapping(df_raw: pd.DataFrame,
                  mapping: dict,
                  schema: dict,
                  completeness_pct: float = 100.0,
                  seed: int = 42) -> pd.DataFrame:
    """
    Apply column mapping (IDS2018 names → CICIDS2017 names) and
    align to the 78-feature schema.

    completeness_pct: 0–100. <100 applies only a random subset of mappings.
    """
    entries = mapping.get("mapping_entries", [])
    feat_names = schema["feature_names"]

    # Build rename map
    rev_map = {}
    for entry in entries:
        src = entry["source_feature"]
        tgt = entry.get("target_feature")
        mtype = entry.get("mapping_type", "exact")
        if tgt and tgt != src and mtype in ("renamed", "renamed_duplicate"):
            rev_map[tgt] = src

    # Partial mapping: randomly drop some rename entries
    if completeness_pct < 100.0:
        rng = np.random.RandomState(seed)
        keys = list(rev_map.keys())
        n_keep = max(0, int(len(keys) * completeness_pct / 100.0))
        keep = set(rng.choice(keys, n_keep, replace=False))
        rev_map = {k: v for k, v in rev_map.items() if k in keep}
        logger.info("Partial mapping: keeping %d/%d rename entries", n_keep, len(keys))

    df_renamed = df_raw.rename(columns=rev_map)

    # Build aligned DataFrame
    df_aligned = pd.DataFrame(index=range(len(df_renamed)))
    for feat in feat_names:
        if feat in df_renamed.columns:
            df_aligned[feat] = pd.to_numeric(
                df_renamed[feat], errors="coerce"
            )
        else:
            df_aligned[feat] = 0.0

    # Handle Fwd Header Length.1 duplicate
    if ("Fwd Header Length.1" in df_aligned.columns and
            "Fwd Header Length" in df_aligned.columns):
        mask = df_aligned["Fwd Header Length.1"].fillna(0).eq(0)
        df_aligned.loc[mask, "Fwd Header Length.1"] = \
            df_aligned.loc[mask, "Fwd Header Length"]

    return df_aligned


def inject_fault(df_raw: pd.DataFrame,
                 fault_config: dict,
                 mapping: dict,
                 schema: dict) -> pd.DataFrame:
    """
    Apply the fault described in fault_config to df_raw and return
    the faulty aligned DataFrame.

    All injections are deterministic via fault_config["random_seed"].
    """
    params = fault_config.get("injector_params", {})
    seed   = fault_config.get("random_seed", 42)
    rng    = np.random.RandomState(seed)
    feat_names = schema["feature_names"]
    fid    = fault_config["fault_id"]
    logger.info("Injecting fault %s: %s", fid, fault_config["fault_name"])

    # ── Step 1: Column mapping ────────────────────────────────────────────────
    apply_map = params.get("apply_mapping", True)
    if apply_map is False:
        # No mapping: align directly with zero-fill for renamed features
        df_aligned = pd.DataFrame(index=range(len(df_raw)))
        for feat in feat_names:
            if feat in df_raw.columns:
                df_aligned[feat] = pd.to_numeric(
                    df_raw[feat], errors="coerce").fillna(0)
            else:
                df_aligned[feat] = 0.0
    elif apply_map == "partial":
        pct = float(params.get("mapping_completeness_pct", 50.0))
        df_aligned = apply_mapping(df_raw, mapping, schema, pct, seed)
    else:
        df_aligned = apply_mapping(df_raw, mapping, schema, 100.0, seed)

    # ── Step 2: Column name corruption ───────────────────────────────────────
    if params.get("corrupt_column_names", False):
        corruption = params.get("corruption_type", "lowercase_and_whitespace")
        if corruption == "lowercase_and_whitespace":
            df_aligned.columns = [f"  {c.lower()}  " for c in df_aligned.columns]
            logger.info("Applied column name corruption: lowercase + whitespace")

    # ── Step 3: Column permutation ───────────────────────────────────────────
    if params.get("permute_columns", False):
        cols = list(df_aligned.columns)
        perm_seed = params.get("permute_seed", seed)
        rng_p = np.random.RandomState(perm_seed)
        perm  = rng_p.permutation(len(cols))
        df_aligned = df_aligned.iloc[:, perm]
        df_aligned.columns = [cols[i] for i in perm]
        logger.info("Applied column permutation (seed=%d)", perm_seed)

    # ── Step 4: Drop features ─────────────────────────────────────────────────
    if params.get("keep_features_n", 0) > 0:
        n_keep = int(params["keep_features_n"])
        all_feats = [f for f in feat_names if f in df_aligned.columns]
        keep_cols = set(all_feats[:n_keep])
        for col in all_feats:
            if col not in keep_cols:
                df_aligned[col] = 0.0
        logger.info("Truncated to %d features: zeroed %d", n_keep, len(all_feats)-n_keep)
    if params.get("drop_features_n", 0) > 0:
        n_drop = params["drop_features_n"]
        strategy = params.get("drop_strategy", "highest_importance")
        if strategy == "highest_importance":
            # Would need RF importances — use first N for simplicity in injector
            # Actual importance-based drop handled in run_benchmark.py
            drop_cols = [f for f in feat_names if f in df_aligned.columns][:n_drop]
        else:
            drop_cols = rng.choice(
                [f for f in feat_names if f in df_aligned.columns],
                n_drop, replace=False
            ).tolist()
        for col in drop_cols:
            if col in df_aligned.columns:
                df_aligned[col] = 0.0
        logger.info("Dropped (zeroed) %d features: %s...", len(drop_cols), drop_cols[:3])

    # -- Step 4b: held-out v1 faults (H02 sign errors, H03 all-NaN columns) --
    _sn = int(params.get("sign_error_features_n", 0))
    if _sn > 0:
        _rs = np.random.RandomState(int(params.get("sign_error_seed", 13)))
        _nonneg = []
        for _f in feat_names:
            if _f in df_aligned.columns:
                _v = pd.to_numeric(df_aligned[_f], errors="coerce").dropna()
                if len(_v) > 0 and _v.ge(0).all() and _v.gt(0).any():
                    _nonneg.append(_f)
        _pick = _rs.choice(_nonneg, min(_sn, len(_nonneg)), replace=False).tolist()
        _rate = float(params.get("sign_error_rate", 0.05))
        for _c in _pick:
            _m = _rs.rand(len(df_aligned)) < _rate
            df_aligned.loc[_m, _c] = -pd.to_numeric(df_aligned.loc[_m, _c], errors="coerce")
        logger.info("Sign errors in %d features", len(_pick))
    _an = int(params.get("all_nan_features_n", 0))
    if _an > 0:
        _ra = np.random.RandomState(int(params.get("all_nan_seed", 11)))
        _cand = [_f for _f in feat_names if _f in df_aligned.columns]
        for _c in _ra.choice(_cand, _an, replace=False).tolist():
            df_aligned[_c] = np.nan
        logger.info("Set %d features to all-NaN", _an)

    # Harness ground truth: model features that are all-zero right after mapping/dropping,
    # i.e. before any NaN/Inf/shift/corruption is applied.
    harness_zero_cols = [f for f in feat_names if f in df_aligned.columns
                         and pd.to_numeric(df_aligned[f], errors="coerce").fillna(0).eq(0).all()]

    # ── Step 5: NaN injection ────────────────────────────────────────────────
    nan_rate = float(params.get("nan_injection_rate", 0.0))
    if nan_rate > 0:
        numeric_cols = [c for c in df_aligned.columns
                        if pd.api.types.is_numeric_dtype(df_aligned[c])]
        for col in numeric_cols:
            mask = rng.rand(len(df_aligned)) < nan_rate
            df_aligned.loc[mask, col] = np.nan
        n_nan = int(df_aligned.isna().sum().sum())
        logger.info("Injected NaN: rate=%.2f → %d values", nan_rate, n_nan)

    # ── Step 6: Inf injection ────────────────────────────────────────────────
    inf_rate = float(params.get("inf_injection_rate", 0.0))
    if inf_rate > 0:
        numeric_cols = [c for c in df_aligned.columns
                        if pd.api.types.is_numeric_dtype(df_aligned[c])]
        for col in numeric_cols:
            mask = rng.rand(len(df_aligned)) < inf_rate
            df_aligned[col] = df_aligned[col].astype(float)
            df_aligned.loc[mask, col] = np.inf
        logger.info("Injected Inf: rate=%.2f", inf_rate)

    # ── Step 7: Magnitude shift ───────────────────────────────────────────────
    shift_map = params.get("magnitude_shift_features", {})
    if shift_map:
        for feat, factor in shift_map.items():
            if feat in df_aligned.columns:
                df_aligned[feat] = df_aligned[feat] * float(factor)
        logger.info("Applied magnitude shift to %d features", len(shift_map))

    # ── Step 8: Constant feature collapse ────────────────────────────────────
    const_strategy = params.get("constant_features_strategy", None)
    if const_strategy:
        n_const = int(params.get("constant_features_n", 5))
        if const_strategy == "top_n_importance":
            # Use fixed known high-importance features for determinism
            HIGH_IMP = [
                "Total Length of Bwd Packets", "Bwd Packet Length Max",
                "Bwd Packet Length Mean", "Destination Port", "Flow Bytes/s",
                "Total Length of Fwd Packets", "Bwd Packet Length Std",
                "Fwd Packet Length Max",
            ]
            const_cols = [f for f in HIGH_IMP if f in df_aligned.columns][:n_const]
        else:
            const_cols = rng.choice(
                [f for f in feat_names if f in df_aligned.columns],
                n_const, replace=False
            ).tolist()
        for col in const_cols:
            if col in df_aligned.columns:
                mean_val = float(df_aligned[col].mean())
                df_aligned[col] = mean_val if not np.isnan(mean_val) else 0.0
        logger.info("Set %d features to constant value: %s...",
                    len(const_cols), const_cols[:3])

    # ── Step 9: Set all to mean (F17 — catastrophic collapse) ────────────────
    if params.get("set_all_to_mean", False):
        for col in df_aligned.columns:
            if pd.api.types.is_numeric_dtype(df_aligned[col]):
                mean_val = float(df_aligned[col].mean())
                df_aligned[col] = mean_val if not np.isnan(mean_val) else 0.0
        logger.info("Set ALL features to their column means")

    # ── Step 10: Fwd/Bwd swap (F16, N03) ─────────────────────────────────────
    if params.get("swap_fwd_bwd", False):
        fwd_cols = [c for c in df_aligned.columns if c.startswith("Fwd ")]
        bwd_cols = [c for c in df_aligned.columns if c.startswith("Bwd ")]
        # Build swap pairs by replacing prefix
        swap_pairs = []
        for fc in fwd_cols:
            bc = "Bwd " + fc[4:]
            if bc in df_aligned.columns:
                swap_pairs.append((fc, bc))
        for fc, bc in swap_pairs:
            df_aligned[fc], df_aligned[bc] = (
                df_aligned[bc].copy(), df_aligned[fc].copy()
            )
        logger.info("Swapped %d Fwd↔Bwd feature pairs", len(swap_pairs))

    # ── Step 11: String dtype injection (F13) ────────────────────────────────
    if params.get("corruption_type") == "string_injection":
        n_feat = int(params.get("corrupt_dtype_features_n", 15))
        rate   = float(params.get("corruption_rate", 0.10))
        cols   = [f for f in feat_names if f in df_aligned.columns][:n_feat]
        for col in cols:
            mask = rng.rand(len(df_aligned)) < rate
            df_aligned[col] = df_aligned[col].astype(object)
            df_aligned.loc[mask, col] = "CORRUPTED"
        # Re-apply to_numeric — corrupted string values → NaN
        for col in cols:
            df_aligned[col] = pd.to_numeric(df_aligned[col], errors="coerce")
        logger.info("Injected string corruption into %d features (rate=%.2f)",
                    n_feat, rate)

    # ── Step 12: Feature leakage — inject extra feature at position 0 (F14) ──
    if params.get("inject_extra_feature"):
        extra_feat = params["inject_extra_feature"]
        pos        = int(params.get("inject_position", 0))
        if extra_feat in df_raw.columns:
            extra_vals = pd.to_numeric(df_raw[extra_feat], errors="coerce").fillna(0)
        else:
            extra_vals = pd.Series(np.zeros(len(df_aligned)), name=extra_feat)
        cols = list(df_aligned.columns)
        cols.insert(pos, extra_feat)
        df_aligned.insert(pos, extra_feat, extra_vals.values)
        # Trim to 78 features (drop last)
        df_aligned = df_aligned.iloc[:, :len(feat_names)]
        df_aligned.columns = feat_names
        logger.info("Injected extra feature '%s' at position %d, trimmed to 78",
                    extra_feat, pos)

    _extra = params.get("inject_extra_features")
    if _extra:
        _pos = int(params.get("inject_position", 0))
        _new = df_aligned.copy()
        for _i, _name in enumerate(_extra):
            if _name in df_raw.columns:
                _arr = pd.to_numeric(df_raw[_name], errors="coerce").fillna(0).values
            else:
                _arr = np.zeros(len(_new))
            _new.insert(_pos + _i, "__extra_%d" % _i, _arr)
        _new = _new.iloc[:, :len(feat_names)]
        _new.columns = feat_names
        df_aligned = _new
        logger.info("Inserted %d extra leading columns, trimmed to %d", len(_extra), len(feat_names))

    n_zero = sum(1 for f in feat_names
                 if f in df_aligned.columns
                 and df_aligned[f].fillna(0).eq(0).all())
    logger.info("Fault %s injected: %d rows, %d zero-filled features",
                fid, len(df_aligned), n_zero)
    df_aligned.attrs["harness_zero_cols"] = harness_zero_cols
    return df_aligned


def run_injection(
    target_csv:   str | Path,
    fault_config: str | Path,
    mapping_json: str | Path,
    schema_json:  str | Path,
    output_csv:   str | Path,
    max_rows:     int = 50_000,
) -> dict:
    """Inject one fault and save the result CSV."""
    fault  = json.load(open(fault_config))
    mapping= json.load(open(mapping_json))
    schema = json.load(open(schema_json))
    df_raw = load_ids2018(target_csv, max_rows)

    df_faulty = inject_fault(df_raw, fault, mapping, schema)

    Path(output_csv).parent.mkdir(parents=True, exist_ok=True)
    df_faulty.to_csv(output_csv, index=False)
    logger.info("Saved faulty CSV: %s (%d rows, %d cols)",
                output_csv, len(df_faulty), len(df_faulty.columns))

    n_zero = sum(1 for f in schema["feature_names"]
                 if f in df_faulty.columns
                 and df_faulty[f].fillna(0).eq(0).all())
    return {
        "fault_id":    fault["fault_id"],
        "fault_name":  fault["fault_name"],
        "n_rows":      len(df_faulty),
        "n_zero_filled": n_zero,
        "output_csv":  str(output_csv),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="NIDSAuditBench Fault Injector"
    )
    parser.add_argument("--target-csv",   required=True)
    parser.add_argument("--fault-config", required=True)
    parser.add_argument("--mapping-json", required=True)
    parser.add_argument("--schema-json",  required=True)
    parser.add_argument("--output-csv",   required=True)
    parser.add_argument("--max-rows",     type=int, default=50_000)
    args = parser.parse_args()

    result = run_injection(
        args.target_csv, args.fault_config, args.mapping_json,
        args.schema_json, args.output_csv, args.max_rows,
    )
    print(json.dumps(result, indent=2))
