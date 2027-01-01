"""Reverse direction (REV_Protocol v1.0, sections 4 to 7): train M1, M2, M3 on IDS2018 and build the reference.
usage: python3 train_rev.py --out DIR [--archive DIR] [--features features_rev.json] [--frac 0.15] [--only SUBSTR ...]
--frac and --only are for machinery tests; the binding run uses the defaults. Reads IDS2018 files only."""
import argparse, glob, hashlib, json, os, time, warnings
import numpy as np, pandas as pd, joblib
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPClassifier
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score, f1_score, recall_score
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--archive", default=os.path.expanduser("~/Downloads/archive"))
ap.add_argument("--features"); ap.add_argument("--frac", type=float, default=0.15)
ap.add_argument("--only", nargs="*", default=[])
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
F = json.load(open(a.features or os.path.join(a.out, "features_rev.json"))); names = F["feature_names"]; NF = len(names)
T0 = time.time(); ATT = 1; CH = 200_000
def status(stage, **kw):
    json.dump({"stage": stage, "elapsed_s": round(time.time() - T0), **kw}, open(os.path.join(a.out, "rev_status.json"), "w"))
    print("[%6ds] %s" % (round(time.time() - T0), stage), kw or "", flush=True)
files = sorted(glob.glob(os.path.join(a.archive, "*-2018_TrafficForML_CICFlowMeter.csv")))
if a.only: files = [f for f in files if any(s in os.path.basename(f) for s in a.only)]
assert files, "no IDS2018 files found"
rng = np.random.RandomState(42); Xs, ys, per_file = [], [], {}
for f in files:
    seen = kept = 0
    for ch in pd.read_csv(f, chunksize=CH, low_memory=False, encoding="utf-8", encoding_errors="replace"):
        ch.columns = [c.strip() for c in ch.columns]
        lab = next(c for c in ch.columns if c.lower() == "label")
        sel = rng.random_sample(len(ch)) < a.frac; seen += len(ch)
        ch = ch[sel]; ch = ch[ch[lab].astype(str).str.strip().str.lower() != "label"]
        Xc = ch[names].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        ok = Xc.notna().all(axis=1).values
        yc = (ch[lab].astype(str).str.strip().str.upper() != "BENIGN").astype(np.int8).values
        Xs.append(Xc.values[ok].astype(np.float64)); ys.append(yc[ok]); kept += int(ok.sum())
    per_file[os.path.basename(f)] = {"rows_seen": seen, "rows_kept": kept}
    status("sampled", file=os.path.basename(f), seen=seen, kept=kept)
X = np.concatenate(Xs); y = np.concatenate(ys); del Xs, ys
assert np.isfinite(X).all() and X.shape[1] == NF
json.dump({"frac": a.frac, "n_rows": int(len(X)), "attack_share": float(y.mean()), "per_file": per_file},
          open(os.path.join(a.out, "sampling_report.json"), "w"), indent=1)
idx = np.arange(len(X))
tr, te = train_test_split(idx, test_size=0.2, random_state=42, stratify=y)
fit_idx, cal_idx = train_test_split(tr, test_size=0.10, random_state=7, stratify=y[tr])
status("split", n_fit=len(fit_idx), n_cal=len(cal_idx), n_test=len(te), attack_share=float(y.mean()))
grid = np.round(np.arange(0.01, 1.00, 0.01), 2)
def best_threshold(ycal, p):
    f1s = np.array([f1_score(ycal, (p >= t).astype(int), pos_label=1) for t in grid])
    return float(grid[int(np.argmax(f1s))]), float(f1s.max())
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
def finish(man):
    man["manifest_sha256"] = hashlib.sha256(json.dumps(man, sort_keys=True).encode()).hexdigest(); return man
