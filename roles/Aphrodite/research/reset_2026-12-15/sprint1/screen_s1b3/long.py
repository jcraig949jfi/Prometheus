"""S1b3. Long no-memory solver and runner. usage: long.py test | one W FID | run WORKERS | report. Plan: ../SCREEN_S1B3_PLAN.md"""
import collections, json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "screen_s1b2"))
import numpy as np
import later as L
from later import C, D, F, X, XS, US, SS, UI, UBANK, SBANK, RED, Map, lam, S5, N5, N7, GRID, ev, sub
CAP, TOTAL = 1500.0, 23.5 * 3600
OUT = HERE / "rows"
U7 = L.Bank([(X, 1, GRID)], 41, 7); UD7 = L.Dag(U7)
assert len(U7.S["I"]) == N7

class Long(L.Solver):
    def p4(self):
        xs = [x for x, _ in self.exs]; ix = [np.array(l, int) + 20 for l in xs]
        st = {"maps": self.maps(ix), "scans": self.scans(xs), "outer_fold": self.outer_fold(xs), "outer_agg": self.outer_agg(ix)}
        used = {k: 0.0 for k in st}; self.steps = collections.Counter(); self.done = []
        while st and not self.hits:
            k = min(st, key=lambda k: used[k]); t = time.process_time(); self.tick()
            try: next(st[k]); self.steps[k] += 1
            except StopIteration: del st[k]; self.done.append(k)
            used[k] += time.process_time() - t
            if len(self.cache) > 4000: self.cache.clear()

    def maps(self, ix):
        seen = set()
        for i in range(N7):
            if US[i] < 2: continue
            M = [UI[i][k] for k in ix]; key = np.concatenate(M).tobytes()
            if key in seen or any((m == F).any() for m in M): continue
            seen.add(key); self.fold_over(M, Map(UBANK.term("I", i), XS), int(US[i]) + 1); yield

    def scans(self, xs):
        seen = set()
        for i in range(len(SS)):
            s = SBANK.term("I", i)
            if D.used(s) != {0, 1}: continue
            for c in (0, 1):
                T = self.traj(s, c, xs)
                if not T or max(abs(v) for l in T for v in l) > 10 ** 17 or repr(T) in seen: continue
                seen.add(repr(T)); self.fold_over(T, ("scanl", lam(2, s), ("int", c), XS), int(SS[i]) + 3); yield

    def outer_fold(self, xs):
        for c in (0, 1):
            N = len(SS); Z = np.full((N, len(xs)), F, np.int64)
            for q, l in enumerate(xs):
                self.tick(); acc = np.full(N, c, np.int64)
                for b in l: acc = L.SD.step(7, acc, int(b))
                Z[:, q] = acc
            yield from self.join(Z, np.arange(S5, N), SS, lambda i, c=c: ("foldl", lam(2, SBANK.term("I", i)), ("int", c), XS))

    def outer_agg(self, ix):
        for r in RED:
            Z = self.agg(UI[:N7], ix, r)
            yield from self.join(Z, np.arange(N5, N7), US, lambda i, r=r: (r, Map(UBANK.term("I", i), XS)))

    def join(self, Z, rows, sizes, build):
        """All pairs (row z, outer body u of size <= 7) with u(z) = y, by bit masks on three examples."""
        rows = rows[(Z[rows] != F).all(1)]
        _, f = np.unique(L.hashes(Z[rows]), return_index=True); rows = rows[np.sort(f)]
        qs = list(self.order[:3])
        for a in range(0, len(rows), 1000):
            r = rows[a:a + 1000]; mask = None
            for q in qs:
                vals, inv = np.unique(Z[r, q], return_inverse=True); bits = []
                for b in range(0, len(vals), 100):
                    self.tick(); bits.append(np.packbits(UD7.points([vals[b:b + 100]], "I", 7) == self.y[q], axis=0).T)
                B = np.concatenate(bits)[inv]; mask = B if mask is None else mask & B
                live = mask.any(1); r, mask = r[live], mask[live]
                if not len(r): break
            for k in range(len(r)):
                for j in np.flatnonzero(np.unpackbits(mask[k])[:N7]):
                    u = UBANK.term("I", int(j))
                    if (ev(u, [Z[r[k]]]) == self.y).all():
                        self.hit(int(US[j] + sizes[r[k]]) + 1, sub(u, 0, build(int(r[k])))); break
            yield

def one(w, fid):
    import run_s1b as R
    from tfs1.e3 import worlds as WD
    t = json.loads((R.PROD / "evaluator" / w / (fid + ".json")).read_text())
    S = Long([(i, o) for i, o in t["dev"]], (), CAP); r = S.solve()
    r["right"] = bool(r["program"] and WD.judge(r["program"], t)["qualified"])
    OUT.mkdir(exist_ok=True)
    (OUT / (fid + ".json")).write_text(json.dumps({"world": w, "family_id": fid, "rung": t["rung"], "witness": t["witness"],
        "long": r, "steps": dict(getattr(S, "steps", {})), "exhausted": getattr(S, "done", [])}, indent=1))

