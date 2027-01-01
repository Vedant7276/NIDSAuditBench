"""Reverse direction (REV_Protocol v1.0, section 9): recall, ROC-AUC on the correct pipeline and whether G3 fires.
usage: python3 desc_rev.py --file NAME=DIR [--file NAME2=DIR2]"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze2
ap = argparse.ArgumentParser(); ap.add_argument("--file", action="append", required=True); a = ap.parse_args()
for item in a.file:
    name, d = item.split("=", 1); runs = analyze2.load(d)
    for mk in analyze2.MODELS:
        for seed in (42, 43, 44):
            r = runs[(mk, "K00", seed, 0)]; p = r["perf"]
            print("%s %s K00 seed %d: threshold %s%%, attack recall %.4f, ROC-AUC %.4f, G3 fires %s, verdict %s, PVS %.3f" % (
                  name, mk, seed, p["threshold_pct"], p["attack_recall"], p["roc_auc"],
                  "G3_PREDICTION_COLLAPSE" in json.dumps(r), r["verdict"], r["pvs"]))