def perm_imp(clf, Xc, yc):
    sub, _ = train_test_split(np.arange(len(yc)), train_size=(20000 if len(yc) > 40000 else len(yc) // 2), random_state=42, stratify=yc)
    pi = permutation_importance(clf, Xc[sub], yc[sub], scoring="roc_auc", n_repeats=5, random_state=42)
    return pi.importances_mean, np.clip(pi.importances_mean, 0, None)
ycal, yte = y[cal_idx], y[te]; report, fallback = [], False
# M1
rf_fit = fit_idx
try:
    rf = RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1); rf.fit(X[rf_fit].astype(np.float32), y[rf_fit])
except MemoryError:
    fallback = True; rf_fit = np.random.RandomState(42).choice(fit_idx, len(fit_idx) // 2, replace=False)
    rf = RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1); rf.fit(X[rf_fit].astype(np.float32), y[rf_fit])
status("m1_trained", fallback_half_fit=fallback)
thr1, f1c1 = best_threshold(ycal, rf.predict_proba(X[cal_idx].astype(np.float32))[:, ATT])
p1 = rf.predict_proba(X[te].astype(np.float32))[:, ATT]; auc1 = roc_auc_score(yte, p1)
joblib.dump(rf, os.path.join(a.out, "rf_model.pkl"))
m1 = finish({"manifest_version": "rev-1", "model_id": "ictds_rf_rev_v1", "model_type": "RandomForestClassifier",
  "n_estimators": 200, "random_state": 42, "class_weight": None, "n_features": NF, "feature_names": names,
  "feature_order_hash_sha256": F["feature_order_hash_sha256"], "first_feature": names[0], "last_feature": names[-1],
  "source_dataset": "CSE-CIC-IDS2018", "source_collector": "CICFlowMeter-v3",
  "rf_decision_threshold_pct": int(round(thr1 * 100)), "frozen": False,
  "notes": "reverse direction, REV_Protocol v1.0; threshold = F1 maximum on the calibration split; fallback half fit: %s" % fallback})
json.dump(m1, open(os.path.join(a.out, "rf_schema_manifest.json"), "w"), indent=1)
report.append("M1 RF: threshold %.2f (F1 %.4f on calibration), IDS2018 test ROC-AUC %.4f, recall %.4f, fallback half fit %s" % (
    thr1, f1c1, auc1, recall_score(yte, (p1 >= thr1).astype(int)), fallback))
# M2
scaler = StandardScaler()
for i in range(0, len(fit_idx), CH): scaler.partial_fit(X[fit_idx[i:i + CH]])
def scaled(ix):
    out = np.empty((len(ix), NF), dtype=np.float32)
    for i in range(0, len(ix), CH): out[i:i + CH] = scaler.transform(X[ix[i:i + CH]])
    return out
Xfit = scaled(fit_idx)
clf2 = MLPClassifier(hidden_layer_sizes=(128, 64), activation="relu", solver="adam", learning_rate_init=1e-3, batch_size=256,
                     max_iter=200, random_state=42, early_stopping=True, validation_fraction=0.1, n_iter_no_change=10)
with warnings.catch_warnings(record=True) as W:
    warnings.simplefilter("always"); clf2.fit(Xfit, y[fit_idx])
del Xfit; assert list(clf2.classes_) == [0, 1]; status("m2_trained", n_iter=int(clf2.n_iter_))
Xcal2 = scaled(cal_idx); thr2, f1c2 = best_threshold(ycal, clf2.predict_proba(Xcal2)[:, ATT]); raw2, imp2 = perm_imp(clf2, Xcal2, ycal)
p2 = clf2.predict_proba(scaled(te))[:, ATT]; auc2 = roc_auc_score(yte, p2)
joblib.dump(clf2, os.path.join(a.out, "m2_model.joblib")); joblib.dump(scaler, os.path.join(a.out, "m2_scaler.joblib"))
m2 = finish({"manifest_version": "m2-rev-1", "model_id": "ictds_mlp_rev_v1", "model_type": "MLPClassifier+StandardScaler",
  "n_features": NF, "feature_names": names, "feature_order_hash_sha256": F["feature_order_hash_sha256"],
  "source_dataset": "CSE-CIC-IDS2018", "classes_": [0, 1], "attack_class_index": ATT, "decision_threshold": thr2,
  "decision_threshold_pct": int(round(thr2 * 100)), "rf_decision_threshold_pct": int(round(thr2 * 100)),
  "feature_importances": [float(v) for v in imp2], "feature_importances_raw": [float(v) for v in raw2], "frozen": False})
json.dump(m2, open(os.path.join(a.out, "m2_schema_manifest.json"), "w"), indent=1)
report.append("M2 MLP: threshold %.2f (F1 %.4f), test ROC-AUC %.4f, recall %.4f, n_iter %d" % (
    thr2, f1c2, auc2, recall_score(yte, (p2 >= thr2).astype(int)), clf2.n_iter_))
# M3
Xfit3 = X[fit_idx].astype(np.float32)
clf3 = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=31, early_stopping=True,
                                      validation_fraction=0.1, n_iter_no_change=10, random_state=42)
