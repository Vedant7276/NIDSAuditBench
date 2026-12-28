"""CDIVS 2.0 pre-freeze tests T1-T8 (protocol v1.5, Section 8, step 2).
Development file (Wed-14-02) and CICIDS2017 reference data only. Refuses fresh files.
usage: python test_harness2.py --csv <Wednesday-14-02 csv> --m1-threshold-pct 10 [--f00-json <first-benchmark F00 result>]"""
import argparse, hashlib, json, sys, os, warnings
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness2 as H, faults2
from models2 import M2Deployed
warnings.filterwarnings("ignore")

def fhash(df): return hashlib.sha256(pd.util.hash_pandas_object(df, index=True).values.tobytes()).hexdigest()
results = []
def report(name, ok, msg=""):
    results.append((name, ok)); print("%s %s %s" % ("PASS" if ok else "FAIL", name, msg), flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True); ap.add_argument("--m1-threshold-pct", type=float, required=True)
    ap.add_argument("--f00-json", default=None); ap.add_argument("--max-rows", type=int, default=20000)
    for k, v in H.DEFAULTS.items(): ap.add_argument("--" + k.replace("_", "-"), default=v)
    a = ap.parse_args(); H.guard_file(a.csv)
    S = H.Setup(a); raw = S.load_ids2018(a.csv, a.max_rows, seed=42)
    ref = np.load(a.reference, allow_pickle=True)

    # T1: M1 under the new harness reproduces the first benchmark's F00 (needs threshold 10)
    r00, p00 = H.run_config(S, "M1", "K00", raw)
    if a.f00_json:
        f = json.load(open(a.f00_json)); pm = f.get("perf_metrics", f)
        d = {k: abs(pm[k] - r00["perf"][k]) for k in ("macro_f1", "attack_recall", "roc_auc") if pm.get(k) is not None}
        report("T1 M1 K00 equals first-benchmark F00", all(v < 5e-4 for v in d.values()), str({k: round(v, 5) for k, v in d.items()}))
    else:
        print("SKIP T1 (no --f00-json given; T1 is NOT passed). M1 K00 perf: %s" % {k: round(r00["perf"][k], 4) for k in ("macro_f1", "attack_recall", "roc_auc")})

    # T2: positional input: 78 columns; a permuted frame changes M1's output
    _, d00, _ = faults2.build("K00", raw, S.align, S.ctx); _, d02, _ = faults2.build("K02", raw, S.align, S.ctx)
    X00, X02 = H.model_input(d00), H.model_input(d02)
    p_a = S.rf.predict_proba(X00.astype(np.float32))[:, 1]; p_b = S.rf.predict_proba(X02.astype(np.float32))[:, 1]
    report("T2 positional input", X00.shape[1] == 78 and np.abs(p_a - p_b).max() > 0, "max|dp|=%.4f" % np.abs(p_a - p_b).max())

    # T3: wrapper importances reach Check C; top-10 non-empty and zeroing a top-10 feature is seen
    for mkk, dep in (("M2", H.Deployed(S.m2)), ("M3", S.m3)):
        top = np.argsort(-dep.feature_importances_)[:10]
        dz = d00.copy(); dz[S.names[int(top[0])]] = 0.0
        c = S.pa.check_zero_fill_risk(dz, S.schema_for(mkk), S.mapping, dep)
        report("T3 %s wrapper importances reach Check C" % mkk, len(top) == 10 and len(c.get("high_importance_zero_filled", [])) >= 1,
               str(c.get("high_importance_zero_filled")))

    # T4: wrapper predict_proba == scaler then MLP on 1,000 CICIDS2017 rows (reference test sample)
    Xr = np.asarray(ref["test_sample"][:1000], dtype=np.float64)
    man = S.m2.scaler.transform(Xr).astype(np.float32); pw = S.m2.predict_proba(Xr)
    pm_ = S.m2.clf.predict_proba(man)
    report("T4 wrapper equals scaler->MLP", np.allclose(pw, pm_), "max diff %.2e" % np.abs(pw - pm_).max())
    p3w = S.m3.predict_proba(Xr); p3m = S.m3.clf.predict_proba(Xr.astype(np.float32))
    report("T4 M3 wrapper equals the trees on the same input", np.allclose(p3w, p3m), "max diff %.2e" % np.abs(p3w - p3m).max())

    # T5: determinism of every fault
    ok = True
    for k in ["K%02d" % i for i in range(20)]:
        r1, f1, i1 = faults2.build(k, raw, S.align, S.ctx); r2, f2, i2 = faults2.build(k, raw, S.align, S.ctx)
        ok &= fhash(f1) == fhash(f2) and list(r1.columns) == list(r2.columns) and i1 == i2
    for rep in (1, 2):
        for k in ["K%02d" % i for i in range(1, 20)]:
            r1, f1, i1 = faults2.build(k, raw, S.align, S.ctx, rep); r2, f2, i2 = faults2.build(k, raw, S.align, S.ctx, rep)
            ok &= fhash(f1) == fhash(f2) and i1 == i2 and i1["rep"] == rep
    _, f0, i0 = faults2.build("K04", raw, S.align, S.ctx, 0); _, f1, i1 = faults2.build("K04", raw, S.align, S.ctx, 1)
    ok &= i0["absent"] != i1["absent"] and i1["seed"] == i0["seed"] + 100
    report("T5 faults deterministic, also for replications 1 and 2 (seed + 100 rep)", ok)

    # T6: K19 and K00 give identical predictions (row permutation only), per model
    ok6 = True
    for mk in ("M1", "M2", "M3"):
        k0, q0 = H.run_config(S, mk, "K00", raw); k19, q19 = H.run_config(S, mk, "K19", raw)
        same = np.allclose(np.sort(q0), np.sort(q19)) and abs(k0["perf"]["macro_f1"] - k19["perf"]["macro_f1"]) < 1e-9 \
               and abs(k0["perf"]["attack_recall"] - k19["perf"]["attack_recall"]) < 1e-9
        ok6 &= same
    report("T6 K19 == K00 predictions", ok6)

    # T7: K05 top-10 condition for both models
    _, _, i5 = faults2.build("K05", raw, S.align, S.ctx)
    report("T7 K05 top-10 condition", len(i5["absent"]) == 35 and all(len(set(i5["absent"]) & t) >= 1 for t in S.ctx.top10),
           "absent=35, top10 hit M1/M2: %s" % [len(set(i5["absent"]) & t) for t in S.ctx.top10])

    # T8: input routing on K02
    class Rec:
        def __init__(s, m): s.m, s.X = m, []
        def __getattr__(s, n): return getattr(s.m, n)
        def predict_proba(s, X): s.X.append(np.asarray(X).copy()); return s.m.predict_proba(X)
    rec = Rec(S.rf); sch = S.schema_for("M1")
    S.pa.check_input_degeneracy(d02, rec, sch)
    rows00 = {tuple(np.round(r, 4)) for r in d00[S.names].to_numpy(dtype=np.float64)}
    got = rec.X[0] if rec.X else None
    g_ok = got is not None and all(tuple(np.round(r, 4)) in rows00 for r in np.asarray(got, dtype=np.float64)[:50])
    e0 = S.pa.check_feature_order(d00, sch).get("score", 1.0); e2 = S.pa.check_feature_order(d02, sch).get("score", 1.0)
    pos_ok = np.abs(p_a - p_b).max() > 0 and list(d02.columns) != S.names
    hdr = H.post_mapping_header(raw, S.mapping)
    absent = [f for f in S.names if f not in hdr]
    hdr_ok = all((d00[f] == 0).all() for f in absent)
    report("T8 routing: G name-restored (K02 rows == K00 rows)", g_ok)
    report("T8 routing: E sees faulty order (score %.3f < %.3f)" % (e2, e0), e2 < e0)
    report("T8 routing: model input positional", pos_ok)
    report("T8 header-profile function consistent with apply_mapping (absent=%s)" % absent, hdr_ok)
    import loader2, glob
    ddir = os.path.dirname(os.path.abspath(a.csv))
    for pref in H.DEV_FILE_PREFIXES:
        hits = glob.glob(os.path.join(ddir, pref + "*.csv"))
        if not hits:
            print("SKIP T9 for", pref, "(development file not found next to --csv)"); continue
        for sd in (42, 43):
            x = S.load_ids2018(hits[0], a.max_rows, seed=sd); y = loader2.load_sample_lowmem(hits[0], a.max_rows, sd)
            ok = list(x.columns) == list(y.columns) and len(x) == len(y)
            if ok:
                for c in x.columns:
                    if pd.api.types.is_numeric_dtype(x[c]) != pd.api.types.is_numeric_dtype(y[c]): ok = False; break
                    if not pd.api.types.is_numeric_dtype(x[c]): same = x[c].astype(str).equals(y[c].astype(str))
                    else: same = np.array_equal(x[c].to_numpy(float), y[c].to_numpy(float), equal_nan=True)
                    if not same: ok = False; break
            if ok:
                ok = bool((S.get_label(x) == S.get_label(y)).all()) and \
                     H.raw_nonnumeric_count(x, S.mapping, S.names) == H.raw_nonnumeric_count(y, S.mapping, S.names)
                try: pd.testing.assert_frame_equal(S.align(x), S.align(y))
                except AssertionError: ok = False
            report("T9 lowmem loader equals load_ids2018: %s seed %d (%d rows)" % (pref, sd, len(x)), ok)
            del x, y
    bad = [n for n, ok in results if not ok]
    print("\n%d tests, %d failed %s" % (len(results), len(bad), bad)); sys.exit(1 if bad else 0)
main()
