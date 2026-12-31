"""Great Expectations and TFDV baselines on exported faulty frames (run in bl_env, not cnn_env).
Reference: names, training min and max and the 20,000-row training sample of CICIDS2017, the same
reference the Range and Drift validators use. No threshold is tuned on any evaluation file."""
import argparse, glob, json, os
import numpy as np, pandas as pd

def load_ref(npz):
    z = np.load(os.path.expanduser(npz), allow_pickle=True)
    names = [str(n) for n in z["names"]]
    ref = pd.DataFrame(np.asarray(z["train_sample"], dtype=np.float64), columns=names)
    return names, np.asarray(z["minv"], dtype=float), np.asarray(z["maxv"], dtype=float), ref

def ge_flags(df, names, minv, maxv):
    import great_expectations as gx
    import great_expectations.expectations as gxe
    ctx = gx.get_context(mode="ephemeral")
    asset = ctx.data_sources.add_pandas("p").add_dataframe_asset("a")
    bdef = asset.add_batch_definition_whole_dataframe("b")
    batch = bdef.get_batch(batch_parameters={"dataframe": df})
    exps = [gxe.ExpectTableColumnsToMatchOrderedList(column_list=names)]
    for j, c in enumerate(names):
        if c in df.columns:
            exps.append(gxe.ExpectColumnValuesToBeBetween(column=c, min_value=float(minv[j]),
                        max_value=float(maxv[j]), mostly=0.95))
            exps.append(gxe.ExpectColumnValuesToNotBeNull(column=c, mostly=0.99))
    res = batch.validate(gx.ExpectationSuite(name="s", expectations=exps))
    kinds = sorted({r.expectation_config.type for r in res.results if not r.success})
    return {"flag": not res.success, "failed_types": kinds}

def tfdv_schemas(ref, names, minv, maxv):
    import tensorflow_data_validation as tfdv
    from tensorflow_metadata.proto.v0 import schema_pb2
    s_ref = tfdv.generate_statistics_from_dataframe(ref)
    sch, sch_tol, sch_dom = [tfdv.infer_schema(s_ref) for _ in range(3)]
    for s in (sch_tol, sch_dom):
        for ft in s.feature:
            ft.presence.min_fraction = 0.99
            ft.ClearField("shape")
    for j, c in enumerate(names):
        tfdv.set_domain(sch_dom, c, schema_pb2.FloatDomain(name=c, min=float(minv[j]), max=float(maxv[j])))
    return sch, sch_tol, sch_dom

def tfdv_flags(df, sch, sch_tol, sch_dom):
    import tensorflow_data_validation as tfdv
    s_f = tfdv.generate_statistics_from_dataframe(df)
    out = {}
    for tag, s in (("TFDV-default", sch), ("TFDV-tolerant", sch_tol), ("TFDV-tol-domain", sch_dom)):
        an = tfdv.validate_statistics(s_f, s)
        out[tag] = {"flag": len(an.anomaly_info) > 0,
                    "reasons": sorted({str(i.short_description) for i in an.anomaly_info.values()})}
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ref", default="~/nids_audit_bundle_v2/manifests/reference_stats_cicids2017_train.npz")
    a = ap.parse_args()
    names, minv, maxv, ref = load_ref(a.ref)
    sch, sch_tol, sch_dom = tfdv_schemas(ref, names, minv, maxv)
    out = {}
    for f in sorted(glob.glob(os.path.join(os.path.expanduser(a.frames), "*.parquet"))):
        key = os.path.basename(f)[:-8]
        df = pd.read_parquet(f).astype(np.float64)
        r = {"GE": ge_flags(df, names, minv, maxv)}
        r.update(tfdv_flags(df, sch, sch_tol, sch_dom))
        out[key] = r
        print("%-8s GE %-5s %-30s TFDV %-5s tol %-5s tol+domain %-5s" % (key, r["GE"]["flag"],
              ",".join(r["GE"]["failed_types"])[:30], r["TFDV-default"]["flag"], r["TFDV-tolerant"]["flag"], r["TFDV-tol-domain"]["flag"]), flush=True)
    json.dump(out, open(os.path.expanduser(a.out), "w"), indent=1)
    print("wrote", a.out)

if __name__ == "__main__":
    main()
