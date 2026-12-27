"""Patch harness2.py in place: replace validator_inputs by the extended version (adds by-name range counts,
KS statistics, all-zero columns, raw non-numeric count). Fails if the file is not the expected one."""
import sys
p = sys.argv[1]; s = open(p).read()
assert "raw_nonnumeric_count" not in s, "already patched"
i = s.index("def validator_inputs"); j = s.index("def run_config")
NEW = r'''def raw_nonnumeric_count(raw_used, mapping, names):
    """Protocol Section 3, non-numeric rule of R: values of the expected feature columns of the
    raw file (after the declared renaming) that are non-empty after stripping and fail numeric
    conversion (inf, -inf, Infinity, NaN in any case convert)."""
    rev = {}
    for e in mapping.get("mapping_entries", []):
        src, tgt = e["source_feature"], e.get("target_feature")
        if tgt and tgt != src and e.get("mapping_type", "exact") in ("renamed", "renamed_duplicate"):
            rev[tgt] = src
    ren = raw_used.rename(columns=rev); want = set(names); bad = 0
    for i, c in enumerate(ren.columns):
        if c not in want: continue
        col = ren.iloc[:, i]
        if col.dtype != object: continue
        sv = col.astype(str).str.strip()
        nonempty = (sv != "") & (sv.str.lower() != "nan")
        bad += int((nonempty & pd.to_numeric(sv, errors="coerce").isna()).sum())
    return bad

def validator_inputs(df_faulty, raw_used, mapping, ctx, info):
    from scipy.stats import ks_2samp
    X = numeric(df_faulty)
    nonfin = ~np.isfinite(X); fin = ~nonfin
    with np.errstate(invalid="ignore"):
        oor = ((X < ctx.minv) | (X > ctx.maxv)) & fin
    cols = [str(c) for c in df_faulty.columns]
    idx = {n: j for j, n in enumerate(ctx.names)}
    n_f = len(ctx.names)
    oor_by, fin_by, ks_by = [None] * n_f, [None] * n_f, [None] * n_f
    allzero = []
    for p, n in enumerate(cols):
        j = idx[n]; col = X[:, p]; f = np.isfinite(col); v = col[f]
        fin_by[j] = int(f.sum())
        if len(v):
            oor_by[j] = int(((v < ctx.minv[j]) | (v > ctx.maxv[j])).sum())
            ks_by[j] = float(ks_2samp(v, ctx.ref[:, j]).statistic)
        if (np.nan_to_num(col) == 0).all(): allzero.append(n)
    return {"nonfinite_count": nonfin.sum(0).tolist(), "finite_count": fin.sum(0).tolist(),
            "out_of_range_count": oor.sum(0).tolist(), "n_rows": int(X.shape[0]),
            "post_mapping_header": post_mapping_header(raw_used, mapping),
            "frame_columns": cols,
            "out_of_range_count_byname": oor_by, "finite_count_byname": fin_by, "ks_byname": ks_by,
            "allzero_cols": sorted(allzero),
            "raw_nonnumeric_count": raw_nonnumeric_count(raw_used, mapping, ctx.names),
            "harness_zero_cols": info.get("h_zero", [])}

'''
open(p + ".pre_patch", "w").write(s)
open(p, "w").write(s[:i] + NEW + s[j:])
print("patched", p)
