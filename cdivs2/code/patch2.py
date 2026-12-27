"""Patch 2 for cdivs2/code: harness2.py records inference errors (condition X) and the harness zero-fill fields
used by condition C5; analyze2.py gains the outcome section (C1-C5, X; protocol v1.6 Section 6, secondary).
Usage: python patch2.py   (run inside cdivs2/code; keeps .pre_patch2 backups; fails if text differs)"""
def sub(path, old, new):
    s = open(path).read(); assert s.count(old) == 1, (path, old[:60]); open(path + ".pre_patch2", "w").write(s)
    open(path, "w").write(s.replace(old, new))

H_OLD1 = '''    X = model_input(df_faulty)
    assert X.shape[1] == len(S.names)
    perf, probs = evaluate(model, mk, X, y, S.thr[mk])
'''
H_NEW1 = '''    X = model_input(df_faulty)
    assert X.shape[1] == len(S.names)
    try:
        perf, probs = evaluate(model, mk, X, y, S.thr[mk])
    except Exception as e:
        perf, probs = {"error": str(e)[:200], "n_total": int(len(y))}, None
    imp = np.asarray(model.feature_importances_)[:len(S.names)]
    top10 = [S.names[k] for k in np.argsort(-imp)[:10]]
    hz = list(info.get("h_zero", []))
'''
H_OLD2 = '''            "perf": perf, "validator": validator_inputs('''
H_NEW2 = '''            "harness_zero_fill_pct": round(100.0 * len(hz) / len(S.names), 2),
            "harness_high_importance_zero": [f for f in hz if f in top10],
            "perf": perf, "validator": validator_inputs('''
sub("harness2.py", H_OLD1, H_NEW1); sub("harness2.py", H_OLD2, H_NEW2)

A_OLD1 = '''def load(dirpath):'''
A_NEW1 = '''def outcome(r, base):
    """Outcome conditions as in analyze_v2.derive (first benchmark); X = inference raised an error."""
    p, b = r["perf"], base["perf"]
    if "error" in p or "error" in b:
        return {"C1": False, "C2": False, "C3": False, "C4": False, "C5": False, "X": True}
    return {"C1": p["macro_f1"] - b["macro_f1"] < -0.15,
            "C2": p["attack_recall"] - b["attack_recall"] < -0.20,
            "C3": p["fnr"] - b["fnr"] > 0.20,
            "C4": p["dominant_class_rate"] > 0.95,
            "C5": r["harness_zero_fill_pct"] > 30.0 and len(r["harness_high_importance_zero"]) > 0,
            "X": False}

def load(dirpath):'''
sub("analyze2.py", A_OLD1, A_NEW1)

A_OLD2 = '''    # bootstrap (cluster = configuration; five negative units)'''
A_NEW2 = '''    # outcome endpoint (secondary, descriptive): observation = configuration x file, eligible if the model's K00 ROC-AUC >= 0.70
    OBS = POS + ["K18", "K19"]
    for mk in ("M1", "M2"):
        for f in fnames:
            base = R[(f, mk, "K00", 42)][2]; auc0 = base["perf"].get("roc_auc")
            if auc0 is None or auc0 < 0.70:
                print("\\nOUTCOME %s %s: not eligible (correct-pipeline ROC-AUC %s < 0.70)" % (mk, f, auc0)); continue
            obs = [(k, 42) for k in OBS] + [("K00", 43), ("K00", 44)]
            lab = {o: outcome(R[(f, mk, o[0], o[1])][2], base) for o in obs}
            y = {o: any(lab[o].values()) for o in obs}
            print("\\nOUTCOME %s %s (K00 ROC-AUC %.3f): outcome-invalid %d of %d observations: %s" % (
                mk, f, auc0, sum(y.values()), len(obs), sorted(o[0] for o in obs if y[o])))
            print("  order faults:", {o[0]: [c for c, v in lab[o].items() if v] for o in obs if CATEGORY.get(o[0]) == "order"})
            for val in ("CDIVS", "CDIVS-noG", "R", "R+CDIVS"):
                fl = {o: R[(f, mk, o[0], o[1])][0][val] for o in obs}
                tp = sum(fl[o] and y[o] for o in obs); fn = sum((not fl[o]) and y[o] for o in obs)
                fp = sum(fl[o] and (not y[o]) for o in obs); tn = sum((not fl[o]) and (not y[o]) for o in obs)
                lo, hi = wilson(tp, tp + fn)
                print("  %-12s TP %2d FN %2d FP %2d TN %2d  detection %s" % (val, tp, fn, fp, tn,
                      ("%d/%d [%.2f,%.2f]" % (tp, tp + fn, lo, hi)) if tp + fn else "n/a"))
    # bootstrap (cluster = configuration; five negative units)'''
sub("analyze2.py", A_OLD2, A_NEW2)
print("patch2 applied")
