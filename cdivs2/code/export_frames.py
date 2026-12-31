"""Export the faulty aligned frames of the CDIVS 2.0 configurations for the baseline comparison.
Imports the frozen harness2, faults2 and loader2 unchanged and writes parquet files only.
Configurations: the 15 design-invalid ones (K01-K13, K16, K17) and the 4 control observations
(K00 seeds 42, 43, 44 and K19 seed 42), all at replication 0 on a 20,000-row sample."""
import argparse, json, os, sys, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
KIDS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 16, 17]
CONFIGS = [("K%02d" % i, 42) for i in KIDS] + [("K00", 42), ("K00", 43), ("K00", 44), ("K19", 42)]

def main():
    import harness2, loader2, faults2
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--rundir", help="archived CDIVS 2.0 run directory to compare against")
    a = ap.parse_args()
    harness2.guard_file(a.csv); os.makedirs(a.out, exist_ok=True)
    ns = types.SimpleNamespace(csv=a.csv, m1_threshold_pct=10.0, **harness2.DEFAULTS)
    S = harness2.Setup(ns); cache = {}; bad = 0
    for kid, seed in CONFIGS:
        if seed not in cache:
            cache[seed] = loader2.load_sample(a.csv, 20000, seed, S.load_ids2018)
        raw_used, df, info = faults2.build(kid, cache[seed].copy(), S.align, S.ctx, 0)
        df.to_parquet("%s/%s_s%d.parquet" % (a.out, kid, seed))
        line = "%s s%d rows %d cols %d" % (kid, seed, len(df), df.shape[1])
        if a.rundir:
            arch = json.load(open("%s/M2_%s_s%d.json" % (a.rundir, kid, seed)))["validator"]
            vi = harness2.validator_inputs(df, raw_used, S.mapping, S.ctx, info)
            now = json.loads(json.dumps(vi, default=str))
            ok = (arch == now); bad += (not ok); line += "  matches archive: %s" % ok
        print(line, flush=True)
    print("done; configurations: %d; mismatches with archive: %d" % (len(CONFIGS), bad))

if __name__ == "__main__":
    main()
