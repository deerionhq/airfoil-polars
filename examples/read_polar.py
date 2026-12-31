#!/usr/bin/env python3
"""Print one polar and its best cl/cd. Usage: read_polar.py e387 200000 9"""
import gzip, json, os, sys

fid, re, ncrit = (sys.argv[1:] + ["e387", "200000", "9"][len(sys.argv) - 1:])[:3]
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "polars", fid + ".json.gz")
with gzip.open(path, "rt") as f: foil = json.load(f)
polar = foil["polars"]["n" + ncrit][re]
print(foil["name"], "Re", re, "Ncrit", ncrit)
print(" alpha      cl       cd")
for alpha, cl, cd, cdp, cm, xtr in polar[::8]: print(f"{alpha:6.2f} {cl:7.4f} {cd:8.5f}")
if polar:
    best = max(polar, key=lambda r: r[1] / r[2])
    print(f"best cl/cd {best[1] / best[2]:.1f} at alpha {best[0]}")
