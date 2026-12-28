"""CDIVS 2.0 protocol (v1.9), Section 2: train M3 (histogram gradient-boosted trees, no scaler).
Reads CICIDS2017 only. Reuses the loading, cleaning, labelling and 80/20 split of
code/build_reference.py (itself a rebuild of train_network_classifier.py).
Same data, split, calibration split and threshold rule as M2.
Writes: artifacts/m3_model.joblib, m3_schema_manifest.json, m3_training_report.txt,
m3_status.json. No IDS2018 file is read."""
import sys, os, json, time, hashlib, warnings, platform
import numpy as np, pandas as pd, joblib, sklearn
from sklearn.model_selection import train_test_split
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score, f1_score, recall_score

NET = "/Users/vedantpandharkar/Desktop/Desktop/ICTDS 2/Code/network_v2"
RF_MANIFEST = os.path.expanduser("~/nids_audit_bundle_v2/manifests/model_schema_manifest.json")
ART = os.path.expanduser("~/nids_audit_bundle_v2/cdivs2/artifacts")
os.makedirs(ART, exist_ok=True)
T0 = time.time()
def status(stage, **kw):
    json.dump({"stage": stage, "elapsed_s": round(time.time() - T0), **kw},
              open(os.path.join(ART, "m3_status.json"), "w"))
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

def prep(ix):                                              # raw (unscaled) features, float32
    return X[ix].astype(np.float32)
Xfit, yfit = prep(fit_idx), y[fit_idx]
status("training")
clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=31, early_stopping=True,
                                     validation_fraction=0.1, n_iter_no_change=10, random_state=42)
with warnings.catch_warnings(record=True) as W:
    warnings.simplefilter("always")
    clf.fit(Xfit, yfit)
warn_txt = sorted({str(w.message) for w in W})
del Xfit
assert list(clf.classes_) == [0, 1]
ATT = 1
status("trained", n_iter=int(clf.n_iter_), warnings=warn_txt)

Xcal, ycal = prep(cal_idx), y[cal_idx]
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

Xte = prep(te); yte = y[te]
pte = clf.predict_proba(Xte)[:, ATT]; hat = (pte >= thr).astype(int)
rep = (f"CICIDS2017 test split (n={len(te)}): ROC-AUC {roc_auc_score(yte, pte):.4f}, "
       f"attack F1 {f1_score(yte, hat):.4f}, attack recall {recall_score(yte, hat):.4f}, "
       f"benign recall {recall_score(yte, hat, pos_label=0):.4f}\n"
       f"calibration split: threshold {thr}, F1 {f1s.max():.4f}\n"
       f"n_iter_ {clf.n_iter_} of max_iter 300, best validation score (negative log-loss) {float(np.max(clf.validation_score_)):.4f}\n"
       f"warnings: {warn_txt}\nnegative permutation importances clipped: {int((imp_raw<0).sum())}\n"
       f"top-10 features: {top10}\n")
open(os.path.join(ART, "m3_training_report.txt"), "w").write(rep); print(rep)

sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
mp = os.path.join(ART, "m3_model.joblib")
joblib.dump(clf, mp)
man = {
  "manifest_version": "m3-1", "model_id": "ictds_hgb_v1", "model_type": "HistGradientBoostingClassifier",
  "n_features": len(names), "feature_names": names,
  "feature_order_hash_sha256": rf["feature_order_hash_sha256"],
  "source_dataset": "CICIDS2017", "classes_": [0, 1], "attack_class_index": ATT,
  "decision_threshold": thr, "decision_threshold_pct": int(round(thr * 100)),
  "rf_decision_threshold_pct": int(round(thr * 100)),    # legacy key name still read by the auditor
  "feature_importances": [float(v) for v in imp], "feature_importances_raw": [float(v) for v in imp_raw],
  "importance_method": "permutation, roc_auc, n_repeats=5, random_state=42, 20000-row subsample of calibration split, clipped at 0",
  "hyperparameters": {"max_iter": 300, "learning_rate": 0.1, "max_leaf_nodes": 31, "early_stopping": True,
      "validation_fraction": 0.1, "n_iter_no_change": 10, "random_state": 42},
  "training": {"n_iter": int(clf.n_iter_), "best_validation_score_neg_logloss": float(np.max(clf.validation_score_)),
      "warnings": warn_txt, "input_dtype": "float32, raw features, no scaler"},
  "splits": {"outer": "80/20 stratified, random_state 42", "n_train": int(len(tr)), "n_test": int(len(te)),
      "calibration": "10% of train, stratified, random_state 7", "n_fit": int(len(fit_idx)), "n_cal": int(len(cal_idx))},
  "versions": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
      "scikit_learn": sklearn.__version__},
  "files": {"model_sha256": sha(mp),
      "train_script_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest()},
  "frozen": False,
}
man["manifest_sha256"] = hashlib.sha256(json.dumps(man, sort_keys=True).encode()).hexdigest()
json.dump(man, open(os.path.join(ART, "m3_schema_manifest.json"), "w"), indent=1)
status("done", threshold=thr)
