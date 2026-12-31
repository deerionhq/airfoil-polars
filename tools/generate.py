#!/usr/bin/env python3
"""Generate XFOIL polars for the UIUC catalogue and the NACA 4-digit family.

One file per airfoil: <root>/data/polars/<id>.json.gz (format: see README).
Resumable: an airfoil/Ncrit pair that is already on disk is skipped.

Usage: generate.py <root> [workers] [ncrits, e.g. 9,5]
Needs: <root>/work/xfoil          XFOIL 6.99x executable (not included, GPL)
       <root>/work/uiuc-selig.txt made by prepare_catalog.py
Env:   ONLY=e387,s1223            solve only these ids
       SHARD=k/n                  solve every n-th airfoil, starting at k
"""
import gzip, json, math, os, select, shutil, subprocess, sys, tempfile, time
from multiprocessing import Pool

ROOT = os.path.abspath(sys.argv[1])
WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 8
NCRITS = [int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "9,5").split(",")]
XF = os.path.join(ROOT, "work", "xfoil")
CAT = os.path.join(ROOT, "work", "uiuc-selig.txt")
DB = os.path.join(ROOT, "data", "polars")
TMP = os.path.join(ROOT, "work", "tmp")
FIX = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "corrections.json")))
RES = [20000, 30000, 50000, 75000, 100000, 150000, 200000, 300000, 500000, 750000, 1000000, 1500000, 2000000, 3000000]
STEP = 0.25

def naca4(code, n=100):
    m = int(code[0]) / 100; p = int(code[1]) / 10; t = int(code[2:]) / 100
    U = []; L = []
    for i in range(n + 1):
        x = (1 - math.cos(math.pi * i / n)) / 2
        yt = 5 * t * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4)  # closed trailing edge
        if m == 0 or p == 0: yc = 0; s = 0
        elif x < p: yc = m / (p * p) * (2 * p * x - x * x); s = 2 * m / (p * p) * (p - x)
        else: yc = m / ((1 - p) ** 2) * ((1 - 2 * p) + 2 * p * x - x * x); s = 2 * m / ((1 - p) ** 2) * (p - x)
        th = math.atan(s)
        U.append((x - yt * math.sin(th), yc + yt * math.cos(th))); L.append((x + yt * math.sin(th), yc - yt * math.cos(th)))
    return list(reversed(U)) + L[1:]

def catalog():
    out = []; cur = None
    for line in open(CAT, encoding="latin-1"):
        if line.startswith("@@ "):
            if cur and len(cur["pts"]) >= 20: out.append(cur)
            fn = line[3:].strip(); cur = {"id": fn[:-4].lower() if fn.lower().endswith(".dat") else fn.lower(), "name": None, "pts": []}
            continue
        if cur is None: continue
        if cur["name"] is None: cur["name"] = line.strip()[:80] or cur["id"]; continue
        v = line.split()
        if len(v) == 2:
            try: cur["pts"].append((float(v[0]), float(v[1])))
            except ValueError: pass
    if cur and len(cur["pts"]) >= 20: out.append(cur)
    return out

def selig(pts):
    """Convert Lednicer order (upper and lower listed separately, both 0 to 1) to Selig order; leave Selig input alone."""
    xs = [p[0] for p in pts]
    if max(xs) > 1.5:  # Lednicer: the first line holds the point counts
        nu, nl = int(pts[0][0]), int(pts[0][1]); body = pts[1:]
        up, lo = body[:nu], body[nu:nu + nl]
        return list(reversed(up)) + lo[1:]
    return pts

def corrected(fid, pts):
    """Drop source points listed in corrections.json (typos, doubled points)."""
    bad = {tuple(p) for p in FIX["dropped_points"].get(fid, [])}
    pts = [p for p in pts if tuple(p) not in bad]
    if fid in FIX["doubled_points"]: pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
    return pts

def open_te(pts, gap, blend=0.1):
    """Open the trailing edge by `gap` chords, half on each surface, fading out ahead of x=1. Camber is unchanged."""
    le = min(range(len(pts)), key=lambda i: pts[i][0])
    return [(x, y + (1 if i < le else -1 if i > le else 0) * gap / 2 * math.exp(-(1 - x) / blend)) for i, (x, y) in enumerate(pts)]

