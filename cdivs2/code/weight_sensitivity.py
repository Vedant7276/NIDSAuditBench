import io, re, sys, contextlib
import analyze2 as A

KEYS = ["S_schema", "S_order", "S_preprocessing", "S_quality", "S_degeneracy"]
BASE = [0.25, 0.20, 0.25, 0.15, 0.15]
ARGS = ["analyze2.py", "--file", "Tue-20-02=../run_tue20", "--file", "Wed-21-02=../run_wed21", "--profiles", "../header_profiles_v2.json", "--reps", "200"]
NAMES = {"SAFE": "SAFE_FOR_INFERENCE", "CAUTION": "CAUTION_REVIEW_REQUIRED", "UNSAFE": "UNSAFE_DO_NOT_DEPLOY"}
MISMATCH = [0]
ORIG_LOAD = A.load

def make_load(w):
    def load2(d):
        runs = ORIG_LOAD(d)
        for r in runs.values():
            new = sum(w[i] * r["S"][KEYS[i]] for i in range(5))
            if r["verdict"].startswith("UNSAFE") and r["pvs"] >= 0.50:
                v = r["verdict"]
            else:
                v = NAMES[A.tier(new)]
            if v.split("_")[0] != r["verdict"].split("_")[0]:
                MISMATCH[0] += 1
            r["pvs"] = new
            r["verdict"] = v
        return runs
    return load2

def variants():
    out = [("baseline", BASE), ("equal", [0.2] * 5)]
    for i in range(5):
        for f in (0.5, 1.5):
            w = list(BASE)
            w[i] *= f
            s = sum(w)
            w = [x / s for x in w]
            out.append((KEYS[i][2:] + " x" + str(f), w))
    return out

def run(w):
    A.load = make_load(w)
    sys.argv = list(ARGS)
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            A.main()
    except SystemExit:
        pass
    return buf.getvalue()

def parse(text):
    res = {}
    for sec in re.split(r"=+ model ", text)[1:]:
        rows = {}
        pat = r"^(CDIVS|R|R\+CDIVS)\s+(\d+)/15\s+\[[^\]]*\]\s+\d+/15\s+\d+/15\s+(\d+)/8"
        for g in re.finditer(pat, sec, re.M):
            rows[g.group(1)] = (int(g.group(2)), int(g.group(3)))
        res[sec[:2]] = rows
    p = re.search(r"difference (-?\d+) \(need >= 2\); control observations flagged by R\+CDIVS but not R: (\d+) \(need 0\) -> (NOT MET|MET)", text)
    return res, p

print("variant | weights | per model: C = CDIVS detections of 15, R, R+C, fa = controls flagged by R+CDIVS of 8 | M2 primary | tier changes vs stored")
for name, w in variants():
    MISMATCH[0] = 0
    res, p = parse(run(w))
    parts = []
    for m in ("M1", "M2", "M3"):
        r = res.get(m, {})
        parts.append(m + " C" + str(r.get("CDIVS", ("?", "?"))[0]) + " R" + str(r.get("R", ("?", "?"))[0]) + " R+C" + str(r.get("R+CDIVS", ("?", "?"))[0]) + " fa" + str(r.get("R+CDIVS", ("?", "?"))[1]))
    prim = (p.group(3) + " diff " + p.group(1) + " ctrl " + p.group(2)) if p else "no-primary-line"
    print(name, [round(x, 3) for x in w], " | ".join(parts), "| M2 primary:", prim, "| tier changes:", MISMATCH[0])
