"""CDIVS 2.0 protocol, Section 5: fault configurations K01-K19.
K18 and K19 act on the raw file (stage a); all others act on the aligned frame
(stage b, manifest order, 78 numeric columns). K14 and K15 change nothing here:
the harness handles the scaler stage. Seed of Kn is 20260 + n."""
import numpy as np, pandas as pd

NSEED = 20260

class Ctx:
    def __init__(self, feat_names, minv, maxv, ref_sample, top10_idx_models):
        self.names = list(feat_names)
        self.minv, self.maxv = np.asarray(minv, float), np.asarray(maxv, float)
        self.ref = np.asarray(ref_sample, float)
        self.top10 = [set(map(int, t)) for t in top10_idx_models]
        self.nonconst = [j for j in range(len(self.names)) if self.minv[j] < self.maxv[j]]
        self.nonneg = [j for j in self.nonconst if self.minv[j] >= 0]

def make_ctx(npz_path, feat_names, importances_by_model):
    z = np.load(npz_path, allow_pickle=True)
    assert list(z["names"]) == list(feat_names), "reference names differ from manifest"
    top10 = [np.argsort(-np.asarray(imp))[:10] for imp in importances_by_model]
    return Ctx(feat_names, z["minv"], z["maxv"], z["train_sample"], top10)

def _nm(ctx, idx): return [ctx.names[j] for j in idx]
def _zero(df, names):
    for c in names: df[c] = 0.0
    return df
def _perm(df, perm):
    cols = list(df.columns)
    out = df.iloc[:, list(perm)].copy()
    out.columns = [cols[i] for i in perm]
    return out

def s_swap_pairs(df, rng, ctx):
    p = rng.permutation(len(ctx.names))[:10]
    perm = np.arange(len(ctx.names))
    for a, b in zip(p[0::2], p[1::2]): perm[a], perm[b] = b, a
    return _perm(df, perm), {"pairs": [(int(a), int(b)) for a, b in zip(p[0::2], p[1::2])]}
def s_reverse(df, rng, ctx):
    return _perm(df, np.arange(len(ctx.names))[::-1]), {}
def s_rotate(df, rng, ctx):
    n = len(ctx.names); return _perm(df, list(range(n - 20, n)) + list(range(n - 20))), {}
def s_absent(n_abs, need_top10=False):
    def f(df, rng, ctx):
        n = len(ctx.names)
        for _ in range(1000 if need_top10 else 1):
            idx = rng.choice(n, n_abs, replace=False)
            if not need_top10 or all(len(set(map(int, idx)) & t) >= 1 for t in ctx.top10): break
        else:
            raise RuntimeError("K05: no draw satisfied the top-10 condition")
        return _zero(df, _nm(ctx, idx)), {"absent": sorted(int(i) for i in idx)}
    return f
def s_dup_values(df, rng, ctx):
    j1, j2 = rng.choice(ctx.nonconst, 2, replace=False)
    df[ctx.names[j2]] = df[ctx.names[j1]].values
    return df, {"j1": int(j1), "j2": int(j2)}
def s_scale(factor, exclude=None):
    def f(df, rng, ctx):
        pool = [j for j in ctx.nonconst if not exclude or j not in exclude]
        idx = rng.choice(pool, 10, replace=False)
        for j in idx: df[ctx.names[j]] = df[ctx.names[j]] * factor
        return df, {"scaled": sorted(int(i) for i in idx), "factor": factor}
    return f
def s_negate(df, rng, ctx):
    idx = rng.choice(ctx.nonneg, 10, replace=False); n = len(df)
    for j in idx:
        m = rng.rand(n) < 0.05
        df.loc[m, ctx.names[j]] = -df.loc[m, ctx.names[j]]
    return df, {"negated": sorted(int(i) for i in idx)}
def s_log1p(df, rng, ctx):
    idx = rng.choice(ctx.nonneg, 10, replace=False)
    for j in idx: df[ctx.names[j]] = np.log1p(df[ctx.names[j]])
    return df, {"log1p": sorted(int(i) for i in idx)}
