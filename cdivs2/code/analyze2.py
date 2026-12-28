"""CDIVS 2.0 frozen analysis (protocol v1.6, Sections 3 and 6). Reads the result JSONs of
harness2.py for the two evaluation files; computes validator flags, the design endpoint,
Wilson intervals, cluster-bootstrap intervals and the primary endpoint.
Not implemented here (reported separately once the outcome code is frozen): outcome conditions C1-C5, X.
usage: python analyze2.py --file NAME=DIR --file NAME2=DIR2 [--profiles header_profiles.json | --profile-from-k00]
       ; --profile-from-k00 is for development dry runs only."""
import argparse, glob, json, math, os, re
import numpy as np

CATEGORY = {"K01": "order", "K02": "order", "K03": "order", "K04": "structure", "K05": "structure",
            "K06": "value", "K07": "value", "K08": "value", "K09": "value", "K10": "value", "K11": "value",
            "K12": "value", "K13": "semantic", "K16": "compound", "K17": "compound"}
POS = sorted(CATEGORY)                      # the 15 file-visible design-invalid configurations
PIPE = ["K14", "K15"]                        # pipeline faults: reported, excluded from the primary endpoint
VALIDATORS = ["CDIVS", "CDIVS-noG", "R", "R-aligned", "R+CDIVS", "R+CDIVS-noG", "D", "S2"]
N_FEAT = 78
MODELS = ("M1", "M2", "M3")        # M2 carries the primary endpoint; M1 and M3 are secondary

def wilson(k, n, z=1.959964):
    if n == 0: return (float("nan"), float("nan"))
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))

def tier(p): return "SAFE" if p >= 0.80 else ("CAUTION" if p >= 0.50 else "UNSAFE")

def removed_pvs(r):
    """PVS and verdict with G3 and G4 penalties removed (same arithmetic as ablate_check_g.py)."""
    t = json.dumps(r)
    g1 = "G1_LOW_UNIQUE_INPUT_RATIO" in t; g2 = "G2_FEATURE_VARIANCE_COLLAPSE" in t
    g3 = "G3_PREDICTION_COLLAPSE" in t; g4 = "G4_PROBABILITY_COLLAPSE" in t
    pvs, v, sdeg = r["pvs"], r["verdict"], r["S"]["S_degeneracy"]
    if not (g3 or g4): return v, pvs
    if sdeg <= 0.0001:                                   # floor hit: rebuild from G1 and G2
        n0 = re.findall(r"(\d+) features have near-zero variance", t)
        assert n0 or not g2, ("floor row without parsable G2 count", r["fault"], r["file"])
        pen2 = min(0.40, int(n0[0]) / N_FEAT) if (g2 and n0) else 0.0
        new_s = 1.0 - 0.20 * g1 - pen2
    else:
        new_s = sdeg + 0.40 * g3 + 0.30 * g4
        assert new_s <= 1.0001, (r["fault"], r["file"])
    new = pvs + 0.15 * (new_s - sdeg)
    override = v.startswith("UNSAFE") and pvs >= 0.50
    return ("UNSAFE" if override else ("%s" % tier(new))), new

def s_R(v, profile):
    if v["raw_nonnumeric_count"] > 0 or sorted(v["post_mapping_header"]) != sorted(profile): return float("inf")
    n = v["n_rows"]
    nf = max(c / n for c in v["nonfinite_count"]) / 0.01
    oor = 0.0
    for o, f in zip(v["out_of_range_count"], v["finite_count"]):
        oor = max(oor, (o / f) / 0.05 if f > 0 else 0.0)
    return max(nf, oor)

