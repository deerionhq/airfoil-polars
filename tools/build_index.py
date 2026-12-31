#!/usr/bin/env python3
"""data/polars/*.json.gz -> data/index.json (id, name, source, thickness, camber). Usage: build_index.py <root>"""
import gzip, json, os, sys

root = os.path.abspath(sys.argv[1]); db = os.path.join(root, "data", "polars"); foils = []; res = set(); ncrits = set()

def at(side, x):
    s = sorted(side)
    for (x0, y0), (x1, y1) in zip(s, s[1:]):
        if x0 <= x <= x1: return y0 + (y1 - y0) * ((x - x0) / (x1 - x0) if x1 > x0 else 0)
    return 0.0

for name in sorted(os.listdir(db)):
    if not name.endswith(".json.gz"): continue
    with gzip.open(os.path.join(db, name), "rt") as f: d = json.load(f)
    xs, ys = d["pts"][0::2], d["pts"][1::2]
    le = min(range(len(xs)), key=lambda i: xs[i]); up = list(zip(xs[:le + 1], ys[:le + 1])); lo = list(zip(xs[le:], ys[le:]))
    grid = [i / 100 for i in range(1, 100)]
    t = max(at(up, x) - at(lo, x) for x in grid); c = max(((at(up, x) + at(lo, x)) / 2 for x in grid), key=abs)
    for k, v in d["polars"].items(): ncrits.add(int(k[1:])); res.update(map(int, v))
    foils.append({"id": d["id"], "name": d["name"], "src": d["src"], "t": round(t, 4), "c": round(c, 4), "n": sorted(int(k[1:]) for k in d["polars"])})
with open(os.path.join(root, "data", "index.json"), "w") as f:
    json.dump({"re": sorted(res), "ncrit": sorted(ncrits), "foils": foils}, f, separators=(",", ":"))
print(len(foils), "airfoils")
