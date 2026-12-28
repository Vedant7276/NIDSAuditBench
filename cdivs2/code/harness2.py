"""CDIVS 2.0 positional harness (protocol v1.5, Sections 2, 3, 8).
Differences from the first benchmark's run_one_fault, and nothing else:
  * model input = faulty aligned frame passed POSITIONALLY (names ignored);
  * one decision threshold per model (passed in, not read from the harness constant);
  * M2 has a scaler stage (K14: no scaler, K15: scaler refit on the evaluated frame);
  * extra validator inputs are stored in each result.
Auditor code is imported unchanged from --auditor-dir (a run directory)."""
import argparse, json, os, sys, time, warnings
import numpy as np, pandas as pd, joblib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import faults2, loader2
from models2 import M2Deployed, M3Deployed

DEV_FILE_PREFIXES = ("Wednesday-14-02-2018", "Thursday-15-02-2018", "Friday-16-02-2018")
FREEZE_FILE = os.path.join(HERE, "..", "FREEZE_HASHES_V2.txt")
ROOT = os.path.expanduser("~/Desktop/Desktop/ICTDS 2")
P2 = ROOT + "/research_archive/NIDSAuditBench-Phase2-20261002"
DEFAULTS = dict(
    rf_pkl=ROOT + "/Code/network_v2/network_rf_model.pkl",
    mapping=P2 + "/cicids2017_ids2018_mapping_manifest.json",
    schema=P2 + "/model_schema_manifest.json",
    weights=P2 + "/cdivs_expert_weights.json",
    reference=os.path.expanduser("~/nids_audit_bundle_v2/manifests/reference_stats_cicids2017_train.npz"),
    m2_dir=os.path.expanduser("~/nids_audit_bundle_v2/cdivs2/artifacts"),
    m3_dir=os.path.expanduser("~/nids_audit_bundle_v2/cdivs2/artifacts"),
    auditor_dir=os.path.expanduser("~/nids_run_v2"),
)

def load_auditor(auditor_dir):
    sys.path.insert(0, auditor_dir)
    import auditor.pipeline_auditor as pa
    from benchmark.fault_injector import load_ids2018, apply_mapping
    from auditor.run_benchmark import get_label
    return pa, load_ids2018, apply_mapping, get_label

def guard_file(csv):
    base = os.path.basename(csv)
    if base.startswith(DEV_FILE_PREFIXES): return
    if not os.path.exists(FREEZE_FILE):
        raise SystemExit("REFUSED: %s is not a development file and %s does not exist "
                         "(no fresh-file run before the binding freeze)." % (base, FREEZE_FILE))

def post_mapping_header(df_raw, mapping):
    """Header after whitespace stripping (load_ids2018) and the renaming of apply_mapping;
    returned as a sorted list (multiset). Same rename rule as apply_mapping."""
    rev = {}
    for e in mapping.get("mapping_entries", []):
        src, tgt = e["source_feature"], e.get("target_feature")
        if tgt and tgt != src and e.get("mapping_type", "exact") in ("renamed", "renamed_duplicate"):
            rev[tgt] = src
    return sorted(df_raw.rename(columns=rev).columns)

class Deployed:
    """M2 as deployed: the auditor's predict_proba(X) goes through a fixed scaler mode."""
    def __init__(self, base, scaler="manifest"):
        self.base, self.scaler = base, scaler
        for a in ("feature_names_in_", "n_features_in_", "feature_importances_", "classes_"):
            setattr(self, a, getattr(base, a))
    def predict_proba(self, X): return self.base.predict_proba(X, scaler=self.scaler)

class Setup:
    def __init__(self, a, auditor=None):
        self.pa, self.load_ids2018, self.apply_mapping, self.get_label = auditor or load_auditor(a.auditor_dir)
        self.mapping = json.load(open(a.mapping)); self.schema = json.load(open(a.schema))
        self.weights = json.load(open(a.weights))
        self.names = list(self.schema["feature_names"])
        self.rf = joblib.load(a.rf_pkl)
        self.m2 = M2Deployed(a.m2_dir + "/m2_model.joblib", a.m2_dir + "/m2_scaler.joblib",
                             a.m2_dir + "/m2_schema_manifest.json")
        self.m3 = M3Deployed(a.m3_dir + "/m3_model.joblib", a.m3_dir + "/m3_schema_manifest.json")
        self.thr = {"M1": float(a.m1_threshold_pct), "M2": float(self.m2.manifest["decision_threshold_pct"]),
                    "M3": float(self.m3.manifest["decision_threshold_pct"])}
        self.ctx = faults2.make_ctx(a.reference, self.names,
                                    [np.asarray(self.rf.feature_importances_)[:len(self.names)],
                                     self.m2.feature_importances_, self.m3.feature_importances_])
        self.align = lambda r: self.apply_mapping(r, self.mapping, self.schema, 100.0, 42)
    def schema_for(self, mk):
        s = dict(self.schema); s["rf_decision_threshold_pct"] = self.thr[mk]
        if mk == "M2":
            s["model_id"] = self.m2.manifest["model_id"]; s["model_type"] = "MLPClassifier+StandardScaler"
        if mk == "M3":
            s["model_id"] = self.m3.manifest["model_id"]; s["model_type"] = "HistGradientBoostingClassifier"
        return s
    def deployed(self, mk, kid, df_faulty):
        if mk == "M1": return self.rf
        if mk == "M3": return self.m3
        if kid == "K14": return Deployed(self.m2, scaler=None)
        if kid == "K15":
            from sklearn.preprocessing import StandardScaler
            return Deployed(self.m2, scaler=StandardScaler().fit(M2Deployed.clean(numeric(df_faulty))))
        return Deployed(self.m2, scaler="manifest")

