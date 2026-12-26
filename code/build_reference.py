"""Source-domain reference statistics for the baseline validators.
Rebuilds the model's training rows exactly as train_network_classifier.py does:
all CICIDS2017 CSVs, cleaned per file (cleaner.clean_dataset), concatenated,
numeric columns only, stratified 80/20 split with random_state=42.
No IDS2018 data is used."""
import sys, os, json, hashlib
import numpy as np, pandas as pd
from sklearn.model_selection import train_test_split

NET = "/Users/vedantpandharkar/Desktop/Desktop/ICTDS 2/Code/network_v2"
MANIFEST = os.path.expanduser("~/nids_audit_bundle_v2/manifests/model_schema_manifest.json")
OUT = os.path.expanduser("~/nids_audit_bundle_v2/manifests/reference_stats_cicids2017_train.npz")
os.chdir(NET); sys.path.insert(0, NET)
from data_loader import load_all_datasets
from cleaner import clean_dataset

frames = []
for _, d in load_all_datasets().items():
    d, _ = clean_dataset(d)
    frames.append(d)
df = pd.concat(frames, ignore_index=True)
df.columns = df.columns.str.strip()
y = (df["Label"] != "BENIGN").astype(int).values
X = df.drop(columns=["Label"]).select_dtypes(include="number")
del df, frames

m = json.load(open(MANIFEST))
assert list(X.columns) == m["feature_names"], "feature names/order differ from the manifest"

idx = np.arange(len(X))
tr, te = train_test_split(idx, test_size=0.2, random_state=42, stratify=y)
Xtr = X.iloc[tr].to_numpy(dtype=np.float64)
Xte = X.iloc[te].to_numpy(dtype=np.float64)
rng = np.random.default_rng(42)
tr_s = Xtr[rng.choice(len(Xtr), 20000, replace=False)].astype(np.float32)
te_s = Xte[rng.choice(len(Xte), 20000, replace=False)].astype(np.float32)

np.savez_compressed(OUT, names=np.array(X.columns), minv=Xtr.min(0), maxv=Xtr.max(0),
                    train_sample=tr_s, test_sample=te_s,
                    n_train=len(tr), n_test=len(te))
print("rows total:", len(X), "| train:", len(tr), "| test:", len(te))
print("attack share (train):", round(float(y[tr].mean()), 4))
print("features:", X.shape[1], "| constant in training:", int((Xtr.min(0) == Xtr.max(0)).sum()))
print("wrote", OUT, hashlib.sha256(open(OUT, "rb").read()).hexdigest()[:16])
