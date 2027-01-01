"""Reverse direction (REV_Protocol v1.0, sections 3 and 7): inverted mapping manifest and feature list.
usage: python3 build_rev_artifacts.py --out DIR [--mapping FORWARD_MANIFEST] [--check-csv NAME=PATH ...]
Reads only the forward mapping manifest and, for checks, the header row of each --check-csv file."""
import argparse, json, os, hashlib
import pandas as pd
DEF = os.path.expanduser("~/Desktop/Desktop/ICTDS 2/research_archive/NIDSAuditBench-Phase2-20261002/"
                         "cicids2017_ids2018_mapping_manifest.json")
ap = argparse.ArgumentParser()
ap.add_argument("--mapping", default=DEF); ap.add_argument("--out", required=True)
ap.add_argument("--check-csv", action="append", default=[])
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
m = json.load(open(a.mapping)); E = m["mapping_entries"]
rev, names, dup = [], [], []
for e in E:
    if e.get("mapping_type") == "renamed_duplicate":
        dup.append(e["source_feature"]); continue
    rev.append({"source_feature": e["target_feature"], "target_feature": e["source_feature"],
                "mapping_type": e["mapping_type"],
                "semantic_equivalence_confirmed": e.get("semantic_equivalence_confirmed", True),
                "zero_fill_risk": e.get("zero_fill_risk", "none")})
    names.append(e["target_feature"])
assert len(E) == 78 and len(dup) == 1 and len(names) == 77 == len(set(names)), (len(E), len(dup), len(names))
fwd = {(e["source_feature"], e["target_feature"]) for e in E if e.get("mapping_type") != "renamed_duplicate"}
back = {(e["target_feature"], e["source_feature"]) for e in rev}
assert fwd == back, "check (a) failed: reverse entries are not the swapped forward entries"
print("check (a) OK: %d entries swapped, 1 renamed_duplicate dropped (%s)" % (len(rev), dup[0]))
out = {k: v for k, v in m.items() if k not in ("mapping_entries", "manifest_sha256")}
out.update({"manifest_id": "reverse_" + str(m.get("manifest_id", "")),
            "source_dataset": m.get("target_dataset"), "target_dataset": m.get("source_dataset"),
            "source_collector": m.get("target_collector"), "target_collector": m.get("source_collector"),
            "n_source_features": len(rev), "n_exact_matches": sum(e["mapping_type"] == "exact" for e in rev),
            "n_renamed_matches": sum(e["mapping_type"] != "exact" for e in rev), "n_missing": 0,
            "ids2018_only_columns": dup,  # key name kept for the unchanged auditor; it lists the 2017-only column
            "mapping_entries": rev})
out["manifest_sha256"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()
json.dump(out, open(os.path.join(a.out, "mapping_rev.json"), "w"), indent=1)
feat = {"n_features": 77, "feature_names": names, "feature_order_hash_sha256": hashlib.sha256("|".join(names).encode()).hexdigest(),
        "dropped_2017_column": dup, "note": "hash of the names joined by |"}
json.dump(feat, open(os.path.join(a.out, "features_rev.json"), "w"), indent=1)
print("wrote mapping_rev.json and features_rev.json; feature order hash", feat["feature_order_hash_sha256"][:12])
ren = {e["target_feature"]: e["source_feature"] for e in rev if e["target_feature"] != e["source_feature"]}
for item in a.check_csv:
    nm, path = item.split("=", 1)
    hdr = list(pd.read_csv(path, nrows=0, encoding="utf-8", encoding_errors="replace").columns.str.strip())
    h2 = [ren.get(c, c) for c in hdr]
    extra = sorted(set(h2) - set(names)); missing = sorted(set(names) - set(h2))
    ok = (not missing) and extra == sorted(dup + ["Label"]) and len(h2) == len(set(h2))
    print("check (b) %s: %s; columns %d; missing %s; extra %s" % (nm, "OK" if ok else "FAILED", len(hdr), missing, extra))
    if not ok: raise SystemExit("STOP: check (b) failed for " + nm)
