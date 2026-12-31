#!/usr/bin/env python3
"""Check every data file: structure, numbers, ordering, coverage. Exits 1 on a structural fault. Usage: check.py <root>"""
import collections, gzip, json, math, os, sys
from multiprocessing import Pool

ROOT = os.path.abspath(sys.argv[1]); DB = os.path.join(ROOT, "data", "polars")
RES = [20000, 30000, 50000, 75000, 100000, 150000, 200000, 300000, 500000, 750000, 1000000, 1500000, 2000000, 3000000]

def one(name):
    with gzip.open(os.path.join(DB, name), "rt") as f: d = json.load(f)
    bad = []; sizes = []; jumps = 0
    if d["id"] + ".json.gz" != name: bad.append("id")
    if set(d["polars"]) != {"n9", "n5"} or any(list(map(int, v)) != RES for v in d["polars"].values()): bad.append("polars")
    if len(d["pts"]) % 2 or len(d["pts"]) < 40: bad.append("pts")
    for v in d["polars"].values():
        for p in v.values():
            sizes.append(len(p)); a = [r[0] for r in p]
            if any(len(r) != 6 or not all(math.isfinite(x) for x in r) or r[2] <= 0 for r in p): bad.append("row")
            if any(y <= x for x, y in zip(a, a[1:])): bad.append("order")
            jumps += any(y[0] - x[0] < .26 and abs(y[1] - x[1]) > .5 for x, y in zip(p, p[1:]))
    return name, bad, sizes, jumps

if __name__ == "__main__":
    with Pool(min(6, os.cpu_count())) as pool: out = pool.map(one, sorted(os.listdir(DB)), chunksize=40)
    sizes = [s for o in out for s in o[2]]; faults = [(o[0], o[1]) for o in out if o[1]]
    ids = {f["id"] for f in json.load(open(os.path.join(ROOT, "data", "index.json")))["foils"]}
    if ids != {o[0][:-8] for o in out}: faults.append(("index.json", "does not match the files"))
    print(f"airfoils {len(out)}, polars {len(sizes)}, points {sum(sizes)}")
    print(f"empty polars {sizes.count(0)}, under 30 points {sum(0 < s < 30 for s in sizes)}, 60 or more {sum(s >= 60 for s in sizes)}")
    print(f"polars with a cl jump over 0.5 between neighbours: {sum(o[3] for o in out)}; empty airfoils {sum(not any(o[2]) for o in out)}")
    print("structural faults:", faults or "none"); sys.exit(bool(faults))
