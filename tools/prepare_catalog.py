#!/usr/bin/env python3
"""Join the UIUC .dat files into the single text file generate.py reads.

Download coord_seligFmt.zip from https://m-selig.ae.illinois.edu/ads/coord_database.html, unpack it, then:
    prepare_catalog.py <folder with .dat files> work/uiuc-selig.txt
"""
import os, sys

src, out = sys.argv[1], sys.argv[2]
names = sorted((n for n in os.listdir(src) if n.lower().endswith(".dat")), key=str.lower)
with open(out, "w", encoding="latin-1") as f:
    for n in names:
        lines = open(os.path.join(src, n), encoding="latin-1").read().splitlines()
        f.write(f"@@ {n}\n" + "\n".join(" ".join(l.split()) for l in lines if l.strip()) + "\n")
print(len(names), "files")
