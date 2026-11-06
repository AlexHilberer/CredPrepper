"""Compares two folders of screenshots from visual.js: python3 compare_screens.py before after [tolerance in percent]."""
import os
import sys

from PIL import Image, ImageChops

before, after = sys.argv[1], sys.argv[2]
tolerance = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05
names = sorted(name for name in os.listdir(before) if name.endswith(".png"))
worst = 0.0
failures = []
for name in names:
    other = os.path.join(after, name)
    if not os.path.exists(other):
        failures.append(f"{name}: missing after")
        continue
    a, b = Image.open(os.path.join(before, name)).convert("RGB"), Image.open(other).convert("RGB")
    if a.size != b.size:
        failures.append(f"{name}: size {a.size} -> {b.size}")
        continue
    diff = ImageChops.difference(a, b).convert("L").point(lambda value: 255 if value > 24 else 0)
    changed = sum(1 for value in diff.getdata() if value) / (a.size[0] * a.size[1]) * 100
    worst = max(worst, changed)
    if changed > tolerance:
        failures.append(f"{name}: {changed:.3f}% of pixels differ")
print(f"{len(names)} screens compared, worst difference {worst:.3f}%")
print("\n".join(failures) if failures else "NO DIFFERENCES ABOVE TOLERANCE")
sys.exit(1 if failures else 0)
