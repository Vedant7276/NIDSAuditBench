"""Degradation-only set (at least one of C1-C4, and neither C5 nor the
inference-failure column E) with and without the G3/G4 penalties.
Reuses removed_verdict() from ablate_check_g.py unchanged (its source up to
'def evaluate' is exec'd, so nothing is recomputed differently). Reads the
ledger for the condition columns; writes nothing."""
import csv, glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "ablate_check_g.py")).read().split("def evaluate")[0]
exec(src)   # defines derive, conf, tier, removed_verdict, RELABEL, HERE

cands = [sys.argv[1]] if len(sys.argv) > 1 else [
    "results/ledger_v2.csv", "../results/ledger_v2.csv", "ledger_v2.csv"]
led_path = next((c for c in cands if os.path.exists(c)), None)
assert led_path, "ledger not found; pass its path as argv[1]"
T = lambda v: str(v).strip().lower() in ("1", "1.0", "true")
ledger = list(csv.DictReader(open(led_path)))

def dkey(s): return re.sub(r"[^0-9]", "", s)
dev = {}
for path in sorted(glob.glob("out_full_*/**/benchmark_results.json", recursive=True)):
    dev[path.split("/")[0].replace("out_full_", "")] = json.load(open(path))["results"]

def match_day(label):
    k = dkey(label)
    m = [d for d in dev if dkey(d).startswith(k) or k.startswith(dkey(d))]
    assert len(m) == 1, (label, list(dev))
    return m[0]

tot = [0, 0, 0]
print("DEGRADATION-ONLY SET (C1-C4 fired, C5 and E not fired), development files")
for day in sorted({r["day"] for r in ledger}):
    rows = {r["fault_id"]: r for r in dev[match_day(day)]}
    deg = [r["fault_id"] for r in ledger if r["day"] == day
           and any(T(r[c]) for c in ("C1", "C2", "C3", "C4"))
           and not T(r["C5"]) and not T(r["E"])]
    kept = [f for f in deg if not rows[f]["auditor_verdict"].startswith("SAFE")]
    rem = [f for f in deg if not removed_verdict(rows[f])[0].startswith("SAFE")]
    lost = [f for f in kept if f not in rem]
    print(f"  {day:10} n={len(deg)}  flagged as published={len(kept)}  "
          f"flagged with G3/G4 removed={len(rem)}  lost={lost}")
    print(f"             set={deg}")
    tot[0] += len(deg); tot[1] += len(kept); tot[2] += len(rem)
print(f"  pooled: n={tot[0]}  published={tot[1]}  without G3/G4={tot[2]}")
print("  (paper: 7/4 Fri-16, 5/3 Thu-15, 2/1 Wed-14, pooled 14 / 8)")
assert tot[0] == 14 and tot[1] == 8, "published counts differ from the paper"
