import os, shutil
r = open("run_benchmark.py").read()
assert "sample_seed" not in r, "already patched"

a = "    max_rows:     int = 20_000,\n) -> dict:"
assert r.count(a) == 1, "signature"
r = r.replace(a, "    max_rows:     int = 20_000,\n    sample_seed:  int = 42,\n) -> dict:")

b = "df_raw = load_ids2018(target_csv, max_rows)"
assert r.count(b) == 1, "load call"
r = r.replace(b, "df_raw = load_ids2018(target_csv, max_rows, seed=sample_seed)")

c = '    parser.add_argument("--max-rows",     type=int, default=20_000)\n'
assert r.count(c) == 1, "argparse"
r = r.replace(c, c + '    parser.add_argument("--sample-seed",  type=int, default=42)\n')

d = "        max_rows     = args.max_rows,\n"
assert r.count(d) == 1, "call site (%d)" % r.count(d)
r = r.replace(d, d + "        sample_seed  = args.sample_seed,\n")

shutil.copy("run_benchmark.py", "run_benchmark.py.pre_seed")
open("run_benchmark.py", "w").write(r)

V2 = os.path.expanduser("~/nids_run_v2/src")
for f in ("fault_injector.py", "run_benchmark.py"):
    shutil.copy(f, V2 + "/" + f)
print("seed option added; v2 copy refreshed")
