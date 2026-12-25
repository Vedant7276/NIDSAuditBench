import glob, json
from sklearn.metrics import roc_auc_score

def lt(v, t): return v is not None and v < t
def gt(v, t): return v is not None and v > t

def derive(r):
    dm, pm = r["delta_metrics"], r["perf_metrics"]
    return {
        "C1": lt(dm.get("delta_macro_f1"), -0.15),
        "C2": lt(dm.get("delta_attack_recall"), -0.20),
        "C3": gt(dm.get("delta_fnr"), 0.20),
        "C4": gt(pm.get("dominant_class_rate"), 0.95),
        "C5": r["harness_zero_fill_pct"] > 30.0 and len(r["harness_high_importance_zero"]) > 0,
        "E":  bool(pm.get("error")),
    }

def score_fns():
    return {
      "schema_avg":      lambda r: r["S_schema"],
      "schema+order":    lambda r: (0.25*r["S_schema"] + 0.20*r["S_order"]) / 0.45,
      "unweighted":      lambda r: (r["S_schema"]+r["S_order"]+r["S_preprocessing"]+r["S_quality"]+r["S_degeneracy"]) / 5,
      "PVS_no_override": lambda r: r["auditor_pvs"],
    }

def conf(flags, y):
    tp = sum(f and l for f, l in zip(flags, y)); fn = sum((not f) and l for f, l in zip(flags, y))
    fp = sum(f and (not l) for f, l in zip(flags, y)); tn = sum((not f) and (not l) for f, l in zip(flags, y))
    return tp, fn, fp, tn

def line(name, flags, y, auc=None):
    tp, fn, fp, tn = conf(flags, y)
    a = f" AUROC={auc}" if auc is not None else ""
    print(f"  {name:22} INVALID={sum(y):2} TP={tp:2} FN={fn:2} FP={fp:2} TN={tn:2} det={tp/max(tp+fn,1):.3f} fpr={fp/max(fp+tn,1):.3f}{a}")

for path in sorted(glob.glob("out_full_*/**/benchmark_results.json", recursive=True)):
    rows = json.load(open(path))["results"]
    day = path.split("/")[0]
    conds = [derive(r) for r in rows]
    y_all  = [any(c.values()) for c in conds]
    y_perf = [any(c[k] for k in ("C1","C2","C3","C4")) for c in conds]
    y_str  = [c["C5"] or c["E"] for c in conds]
    flag   = [r["auditor_verdict"] != "SAFE_FOR_INFERENCE" for r in rows]
    base   = rows[0]["perf_metrics"].get("roc_auc")
    print(f"\n=== {day}  n={len(rows)}  F00 AUC={base} ===")
    auc = round(roc_auc_score(y_all, [-r["auditor_pvs"] for r in rows]), 4) if 0 < sum(y_all) < len(y_all) else "n/a"
    line("Combined (C1-C5,E)", flag, y_all, auc)
    line("Performance (C1-C4)", flag, y_perf)
    line("Structural/failure (C5,E)", flag, y_str)
    indep = [i for i, c in enumerate(conds) if y_perf[i] and not c["C5"] and not c["E"]]
    print(f"  C1-C4-positive with C5,E False: {len(indep)}; flagged: {sum(flag[i] for i in indep)}")
    print("  -- comparators (flag if score < 0.80), combined labels --")
    for name, f_ in score_fns().items():
        s = [f_(r) for r in rows]
        line(name, [v < 0.80 for v in s], y_all, round(roc_auc_score(y_all, [-v for v in s]), 4) if 0 < sum(y_all) < len(y_all) else "n/a")
    line("full_CDIVS", flag, y_all)
    print("  fault  label  conds     PVS    verdict   wrs")
    for r, c, lab in zip(rows, conds, y_all):
        tags = "".join(k if k == "E" else k[1] for k, v in c.items() if v) or "-"
        print(f"  {r['fault_id']:5} {'INVAL' if lab else 'VALID'}  {tags:8} {r['auditor_pvs']:.4f} {r['auditor_verdict'][:7]:8} {r['weighted_risk_score']:.4f}")
