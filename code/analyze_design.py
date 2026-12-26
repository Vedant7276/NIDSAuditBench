import csv, glob, json
from sklearn.metrics import roc_auc_score
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "analyze_v2.py")).read().split("for path in sorted")[0])   # reuse derive/conf helpers

# Section IV-B: N02 (row order) was first labelled invalid, but its output is
# identical to F00 in every ledger column, so it is design-valid.
RELABEL = {"N02": "VALID_PIPELINE"}
def design(r):
    return RELABEL.get(r["fault_id"], r["ground_truth_label"])

days, ledger = {}, []
for path in sorted(glob.glob("out_full_*/**/benchmark_results.json", recursive=True)):
    rows = json.load(open(path))["results"]
    day = path.split("/")[0].replace("out_full_", "")
    days[day] = rows
    for r in rows:
        c = derive(r)
        pm = r["perf_metrics"]
        ledger.append({
            "day": day, "fault_id": r["fault_id"], "design_label": design(r), "design_label_original": r["ground_truth_label"],
            **{k: int(v) for k, v in c.items()},
            "outcome_invalid": int(any(c.values())),
            "pvs": r["auditor_pvs"], "S_schema": r["S_schema"], "S_order": r["S_order"],
            "S_preprocessing": r["S_preprocessing"], "S_quality": r["S_quality"],
            "S_degeneracy": r["S_degeneracy"], "wrs": r["weighted_risk_score"],
            "zero_fill_pct": r["zero_fill_pct"], "verdict": r["auditor_verdict"],
            "macro_f1": pm.get("macro_f1"), "attack_recall": pm.get("attack_recall"),
            "roc_auc": pm.get("roc_auc"), "error": pm.get("error", "")[:60],
        })

with open("ledger_v2.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(ledger[0].keys())); w.writeheader(); w.writerows(ledger)

print("DESIGN endpoint (stored label, N02 relabelled valid) per day")
for day, rows in days.items():
    yd = [design(r) == "INVALID_PIPELINE" for r in rows]
    fl = [r["auditor_verdict"] != "SAFE_FOR_INFERENCE" for r in rows]
    tp, fn, fp, tn = conf(fl, yd)
    auc = round(roc_auc_score(yd, [-r["auditor_pvs"] for r in rows]), 4)
    missed = [r["fault_id"] for r, f_, y_ in zip(rows, fl, yd) if y_ and not f_]
    print(f"  {day:16} INVALID={sum(yd)} TP={tp} FN={fn} FP={fp} TN={tn} det={tp/(tp+fn):.3f} fpr={fp/(fp+tn):.3f} AUROC={auc} missed={missed}")

print("\nDESIGN endpoint sensitivity (stricter labels)")
for name, extra in [("F05,F07,F08 invalid", {"F05", "F07", "F08"}),
                    ("F05-F08 invalid", {"F05", "F06", "F07", "F08"})]:
    for day, rows in days.items():
        yd = [design(r) == "INVALID_PIPELINE" or r["fault_id"] in extra for r in rows]
        fl = [r["auditor_verdict"] != "SAFE_FOR_INFERENCE" for r in rows]
        tp, fn, fp, tn = conf(fl, yd)
        print(f"  {name:22} {day:16} det={tp}/{tp+fn} fa={fp}/{fp+tn}")

print("\nVerdict stability across days (S=SAFE C=CAUTION U=UNSAFE)")
ids = [r["fault_id"] for r in next(iter(days.values()))]
print("  fault " + " ".join(f"{d[:9]:>9}" for d in days))
for i, fid in enumerate(ids):
    print(f"  {fid:5} " + " ".join(f"{list(days.values())[j][i]['auditor_verdict'][0]:>9}" for j in range(len(days))))
print("\nwrote ledger_v2.csv with", len(ledger), "rows")
