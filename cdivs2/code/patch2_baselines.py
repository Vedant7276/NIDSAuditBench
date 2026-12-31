p = "run_baselines.py"
s = open(p).read()
a = "            ft.presence.min_fraction = 0.99\n"
assert s.count(a) == 1
open(p, "w").write(s.replace(a, a + '            ft.ClearField("value_count")\n'))
print("patched")