def gate():
    import run_s1b as R
    return {w: json.loads((HERE.parent / "screen_s1b2" / "rows" / (w + ".json")).read_text())["rows"] for w in R.GATE}

def run(n):
    base = sum(a["cpu_s"] for rs in gate().values() for r in rs for k, a in r["arms"].items() if k in ("Own", "Sham"))
    todo = [(w, r["family_id"]) for w, rs in gate().items() for r in rs if not r["arms"]["None"]["program"]]
    todo.sort(key=lambda x: L.np.random.default_rng(int(x[1][1:9], 16) + int(x[1].split("-F")[1][:3])).random())   # mixed order
    def job(x):
        if (OUT / (x[1] + ".json")).exists(): return
        used = base + sum(json.loads(p.read_text())["long"]["cpu_s"] for p in OUT.glob("*.json")) if OUT.exists() else base
        if used + n * CAP > TOTAL: print("ceiling, not started:", x[1], flush=True); return
        p = subprocess.run([sys.executable, __file__, "one", *x], capture_output=True, text=True, creationflags=0x4000)
        r = json.loads((OUT / (x[1] + ".json")).read_text()) if not p.returncode else None
        print(x[1], "ERROR " + p.stderr[-800:] if p.returncode else (r["long"]["status"], r["long"]["right"], r["long"]["cpu_s"], r["steps"]), flush=True)
    with ThreadPoolExecutor(n) as ex: list(ex.map(job, todo))

def form(w):
    return "fold step over a map" if "foldl" in w and "(map" in w else "fold over a scan" if "scanl" in w else "fold over a filter" if "foldl" in w and "filter" in w else "fold, other" if "foldl" in w else "no fold"

def report():
    G = gate(); T = (40, 100, 200, 400, 800, 1500); cur = collections.Counter(); by = collections.defaultdict(collections.Counter); per = {}; oth = collections.Counter(); cpu = 0; miss = []
    for w, rs in G.items():
        c = collections.Counter()
        for r in rs:
            a = r["arms"]; cpu += sum(a[k]["cpu_s"] for k in ("Own", "Sham") if k in a)
            lab = lambda x: "right" if x["right"] else "wrong" if x["program"] else "nothing"
            if a["None"]["program"]:
                for k in ("None", "Own", "Sham"):
                    if k in a: oth["%s %s" % (k, lab(a[k]))] += 1
                continue
            p = OUT / (r["family_id"] + ".json")
            if not p.exists(): miss.append(r["family_id"]); continue
            l = json.loads(p.read_text())["long"]; cpu += l["cpu_s"]; f = form(r["witness"]); c["tasks"] += 1; by[f]["tasks"] += 1
            for k, x in (("Long", l), ("Author", a["Author"]), ("Own", a["Own"]), ("Sham", a["Sham"])):
                c["%s %s" % (k, lab(x))] += 1; by[f]["%s %s" % (k, lab(x))] += 1
            for t in T: cur[t] += l["right"] and l["cpu_s"] <= t + 5
        per[w] = dict(c)
    tot = collections.Counter()
    for c in per.values(): tot.update(c)
    d = [p.get("Own right", 0) - p.get("Long right", 0) for p in per.values()]; o, l, s = tot["Own right"], tot["Long right"], tot["Sham right"]
    v = "INCOMPLETE" if miss else "MEMORY" if o - l >= 9 and sum(x > 0 for x in d) >= 6 and o - s >= 9 else "PATIENCE" if l >= o else "MIXED"
    res = {"verdict": v, "unfinished": miss, "totals": dict(tot), "own_minus_long_by_world": d, "rival_right_by_cpu_s": dict(cur), "by_form": {k: dict(x) for k, x in by.items()},
           "other_88": dict(oth), "core_h": round(cpu / 3600, 2), "worlds": per}
    (HERE / "SCORE.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))

def test():
    import random
    r = random.Random(9)
    for s in ["(sub (gcd (pow 2 3) (foldl (lam a (lam b (sub (mul b (add a 3)) a))) 0 xs)) (foldl (lam a (lam b (sub (mul b (add a 3)) a))) 0 xs))",
              "(foldl (lam a (lam b (sub (mod a 3) b))) 0 (map (lam x (mul x (add x 3))) xs))",
              "(foldl (lam a (lam b (mul b (add a b)))) 0 (scanl (lam a (lam b (sub (mod a 3) b))) 0 xs))"]:
        fn = C.compile_term(C.parse(s), None, None, False); ex = []
        while len(ex) < 12:
            x = [r.randint(-20, 20) for _ in range(r.randint(2, 8))]; y = C.run(fn, x)
            if y != C.FAIL: ex.append((x, y))
        S = Long(ex, (), 300); print(s, "\n   ", S.solve(), dict(getattr(S, "steps", {})), getattr(S, "done", []), flush=True)

if __name__ == "__main__":
    a = sys.argv
    one(a[2], a[3]) if a[1] == "one" else run(int(a[2])) if a[1] == "run" else report() if a[1] == "report" else test()
