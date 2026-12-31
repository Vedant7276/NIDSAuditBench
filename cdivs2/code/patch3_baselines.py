p = "run_baselines.py"
s = open(p).read()
a = 'ft.ClearField("value_count")'
assert s.count(a) == 1
open(p, "w").write(s.replace(a, 'ft.ClearField("shape")'))
print("patched")
