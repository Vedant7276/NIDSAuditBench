"""Stronger baselines: GE distribution expectations and TFDV drift comparators on the exported frames.
Run in bl_env next to run_baselines.py (frozen, imported for the reference loader and the first-round suites).
Thresholds come from the reference or from the fixed grids of BASELINES2_Protocol; nothing is tuned on an
evaluation file."""
import argparse, glob, json, os
import numpy as np, pandas as pd
import run_baselines as rb

QS = [0.05, 0.25, 0.50, 0.75, 0.95]
GE_T = [0.01, 0.05, 0.10, 0.20, 0.30, 0.50, 0.75, 1.00]
JS = [0.05, 0.10, 0.20, 0.30, 0.50, 0.70, 0.90, 1.00]

def ge_full_flags(df, names, minv, maxv, ref):
    import great_expectations as gx
    import great_expectations.expectations as gxe
    qref = ref[names].quantile(QS).to_numpy()
    ctx = gx.get_context(mode="ephemeral")
    asset = ctx.data_sources.add_pandas("p").add_dataframe_asset("a")
    batch = asset.add_batch_definition_whole_dataframe("b").get_batch(batch_parameters={"dataframe": df})
    out = {}
    for t in GE_T:
        exps = [gxe.ExpectTableColumnsToMatchOrderedList(column_list=names)]
        for j, c in enumerate(names):
            if c not in df.columns:
                continue
            exps.append(gxe.ExpectColumnValuesToBeBetween(column=c, min_value=float(minv[j]),
                        max_value=float(maxv[j]), mostly=0.95))
            exps.append(gxe.ExpectColumnValuesToNotBeNull(column=c, mostly=0.99))
            w = t * float(maxv[j] - minv[j])
            exps.append(gxe.ExpectColumnQuantileValuesToBeBetween(column=c, quantile_ranges={
                "quantiles": QS, "value_ranges": [[float(qref[i, j] - w), float(qref[i, j] + w)] for i in range(len(QS))]}))
        res = batch.validate(gx.ExpectationSuite(name="s%s" % t, expectations=exps))
        kinds = sorted({r.expectation_config.type for r in res.results if not r.success})
        out["GE-full-%.2f" % t] = {"flag": not res.success, "reasons": kinds}
    return out

def tfdv_schemas(ref, names, minv, maxv):
    import tensorflow_data_validation as tfdv
    from tensorflow_metadata.proto.v0 import schema_pb2
    s_ref = tfdv.generate_statistics_from_dataframe(ref)
    sch = {}
    for dom in (False, True):
        base = tfdv.infer_schema(s_ref)
        for ft in base.feature:
            ft.presence.min_fraction = 0.99
            ft.ClearField("shape")
        if dom:
            for j, c in enumerate(names):
                tfdv.set_domain(base, c, schema_pb2.FloatDomain(name=c, min=float(minv[j]), max=float(maxv[j])))
        for jt in JS:
            s = schema_pb2.Schema(); s.CopyFrom(base)
            for ft in s.feature:
                ft.drift_comparator.jensen_shannon_divergence.threshold = jt
            sch[("TFDV-full-%.2f" if dom else "TFDV-drift-only-%.2f") % jt] = s
    return s_ref, sch

def tfdv_flags(df, s_ref, sch):
    import tensorflow_data_validation as tfdv
    s_f = tfdv.generate_statistics_from_dataframe(df)
    out = {}
    for tag, s in sch.items():
        an = tfdv.validate_statistics(s_f, s, previous_statistics=s_ref)
        out[tag] = {"flag": len(an.anomaly_info) > 0,
                    "reasons": sorted({str(i.short_description) for i in an.anomaly_info.values()})}
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ref", default="~/nids_audit_bundle_v2/manifests/reference_stats_cicids2017_train.npz")
    a = ap.parse_args()
    names, minv, maxv, ref = rb.load_ref(a.ref)
    s_ref, sch = tfdv_schemas(ref, names, minv, maxv)
    out = {}
    for f in sorted(glob.glob(os.path.join(os.path.expanduser(a.frames), "*.parquet"))):
        key = os.path.basename(f)[:-8]
        df = pd.read_parquet(f).astype(np.float64)
        r = ge_full_flags(df, names, minv, maxv, ref)
        r.update(tfdv_flags(df, s_ref, sch))
        out[key] = r
        print("%-8s %s" % (key, " ".join("%s=%d" % (k.replace("TFDV-", "T-").replace("GE-full-", "G"), v["flag"]) for k, v in r.items())), flush=True)
    json.dump(out, open(os.path.expanduser(a.out), "w"), indent=1)
    print("wrote", a.out)

if __name__ == "__main__":
    main()
