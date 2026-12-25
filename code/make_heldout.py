import json, os, shutil, hashlib
import numpy as np

P0 = os.getcwd()
P2 = os.path.expanduser("~/Desktop/Desktop/ICTDS 2/research_archive/NIDSAuditBench-Phase2-20261002")

# ---- backups
for f in ("fault_injector.py", "run_benchmark.py"):
    if not os.path.exists(f + ".pre_heldout"):
        shutil.copy(f, f + ".pre_heldout")

# ---- injector patch (new optional parameters; defaults leave old behaviour unchanged)
s = open("fault_injector.py").read()
assert "Step 4b" not in s, "already patched"

anchor_a = "    # Harness ground truth: model features that are all-zero right after mapping/dropping,\n"
assert s.count(anchor_a) == 1
step4b = '''    # -- Step 4b: held-out v1 faults (H02 sign errors, H03 all-NaN columns) --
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

'''
s = s.replace(anchor_a, step4b + anchor_a)

anchor_b = "    n_zero = sum(1 for f in feat_names\n"
assert s.count(anchor_b) == 1
h07 = '''    _extra = params.get("inject_extra_features")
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

'''
s = s.replace(anchor_b, h07 + anchor_b)
open("fault_injector.py", "w").write(s)

# ---- run_benchmark patch: accept H00 as the baseline
r = open("run_benchmark.py").read()
old = 'f00 = next((f for f in fault_configs if f["fault_id"] == "F00"), None)'
assert r.count(old) == 1
r = r.replace(old, 'f00 = next((f for f in fault_configs if f["fault_id"] in ("F00", "H00")), None)')
open("run_benchmark.py", "w").write(r)

# ---- held-out configs
schema = json.load(open(P2 + "/model_schema_manifest.json"))
feat = schema["feature_names"]
units = np.random.RandomState(7).choice(feat, 10, replace=False).tolist()
base = json.load(open(P0 + "/fault_configs/development/F00_correct_pipeline.json"))

def cfg(fid, name, desc, label, params):
    return {"fault_id": fid, "fault_name": name, "partition": "heldout_v1",
            "fault_description": desc, "fault_category": "heldout_v1",
            "ground_truth_label": label, "injector_params": params,
            "random_seed": 42, "expected_verdict": "",
            "affected_feature_count": 0, "high_importance_features_affected": []}

cfgs = []
h00 = dict(base); h00.update({"fault_id": "H00", "fault_name": "correct_pipeline_heldout",
                              "partition": "heldout_v1"})
cfgs.append(h00)
cfgs += [
 cfg("H01", "wrong_units_10_features", "10 features scaled by 1e-3 (rng seed 7)", "INVALID_PIPELINE",
     {"apply_mapping": True, "magnitude_shift_features": {u: 0.001 for u in units}}),
 cfg("H02", "sign_errors_nonnegative_features", "5% of rows negated in 10 non-negative features", "INVALID_PIPELINE",
     {"apply_mapping": True, "sign_error_features_n": 10, "sign_error_rate": 0.05, "sign_error_seed": 13}),
 cfg("H03", "ten_all_nan_columns", "10 features entirely NaN, correct mapping", "INVALID_PIPELINE",
     {"apply_mapping": True, "all_nan_features_n": 10, "all_nan_seed": 11}),
 cfg("H04", "inf_contamination_correct_pipeline", "2% Inf in a correct pipeline", "INVALID_PIPELINE",
     {"apply_mapping": True, "inf_injection_rate": 0.02}),
 cfg("H05", "empty_columns_hidden_by_inf", "40 features zero, 2% Inf in all columns", "INVALID_PIPELINE",
     {"apply_mapping": True, "keep_features_n": 38, "inf_injection_rate": 0.02}),
 cfg("H06", "partial_mapping_80pct", "80% of columns correctly mapped", "INVALID_PIPELINE",
     {"apply_mapping": "partial", "mapping_completeness_pct": 80.0}),
 cfg("H07", "two_extra_leading_columns_shift", "Protocol and Dst Port inserted at 0, trimmed, renamed", "INVALID_PIPELINE",
     {"apply_mapping": True, "inject_extra_features": ["Protocol", "Dst Port"], "inject_position": 0}),
 cfg("H08", "no_mapping_plus_nan", "no mapping and 5% NaN", "INVALID_PIPELINE",
     {"apply_mapping": False, "nan_injection_rate": 0.05}),
]
os.makedirs("fault_configs/heldout_v1", exist_ok=True)
for c in cfgs:
    c.pop("config_sha256", None)
    c["config_sha256"] = hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()
    fn = "fault_configs/heldout_v1/%s_%s.json" % (c["fault_id"], c["fault_name"])
    json.dump(c, open(fn, "w"), indent=2)
print("wrote", len(cfgs), "configs; H01 features:", units)

# ---- auditor v2 build (separate copy; v1 file untouched)
V2 = os.path.expanduser("~/nids_run_v2")
os.makedirs(V2 + "/src", exist_ok=True)
for f in os.listdir(P0):
    if f.endswith(".py"):
        shutil.copy(os.path.join(P0, f), V2 + "/src/" + f)
pa = open(V2 + "/src/pipeline_auditor.py").read()
old = "            col = df_aligned[feat].fillna(0)\n"
assert pa.count(old) == 1
assert "import numpy as np" in pa
pa = pa.replace(old, "            col = df_aligned[feat].replace([np.inf, -np.inf], np.nan).fillna(0)\n")
open(V2 + "/src/pipeline_auditor.py", "w").write(pa)
for name in ("auditor", "benchmark"):
    link = V2 + "/" + name
    if not os.path.lexists(link):
        os.symlink(V2 + "/src", link)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
print("v1 auditor sha:", sha(P0 + "/pipeline_auditor.py"), " v2 auditor sha:", sha(V2 + "/src/pipeline_auditor.py"))