clf3.fit(Xfit3, y[fit_idx]); del Xfit3; assert list(clf3.classes_) == [0, 1]; status("m3_trained", n_iter=int(clf3.n_iter_))
Xcal3 = X[cal_idx].astype(np.float32); thr3, f1c3 = best_threshold(ycal, clf3.predict_proba(Xcal3)[:, ATT]); raw3, imp3 = perm_imp(clf3, Xcal3, ycal)
p3 = clf3.predict_proba(X[te].astype(np.float32))[:, ATT]; auc3 = roc_auc_score(yte, p3)
joblib.dump(clf3, os.path.join(a.out, "m3_model.joblib"))
m3 = finish({"manifest_version": "m3-rev-1", "model_id": "ictds_hgb_rev_v1", "model_type": "HistGradientBoostingClassifier",
  "n_features": NF, "feature_names": names, "feature_order_hash_sha256": F["feature_order_hash_sha256"],
  "source_dataset": "CSE-CIC-IDS2018", "classes_": [0, 1], "attack_class_index": ATT, "decision_threshold": thr3,
  "decision_threshold_pct": int(round(thr3 * 100)), "rf_decision_threshold_pct": int(round(thr3 * 100)),
  "feature_importances": [float(v) for v in imp3], "feature_importances_raw": [float(v) for v in raw3], "frozen": False})
json.dump(m3, open(os.path.join(a.out, "m3_schema_manifest.json"), "w"), indent=1)
report.append("M3 HGB: threshold %.2f (F1 %.4f), test ROC-AUC %.4f, recall %.4f, n_iter %d" % (
    thr3, f1c3, auc3, recall_score(yte, (p3 >= thr3).astype(int)), clf3.n_iter_))
# reference
mn = np.full(NF, np.inf); mx = np.full(NF, -np.inf)
for i in range(0, len(tr), CH):
    b = X[tr[i:i + CH]]; mn = np.minimum(mn, b.min(axis=0)); mx = np.maximum(mx, b.max(axis=0))
r2 = np.random.RandomState(42)
trs = r2.choice(tr, min(20000, len(tr)), replace=False); tes = r2.choice(te, min(20000, len(te)), replace=False)
np.savez(os.path.join(a.out, "reference_stats_ids2018_train.npz"), names=np.array(names, dtype=object), minv=mn, maxv=mx,
         train_sample=X[trs].astype(np.float32), test_sample=X[tes].astype(np.float32), n_train=len(tr), n_test=len(te))
# check (d): reload and recompute
ok = []
for nm, path, Xt, pp in (("M1", "rf_model.pkl", X[te].astype(np.float32), p1), ("M3", "m3_model.joblib", X[te].astype(np.float32), p3)):
    q = joblib.load(os.path.join(a.out, path)).predict_proba(Xt)[:, ATT]; ok.append((nm, bool(np.allclose(q, pp, atol=1e-9))))
q2 = joblib.load(os.path.join(a.out, "m2_model.joblib")).predict_proba(
    joblib.load(os.path.join(a.out, "m2_scaler.joblib")).transform(X[te]).astype(np.float32))[:, ATT]
ok.append(("M2", bool(np.allclose(q2, p2, atol=1e-6))))
report.append("check (d) reload reproduces test predictions: %s" % ok)
usable = min(auc1, auc2, auc3) >= 0.90
report.append("usable (every model ROC-AUC >= 0.90 on the IDS2018 test split): %s" % usable)
open(os.path.join(a.out, "rev_training_report.txt"), "w").write("\n".join(report) + "\n"); print("\n".join(report))
status("done", usable=usable, reload_ok=all(v for _, v in ok))
if not usable: raise SystemExit("STOP: a model is not usable (ROC-AUC < 0.90); no test file may be run")
if not all(v for _, v in ok): raise SystemExit("STOP: check (d) failed")
