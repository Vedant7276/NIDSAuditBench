"""Exploratory additions to analyze_baselines.py (no re-run needed):
S2 = contract schema validator: flags when the set of absent/all-zero features
differs from the correct pipeline's set (harness_zero_filled lists).
Also post-hoc union rows. Union rows are exploratory, not pre-specified."""
import json, glob, os, math, csv
B = os.path.expanduser("~/nids_audit_bundle_v2")
def wilson(k, n, z=1.96):
    if n == 0: return (float("nan"),) * 2
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h
def R_flag(r, t=0.05):
    S = bool(r["missing"] or r["dups"] or r["extras"] or r["nonnumeric"])
    nf = [x for x in r["nonfinite_rate"] if x is not None]
    oo = [x for x in r["oor_rate"] if x is not None]
    return S or any(x > 0.01 for x in nf) or any(x > t for x in oo)
def show(name, rows, key):
    tp = sum(1 for x in rows if x[key] and x["f"][name]); fn = sum(1 for x in rows if x[key] and not x["f"][name])
    fp = sum(1 for x in rows if x[key] is False and x["f"][name]); tn = sum(1 for x in rows if x[key] is False and not x["f"][name])
    lo, hi = wilson(tp, tp + fn)
    print("  %-14s det %2d/%2d = %5.1f%% (%2.0f-%2.0f) | false alarms %2d/%2d" % (name, tp, tp + fn, 100 * tp / max(tp + fn, 1), 100 * lo, 100 * hi, fp, fp + tn))
NAMES = ["S2 contract", "R", "CDIVS", "R or CDIVS", "R or S2"]
def build(stats, zsets, cdivs, labels):
    base = zsets["F00"] if "F00" in zsets else zsets["H00"]
    rows = []
    for r in stats:
        fid = r["fault_id"]
        f = {"S2 contract": zsets[fid] != base, "R": R_flag(r), "CDIVS": cdivs[fid]}
        f["R or CDIVS"] = f["R"] or f["CDIVS"]; f["R or S2"] = f["R"] or f["S2 contract"]
        rows.append(dict(id=fid, f=f, **labels(r)))
    return rows

led = {(r["day"], r["fault_id"]): r for r in csv.DictReader(open(B + "/results/ledger_v2.csv"))}
print("=== DEVELOPMENT (exploratory additions)")
for day in ("Wednesday-14-02", "Thursday-15-02", "Friday-16-02"):
    stats = json.load(open("%s/results/baselines/dev_%s.json" % (B, day)))
    path = glob.glob("%s/results/out_full_%s/**/benchmark_results.json" % (B, day), recursive=True)
    assert len(path) == 1, path
    res = {r["fault_id"]: r for r in json.load(open(path[0]))["results"]}
    z = {k: frozenset(v.get("harness_zero_filled", [])) for k, v in res.items()}
    cd = {k: led[(day, k)]["verdict"] != "SAFE_FOR_INFERENCE" for k in z}
    rows = build(stats, z, cd, lambda r: dict(design=led[(day, r["fault_id"])]["design_label"] == "INVALID_PIPELINE",
                                               outcome=bool(int(led[(day, r["fault_id"])]["outcome_invalid"]))))
    print("\n%s | design endpoint" % day)
    for n in NAMES: show(n, rows, "design")
    print(" outcome endpoint")
    for n in NAMES: show(n, rows, "outcome")
    inv = [x for x in rows if x["design"]]
    print("  missed by R or CDIVS:", [x["id"] for x in inv if not x["f"]["R or CDIVS"]])

print("\n=== HELD-OUT (exploratory, report-only)")
pooled = {"v1": [], "v2": []}
for tag in ("Fri0203", "Thu0103"):
    stats = json.load(open("%s/results/baselines/heldout_%s.json" % (B, tag)))
    for v in ("v1", "v2"):
        res = {r["fault_id"]: r for r in json.load(open("%s/results_heldout_run2/%s_%s/benchmark_results.json" % (B, v, tag)))["results"] if "error" not in r}
        z = {k: frozenset(x.get("harness_zero_filled", [])) for k, x in res.items()}
        cd = {k: x["auditor_verdict"] != "SAFE_FOR_INFERENCE" for k, x in res.items()}
        rows = build(stats, z, cd, lambda r: dict(design=r["label"] == "INVALID_PIPELINE"))
        pooled[v] += rows
for v in ("v1", "v2"):
    print("\nPOOLED %s (16 pairs = 8 configurations x 2 files, not independent)" % v)
    for n in NAMES: show(n, pooled[v], "design")