def s_clip90(df, rng, ctx):
    idx = rng.choice(ctx.nonconst, 10, replace=False)
    for j in idx:
        p90 = float(np.percentile(ctx.ref[:, j], 90))
        df[ctx.names[j]] = df[ctx.names[j]].clip(upper=p90)
    return df, {"clipped": sorted(int(i) for i in idx)}
def s_inf(df, rng, ctx):
    pos = rng.choice(len(ctx.names), 10, replace=False); n = len(df)
    for p in pos:
        col = df.columns[p]
        df[col] = df[col].astype(float)
        m = rng.rand(n) < 0.02
        df.loc[m, col] = np.inf
    return df, {"inf_positions": sorted(int(p) for p in pos)}
def s_swap_values(df, rng, ctx):
    cand = []
    nc = ctx.nonconst
    p99 = {j: float(np.percentile(ctx.ref[:, j], 99)) for j in nc}
    for a in range(len(nc)):
        for b in range(a + 1, len(nc)):
            i, j = nc[a], nc[b]; mx = max(p99[i], p99[j])
            if mx > 0 and abs(p99[i] - p99[j]) / mx < 0.10 and \
               max(ctx.minv[i], ctx.minv[j]) <= min(ctx.maxv[i], ctx.maxv[j]):
                cand.append((i, j))
    rng.shuffle(cand)
    pairs = []
    for i, j in cand:
        if all(i not in p and j not in p for p in pairs): pairs.append((i, j))
        if len(pairs) == 2: break
    if len(pairs) < 2: raise RuntimeError("K13: fewer than two disjoint same-range pairs")
    for i, j in pairs:
        a, b = df[ctx.names[i]].copy(), df[ctx.names[j]].copy()
        df[ctx.names[i]], df[ctx.names[j]] = b, a
    return df, {"pairs": [(int(i), int(j)) for i, j in pairs], "n_candidates": len(cand)}

PLAN = {
 "K00": [], "K14": [], "K15": [], "K18": [], "K19": [],
 "K01": [("S", s_swap_pairs)], "K02": [("S", s_reverse)], "K03": [("S", s_rotate)],
 "K04": [("S", s_absent(20))], "K05": [("S", s_absent(35, True))],
 "K06": [("V", s_dup_values)], "K07": [("V", s_scale(1e-3))], "K08": [("V", s_scale(1e3))],
 "K09": [("V", s_negate)], "K10": [("V", s_log1p)], "K11": [("V", s_clip90)],
 "K12": [("V", s_inf)], "K13": [("V", s_swap_values)],
 "K16": [("S", s_swap_pairs), ("V", s_inf)],
}
def build(kid, df_raw, align_fn, ctx, rep=0):
    """Return (df_raw_used, df_faulty, info). df_faulty is the aligned, faulted frame."""
    n = int(kid[1:]); seed = NSEED + n + 100 * rep; rng = np.random.RandomState(seed)
    raw = df_raw
    info = {"fault": kid, "seed": seed, "rep": rep}
    if kid == "K18":
        raw = df_raw.copy()
        for i in range(1, 6): raw["Extra_%d" % i] = rng.rand(len(raw))
    if kid == "K19":
        raw = df_raw.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    df = align_fn(raw).copy()
    h_zero = None
    def hz(d): return [c for c in ctx.names if c in d.columns and
                       pd.to_numeric(d[c], errors="coerce").fillna(0).eq(0).all()]
    if kid == "K17":
        df, i1 = s_absent(20)(df, rng, ctx); h_zero = hz(df)
        z = set(i1["absent"])
        df, i2 = s_scale(1e-3, exclude=z)(df, rng, ctx); info.update(i1); info.update(i2)
    else:
        for tag, fn in PLAN[kid]:
            if tag == "V" and h_zero is None: h_zero = hz(df)
            df, i = fn(df, rng, ctx); info.update(i)
        if h_zero is None: h_zero = hz(df)
    assert df.shape[1] == len(ctx.names), "frame must keep 78 columns"
    info["h_zero"] = h_zero
    return raw, df, info
