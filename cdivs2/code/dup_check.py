"""CICIDS2017 exact-duplicate overlap between the training and test partitions (diagnostic of the in-domain metrics).
Reads CICIDS2017 only, same loading, cleaning and 80/20 split as train_m3.py. No evaluation file is read.
Writes ../artifacts/dup_check_report.txt."""
import sys, os, json
import numpy as np, pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ART = os.path.join(HERE, "..", "artifacts")

def row_hashes(X, chunk=200000):
    out = np.empty(len(X), dtype=np.uint64)
    for i in range(0, len(X), chunk):
        out[i:i + chunk] = pd.util.hash_pandas_object(pd.DataFrame(X[i:i + chunk]), index=False).values
    return out

def overlap_stats(h, y, tr, te):
    htr, hte = h[tr], h[te]
    ustr = pd.unique(htr)
    in_train = np.isin(hte, ustr)
    res = {
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "train_rows_repeated_within_train": int(len(tr) - len(ustr)),
        "test_rows_repeated_within_test": int(len(te) - len(pd.unique(hte))),
        "test_rows_with_exact_match_in_train": int(in_train.sum()),
        "test_rows_with_exact_match_in_train_pct": float(100.0 * in_train.mean()),
        "test_attack_rows_with_match": int((in_train & (y[te] == 1)).sum()),
        "test_benign_rows_with_match": int((in_train & (y[te] == 0)).sum()),
        "n_test_attack": int((y[te] == 1).sum()), "n_test_benign": int((y[te] == 0).sum()),
    }
    return res, in_train

def main():
    NET = "/Users/vedantpandharkar/Desktop/Desktop/ICTDS 2/Code/network_v2"
    os.chdir(NET); sys.path.insert(0, NET)
    from data_loader import load_all_datasets
    from cleaner import clean_dataset
    rf = json.load(open(os.path.expanduser("~/nids_audit_bundle_v2/manifests/model_schema_manifest.json")))
    frames = []
    for _, d in load_all_datasets().items():
        d, _ = clean_dataset(d); frames.append(d)
    df = pd.concat(frames, ignore_index=True); del frames
    df.columns = df.columns.str.strip()
    y = (df["Label"] != "BENIGN").astype(int).values
    Xdf = df.drop(columns=["Label"]).select_dtypes(include="number"); del df
    assert list(Xdf.columns) == rf["feature_names"]
    X = Xdf.to_numpy(dtype=np.float64); del Xdf
    idx = np.arange(len(X))
    tr, te = train_test_split(idx, test_size=0.2, random_state=42, stratify=y)
    assert len(tr) == 2058112 and len(te) == 514528
    h = row_hashes(X)
    res, in_train = overlap_stats(h, y, tr, te)
    lines = ["CICIDS2017 duplicate-overlap diagnostic (exact feature-row match, 64-bit row hash of the 78 features; labels not part of the key)"]
    lines += ["%s: %s" % (k, v) for k, v in res.items()]
    sys.path.insert(0, os.path.join(HERE, "..", "code"))
    from models2 import M2Deployed, M3Deployed
    m2 = M2Deployed(ART + "/m2_model.joblib", ART + "/m2_scaler.joblib", ART + "/m2_schema_manifest.json")
    m3 = M3Deployed(ART + "/m3_model.joblib", ART + "/m3_schema_manifest.json")
    Xte, yte = X[te], y[te]; keep = ~in_train
    for name, m in (("M2", m2), ("M3", m3)):
        p = m.predict_proba(Xte)[:, 1]
        a_all = roc_auc_score(yte, p); a_new = roc_auc_score(yte[keep], p[keep])
        lines.append("%s test ROC-AUC, all test rows %.4f; only test rows with no exact match in train %.4f (n=%d)" % (name, a_all, a_new, int(keep.sum())))
    open(os.path.join(ART, "dup_check_report.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__": main()
