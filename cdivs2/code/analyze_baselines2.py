"""Per-category summary of the baseline comparison. Usage:
python3 analyze_baselines2.py Tue-20-02=FILE.json Wed-21-02=FILE.json   (numpy and json only)"""
import json, math, os, sys
CATEGORY = {"K01": "order", "K02": "order", "K03": "order", "K04": "structure", "K05": "structure",
            "K06": "value", "K07": "value", "K08": "value", "K09": "value", "K10": "value", "K11": "value",
            "K12": "value", "K13": "semantic", "K16": "compound", "K17": "compound"}
VARIANTS = ["GE", "TFDV-default", "TFDV-tolerant", "TFDV-tol-domain"]
CTRL = ["K00_s42", "K00_s43", "K00_s44", "K19_s42"]

def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)

def main():
    R = {}
    for a in sys.argv[1:]:
        n, p = a.split("=", 1); R[n] = json.load(open(os.path.expanduser(p)))
    files = list(R)
    print("baseline comparison | files:", files)
    for v in VARIANTS:
        fl = lambda n, k: bool(R[n][k][v]["flag"])
        both = [k for k in CATEGORY if all(fl(n, k + "_s42") for n in files)]
        lo, hi = wilson(len(both), len(CATEGORY))
        fa = sum(fl(n, c) for n in files for c in CTRL)
        flo, fhi = wilson(fa, len(CTRL) * len(files))
        per = "  ".join("%s %d" % (n[:3], sum(fl(n, k + "_s42") for k in CATEGORY)) for n in files)
        print("\n%-16s detected on both files %2d/15 [%.2f,%.2f] | per file %s | controls flagged %d/%d [%.2f,%.2f]"
              % (v, len(both), lo, hi, per, fa, len(CTRL) * len(files), flo, fhi))
        for cat in ("order", "structure", "value", "semantic", "compound"):
            ks = [k for k in CATEGORY if CATEGORY[k] == cat]
            print("    %-10s n=%d  detected on both files %d  (%s)" % (cat, len(ks), sum(k in both for k in ks),
                  ",".join(k for k in ks if k in both)))
main()
