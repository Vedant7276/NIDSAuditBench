import json, math, random, sys, os

def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - a) / d), min(1.0, (c + a) / d))

def auroc(pos, neg):
    if not pos or not neg:
        return None
    s = 0.0
    for p in pos:
        for q in neg:
            s += 1.0 if p > q else (0.5 if p == q else 0.0)
    return s / (len(pos) * len(neg))

def boot(items, n=2000, seed=0):
    rng = random.Random(seed); vals = []
    for _ in range(n):
        smp = [items[rng.randrange(len(items))] for _ in items]
        a = auroc([s for s, y in smp if y], [s for s, y in smp if not y])
        if a is not None:
            vals.append(a)
    if not vals:
        return None
    vals.sort()
    return (vals[int(0.025 * len(vals))], vals[max(int(0.975 * len(vals)) - 1, 0)])

def lt(a, b): return a is not None and a < b
def gt(a, b): return a is not None and a > b

def derive(r):
    dm, pm = r.get("delta_metrics", {}), r.get("perf_metrics", {})
    return {
        "C1": lt(dm.get("delta_macro_f1"), -0.15),
        "C2": lt(dm.get("delta_attack_recall"), -0.20),
        "C3": gt(dm.get("delta_fnr"), 0.20),
        "C4": gt(pm.get("dominant_class_rate"), 0.95),
        "C5": r.get("harness_zero_fill_pct", 0) > 30.0 and len(r.get("harness_high_importance_zero", [])) > 0,
        "E": bool(pm.get("error")),
    }

def conf(flags, y):
    tp = sum(f and l for f, l in zip(flags, y)); fn = sum((not f) and l for f, l in zip(flags, y))
    fp = sum(f and (not l) for f, l in zip(flags, y)); tn = sum((not f) and (not l) for f, l in zip(flags, y))
    return tp, fn, fp, tn

def report(title, y, flags, scores):
    tp, fn, fp, tn = conf(flags, y)
    pos = tp + fn; neg = fp + tn
    out = "  %-9s INVALID=%2d TP=%2d FN=%2d FP=%2d TN=%2d" % (title, sum(y), tp, fn, fp, tn)
    if pos:
        lo, hi = wilson(tp, pos); out += " det=%.3f [%.2f-%.2f]" % (tp / pos, lo, hi)
    if neg:
        lo, hi = wilson(fp, neg); out += " fa=%.3f [%.2f-%.2f]" % (fp / neg, lo, hi)
    a = auroc([s for s, l in zip(scores, y) if l], [s for s, l in zip(scores, y) if not l])
    if a is not None:
        ci = boot(list(zip(scores, y)))
        out += " AUROC=%.4f" % a + (" [%.3f-%.3f]" % ci if ci else "")
    print(out)

def load(d):
    j = json.load(open(os.path.join(d, "benchmark_results.json")))
    rows = [r for r in j["results"] if "error" not in r]
    errs = [r["fault_id"] for r in j["results"] if "error" in r]
    return rows, errs

def main(dirs):
    pooled = []
    for d in dirs:
        rows, errs = load(d)
        print("=== %s  (n=%d, run errors=%s)" % (os.path.basename(d.rstrip("/")), len(rows), errs))
        base = next((r for r in rows if r["fault_id"] in ("F00", "H00")), None)
        auc0 = base["perf_metrics"].get("roc_auc") if base else None
        print("  baseline ROC-AUC:", auc0)
        yd = [r["ground_truth_label"] == "INVALID_PIPELINE" for r in rows]
        fl = [r["auditor_verdict"] != "SAFE_FOR_INFERENCE" for r in rows]
        sc = [-r["auditor_pvs"] for r in rows]
        report("design", yd, fl, sc)
        pooled += list(zip(yd, fl, sc))
        if auc0 is not None and auc0 < 0.70:
            print("  OUTCOME ENDPOINT EXCLUDED by rule 4.2 (baseline ROC-AUC < 0.70)")
        else:
            yo = [any(derive(r).values()) for r in rows]
            report("outcome", yo, fl, sc)
        print("  fault  design  flags    PVS   verdict   zf_aud  zf_harness")
        for r in rows:
            f = "".join(k for k, v in derive(r).items() if v) or "-"
            print("  %-5s  %-6s  %-6s %.4f  %-8s  %6.2f  %6.2f" % (
                r["fault_id"], "I" if r["ground_truth_label"] == "INVALID_PIPELINE" else "V", f,
                r["auditor_pvs"], r["auditor_verdict"][:8], r.get("zero_fill_pct", 0), r.get("harness_zero_fill_pct", 0)))
    if len(dirs) > 1:
        print("=== POOLED design endpoint over %d runs" % len(dirs))
        report("pooled", [p[0] for p in pooled], [p[1] for p in pooled], [p[2] for p in pooled])

if __name__ == "__main__":
    main(sys.argv[1:])
