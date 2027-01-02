"""Summary of the stronger baseline round. Usage:
python3 analyze_baselines3.py Tue-20-02=FILE.json Wed-21-02=FILE.json   (json and math only)"""
import json, math, os, sys
CATEGORY = {"K01": "order", "K02": "order", "K03": "order", "K04": "structure", "K05": "structure",
            "K06": "value", "K07": "value", "K08": "value", "K09": "value", "K10": "value", "K11": "value",
            "K12": "value", "K13": "semantic", "K16": "compound", "K17": "compound"}
CTRL = ["K00_s42", "K00_s43", "K00_s44", "K19_s42"]

def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)

def main():
    R = {}
    dev = None
    for a in sys.argv[1:]:
        n, p = a.split("=", 1)
        if n == "dev":
            dev = json.load(open(os.path.expanduser(p)))
        else:
            R[n] = json.load(open(os.path.expanduser(p)))
    files = list(R)
    variants = list(R[files[0]]["K00_s42"].keys())
    cal = []
    if dev is not None:
        for fam in ("GE-full-", "TFDV-full-", "TFDV-drift-only-"):
            vs = sorted((v for v in variants if v.startswith(fam)), key=lambda v: float(v[len(fam):]))
            ok = [v for v in vs if not any(dev[c][v]["flag"] for c in CTRL)]
            print("calibration on Wed-14-02 (0 of 4 clean frames flagged): %s -> %s" % (fam[:-1], ok[0] if ok else "none"))
            cal += ok[:1]
    print("stronger baseline comparison | files:", files)
    comp = 0
    for v in variants:
        fl = lambda n, k: bool(R[n][k][v]["flag"])
        both = [k for k in CATEGORY if all(fl(n, k + "_s42") for n in files)]
        lo, hi = wilson(len(both), len(CATEGORY))
        fa = sum(fl(n, c) for n in files for c in CTRL)
        flo, fhi = wilson(fa, len(CTRL) * len(files))
        per = "  ".join("%s %d" % (n[:3], sum(fl(n, k + "_s42") for k in CATEGORY)) for n in files)
        ok = len(both) >= 10 and fa == 0
        comp += ok
        print("\n%-22s%s detected on both files %2d/15 [%.2f,%.2f] | per file %s | controls flagged %d/%d [%.2f,%.2f] | competitive %s"
              % (v, " (calibrated)" if v in cal else "", len(both), lo, hi, per, fa, len(CTRL) * len(files), flo, fhi, ok))
        for cat in ("order", "structure", "value", "semantic", "compound"):
            ks = [k for k in CATEGORY if CATEGORY[k] == cat]
            print("    %-10s n=%d  detected on both files %d  (%s)" % (cat, len(ks), sum(k in both for k in ks),
                  ",".join(k for k in ks if k in both)))
    print("\ncompetitive variants (>=10 of 15 detected on both files and 0 of 8 control observations flagged): %d of %d" % (comp, len(variants)))
main()
