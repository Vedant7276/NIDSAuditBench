"""Patch 3 for cdivs2/code: harness2.py uses loader2.load_sample (memory-safe loader above 1 GB) and tests text columns by is_numeric_dtype, not dtype == object;
test_harness2.py gains T9 (loader equality on the three development files only).
Usage: python patch3.py   (run inside cdivs2/code; keeps .pre_patch3 backups; fails if text differs)"""
def sub(path, old, new):
    s = open(path).read(); assert s.count(old) == 1, (path, old[:60]); open(path + ".pre_patch3", "w").write(s)
    open(path, "w").write(s.replace(old, new))

sub("harness2.py", "import faults2\nfrom models2 import M2Deployed", "import faults2, loader2\nfrom models2 import M2Deployed")
sub("harness2.py", "if seed not in cache: cache[seed] = S.load_ids2018(a.csv, a.max_rows, seed=seed)",
    "if seed not in cache: cache[seed] = loader2.load_sample(a.csv, a.max_rows, seed, S.load_ids2018)")

sub("harness2.py", "        if col.dtype != object: continue\n", "        if pd.api.types.is_numeric_dtype(col): continue\n")

T9 = '''    import loader2, glob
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
                ok = bool((S.get_label(x) == S.get_label(y)).all()) and \\
                     H.raw_nonnumeric_count(x, S.mapping, S.names) == H.raw_nonnumeric_count(y, S.mapping, S.names)
                try: pd.testing.assert_frame_equal(S.align(x), S.align(y))
                except AssertionError: ok = False
            report("T9 lowmem loader equals load_ids2018: %s seed %d (%d rows)" % (pref, sd, len(x)), ok)
            del x, y
'''
sub("test_harness2.py", "    bad = [n for n, ok in results if not ok]", T9 + "    bad = [n for n, ok in results if not ok]")
print("patch3 applied")