def resample(pts, per=80):
    le = min(range(len(pts)), key=lambda i: pts[i][0])
    def samp(s, count):
        L = [0.0]
        for i in range(1, len(s)): L.append(L[-1] + math.hypot(s[i][0] - s[i - 1][0], s[i][1] - s[i - 1][1]))
        tot = L[-1]; out = []; seg = 1
        for i in range(count):
            d = tot * (1 - math.cos(math.pi * i / (count - 1))) / 2
            while seg < len(L) - 1 and L[seg] < d: seg += 1
            sp = L[seg] - L[seg - 1]; r = (d - L[seg - 1]) / sp if sp > 0 else 0
            a = s[seg - 1]; b = s[seg]; out.append((a[0] + (b[0] - a[0]) * r, a[1] + (b[1] - a[1]) * r))
        return out
    if le < 3 or le > len(pts) - 4: return pts
    return samp(pts[:le + 1], per) + samp(pts[le:], per)[1:]

class Xfoil:
    """Drives XFOIL one command at a time, reading up to the next prompt so convergence failures are seen."""
    def __init__(self, w, re, ncrit, iters, polar="polar.txt"):
        self.p = subprocess.Popen(["nice", "-n", os.environ.get("NICE", "0"), XF], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, cwd=w, bufsize=0)
        for c in ["PLOP", "G F", "", "LOAD p.dat", "PANE", "OPER", f"VISC {re}", "VPAR", f"N {ncrit}", "", f"ITER {iters}", "PACC", polar, ""]:
            self.send(c)
        self.drain()

    def drain(self):
        """Discard pending output (extra prompts) so each reply belongs to its own command."""
        while True:
            r, _, _ = select.select([self.p.stdout], [], [], 0.05)
            if not r: return
            if not os.read(self.p.stdout.fileno(), 65536): return

    def send(self, cmd, limit=6.0):
        self.p.stdin.write((cmd + "\n").encode()); self.p.stdin.flush()
        buf = b""; t0 = time.time()
        while time.time() - t0 < limit:
            r, _, _ = select.select([self.p.stdout], [], [], 1.0)
            if not r:
                if self.p.poll() is not None: raise RuntimeError("xfoil exited")
                continue
            chunk = os.read(self.p.stdout.fileno(), 65536)
            if not chunk: raise RuntimeError("xfoil exited")
            buf += chunk
            if re_prompt.search(buf[-200:]): return buf.decode("latin-1")
        raise TimeoutError(cmd)

    def close(self):
        try: self.p.stdin.write(b"PACC\n\n\nQUIT\n"); self.p.stdin.flush(); self.p.wait(1)
        except Exception: pass
        if self.p.poll() is None: self.p.kill(); self.p.wait()

re_prompt = __import__("re").compile(rb"\w>\s*$")

def sweep(pts, re, ncrit, alphas, iters=150):
    """Solve the alphas in order. When one fails, reset the boundary layer (INIT), re-solve the last converged alpha and
    retry through a half step. Four failures in a row count as past stall and end the sweep."""
    w = tempfile.mkdtemp(dir=TMP)
    try:
        with open(os.path.join(w, "p.dat"), "w") as f:
            f.write("AIRFOIL\n"); [f.write(f"{x:.7f} {y:.7f}\n") for x, y in pts]
        # An alpha that takes over 6 s (0.1 s is normal) restarts XFOIL; the sweep continues from the next alpha.
        todo = list(alphas); restarts = 0; files = []
        while todo and restarts <= 3:
            name = f"polar{restarts}.txt"; files.append(name)
            try:
                xf = Xfoil(w, re, ncrit, iters, name)
            except (TimeoutError, RuntimeError):
                break
            last = None; fails = 0
            try:
                while todo:
                    a = todo[0]
                    if "VISCAL:  Convergence failed" not in xf.send(f"ALFA {a}"):
                        last = a; fails = 0; todo.pop(0); continue
                    xf.send("INIT")
                    if last is not None: xf.send(f"ALFA {last}")
                    if "VISCAL:  Convergence failed" not in xf.send(f"ALFA {(a + last) / 2 if last is not None else a}") and \
                       "VISCAL:  Convergence failed" not in xf.send(f"ALFA {a}"):
                        last = a; fails = 0; todo.pop(0); continue
                    todo.pop(0); fails += 1; xf.send("INIT")
                    if last is not None: xf.send(f"ALFA {last}")
                    if fails >= 4: todo = []
            except (TimeoutError, RuntimeError):
                if todo: todo.pop(0)
                restarts += 1
            finally:
                xf.close()
        rows = []
        for name in files:
            try:
                lines = open(os.path.join(w, name)).read().splitlines()
            except FileNotFoundError:
                continue
            started = False
            for line in lines:
                if not started: started = line.strip().startswith("------"); continue
                v = line.split()
                if len(v) >= 6:
                    # The XFOIL build used here writes a broken Bot_Xtr column, so only upper-surface transition is kept.
                    a, cl, cd, cdp, cm, xu = map(float, v[:6])
                    if cd > 0 and 0 <= xu <= 1.01: rows.append([round(a, 2), round(cl, 4), round(cd, 5), round(cdp, 5), round(cm, 4), round(xu, 3)])
        # Half-step retry alphas are not part of the grid.
        grid = set(alphas)
        return [r for r in rows if r[0] in grid]
    finally:
        shutil.rmtree(w, ignore_errors=True)

