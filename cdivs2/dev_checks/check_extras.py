"""Development-file-only check: does a correct pipeline change when the raw file carries the four identifier columns
(Flow ID, Src IP, Src Port, Dst IP) that Tue-20-02 has and the development files do not? The sample is the dev file
Wed-14-02 (seed 42); four columns are inserted at the front of the raw frame; K00 is run with and without them.
No evaluation file is read. Usage: python check_extras.py DEV_CSV"""
import os, sys, types
import numpy as np
sys.path.insert(0, os.path.expanduser("~/nids_audit_bundle_v2/cdivs2/code"))
import harness2 as H, loader2

def main(csv, over=None):
    d = dict(H.DEFAULTS); d.update(over or {})
    a = types.SimpleNamespace(m1_threshold_pct=10.0, **d)
    S = H.Setup(a)
    raw = loader2.load_sample(csv, 20000, 42, S.load_ids2018)
    n = len(raw); rng = np.random.RandomState(0)
    ex = raw.copy()
    ips = ["192.168.%d.%d" % (rng.randint(0, 255), rng.randint(1, 255)) for _ in range(n)]
    ex.insert(0, "Dst IP", ["172.31.%d.%d" % (rng.randint(0, 255), rng.randint(1, 255)) for _ in range(n)])
    ex.insert(0, "Src Port", rng.randint(1024, 65535, n))
    ex.insert(0, "Src IP", ips)
    ex.insert(0, "Flow ID", ["%s-x-%d-6" % (ips[i], i) for i in range(n)])
    out = {}
    for mk in ("M1", "M2", "M3"):
        for tag, df in (("plain", raw), ("with 4 identifier columns", ex)):
            r, _ = H.run_config(S, mk, "K00", df)
            out[(mk, tag)] = r
            print(mk, tag, r["verdict"], round(r["pvs"], 4), {k: round(v, 3) for k, v in r["S"].items()}, r["reason_codes"])
        a0, a1 = out[(mk, "plain")], out[(mk, "with 4 identifier columns")]
        print(mk, "IDENTICAL verdict and PVS:", a0["verdict"] == a1["verdict"] and abs(a0["pvs"] - a1["pvs"]) < 1e-12, "| S equal:", a0["S"] == a1["S"], "| codes equal:", a0["reason_codes"] == a1["reason_codes"])

if __name__ == "__main__":
    main(sys.argv[1])
