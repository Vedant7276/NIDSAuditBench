"""Compare schema-only (S), schema+range (R) and schema+range+drift (D) validators
with CDIVS on the same configurations and labels. Specifications are fixed in
advance; the sensitivity grids are reported in full, none is selected."""
import json, os, math, csv
B = os.path.expanduser("~/nids_audit_bundle_v2")

def wilson(k, n, z=1.96):
    if n == 0: return (float("nan"),) * 2
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h

def S_flag(r): return bool(r["missing"] or r["dups"] or r["extras"] or r["nonnumeric"])
def R_flag(r, t):
    nf = [x for x in r["nonfinite_rate"] if x is not None]
    oo = [x for x in r["oor_rate"] if x is not None]
    return S_flag(r) or any(x > 0.01 for x in nf) or any(x > t for x in oo)
def D_flag(r, k, fr):
    ks = [x for x in r["ks"] if x is not None]
    return R_flag(r, 0.05) or sum(x > k for x in ks) >= math.ceil(fr * 78)

PRIMARY = [("S  schema-only", lambda r: S_flag(r)),
           ("R  schema+range", lambda r: R_flag(r, 0.05)),
           ("D  schema+range+drift", lambda r: D_flag(r, 0.30, 0.10))]
GRID = [("R oor>%g%%" % (100 * t), (lambda t: lambda r: R_flag(r, t))(t)) for t in (0.01, 0.05, 0.20)] + \
       [("D KS>%g share>=%g%%" % (k, 100 * f), (lambda k, f: lambda r: D_flag(r, k, f))(k, f))
        for k in (0.2, 0.3, 0.5) for f in (0.05, 0.10, 0.25)]

def counts(rows, name, key):
    tp = sum(1 for x in rows if x[key] and x["f"][name])
    fn = sum(1 for x in rows if x[key] and not x["f"][name])
    fp = sum(1 for x in rows if x[key] is False and x["f"][name])
    tn = sum(1 for x in rows if x[key] is False and not x["f"][name])
    return tp, fn, fp, tn

def line(name, c):
    tp, fn, fp, tn = c
    lo, hi = wilson(tp, tp + fn)
    return "  %-26s det %2d/%2d = %5.1f%% (%2.0f-%2.0f) | false alarms %2d/%2d" % (
        name, tp, tp + fn, 100 * tp / max(tp + fn, 1), 100 * lo, 100 * hi, fp, fp + tn)

# ---------------- development
led = {(r["day"], r["fault_id"]): r for r in csv.DictReader(open(B + "/results/ledger_v2.csv"))}
print("=== DEVELOPMENT (design labels as in the paper; N02 valid)")
for day in ("Wednesday-14-02", "Thursday-15-02", "Friday-16-02"):
    stats = json.load(open("%s/results/baselines/dev_%s.json" % (B, day)))
    rows = []
    for r in stats:
        L = led[(day, r["fault_id"])]
        f = {n: fn(r) for n, fn in PRIMARY + GRID}
        f["CDIVS"] = L["verdict"] != "SAFE_FOR_INFERENCE"
        rows.append(dict(id=r["fault_id"], design=L["design_label"] == "INVALID_PIPELINE",
                         outcome=bool(int(L["outcome_invalid"])), f=f))
    f00 = next(x for x in rows if x["id"] == "F00")
    print("\n%s | correct pipeline flagged by: %s" % (day, [n for n in f00["f"] if f00["f"][n] and n in dict(PRIMARY) or (n == "CDIVS" and f00["f"][n])]))
    print(" design endpoint")
    for n, _ in PRIMARY: print(line(n, counts(rows, n, "design")))
    print(line("CDIVS", counts(rows, "CDIVS", "design")))
    print(" outcome endpoint")
    for n, _ in PRIMARY: print(line(n, counts(rows, n, "outcome")))
    print(line("CDIVS", counts(rows, "CDIVS", "outcome")))
    inv = [x for x in rows if x["design"]]
    for n, _ in PRIMARY:
        print("  design-invalid caught by CDIVS only vs %-22s: %s | by %s only: %s" % (
            n, [x["id"] for x in inv if x["f"]["CDIVS"] and not x["f"][n]], n.split()[0],
            [x["id"] for x in inv if x["f"][n] and not x["f"]["CDIVS"]]))
    print(" sensitivity (design det / false alarms)")
    for n, _ in GRID:
        tp, fn, fp, tn = counts(rows, n, "design")
        print("   %-24s %2d/%2d  FA %d/%d" % (n, tp, tp + fn, fp, fp + tn))

# ---------------- held-out (design endpoint only)
print("\n=== HELD-OUT (design endpoint only; report-only)")
pooled = {v: [] for v in ("v1", "v2")}
for tag in ("Fri0203", "Thu0103"):
    stats = json.load(open("%s/results/baselines/heldout_%s.json" % (B, tag)))
    for v in ("v1", "v2"):
        res = {r["fault_id"]: r for r in json.load(open("%s/results_heldout_run2/%s_%s/benchmark_results.json" % (B, v, tag)))["results"] if "error" not in r}
        rows = []
        for r in stats:
            f = {n: fn(r) for n, fn in PRIMARY}
            f["CDIVS"] = res[r["fault_id"]]["auditor_verdict"] != "SAFE_FOR_INFERENCE"
            rows.append(dict(id=r["fault_id"], design=r["label"] == "INVALID_PIPELINE", f=f))
        pooled[v] += rows
        print("\n%s %s" % (tag, v))
        for n in [p[0] for p in PRIMARY] + ["CDIVS"]: print(line(n, counts(rows, n, "design")))
        inv = [x for x in rows if x["design"]]
        for n, _ in PRIMARY:
            print("  caught by CDIVS only vs %-22s: %s | by %s only: %s" % (
                n, [x["id"] for x in inv if x["f"]["CDIVS"] and not x["f"][n]], n.split()[0],
                [x["id"] for x in inv if x["f"][n] and not x["f"]["CDIVS"]]))
for v in ("v1", "v2"):
    print("\nPOOLED held-out, CDIVS %s (16 pairs = 8 configurations x 2 files, not independent)" % v)
    for n in [p[0] for p in PRIMARY] + ["CDIVS"]: print(line(n, counts(pooled[v], n, "design")))
