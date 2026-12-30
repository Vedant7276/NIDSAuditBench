"""Threshold-intervention 2x2 test of check G (protocol CDIVS3_2x2_Protocol).

Imports the frozen harness2, loader2, faults2 and analyze2 unchanged. Only S.thr[model] is changed
between cells; nothing else. Two sub-commands:

  python3 run_2x2.py run     --csv FILE --out DIR [--reps 1 2 3] [--models M2 M3 M1]
  python3 run_2x2.py analyze --out DIR
"""
import argparse, glob, json, os, sys, types
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FREEZE_2X2 = os.path.join(HERE, "..", "FREEZE_HASHES_2X2.txt")
N_HALF = 10000            # rows per class per half
SAMPLE_ROWS = 40000       # 20,000 attack + 20,000 benign
SEED_BASE = 7000          # sample and split seed of replication r is 7000 + r
K04_SEED = 20264          # NSEED + 4 (replication 0 of the CDIVS 2.0 protocol)
HEALTHY, COLLAPSED, AUC_MIN = 0.50, 0.01, 0.70
INVARIANCE_TOL = 2e-4     # the auditor rounds check scores to four decimals


def split_halves(y, seed, n_half=N_HALF):
    """Disjoint calibration and evaluation halves, each n_half rows per class (positions in y)."""
    y = np.asarray(y).astype(int)
    rng = np.random.RandomState(seed)
    cal, ev = [], []
    for c in (0, 1):
        pos = np.where(y == c)[0]
        assert len(pos) == 2 * n_half, ("class %d has %d rows, expected %d" % (c, len(pos), 2 * n_half))
        p = rng.permutation(pos)
        cal.append(p[:n_half]); ev.append(p[n_half:2 * n_half])
    cal = np.sort(np.concatenate(cal)); ev = np.sort(np.concatenate(ev))
    assert len(set(cal.tolist()) & set(ev.tolist())) == 0, "calibration and evaluation halves overlap"
    assert len(cal) == len(ev) == 2 * n_half
    return cal, ev


def recal_threshold(y, probs):
    """Threshold (percent) maximising balanced accuracy (Youden J = TPR - FPR) on (y, probs); ties go to the highest threshold."""
    from sklearn.metrics import roc_curve
    fpr, tpr, t = roc_curve(np.asarray(y).astype(int), np.asarray(probs, dtype=np.float64), drop_intermediate=False)
    ok = np.isfinite(t)
    fpr, tpr, t = fpr[ok], tpr[ok], t[ok]
    j = tpr - fpr
    best = float(j.max())
    k = np.where(j >= best - 1e-12)[0][0]
    return float(t[k]) * 100.0, best


def guard(csv):
    import harness2
    harness2.guard_file(csv)
    base = os.path.basename(csv)
    if base.startswith(harness2.DEV_FILE_PREFIXES):
        return
    if not os.path.exists(FREEZE_2X2):
        raise SystemExit("REFUSED: %s is not a development file and %s does not exist "
                         "(no run on the evaluation file before the 2x2 freeze)." % (base, FREEZE_2X2))


def cmd_run(a):
    import harness2, loader2
    from sklearn.metrics import roc_auc_score
    guard(a.csv); os.makedirs(a.out, exist_ok=True)
    ns = types.SimpleNamespace(csv=a.csv, m1_threshold_pct=10.0, **harness2.DEFAULTS)
    S = harness2.Setup(ns)
    T0 = dict(S.thr)
    print("deployed thresholds T0 (percent):", T0, flush=True)
    for rep in a.reps:
        seed = SEED_BASE + rep
        raw = loader2.load_sample(a.csv, SAMPLE_ROWS, seed, S.load_ids2018).reset_index(drop=True)
        y = np.asarray(S.get_label(raw)).astype(int)
        assert len(raw) == SAMPLE_ROWS and int(y.sum()) == SAMPLE_ROWS // 2, (len(raw), int(y.sum()))
        cal_i, ev_i = split_halves(y, seed)
        cal_raw = raw.iloc[cal_i].reset_index(drop=True); ev_raw = raw.iloc[ev_i].reset_index(drop=True)
        y_cal = np.asarray(S.get_label(cal_raw)).astype(int)
        assert int(y_cal.sum()) == N_HALF and len(y_cal) == 2 * N_HALF
        print("rep %d: sample seed %d, calibration %d rows, evaluation %d rows, overlap 0"
              % (rep, seed, len(cal_raw), len(ev_raw)), flush=True)
        for mk in a.models:
            S.thr[mk] = T0[mk]
            rc, probs = harness2.run_config(S, mk, "K00", cal_raw, rep=0)
            assert probs is not None, "calibration run failed for %s" % mk
            assert len(probs) == len(y_cal)
            auc_chk = roc_auc_score(y_cal, probs)
            assert abs(auc_chk - rc["perf"]["roc_auc"]) < 1e-9, "label and probability rows are misaligned"
            T1, f1 = recal_threshold(y_cal, probs)
            print("  %s: T0 %.2f  T1 %.4f percent (calibration J %.4f, calibration AUC %.4f)"
                  % (mk, T0[mk], T1, f1, auc_chk), flush=True)
            for kid in ("K00", "K04"):
                for name, thr in (("T0", T0[mk]), ("T1", T1)):
                    S.thr[mk] = thr
                    r, _ = harness2.run_config(S, mk, kid, ev_raw, rep=0)
                    r["file"] = os.path.basename(a.csv)
                    r = json.loads(json.dumps(r, default=str))
                    if kid == "K04":
                        assert r["info"]["seed"] == K04_SEED, r["info"]
                    assert r["perf"].get("n_attacks") == N_HALF and r["perf"].get("n_total") == 2 * N_HALF
                    cell = {"rep": rep, "model": mk, "input": kid, "thr_name": name, "thr_pct": thr,
                            "T0": T0[mk], "T1": T1, "cal_j": f1, "sample_seed": seed}
                    json.dump({"cell": cell, "result": r}, open("%s/r%d_%s_%s_%s.json"
                              % (a.out, rep, mk, kid, name), "w"), indent=1)
                    print("    %s %s %s thr %.4f: verdict %s pvs %.4f recall %.4f auc %s" % (
                        mk, kid, name, thr, r["verdict"], r["pvs"], r["perf"]["attack_recall"],
                        r["perf"].get("roc_auc")), flush=True)
            S.thr[mk] = T0[mk]
    print("done", flush=True)