def flags(r, profile, s2_ref):
    v = r["validator"]; n = v["n_rows"]; out = {}
    sv, pv_noG = removed_pvs(r)
    out["CDIVS"] = (r["verdict"] != "SAFE_FOR_INFERENCE"); out["CDIVS-noG"] = not sv.startswith("SAFE")
    sR = s_R(v, profile); out["R"] = sR > 1
    # R-aligned: schema rule on the aligned frame (names), range rules by name
    names_ok = sorted(v["frame_columns"]) == sorted(set(v["frame_columns"])) and len(v["frame_columns"]) == N_FEAT
    nf_pos = dict(zip(v["frame_columns"], [c / n for c in v["nonfinite_count"]]))
    ra = (not names_ok) or max(nf_pos.values()) > 0.01
    for o, f in zip(v["out_of_range_count_byname"], v["finite_count_byname"]):
        if f and o is not None and o / f > 0.05: ra = True
    out["R-aligned"] = ra
    out["R+CDIVS"] = out["R"] or out["CDIVS"]; out["R+CDIVS-noG"] = out["R"] or out["CDIVS-noG"]
    drift = sum(1 for k in v["ks_byname"] if k is not None and k > 0.30)
    out["D"] = ra or drift >= 0.10 * N_FEAT
    out["S2"] = set(v["allzero_cols"]) != set(s2_ref)
    scores = {"CDIVS": -r["pvs"], "CDIVS-noG": -pv_noG, "R": sR}
    return out, scores

def outcome(r, base):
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

def load(dirpath):
    runs = {}
    for p in glob.glob(os.path.join(dirpath, "M*_K*_s*.json")):
        r = json.load(open(p)); runs[(r["model"], r["fault"], r["sample_seed"], r.get("rep", 0))] = r
    return runs

