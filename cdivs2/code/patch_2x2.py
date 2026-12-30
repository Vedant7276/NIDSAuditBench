import sys
p = sys.argv[1]
s = open(p).read()
old = s[s.index("def recal_threshold"):s.index("def guard(csv)")]
new = '''def recal_threshold(y, probs):
    """Threshold (percent) maximising balanced accuracy (Youden J = TPR - FPR) on (y, probs); ties go to the highest threshold."""
    from sklearn.metrics import roc_curve
    fpr, tpr, t = roc_curve(np.asarray(y).astype(int), np.asarray(probs, dtype=np.float64), drop_intermediate=False)
    ok = np.isfinite(t)
    fpr, tpr, t = fpr[ok], tpr[ok], t[ok]
    j = tpr - fpr
    best = float(j.max())
    k = np.where(j >= best - 1e-12)[0][0]
    return float(t[k]) * 100.0, best


'''
s = s.replace(old, new)
for a, b in (("(calibration F1 %.4f", "(calibration J %.4f"), ('"cal_f1": f1', '"cal_j": f1')):
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p, "w").write(s)
print("patched", p)
