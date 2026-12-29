import json, os

RUNS = {"Tue-20-02": "../run_tue20", "Wed-21-02": "../run_wed21"}
CONTROLS = [("K00", "s42"), ("K00", "s43"), ("K00", "s44"), ("K19", "s42")]

for label, d in RUNS.items():
    print("=====", label)
    for m in ("M1", "M2", "M3"):
        for k, s in CONTROLS:
            p = d + "/" + m + "_" + k + "_" + s + ".json"
            if not os.path.exists(p):
                print("missing", p)
                continue
            r = json.load(open(p))
            g = r["checks"]["G_input_degeneracy"]
            codes = [i["code"] for i in g["issues"]]
            pf = r["perf"]
            flag = "" if r["verdict"] == "SAFE_FOR_INFERENCE" else "   <<< FLAGGED"
            print(m, k, s, r["verdict"], "pvs", r["pvs"], "G", g["score"], codes,
                  "dom", pf["dominant_class_rate"], "atk_rec", pf["attack_recall"],
                  "auc", round(pf["roc_auc"], 3), "zero", r["zero_fill_pct"], flag)
            if flag:
                for i in g["issues"]:
                    print("      ", i["code"], i["severity"], i["detail"])
