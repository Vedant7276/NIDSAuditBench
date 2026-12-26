"""Raw validator statistics per (file, configuration), computed on df_faulty,
the aligned frame that CDIVS checks C-G receive. Reference ranges and the KS
reference sample come from CICIDS2017 training rows only."""
import sys, os, json, argparse
from pathlib import Path
from collections import Counter
import numpy as np, pandas as pd
from scipy.stats import ks_2samp
sys.path.insert(0, os.getcwd())
from benchmark.fault_injector import load_ids2018, inject_fault

ap = argparse.ArgumentParser()
for k in ("target-csv", "mapping-json", "schema-json", "fault-dir", "reference", "output", "tag"):
    ap.add_argument("--" + k, required=True)
ap.add_argument("--partitions", nargs="+", required=True)
ap.add_argument("--max-rows", type=int, default=20000)
ap.add_argument("--sample-seed", type=int, default=42)
a = ap.parse_args()

mapping = json.load(open(a.mapping_json)); schema = json.load(open(a.schema_json))
expected = list(schema["feature_names"]); exp_set = set(expected)
ref = np.load(a.reference, allow_pickle=True)
assert list(ref["names"]) == expected
minv, maxv, ref_s = ref["minv"], ref["maxv"], ref["train_sample"].astype(np.float64)

df_raw = load_ids2018(a.target_csv, a.max_rows, seed=a.sample_seed)
configs = []
for part in a.partitions:
    for p in sorted((Path(a.fault_dir) / part).glob("*.json")):
        configs.append(json.load(open(p)))

def stats(df):
    cols = list(df.columns); cnt = Counter(cols)
    missing = [f for f in expected if cnt.get(f, 0) == 0]
    dups = [f for f in expected if cnt.get(f, 0) > 1]
    extras = [c for c in cols if c not in exp_set and str(c).strip().lower() != "label"]
    nonnum, nonfin, oor, ks = [], [], [], []
    for j, f in enumerate(expected):
        if cnt.get(f, 0) == 0:
            nonfin.append(None); oor.append(None); ks.append(None); continue
        s = df.loc[:, f]
        if isinstance(s, pd.DataFrame): s = s.iloc[:, 0]
        if not pd.api.types.is_numeric_dtype(s): nonnum.append(f)
        v = pd.to_numeric(s, errors="coerce").to_numpy(dtype=float)
        fin = np.isfinite(v); vf = v[fin]
        nonfin.append(float(1 - fin.mean()) if len(v) else None)
        if len(vf) == 0:
            oor.append(None); ks.append(None); continue
        oor.append(float(np.mean((vf < minv[j]) | (vf > maxv[j]))))
        ks.append(float(ks_2samp(vf, ref_s[:, j]).statistic))
    return dict(n_cols=len(cols), missing=missing, dups=dups, extras=extras,
                nonnumeric=nonnum, nonfinite_rate=nonfin, oor_rate=oor, ks=ks)

out = []
for fc in configs:
    df = inject_fault(df_raw, fc, mapping, schema)
    r = stats(df)
    r.update(day=a.tag, fault_id=fc["fault_id"], label=fc.get("ground_truth_label"))
    out.append(r)
    if fc["fault_id"] in ("F00", "H00"):
        print("  [%s %s] missing=%d dups=%d extras=%s nonnumeric=%d | features with KS>0.30: %d | oor>5%%: %d" % (
            a.tag, fc["fault_id"], len(r["missing"]), len(r["dups"]), r["extras"][:5],
            len(r["nonnumeric"]), sum(1 for x in r["ks"] if x is not None and x > 0.30),
            sum(1 for x in r["oor_rate"] if x is not None and x > 0.05)))
json.dump(out, open(a.output, "w"))
print("  wrote", a.output, len(out), "configurations")
