"""Header profiles for R schema rule (protocol v1.6, Section 3). Reads ONLY the header row of each file
(nrows=0: no values, no labels) and applies the harness own post_mapping_header function.
usage: python make_header_profiles.py --csv NAME=PATH [--csv NAME2=PATH2 ...] --out header_profiles.json"""
import argparse, json, os, sys, hashlib
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness2 as H
ap = argparse.ArgumentParser()
ap.add_argument("--csv", action="append", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--mapping", default=H.DEFAULTS["mapping"])
a = ap.parse_args(); mapping = json.load(open(a.mapping)); out = {}
for item in a.csv:
    name, path = item.split("=", 1)
    hdr = pd.read_csv(path, nrows=0, encoding="utf-8", encoding_errors="replace").columns.str.strip()
    out[name] = H.post_mapping_header(pd.DataFrame(columns=list(hdr)), mapping)
    print(name, os.path.basename(path), len(out[name]), "columns; header sha256", hashlib.sha256("|".join(out[name]).encode()).hexdigest()[:16])
json.dump(out, open(a.out, "w"), indent=1)
