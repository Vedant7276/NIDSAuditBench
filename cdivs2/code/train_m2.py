"""CDIVS 2.0 protocol (draft v1.3), Section 2: train M2 (MLP + external StandardScaler).
Reads CICIDS2017 only. Reuses the loading, cleaning, labelling and 80/20 split of
code/build_reference.py (itself a rebuild of train_network_classifier.py).
Writes: artifacts/m2_model.joblib, m2_scaler.joblib, m2_schema_manifest.json,
m2_training_report.txt, m2_status.json. No IDS2018 file is read."""
import sys, os, json, time, hashlib, warnings, platform
import numpy as np, pandas as pd, joblib, sklearn
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score, f1_score, recall_score

NET = "/Users/vedantpandharkar/Desktop/Desktop/ICTDS 2/Code/network_v2"
RF_MANIFEST = os.path.expanduser("~/nids_audit_bundle_v2/manifests/model_schema_manifest.json")
ART = os.path.expanduser("~/nids_audit_bundle_v2/cdivs2/artifacts")
os.makedirs(ART, exist_ok=True)
T0 = time.time()
def status(stage, **kw):
    json.dump({"stage": stage, "elapsed_s": round(time.time() - T0), **kw},
              open(os.path.join(ART, "m2_status.json"), "w"))
    print(f"[{round(time.time()-T0):6d}s] {stage}", kw or "", flush=True)

os.chdir(NET); sys.path.insert(0, NET)
from data_loader import load_all_datasets
from cleaner import clean_dataset
status("loading")
frames = []
for _, d in load_all_datasets().items():
    d, _ = clean_dataset(d); frames.append(d)
df = pd.concat(frames, ignore_index=True); del frames
df.columns = df.columns.str.strip()
y = (df["Label"] != "BENIGN").astype(int).values
Xdf = df.drop(columns=["Label"]).select_dtypes(include="number"); del df
rf = json.load(open(RF_MANIFEST))
assert list(Xdf.columns) == rf["feature_names"], "feature names/order differ from the RF manifest"
X = Xdf.to_numpy(dtype=np.float64); names = list(Xdf.columns); del Xdf
assert np.isfinite(X).all(), "cleaned data must be finite"

idx = np.arange(len(X))
tr, te = train_test_split(idx, test_size=0.2, random_state=42, stratify=y)
assert len(tr) == 2058112 and len(te) == 514528, (len(tr), len(te))
fit_idx, cal_idx = train_test_split(tr, test_size=0.10, random_state=7, stratify=y[tr])
status("split", n_fit=len(fit_idx), n_cal=len(cal_idx), n_test=len(te))

CH = 200_000
scaler = StandardScaler()
for i in range(0, len(fit_idx), CH):                       # fitted on the fitting split only
    scaler.partial_fit(X[fit_idx[i:i+CH]])
def scaled(ix):
    out = np.empty((len(ix), X.shape[1]), dtype=np.float32)
    for i in range(0, len(ix), CH):
        out[i:i+CH] = scaler.transform(X[ix[i:i+CH]])
    return out
Xfit, yfit = scaled(fit_idx), y[fit_idx]
status("training")
clf = MLPClassifier(hidden_layer_sizes=(128, 64), activation="relu", solver="adam",
                    learning_rate_init=1e-3, batch_size=256, max_iter=200, random_state=42,
                    early_stopping=True, validation_fraction=0.1, n_iter_no_change=10, verbose=True)
with warnings.catch_warnings(record=True) as W:
    warnings.simplefilter("always")
    clf.fit(Xfit, yfit)
warn_txt = sorted({str(w.message) for w in W})
del Xfit
assert list(clf.classes_) == [0, 1]
ATT = 1
status("trained", n_iter=int(clf.n_iter_), warnings=warn_txt)

