"""Recompute verdicts with the model-querying penalties (G3, G4) removed.
Thresholds, weights and the zero-fill override are unchanged. Stored scores
are adjusted arithmetically; the only row where the score floor hid part of
the penalty is F17 (G1 + G2 remain), handled explicitly and asserted."""
import glob, json, re, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "analyze_v2.py")).read().split("for path in sorted")[0])  # derive, conf

def tier(p): return "SAFE" if p >= 0.80 else ("CAUTION" if p >= 0.50 else "UNSAFE")
RELABEL = {"N02": "VALID_PIPELINE"}

def removed_verdict(r):
    t = json.dumps(r)
    g1 = "G1_LOW_UNIQUE_INPUT_RATIO" in t
    g2 = "G2_FEATURE_VARIANCE_COLLAPSE" in t
    g3 = "G3_PREDICTION_COLLAPSE" in t
    g4 = "G4_PROBABILITY_COLLAPSE" in t
    pvs, v, sdeg = r["auditor_pvs"], r["auditor_verdict"], r["S_degeneracy"]
    if not (g3 or g4):
        return v, pvs
    if sdeg <= 0.0001:                       # floor hit: rebuild from G1 and G2
        n0 = re.findall(r"(\d+) features have near-zero variance", t)
        assert r["fault_id"] == "F17" and g1 and g2 and n0 == ["78"], (r["fault_id"], g1, g2, n0)
        new_s = 1.0 - 0.20 - 0.40
    else:
        new_s = sdeg + 0.40 * g3 + 0.30 * g4
        assert new_s <= 1.0001, r["fault_id"]
    new = pvs + 0.15 * (new_s - sdeg)
    override = v.startswith("UNSAFE") and pvs >= 0.50
    return ("UNSAFE" if override else tier(new)), new

def evaluate(title, groups, outcome):
    print("\n==", title)
    for name, rows in groups:
        for mode in ("kept", "removed"):
            fl, yd, yo, lost = [], [], [], []
            for r in rows:
                v0 = not r["auditor_verdict"].startswith("SAFE")
                v1 = (not removed_verdict(r)[0].startswith("SAFE")) if mode == "removed" else v0
                fl.append(v1)
                if mode == "removed" and v0 and not v1: lost.append(r["fault_id"])
                yd.append(RELABEL.get(r["fault_id"], r["ground_truth_label"]) == "INVALID_PIPELINE")
                if outcome: yo.append(any(derive(r).values()))
            d = conf(fl, yd)
            line = f"  {name:22} {mode:8} design TP={d[0]} FN={d[1]} FP={d[2]} TN={d[3]}"
            if outcome:
                o = conf(fl, yo); line += f" | outcome TP={o[0]} FN={o[1]} FP={o[2]} TN={o[3]}"
            if lost: line += f" | lost={lost}"
            print(line)

dev = []
for path in sorted(glob.glob("out_full_*/**/benchmark_results.json", recursive=True)):
    dev.append((path.split("/")[0].replace("out_full_", ""), json.load(open(path))["results"]))
evaluate("DEVELOPMENT (N02 relabelled valid)", dev, True)

held = []
for d in sorted(glob.glob("../results_heldout_run2/v[12]_*[0-9]")):
    if d.endswith(("_s43", "_s44")): continue
    rows = [r for r in json.load(open(os.path.join(d, "benchmark_results.json")))["results"] if "error" not in r]
    held.append((os.path.basename(d), rows))
evaluate("HELD-OUT design endpoint", held, False)