def numeric(df):
    return df.apply(pd.to_numeric, errors="coerce").to_numpy(dtype=np.float64)

def model_input(df_faulty):
    """Positional model input: column order of the frame, names ignored, NaN/Inf -> 0."""
    return M2Deployed.clean(numeric(df_faulty))

def evaluate(model, mk, X, y, thr_pct):
    from sklearn.metrics import (accuracy_score, f1_score, recall_score, roc_auc_score)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        probs = model.predict_proba(X.astype(np.float32))[:, 1] if mk == "M1" else model.predict_proba(X)[:, 1]
    preds = (probs * 100 >= thr_pct).astype(int)
    atk, ben = y == 1, y == 0
    r = {"accuracy": float(accuracy_score(y, preds)),
         "macro_f1": float(f1_score(y, preds, average="macro", zero_division=0)),
         "attack_recall": float(recall_score(y, preds, pos_label=1, zero_division=0)),
         "benign_recall": float(recall_score(y, preds, pos_label=0, zero_division=0)),
         "fpr": float(preds[ben].mean()) if ben.any() else 0.0,
         "fnr": float((preds[atk] == 0).mean()) if atk.any() else 0.0,
         "dominant_class_rate": float(max((preds == 0).mean(), (preds == 1).mean())),
         "mean_attack_prob": float(probs[atk].mean()) if atk.any() else 0.0,
         "mean_benign_prob": float(probs[ben].mean()) if ben.any() else 0.0,
         "n_total": int(len(y)), "n_attacks": int(atk.sum()), "threshold_pct": thr_pct}
    try: r["roc_auc"] = float(roc_auc_score(y, probs))
    except Exception: r["roc_auc"] = None
    return r, probs

def raw_nonnumeric_count(raw_used, mapping, names):
    """Protocol Section 3, non-numeric rule of R: values of the expected feature columns of the
    raw file (after the declared renaming) that are non-empty after stripping and fail numeric
    conversion (inf, -inf, Infinity, NaN in any case convert)."""
    rev = {}
    for e in mapping.get("mapping_entries", []):
        src, tgt = e["source_feature"], e.get("target_feature")
        if tgt and tgt != src and e.get("mapping_type", "exact") in ("renamed", "renamed_duplicate"):
            rev[tgt] = src
    ren = raw_used.rename(columns=rev); want = set(names); bad = 0
    for i, c in enumerate(ren.columns):
        if c not in want: continue
        col = ren.iloc[:, i]
        if pd.api.types.is_numeric_dtype(col): continue
        sv = col.astype(str).str.strip()
        nonempty = (sv != "") & (sv.str.lower() != "nan")
        bad += int((nonempty & pd.to_numeric(sv, errors="coerce").isna()).sum())
    return bad

def validator_inputs(df_faulty, raw_used, mapping, ctx, info):
    from scipy.stats import ks_2samp
    X = numeric(df_faulty)
    nonfin = ~np.isfinite(X); fin = ~nonfin
    with np.errstate(invalid="ignore"):
        oor = ((X < ctx.minv) | (X > ctx.maxv)) & fin
    cols = [str(c) for c in df_faulty.columns]
    idx = {n: j for j, n in enumerate(ctx.names)}
    n_f = len(ctx.names)
    oor_by, fin_by, ks_by = [None] * n_f, [None] * n_f, [None] * n_f
    allzero = []
    for p, n in enumerate(cols):
        j = idx[n]; col = X[:, p]; f = np.isfinite(col); v = col[f]
        fin_by[j] = int(f.sum())
        if len(v):
            oor_by[j] = int(((v < ctx.minv[j]) | (v > ctx.maxv[j])).sum())
            ks_by[j] = float(ks_2samp(v, ctx.ref[:, j]).statistic)
        if (np.nan_to_num(col) == 0).all(): allzero.append(n)
    return {"nonfinite_count": nonfin.sum(0).tolist(), "finite_count": fin.sum(0).tolist(),
            "out_of_range_count": oor.sum(0).tolist(), "n_rows": int(X.shape[0]),
            "post_mapping_header": post_mapping_header(raw_used, mapping),
            "frame_columns": cols,
            "out_of_range_count_byname": oor_by, "finite_count_byname": fin_by, "ks_byname": ks_by,
            "allzero_cols": sorted(allzero),
            "raw_nonnumeric_count": raw_nonnumeric_count(raw_used, mapping, ctx.names),
            "harness_zero_cols": info.get("h_zero", [])}

