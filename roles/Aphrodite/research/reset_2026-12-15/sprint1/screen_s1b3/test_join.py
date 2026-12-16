"""The join must find planted u(foldl s) and u(sum(map f)) when phases 1 to 3 are skipped."""
import random, numpy as np, long as Q
from later import C
r = random.Random(4)
for s, st in [("(sub (gcd (pow 2 3) (foldl (lam a (lam b (sub b (gcd 0 (sub b a))))) 0 xs)) (foldl (lam a (lam b (sub b (gcd 0 (sub b a))))) 0 xs))", "outer_fold"),
              ("(mod (pow (foldl (lam a (lam b (mul (add b 2) (sub a b)))) 1 xs) 2) (add 3 (neg (foldl (lam a (lam b (mul (add b 2) (sub a b)))) 1 xs))))", "outer_fold"),
              ("(gcd (sum (map (lam x (sub (gcd (pow 2 3) x) x)) xs)) (pow 3 3))", "outer_agg")]:
    fn = C.compile_term(C.parse(s), None, None, False); ex = []
    while len(ex) < 12:
        x = [r.randint(-20, 20) for _ in range(r.randint(2, 5))]; y = C.run(fn, x)
        if y != C.FAIL: ex.append((x, y))
    S = Q.Long(ex, (), 400); S.cache = {}; n = 0
    for _ in getattr(S, st)([x for x, _ in ex] if st == "outer_fold" else [np.array(x) + 20 for x, _ in ex]):
        n += 1
        if S.hits: break
    print(st, "found" if S.hits else "MISSED", n, C.to_str(min(S.hits)[1]) if S.hits else "", flush=True)
