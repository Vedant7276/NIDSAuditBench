import json, os
FILES = [("Thu-22-02", "../screen_thu22"), ("Fri-23-02", "../screen_fri23"),
         ("Wed-28-02", "../screen_wed28"), ("Thu-01-03", "../screen_thu01"),
         ("Fri-02-03", "../screen_fri02")]
for name, d in FILES:
    out = []
    for m in ("M1", "M2", "M3"):
        p = os.path.join(d, m + "_K00_s42.json")
        if not os.path.exists(p):
            out.append(m + " missing")
            continue
        pf = json.load(open(p))["perf"]
        r, a = pf["attack_recall"], pf["roc_auc"]
        tag = ""
        if m == "M2":
            tag = " eligible=%s collapsed=%s QUALIFIES=%s" % (a >= 0.70, r < 0.01, a >= 0.70 and r < 0.01)
        out.append("%s recall=%.4f auc=%.4f thr=%s%s" % (m, r, a, pf["threshold_pct"], tag))
    print(name)
    for o in out:
        print("  " + o)