def path(fid): return os.path.join(DB, fid + ".json.gz")

def one(item):
    fid = item["id"]
    try:
        doc = json.load(gzip.open(path(fid), "rt")) if os.path.exists(path(fid)) else None
    except Exception:
        doc = None
    if doc is None:
        doc = {"id": fid, "name": item["name"], "src": item["src"], "pts": [round(c, 5) for p in resample(item["pts"], 60) for c in p], "polars": {}}
    solver = item["pts"] if len(item["pts"]) <= 300 else resample(item["pts"], 120)
    if fid in FIX["te_gap"]:
        doc["teGap"] = FIX["te_gap"][fid]; solver = open_te(item["pts"], doc["teGap"])
    if fid in FIX["dropped_points"]: doc["dropped"] = FIX["dropped_points"][fid]
    t0 = time.time(); done = 0
    for n in NCRITS:
        key = f"n{n}"
        if key in doc["polars"] and len(doc["polars"][key]) == len(RES): continue
        pol = {}
        for re in RES:
            ups = [round(i * STEP, 2) for i in range(int(22 / STEP) + 1)]
            dns = [round(-i * STEP, 2) for i in range(1, int(12 / STEP) + 1)]
            rows = {r[0]: r for r in sweep(solver, re, n, dns) + sweep(solver, re, n, ups)}
            # Sparse polar (XFOIL oscillates at exactly this Re): retry with Re shifted by 3 % and keep the fuller one.
            if len(rows) < 60:
                for k in (1.03, 0.97):
                    alt = {r[0]: r for r in sweep(solver, re * k, n, dns) + sweep(solver, re * k, n, ups)}
                    if len(alt) > len(rows) + 10:
                        rows = alt; doc.setdefault("shifted", {})[f"{key}/{re}"] = round(re * k)
                    if len(rows) >= 60: break
            pol[str(re)] = [rows[k] for k in sorted(rows)]
        doc["polars"][key] = pol; done += 1
        tmpf = path(fid) + ".part"
        with gzip.open(tmpf, "wt") as f: json.dump(doc, f, separators=(",", ":"))
        os.replace(tmpf, path(fid))
    return fid, done, round(time.time() - t0, 1)

def main():
    os.makedirs(DB, exist_ok=True); os.makedirs(TMP, exist_ok=True)
    items = []
    # NACA 4-digit family first (camber 0-9 %, position 10-90 %, thickness 6-25 %), then the UIUC catalogue.
    for m in range(10):
        for p in ([0] if m == 0 else range(1, 10)):
            for t in range(6, 26):
                code = f"{m}{p}{t:02d}"
                if f"naca{code}" in FIX["excluded"]: continue
                items.append({"id": f"naca{code}", "name": f"NACA {code}", "src": "naca4", "pts": naca4(code)})
    have = {i["id"] for i in items}
    for c in catalog():
        if c["id"] in have or c["id"] in FIX["excluded"]: continue  # same NACA section: keep the one from the formula
        items.append({"id": c["id"], "name": c["name"], "src": "uiuc", "pts": corrected(c["id"], selig(c["pts"]))})
    if os.environ.get("SHARD"):
        k_, n_ = map(int, os.environ["SHARD"].split("/")); items = items[k_::n_]
    if os.environ.get("ONLY"): items = [i for i in items if i["id"] in os.environ["ONLY"].split(",")]
    print(f"{len(items)} airfoils, {len(RES)} Re, Ncrit {NCRITS}, {WORKERS} workers", flush=True)
    t0 = time.time(); k = 0
    with Pool(WORKERS) as pool:
        for fid, done, dt in pool.imap_unordered(one, items):
            k += 1
            if done: print(f"{k}/{len(items)} {fid} {dt}s  ({round((time.time() - t0) / 60)} min total)", flush=True)

if __name__ == "__main__":
    main()