def flags_of(res):
    import analyze2
    t = json.dumps(res)
    sv, pv = analyze2.removed_pvs(res)
    pf = res["perf"]
    return {"g2": "G2_FEATURE_VARIANCE_COLLAPSE" in t, "g3": "G3_PREDICTION_COLLAPSE" in t,
            "g4": "G4_PROBABILITY_COLLAPSE" in t, "alert": not sv.startswith("SAFE"),
            "pvs": res["pvs"], "pvs_noG": pv, "verdict": res["verdict"], "verdict_noG": sv,
            "recall": pf["attack_recall"], "auc": pf.get("roc_auc"), "dom": pf["dominant_class_rate"]}


def cmd_analyze(a):
    cells = {}
    for f in sorted(glob.glob(a.out + "/r*_*.json")):
        d = json.load(open(f)); c = d["cell"]
        cells[(c["rep"], c["model"], c["input"], c["thr_name"])] = (c, flags_of(d["result"]))
    reps = sorted({k[0] for k in cells}); models = sorted({k[1] for k in cells})
    print("2x2 threshold-intervention analysis |", a.out, "| replications", reps, "| models", models)
    print("\nmodel rep input thr   thr_pct  G2 G3 G4 integrity  PVS    PVS-noG recall  AUC     dom")
    for k in sorted(cells):
        c, f = cells[k]
        print("%-5s %-3d %-5s %-3s %8.3f  %d  %d  %d  %-9s  %.4f %.4f  %.4f  %s  %.4f" % (
            k[1], k[0], k[2], k[3], c["thr_pct"], f["g2"], f["g3"], f["g4"], f["alert"], f["pvs"],
            f["pvs_noG"], f["recall"], ("%.4f" % f["auc"]) if f["auc"] is not None else "None", f["dom"]))
    bad = []
    for (rep, mk, kid, nm), (c, f) in cells.items():
        if nm == "T0" and (rep, mk, kid, "T1") in cells:
            g = cells[(rep, mk, kid, "T1")][1]
            if abs(f["pvs_noG"] - g["pvs_noG"]) > INVARIANCE_TOL or f["alert"] != g["alert"]:
                bad.append((rep, mk, kid, f["pvs_noG"], g["pvs_noG"]))
    print("\nINVARIANCE (PVS-noG and integrity alert equal at T0 and T1, tolerance %g): %s"
          % (INVARIANCE_TOL, "OK" if not bad else "VIOLATED %s" % bad))
    inc, excl, viol = 0, [], []
    for mk in ("M2", "M3"):
        for rep in reps:
            try:
                c0, f0 = cells[(rep, mk, "K00", "T0")]; c1, f1 = cells[(rep, mk, "K00", "T1")]
            except KeyError:
                continue
            if f0["auc"] is None or f0["auc"] < AUC_MIN:
                excl.append((mk, rep, "ineligible, AUC %s" % f0["auc"])); continue
            if not (f0["recall"] < COLLAPSED and f1["recall"] >= HEALTHY):
                excl.append((mk, rep, "manipulation check failed: recall T0 %.4f, T1 %.4f"
                             % (f0["recall"], f1["recall"]))); continue
            inc += 1
            if not (f0["g3"] and not f1["g3"]):
                viol.append((mk, rep, "G3 at T0 %s, at T1 %s" % (f0["g3"], f1["g3"])))
    print("\nP1 included model-replications: %d of %d" % (inc, 2 * len(reps)))
    for e in excl: print("  excluded:", e)
    for v in viol: print("  violation:", v)
    verdict = "INCONCLUSIVE" if inc < 4 else ("MET" if not viol else "NOT MET")
    print("PRIMARY ENDPOINT P1: %s" % verdict)
    print("\nP2 (K04 integrity alert at T0 and T1, M2 and M3):")
    for mk in ("M2", "M3"):
        for rep in reps:
            try:
                print("  %s rep %d: T0 %s, T1 %s" % (mk, rep, cells[(rep, mk, "K04", "T0")][1]["alert"],
                                                    cells[(rep, mk, "K04", "T1")][1]["alert"]))
            except KeyError:
                pass
    print("\nP3 (M1, K00, G3 at T0 and T1):")
    for rep in reps:
        try:
            print("  M1 rep %d: T0 %s, T1 %s" % (rep, cells[(rep, "M1", "K00", "T0")][1]["g3"],
                                                cells[(rep, "M1", "K00", "T1")][1]["g3"]))
        except KeyError:
            pass


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--csv", required=True); r.add_argument("--out", required=True)
    r.add_argument("--reps", nargs="+", type=int, default=[1, 2, 3])
    r.add_argument("--models", nargs="+", default=["M2", "M3", "M1"])
    z = sub.add_parser("analyze"); z.add_argument("--out", required=True)
    a = ap.parse_args()
    cmd_run(a) if a.cmd == "run" else cmd_analyze(a)


if __name__ == "__main__":
    main()