Xcal, ycal = scaled(cal_idx), y[cal_idx]
pcal = clf.predict_proba(Xcal)[:, ATT]
grid = np.round(np.arange(0.01, 1.00, 0.01), 2)
f1s = np.array([f1_score(ycal, (pcal >= t).astype(int), pos_label=1) for t in grid])
thr = float(grid[int(np.argmax(f1s))])                    # ties -> lowest threshold
status("threshold", threshold=thr, f1_cal=float(f1s.max()))

sub, _ = train_test_split(np.arange(len(cal_idx)), train_size=20000, random_state=42, stratify=ycal)
pi = permutation_importance(clf, Xcal[sub], ycal[sub], scoring="roc_auc", n_repeats=5, random_state=42)
imp_raw = pi.importances_mean
imp = np.clip(imp_raw, 0, None)                           # clipped at 0 for the manifest
top10 = [names[i] for i in np.argsort(-imp)[:10]]

Xte = scaled(te); yte = y[te]
pte = clf.predict_proba(Xte)[:, ATT]; hat = (pte >= thr).astype(int)
rep = (f"CICIDS2017 test split (n={len(te)}): ROC-AUC {roc_auc_score(yte, pte):.4f}, "
       f"attack F1 {f1_score(yte, hat):.4f}, attack recall {recall_score(yte, hat):.4f}, "
       f"benign recall {recall_score(yte, hat, pos_label=0):.4f}\n"
       f"calibration split: threshold {thr}, F1 {f1s.max():.4f}\n"
       f"n_iter_ {clf.n_iter_} of max_iter 200, best_validation_score_ {clf.best_validation_score_:.4f}\n"
       f"warnings: {warn_txt}\nnegative permutation importances clipped: {int((imp_raw<0).sum())}\n"
       f"top-10 features: {top10}\n")
open(os.path.join(ART, "m2_training_report.txt"), "w").write(rep); print(rep)

sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
mp, sp = os.path.join(ART, "m2_model.joblib"), os.path.join(ART, "m2_scaler.joblib")
joblib.dump(clf, mp); joblib.dump(scaler, sp)
man = {
  "manifest_version": "m2-1", "model_id": "ictds_mlp_v1", "model_type": "MLPClassifier+StandardScaler",
  "n_features": len(names), "feature_names": names,
  "feature_order_hash_sha256": rf["feature_order_hash_sha256"],
  "source_dataset": "CICIDS2017", "classes_": [0, 1], "attack_class_index": ATT,
  "decision_threshold": thr, "decision_threshold_pct": int(round(thr * 100)),
  "rf_decision_threshold_pct": int(round(thr * 100)),    # legacy key name still read by the auditor
  "feature_importances": [float(v) for v in imp], "feature_importances_raw": [float(v) for v in imp_raw],
  "importance_method": "permutation, roc_auc, n_repeats=5, random_state=42, 20000-row subsample of calibration split, clipped at 0",
  "hyperparameters": {"hidden_layer_sizes": [128, 64], "activation": "relu", "solver": "adam",
      "learning_rate_init": 1e-3, "batch_size": 256, "max_iter": 200, "random_state": 42,
      "early_stopping": True, "validation_fraction": 0.1, "n_iter_no_change": 10, "alpha": clf.alpha},
  "training": {"n_iter": int(clf.n_iter_), "best_validation_score": float(clf.best_validation_score_),
      "warnings": warn_txt, "array_dtype_after_scaling": "float32"},
  "splits": {"outer": "80/20 stratified, random_state 42", "n_train": int(len(tr)), "n_test": int(len(te)),
      "calibration": "10% of train, stratified, random_state 7", "n_fit": int(len(fit_idx)), "n_cal": int(len(cal_idx))},
  "versions": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
      "scikit_learn": sklearn.__version__},
  "files": {"model_sha256": sha(mp), "scaler_sha256": sha(sp),
      "train_script_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest()},
  "frozen": False,
}
man["manifest_sha256"] = hashlib.sha256(json.dumps(man, sort_keys=True).encode()).hexdigest()
json.dump(man, open(os.path.join(ART, "m2_schema_manifest.json"), "w"), indent=1)
status("done", threshold=thr)
