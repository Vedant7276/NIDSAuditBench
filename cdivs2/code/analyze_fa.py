"""False-alarm study: clean samples (K00, sample seeds 45-64) of both fresh files, all validators.
Imports the frozen analyze2 unchanged (flag definitions). Usage:
python3 analyze_fa.py --file Tue-20-02=DIR --file Wed-21-02=DIR --archive Tue-20-02=ARCH --archive Wed-21-02=ARCH --profiles P"""
import argparse, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze2
SEEDS = list(range(45, 65))
VALS = ["CDIVS", "CDIVS-noG", "R", "R-aligned", "R+CDIVS", "R+CDIVS-noG", "D", "S2"]

def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", action="append", required=True); ap.add_argument("--archive", action="append", required=True)
    ap.add_argument("--profiles", required=True)
    a = ap.parse_args()
    prof = json.load(open(a.profiles)); arch = dict(x.split("=", 1) for x in a.archive)
    cells, bad, files = {}, 0, []
    for item in a.file:
        fname, d = item.split("=", 1); files.append(fname)
        runs = analyze2.load(d); old = analyze2.load(arch[fname])
        for mk in analyze2.MODELS:
            k0, o = runs[(mk, "K00", 42, 0)], old[(mk, "K00", 42, 0)]
            same = k0["verdict"] == o["verdict"] and abs(k0["pvs"] - o["pvs"]) < 1e-9 and k0["validator"] == o["validator"]
            bad += (not same); print("reproduction check %s %s seed 42: %s" % (fname, mk, "OK" if same else "MISMATCH"))
            s2ref = k0["validator"]["allzero_cols"]
            for seed in SEEDS:
                r = runs[(mk, "K00", seed, 0)]; r["file"] = fname
                fl, _ = analyze2.flags(r, prof[fname], s2ref)
                cells.setdefault((fname, mk), []).append((fl, "G3_PREDICTION_COLLAPSE" in json.dumps(r),
                                                          r["perf"]["attack_recall"] < 0.01))
    if bad: sys.exit("STOP: reproduction check failed; no analysis is made")
    n = len(SEEDS) * len(files)
    for mk in analyze2.MODELS:
        print("\n== model %s: clean samples flagged (K00, seeds 45-64, files %s) ==" % (mk, ", ".join(files)))
        for v in VALS:
            per = [sum(c[0][v] for c in cells[(f, mk)]) for f in files]; k = sum(per); lo, hi = wilson(k, n)
            print("  %-12s %2d/%d [%.2f,%.2f]  per file %s" % (v, k, n, lo, hi, per))
        k = sum(c[0]["R+CDIVS"] and not c[0]["R"] for f in files for c in cells[(f, mk)]); lo, hi = wilson(k, n)
        print("  extra (flagged by R+CDIVS, not by R): %d/%d [%.2f,%.2f]" % (k, n, lo, hi))
        for f in files:
            cs = cells[(f, mk)]
            print("  %s: G3 fires %d/20; recall below 0.01 at the deployed threshold %d/20; both %d/20" % (
                  f, sum(c[1] for c in cs), sum(c[2] for c in cs), sum(c[1] and c[2] for c in cs)))

if __name__ == "__main__":
    main()
