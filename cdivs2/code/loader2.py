"""Memory-safe equivalent of benchmark.fault_injector.load_ids2018 (stratified, seeded sample).
Draws the same rows in the same order using the same RandomState calls that pandas DataFrame.sample makes,
without holding the whole file in memory: pass 1 reads the file in chunks (label masks and, per column, whether
every value parses as a number), pass 2 keeps the selected rows. Equality with load_ids2018 is tested on the
development files (T9)."""
import os
import numpy as np, pandas as pd

_LAB = {}
KW = dict(encoding="utf-8", encoding_errors="replace")

def _scan(path):
    """Pass 1: label masks (valid = not a repeated header row, ben = BENIGN) and, per column, whether every value in the
    whole file parses as a number (the dtype a whole-file read_csv would give: numeric, else text)."""
    if path in _LAB: return _LAB[path]
    hdr = pd.read_csv(path, nrows=0, **KW).columns
    lab = [c for c in hdr if c.strip().lower() == "label"][0]
    valid, ben = [], []
    numeric = {c: True for c in hdr}
    for ch in pd.read_csv(path, dtype=str, chunksize=100_000, **KW):
        s = ch[lab].astype(str).str.strip()
        valid.append((s.str.lower() != "label").to_numpy()); ben.append((s.str.upper() == "BENIGN").to_numpy())
        for c in hdr:
            if numeric[c]:
                col = ch[c]; co = pd.to_numeric(col, errors="coerce")
                if (co.isna() & col.notna()).any(): numeric[c] = False
    _LAB[path] = (np.concatenate(valid), np.concatenate(ben), numeric)
    return _LAB[path]

def load_sample_lowmem(path, max_rows=50_000, seed=42, chunk=100_000):
    valid, ben, numeric = _scan(path)
    ben_idx = np.flatnonzero(valid & ben); atk_idx = np.flatnonzero(valid & ~ben)
    nb = min(max_rows // 2, len(ben_idx))
    na = min(max_rows - nb, len(atk_idx))
    lb = np.random.RandomState(seed).choice(len(ben_idx), nb, replace=False)
    la = np.random.RandomState(seed).choice(len(atk_idx), na, replace=False)
    pos = np.concatenate([ben_idx[lb], atk_idx[la]])
    perm = np.random.RandomState(seed).choice(len(pos), len(pos), replace=False)
    pos = pos[perm]
    want = np.sort(pos); parts = []; start = 0
    for ch in pd.read_csv(path, dtype=str, chunksize=chunk, **KW):
        lo, hi = start, start + len(ch)
        sel = want[(want >= lo) & (want < hi)] - lo
        if len(sel):
            part = ch.iloc[sel].copy(); part.index = sel + lo; parts.append(part)
        start = hi
    assert start == len(valid), "pass 2 row count differs from pass 1"
    df = pd.concat(parts).loc[pos]
    for c in df.columns:
        if numeric[c]: df[c] = pd.to_numeric(df[c])
    df.columns = df.columns.str.strip()
    return df.reset_index(drop=True)

def load_sample(path, max_rows, seed, standard_loader, big_bytes=1_000_000_000):
    """Standard loader below 1 GB, memory-safe loader above (both verified equal on development files)."""
    if os.path.getsize(path) > big_bytes: return load_sample_lowmem(path, max_rows, seed)
    return standard_loader(path, max_rows, seed=seed)
