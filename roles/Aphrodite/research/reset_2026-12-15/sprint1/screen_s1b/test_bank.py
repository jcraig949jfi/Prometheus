"""Every stored value must equal the tfs1 interpreter's value for the rebuilt body. Also prints bank sizes and times."""
import sys, time, random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "beta04"))
import numpy as np
from bank import Bank, F
from tfs1 import core as C

def check(B, envs, n=4000):
    rng = random.Random(1); bad = 0
    for t in "IB":
        N = len(B.S[t])
        for i in rng.sample(range(N), min(n, N)):
            tm = B.term(t, i)
            assert C.size(tm) == B.S[t][i], (tm, B.S[t][i])
            f = C.compile_term(tm, None, None, False)
            for q, e in enumerate(envs):
                try: v = int(f(e))
                except C.Fail: v = int(F)
                bad += v != int(B.V[t][i, q])
    return bad

if __name__ == "__main__":
    g = np.arange(-20, 21)
    for m in (5, 6, 7):
        t0 = time.process_time()
        B = Bank([(("var", 0), 1, g)], 41, m)
        print("unary", m, {k: len(v) for k, v in B.S.items()}, "complete", B.complete, round(time.process_time() - t0, 1), "cpu-s", "mismatches", check(B, [(int(x),) for x in g], 1500), flush=True)
    r = random.Random(0)
    pts = [(r.choice([0, 1, r.randint(-400, 400), r.randint(-10 ** 9, 10 ** 9)]), r.randint(-20, 20)) for _ in range(48)]
    a, b = np.array(pts).T
    for m in (4, 5, 6):
        t0 = time.process_time()
        B = Bank([(("var", 1), 1, a), (("var", 0), 1, b)], 48, m)
        print("binary", m, {k: len(v) for k, v in B.S.items()}, "complete", B.complete, round(time.process_time() - t0, 1), "cpu-s", "mismatches", check(B, pts, 1500), flush=True)

def rand_term(r, t, n, nv):
    """Random body of exactly size n (None if impossible); independent of the bank's generator."""
    if n == 1:
        return None if t == "B" else r.choice([("var", k) for k in range(nv)] * 2 + [("int", k) for k in range(4)])
    ops = [("neg", "I")] if t == "I" else [("not", "B")]
    if n >= 3:
        ops = ops + ([(o, "II") for o in ("add", "sub", "mul", "div", "mod", "gcd", "pow")] if t == "I"
                     else [(o, "II") for o in ("lt", "eq", "gt")] + [(o, "BB") for o in ("and", "or")])
    if t == "I" and n >= 6:
        ops.append(("if", "BII"))
    for _ in range(20):
        op, at = r.choice(ops); left = n - 1; parts = []
        for k in range(len(at) - 1):
            parts.append(r.randint(1, left - (len(at) - 1 - k))); left -= parts[-1]
        a = [rand_term(r, ty, p, nv) for ty, p in zip(at, parts + [left])]
        if None not in a:
            return (op,) + tuple(a)

def completeness(B, envs, top, nv, n=20000):
    from bank import hashes
    r = random.Random(7); miss = tot = 0
    for _ in range(n):
        t = r.choice("IIB"); tm = rand_term(r, t, r.randint(1, top), nv)
        if tm is None: continue
        f = C.compile_term(tm, None, None, False); v = []
        for e in envs:
            try: v.append(int(f(e)))
            except C.Fail: v.append(int(F))
        if all(x == int(F) for x in v): continue
        tot += 1; miss += not np.isin(hashes(np.array([v], np.int64)), B.seen[t])[0]
    return miss, tot

if __name__ == "__main__":
    print("unary 7 missing/tested", completeness(Bank([(("var", 0), 1, g)], 41, 7), [(int(x),) for x in g], 7, 1))
    print("binary 6 missing/tested", completeness(B, pts, 6, 2))
    for lab, vs, P, m in (("unary 8", [(("var", 0), 1, g)], 41, 8), ("binary 7", [(("var", 1), 1, a), (("var", 0), 1, b)], 48, 7)):
        t0 = time.process_time(); B = Bank(vs, P, m)
        print(lab, {k: len(v) for k, v in B.S.items()}, round(time.process_time() - t0, 1), "cpu-s", flush=True)