def run_config(S, mk, kid, df_raw, weights=None, rep=0):
    t0 = time.time(); pa = S.pa
    raw_used, df_faulty, info = faults2.build(kid, df_raw, S.align, S.ctx, rep)
    y = S.get_label(raw_used)
    schema = S.schema_for(mk); model = S.deployed(mk, kid, df_faulty)
    checks = {}
    checks["A_model_schema"]     = pa.check_model_schema(model, schema)
    checks["B_target_schema"]    = pa.check_target_schema(raw_used, schema, S.mapping)
    checks["C_zero_fill_risk"]   = pa.check_zero_fill_risk(df_faulty, schema, S.mapping, model)
    checks["D_data_quality"]     = pa.check_data_quality(df_faulty, schema)
    checks["E_feature_order"]    = pa.check_feature_order(df_faulty, schema)
    checks["F_preprocessing"]    = pa.check_preprocessing(df_faulty, schema)
    checks["G_input_degeneracy"] = pa.check_input_degeneracy(df_faulty, model, schema)
    res = pa.compute_cdivs(checks, weights or S.weights)
    codes = pa.collect_reason_codes(checks)
    X = model_input(df_faulty)
    assert X.shape[1] == len(S.names)
    try:
        perf, probs = evaluate(model, mk, X, y, S.thr[mk])
    except Exception as e:
        perf, probs = {"error": str(e)[:200], "n_total": int(len(y))}, None
    imp = np.asarray(model.feature_importances_)[:len(S.names)]
    top10 = [S.names[k] for k in np.argsort(-imp)[:10]]
    hz = list(info.get("h_zero", []))
    return {"model": mk, "fault": kid, "rep": rep, "info": info,
            "verdict": res["verdict"], "pvs": res["PIPELINE_VALIDITY_SCORE"],
            "S": {k: res[k] for k in res if k.startswith("S_")},
            "reason_codes": codes,
            "checks": {k: {"score": v.get("score", 1.0), "issues": v.get("issues", [])} for k, v in checks.items()},
            "zero_fill_pct": checks["C_zero_fill_risk"].get("zero_fill_pct", 0),
            "high_importance_zero": checks["C_zero_fill_risk"].get("high_importance_zero_filled", []),
            "harness_zero_fill_pct": round(100.0 * len(hz) / len(S.names), 2),
            "harness_high_importance_zero": [f for f in hz if f in top10],
            "perf": perf, "validator": validator_inputs(df_faulty, raw_used, S.mapping, S.ctx, info),
            "runtime_s": round(time.time() - t0, 2)}, probs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--m1-threshold-pct", type=float, required=True)
    ap.add_argument("--models", nargs="+", default=["M1", "M2", "M3"])
    ap.add_argument("--reps", nargs="+", type=int, default=[0, 1, 2])
    ap.add_argument("--faults", nargs="+", default=["K%02d" % i for i in range(20)])
    ap.add_argument("--k00-seeds", nargs="+", type=int, default=[42, 43, 44])
    ap.add_argument("--max-rows", type=int, default=20000)
    for k, v in DEFAULTS.items(): ap.add_argument("--" + k.replace("_", "-"), default=v)
    a = ap.parse_args()
    guard_file(a.csv); os.makedirs(a.out, exist_ok=True)
    S = Setup(a)
    cache = {}
    def raw(seed):
        if seed not in cache: cache[seed] = loader2.load_sample(a.csv, a.max_rows, seed, S.load_ids2018)
        return cache[seed]
    for kid in a.faults:
        for seed in (a.k00_seeds if kid == "K00" else [42]):
            for mk in a.models:
                for rep in ([0] if kid in ("K00", "K14", "K15") else a.reps):
                    r, _ = run_config(S, mk, kid, raw(seed), rep=rep)
                    r["file"] = os.path.basename(a.csv); r["sample_seed"] = seed
                    json.dump(r, open("%s/%s_%s_s%d%s.json" % (a.out, mk, kid, seed, "" if rep == 0 else "_r%d" % rep), "w"), default=str, indent=1)
                    print(mk, kid, seed, "rep", rep, r["verdict"], round(r["pvs"], 3), r["perf"].get("roc_auc"), flush=True)

if __name__ == "__main__": main()
