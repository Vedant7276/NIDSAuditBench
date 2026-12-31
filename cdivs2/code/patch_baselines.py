p = "run_baselines.py"
s = open(p).read()
R = [
("    sch, sch_dom = tfdv.infer_schema(s_ref), tfdv.infer_schema(s_ref)\n    for j, c in enumerate(names):\n",
 "    sch, sch_tol, sch_dom = [tfdv.infer_schema(s_ref) for _ in range(3)]\n    for s in (sch_tol, sch_dom):\n        for ft in s.feature:\n            ft.presence.min_fraction = 0.99\n    for j, c in enumerate(names):\n"),
("    return sch, sch_dom\n", "    return sch, sch_tol, sch_dom\n"),
("def tfdv_flags(df, sch, sch_dom):", "def tfdv_flags(df, sch, sch_tol, sch_dom):"),
('(("TFDV-default", sch), ("TFDV-domain", sch_dom))', '(("TFDV-default", sch), ("TFDV-tolerant", sch_tol), ("TFDV-tol-domain", sch_dom))'),
("    sch, sch_dom = tfdv_schemas(ref, names, minv, maxv)\n", "    sch, sch_tol, sch_dom = tfdv_schemas(ref, names, minv, maxv)\n"),
("tfdv_flags(df, sch, sch_dom))", "tfdv_flags(df, sch, sch_tol, sch_dom))"),
('TFDV %-5s TFDV-domain %-5s"', 'TFDV %-5s tol %-5s tol+domain %-5s"'),
('r["TFDV-default"]["flag"], r["TFDV-domain"]["flag"])', 'r["TFDV-default"]["flag"], r["TFDV-tolerant"]["flag"], r["TFDV-tol-domain"]["flag"])'),
]
for a, b in R:
    assert s.count(a) == 1, a[:50]
    s = s.replace(a, b)
open(p, "w").write(s)
print("patched")