def auroc(pos, neg):
    if not pos or not neg: return float("nan")
    s = 0.0
    for a in pos:
        for b in neg: s += 1.0 if a > b else (0.5 if a == b else 0.0)
    return s / (len(pos) * len(neg))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", action="append", required=True)
    ap.add_argument("--profiles"); ap.add_argument("--profile-from-k00", action="store_true")
    ap.add_argument("--reps", type=int, default=2000); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    files = [tuple(x.split("=", 1)) for x in a.file]; assert len(files) == 2, "exactly two evaluation files"
    prof = json.load(open(a.profiles)) if a.profiles else {}
    R = {}                                            # (file, model, kid, seed) -> (flags, scores, run), replication 0
    RR = {}                                           # (file, model, kid, rep) -> same, replications 1 and 2
    for fname, d in files:
        runs = load(d)
        for mk in MODELS:
            k0 = runs[(mk, "K00", 42, 0)]
            profile = k0["validator"]["post_mapping_header"] if a.profile_from_k00 else prof[fname]
            s2ref = k0["validator"]["allzero_cols"]
            for (m, kid, seed, rep), r in runs.items():
                if m != mk: continue
                r["file"] = fname
                if rep == 0: R[(fname, m, kid, seed)] = (*flags(r, profile, s2ref), r)
                else: RR[(fname, m, kid, rep)] = (*flags(r, profile, s2ref), r)
    fnames = [f for f, _ in files]
    ctrl = [("K00", 42), ("K00", 43), ("K00", 44), ("K19", 42)]
    print("CDIVS 2.0 analysis | files:", fnames, "| profile source:", "K00 (dev dry run only)" if a.profile_from_k00 else a.profiles)
    for mk in MODELS:
        print("\n================ model %s ================" % mk)
        print("%-12s %-9s %-9s %-9s %-9s %-14s %-9s %-9s" % (("validator", "det both") + tuple(fnames) + ("FA (8 ctrl)", "K19 cfg", "K18 " + fnames[0][:3], "K18 " + fnames[1][:3])))
        for val in VALIDATORS:
            det_f = {f: sum(R[(f, mk, k, 42)][0][val] for k in POS) for f in fnames}
            det_both = sum(all(R[(f, mk, k, 42)][0][val] for f in fnames) for k in POS)
            fa = sum(R[(f, mk, k, s)][0][val] for f in fnames for k, s in ctrl if k == "K00") + \
                 sum(R[(f, mk, "K19", 42)][0][val] for f in fnames)
            k19 = any(R[(f, mk, "K19", 42)][0][val] for f in fnames)
            k18 = [R[(f, mk, "K18", 42)][0][val] for f in fnames]
            lo, hi = wilson(det_both, 15)
            print("%-12s %2d/15 [%.2f,%.2f] %2d/15 %2d/15   %d/8  %s  %s %s" % (val, det_both, lo, hi, det_f[fnames[0]], det_f[fnames[1]], fa, k19, k18[0], k18[1]))
        if mk == "M2": print("  pipeline faults (M2 only, K14 and K15 do not apply to M1 and M3; flags, both files): " + "; ".join(
            "%s %s" % (k, {v: [R[(f, mk, k, 42)][0][v] for f in fnames] for v in ("CDIVS", "R", "R+CDIVS")}) for k in PIPE))
        print("  by category, detected on both files (R, CDIVS, R+CDIVS):")
        for cat in sorted(set(CATEGORY.values())):
            ks = [k for k in POS if CATEGORY[k] == cat]
            c = {v: sum(all(R[(f, mk, k, 42)][0][v] for f in fnames) for k in ks) for v in ("R", "CDIVS", "R+CDIVS")}
            print("    %-10s n=%d  R %d  CDIVS %d  R+CDIVS %d" % (cat, len(ks), c["R"], c["CDIVS"], c["R+CDIVS"]))
    # primary endpoint: M2
    mk = "M2"
    det = lambda val: sum(all(R[(f, mk, k, 42)][0][val] for f in fnames) for k in POS)
    diff = det("R+CDIVS") - det("R")
    ctrl_obs = [(f, k, s) for f in fnames for k, s in ctrl if k == "K00"] + [(f, "K19", 42) for f in fnames]
    extra_fa = [o for o in ctrl_obs if R[(o[0], mk, o[1], o[2])][0]["R+CDIVS"] and not R[(o[0], mk, o[1], o[2])][0]["R"]]
    print("\nPRIMARY ENDPOINT (M2, design endpoint, 15 configurations): R+CDIVS %d, R %d, difference %d (need >= 2); "
          "control observations flagged by R+CDIVS but not R: %d (need 0) -> %s" % (
          det("R+CDIVS"), det("R"), diff, len(extra_fa), "MET" if diff >= 2 and not extra_fa else "NOT MET"))
    # secondary replication: three fault seeds per configuration (descriptive; the primary endpoint uses replication 0 only)
    print("\nSECONDARY REPLICATION (fault seeds 20260+n, +100, +200; cluster = configuration; not part of the primary endpoint)")
    rng2 = np.random.RandomState(a.seed + 1)
    for mk in MODELS:
        reps = sorted({rep for (_, m, _, rep) in RR if m == mk} | {0})
        def det(val, k, rep):
            return all((R[(f, mk, k, 42)] if rep == 0 else RR[(f, mk, k, rep)])[0][val] for f in fnames)
        print("  %s " % mk + "; ".join("rep %d: R %d, CDIVS %d, R+CDIVS %d" % (rep, *(sum(det(v, k, rep) for k in POS) for v in ("R", "CDIVS", "R+CDIVS"))) for rep in reps))
        dconf = [np.mean([det("R+CDIVS", k, r) for r in reps]) - np.mean([det("R", k, r) for r in reps]) for k in POS]
        boot = [len(POS) * np.mean([dconf[i] for i in rng2.randint(0, len(POS), len(POS))]) for _ in range(a.reps)]
        extra = 0
        for f in fnames:
            for k, s in (("K00", 42), ("K00", 43), ("K00", 44), ("K19", 42)):
                x = R[(f, mk, k, s)][0]; extra += int(x["R+CDIVS"] and not x["R"])
            for rep in reps:
                if rep:
                    x = RR[(f, mk, "K19", rep)][0]; extra += int(x["R+CDIVS"] and not x["R"])
        print("     mean extra detections of R+CDIVS over R per 15 configurations: %.2f, 95%% bootstrap CI (%.2f, %.2f); control observations flagged by R+CDIVS but not R: %d" % (
              len(POS) * np.mean(dconf), np.percentile(boot, 2.5), np.percentile(boot, 97.5), extra))
    # outcome endpoint (secondary, descriptive): observation = configuration x file, eligible if the model's K00 ROC-AUC >= 0.70
    OBS = POS + ["K18", "K19"]
    for mk in MODELS:
        for f in fnames:
            base = R[(f, mk, "K00", 42)][2]; auc0 = base["perf"].get("roc_auc")
            if auc0 is None or auc0 < 0.70:
                print("\nOUTCOME %s %s: not eligible (correct-pipeline ROC-AUC %s < 0.70)" % (mk, f, auc0)); continue
            obs = [(k, 42) for k in OBS] + [("K00", 43), ("K00", 44)]
            lab = {o: outcome(R[(f, mk, o[0], o[1])][2], base) for o in obs}
            y = {o: any(lab[o].values()) for o in obs}
            print("\nOUTCOME %s %s (K00 ROC-AUC %.3f): outcome-invalid %d of %d observations: %s" % (
                mk, f, auc0, sum(y.values()), len(obs), sorted(o[0] for o in obs if y[o])))
            print("  order faults:", {o[0]: [c for c, v in lab[o].items() if v] for o in obs if CATEGORY.get(o[0]) == "order"})
            for val in ("CDIVS", "CDIVS-noG", "R", "R+CDIVS"):
                fl = {o: R[(f, mk, o[0], o[1])][0][val] for o in obs}
                tp = sum(fl[o] and y[o] for o in obs); fn = sum((not fl[o]) and y[o] for o in obs)
                fp = sum(fl[o] and (not y[o]) for o in obs); tn = sum((not fl[o]) and (not y[o]) for o in obs)
                lo, hi = wilson(tp, tp + fn)
                print("  %-12s TP %2d FN %2d FP %2d TN %2d  detection %s" % (val, tp, fn, fp, tn,
                      ("%d/%d [%.2f,%.2f]" % (tp, tp + fn, lo, hi)) if tp + fn else "n/a"))
    # bootstrap (cluster = configuration; five negative units)
    rng = np.random.RandomState(a.seed)
    neg_units = [("K00", 42), ("K00", 43), ("K00", 44), ("K19", 42), ("K18", 42)]
    for mk in MODELS:
        diffs, au = [], {v: [] for v in ("CDIVS", "CDIVS-noG", "R")}
        au_nk18 = {v: [] for v in au}
        for _ in range(a.reps):
            pk = rng.randint(0, len(POS), len(POS)); nk = rng.randint(0, len(neg_units), len(neg_units))
            P = [POS[i] for i in pk]
            diffs.append(sum(all(R[(f, mk, k, 42)][0]["R+CDIVS"] for f in fnames) for k in P) -
                         sum(all(R[(f, mk, k, 42)][0]["R"] for f in fnames) for k in P))
            for v in au:
                pos = [R[(f, mk, k, 42)][1][v] for k in P for f in fnames]
                negs = [neg_units[i] for i in nk]
                neg = [R[(f, mk, k, s)][1][v] for (k, s) in negs for f in fnames]
                au[v].append(auroc(pos, neg))
                neg2 = [R[(f, mk, k, s)][1][v] for (k, s) in negs if k != "K18" for f in fnames]
                au_nk18[v].append(auroc(pos, neg2))
        ci = lambda x: tuple(round(float(q), 3) for q in np.nanpercentile(x, [2.5, 97.5]))
        print("\n%s bootstrap (%d reps, seed %d): R+CDIVS minus R detected, 95%% percentile CI %s" % (mk, a.reps, a.seed, ci(diffs)))
        for v in au:
            pos = [R[(f, mk, k, 42)][1][v] for k in POS for f in fnames]
            neg = [R[(f, mk, k, s)][1][v] for (k, s) in neg_units for f in fnames]
            neg2 = [R[(f, mk, k, s)][1][v] for (k, s) in neg_units if k != "K18" for f in fnames]
            print("  AUROC %-10s with K18 %.3f %s | without K18 %.3f %s" % (v, auroc(pos, neg), ci(au[v]), auroc(pos, neg2), ci(au_nk18[v])))
if __name__ == "__main__": main()
