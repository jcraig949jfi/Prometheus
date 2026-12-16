"""Dag.points and Dag.step must agree with the tfs1 interpreter on new inputs; planted programs must be found."""
import random, numpy as np, time
import later as L
from later import C, F
r = random.Random(5)
def val(t, env):
    try: return int(C.compile_term(t, None, None, False)(env))
    except C.Fail: return int(F)
p = np.array([r.randint(-5000, 5000) for _ in range(30)]); bad = 0
V = L.UD.points([p])
for i in r.sample(range(len(V)), 800):
    t = L.UBANK.term("I", i); bad += any(val(t, (int(x),)) != int(V[i, k]) for k, x in enumerate(p))
N = L.SD.rows(7)[0]; acc = np.array([r.randint(-300, 300) for _ in range(N)]); t0 = time.process_time(); Z = L.SD.step(7, acc, 13); dt = time.process_time() - t0
for i in r.sample(range(N), 3000): bad += val(L.SBANK.term("I", i), (int(acc[i]), 13)) != int(Z[i])
sel = np.array(sorted(r.sample(range(N), 2000))); bad += int((L.SD.step(7, acc[sel], 13, sel) != Z[sel]).sum())
print("bodies", N, "mismatches", bad, "one step over all bodies", round(dt, 3), "cpu-s")
P = ["(sum (map (lam x (mul (mul x x) 3)) xs))", "(neg (len (filter (lam x (lt (sub (neg x) 3) 2)) xs)))", "(mul (head xs) (head xs))",
     "(foldl (lam a (lam b (mul b (add a b)))) 0 (filter (lam x (lt x 3)) xs))", "(foldl (lam a (lam b (add a b))) 0 (scanl (lam a (lam b (sub (mod a 3) b))) 0 xs))",
     "(foldl (lam a (lam b (sub (mod a 3) b))) 1 (map (lam x (sub x 1)) xs))", "(sum (map (lam x (if (lt x 4) (mul x x) x)) xs))", "(max (map (lam x (sub (mul x x) 7)) xs))"]
for s in P:
    fn = C.compile_term(C.parse(s), None, None, False); ex = []
    while len(ex) < 12:
        x = [r.randint(-20, 20) for _ in range(r.randint(2, 8))]; y = C.run(fn, x)
        if y != C.FAIL: ex.append((x, y))
    print(s, "\n    ->", L.Solver(ex).solve(), flush=True)
