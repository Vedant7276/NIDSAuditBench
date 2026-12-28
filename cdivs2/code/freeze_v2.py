"""CDIVS 2.0 freeze (protocol v1.11, Section 8, step 2). Run from cdivs2/code.
Default is a REPORT ONLY pass: it writes nothing at the paths the harness checks. With --write it writes
cdivs2/FREEZE_HASHES_V2.txt (whose existence lets the harness open a non-development file), cdivs2/FREEZE_META_V2.json
and cdivs2/header_profiles_v2.json.
What it reads from the two evaluation files: the bytes (SHA-256), the header row (nrows=0), and the K00 seed-42 sample
only to count raw non-numeric values in the expected feature columns (no labels, no model, no validator is used).
It refuses --write if the git working tree has modified tracked files, if any listed file is missing, or if a raw
non-numeric count is above zero (the protocol would have to be amended first)."""
import argparse, glob, hashlib, json, os, platform, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import harness2 as H

def sha256(path, blk=8 * 1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(blk), b""): h.update(b)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--eval", action="append", required=True, help="LABEL=PATH, exactly two")
    ap.add_argument("--bundle", default=os.path.expanduser("~/nids_audit_bundle_v2"))
    ap.add_argument("--write", action="store_true")
    for k in ("rf_pkl", "mapping", "schema", "weights", "auditor_dir"):
        ap.add_argument("--" + k.replace("_", "-"), default=H.DEFAULTS[k])
    a = ap.parse_args()
    assert len(a.eval) == 2, "exactly two evaluation files"
    B = a.bundle; C = os.path.join(B, "cdivs2")
    problems = []

    def git(*args): return subprocess.run(["git", "-C", B] + list(args), capture_output=True, text=True).stdout.strip()
    head = git("rev-parse", "HEAD"); dirty = git("status", "--porcelain", "--untracked-files=no")
    if dirty: problems.append("tracked files modified: " + dirty.replace("\n", "; "))

    listed = {}
    def add(label, path):
        if not os.path.isfile(path): problems.append("missing: " + path); return
        listed[label] = (sha256(path), os.path.getsize(path))
    for p in sorted(glob.glob(os.path.join(C, "code", "*.py"))): add("code/" + os.path.basename(p), p)
    for f in ("m2_model.joblib", "m2_scaler.joblib", "m2_schema_manifest.json", "m3_model.joblib", "m3_schema_manifest.json"):
        add("artifacts/" + f, os.path.join(C, "artifacts", f))
    add("reference/reference_stats_cicids2017_train.npz", os.path.join(B, "manifests", "reference_stats_cicids2017_train.npz"))
    add("manifests/model_schema_manifest.json", os.path.join(B, "manifests", "model_schema_manifest.json"))
    add("M1/network_rf_model.pkl", a.rf_pkl); add("mapping", a.mapping); add("schema", a.schema); add("weights", a.weights)
    add("protocol/" + os.path.basename(a.protocol), a.protocol)
    for sub in ("auditor", "benchmark"):
        for p in sorted(glob.glob(os.path.join(a.auditor_dir, sub, "*.py"))): add("auditor_dir/%s/%s" % (sub, os.path.basename(p)), p)

    mapping = json.load(open(a.mapping)); names = list(json.load(open(a.schema))["feature_names"])
    pa, load_ids2018, apply_mapping, get_label = H.load_auditor(a.auditor_dir)
    evals, profiles = {}, {}
    for item in a.eval:
        label, path = item.split("=", 1)
        import pandas as pd
        hdr = pd.read_csv(path, nrows=0, encoding="utf-8", encoding_errors="replace").columns.str.strip()
        profiles[label] = H.post_mapping_header(pd.DataFrame(columns=list(hdr)), mapping)
        raw = H.loader2.load_sample(path, 20000, 42, load_ids2018)
        nn = int(H.raw_nonnumeric_count(raw, mapping, names)); del raw
        evals[label] = dict(file=os.path.basename(path), sha256=sha256(path), bytes=os.path.getsize(path),
                            header_columns_after_mapping=len(profiles[label]),
                            header_profile_sha256=hashlib.sha256("|".join(profiles[label]).encode()).hexdigest(),
                            k00_seed42_raw_nonnumeric_count=nn)
        if nn > 0: problems.append("%s: raw non-numeric count %d > 0, amend the protocol before binding" % (label, nn))

    import numpy, sklearn, scipy
    meta = dict(git_head=head, protocol=os.path.basename(a.protocol),
                software=dict(python=platform.python_version(), numpy=numpy.__version__, pandas=pd.__version__,
                              scikit_learn=sklearn.__version__, scipy=scipy.__version__),
                evaluation_files=evals, n_listed_files=len(listed))
    lines = ["%s  %s  %d" % (h, k, n) for k, (h, n) in sorted(listed.items())]
    for lab, e in sorted(evals.items()): lines.append("%s  EVAL:%s:%s  %d" % (e["sha256"], lab, e["file"], e["bytes"]))
    body = "\n".join(lines) + "\n"; overall = hashlib.sha256(body.encode()).hexdigest()
    print(body); print("evaluation files:", json.dumps(evals, indent=1)); print("git HEAD:", head)
    print("overall SHA-256 of the hash list:", overall)
    if problems:
        print("\nPROBLEMS (--write refused):"); [print(" -", p) for p in problems]
    if not a.write:
        print("\nreport only; nothing written."); return 0 if not problems else 1
    if problems: return 1
    open(os.path.join(C, "FREEZE_HASHES_V2.txt"), "w").write(body)
    json.dump(dict(meta, overall_sha256_of_hash_list=overall), open(os.path.join(C, "FREEZE_META_V2.json"), "w"), indent=1)
    json.dump(profiles, open(os.path.join(C, "header_profiles_v2.json"), "w"), indent=1)
    print("\nwritten: FREEZE_HASHES_V2.txt, FREEZE_META_V2.json, header_profiles_v2.json")
    return 0

if __name__ == "__main__": sys.exit(main())
