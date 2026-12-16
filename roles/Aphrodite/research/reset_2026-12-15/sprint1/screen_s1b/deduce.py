"""Deduction learner for S1b. Input: dev examples of List-output tasks of one world. Output: a ranked function list.
Reads no rung, test, witness or mechanism. Function bodies are tfs1.core terms: unary x = var 0; binary a = var 1, b = var 0.
Supplied structure: see ../SCREEN_S1B_PLAN.md."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "beta04"))
import numpy as np
from bank import Bank, F, ap, hashes
from tfs1 import core as C

GRID = np.arange(-20, 21)
A2, B2 = [m.ravel() for m in np.meshgrid(np.arange(-20, 21), np.arange(-20, 21), indexing="ij")]
X, VA, VB = ("var", 0), ("var", 1), ("var", 0)
VIEWS = [("xs",), ("rev", ("xs",))] + [(o, ("int", k), ("xs",)) for o in ("drop", "take") for k in (1, 2, 3)]
K_LIST, K_LIB = 10, 20

def ev(t, cols):
    """Vectorised body evaluation. cols[i] = values of var i (any shape)."""
    if t[0] == "int": return np.full(cols[0].shape, t[1], np.int64)
    if t[0] == "var": return cols[t[1]]
    return ap(t[0], *[ev(c, cols) for c in t[1:]])

def view(v, xs):
    if v == ("xs",): return xs
    if v[0] == "rev": return xs[::-1]
    return xs[v[1][1]:] if v[0] == "drop" else xs[: v[1][1]]

def table(pairs):
    d = {}
    for k, y in pairs:
        if d.setdefault(k, y) != y: return None
    return d

# ------------------------------------------------------------------ fitting a body to a table
def best(sols, slack=1, cap=6):
    seen, out = set(), []
    for c, t in sorted(sols, key=lambda s: (s[0], repr(s[1]))):
        if t not in seen and (not out or c <= out[0][0] + slack):
            seen.add(t); out.append((c, t))
    return out[:cap]

def fit_int(Bk, V, VBo, y):
    """Bodies whose values on the table equal y: direct; add/sub/mul at the top; one `if` at the top."""
    S, SB, n = Bk.S["I"], Bk.S["B"], len(y)
    T = lambda i: Bk.term("I", i)
    M = V == y
    d = np.flatnonzero(M.all(1))
    if len(d): return best([(int(S[i]), T(i)) for i in d[:4]])
    sols = []
    def lookup(need, rows, cols, build, check):
        hb = hashes(V[:, cols]); o = np.argsort(hb, kind="stable"); sb = hb[o]
        hn = hashes(need); p = np.searchsorted(sb, hn); p[p == len(sb)] = 0
        hit = np.flatnonzero(sb[p] == hn)
        j = o[p[hit]]; i = rows[hit]
        for q in np.argsort(S[i] + S[j], kind="stable")[:20]:
            if (check(V[i[q]], V[j[q]]) == y).all():
                sols.append((int(1 + S[i[q]] + S[j[q]]), build(T(i[q]), T(j[q]))))
    allc, ok = np.arange(n), np.flatnonzero((V != F).all(1))
    W = V[ok]
    lookup(y - W, ok, allc, lambda a, b: ("add", a, b), lambda a, b: ap("add", a, b))
    lookup(W - y, ok, allc, lambda a, b: ("sub", a, b), lambda a, b: ap("sub", a, b))
    nz = np.flatnonzero(y != 0)
    if len(nz) >= 3:
        g = np.flatnonzero(((W[:, nz] != 0)).all(1))
        g = g[(y[nz] % W[np.ix_(g, nz)] == 0).all(1)] if len(g) else g
        if len(g):
            lookup(y[nz] // W[np.ix_(g, nz)], ok[g], nz, lambda a, b: ("mul", a, b), lambda a, b: ap("mul", a, b))
    # if: a split c, and on each side the smallest body that fits it
    _, f = np.unique(hashes(VBo), return_index=True); f.sort()
    rows = np.flatnonzero(M.sum(1) >= 3)
    if len(rows):
        R = M[rows]
        for c in f[:400]:
            m = VBo[c] == 1
            if (VBo[c] == F).any() or min(m.sum(), n - m.sum()) < 3: continue
            a, b = R[:, m].all(1), R[:, ~m].all(1)
            if a.any() and b.any():
                i, j = rows[a.argmax()], rows[b.argmax()]
                sols.append((int(1 + SB[c] + S[i] + S[j]), (("if", c), int(i), int(j))))
    out = []
    for c, t in best([(c, t) for c, t in sols]):
        out.append((c, ("if", Bk.term("B", t[0][1]), T(t[1]), T(t[2])) if isinstance(t[0], tuple) else t))
    return out

def fit_bool(Bk, VBo, y):
    S = Bk.S["B"]
    d = np.flatnonzero((VBo == y).all(1))
    if len(d): return best([(int(S[i]), Bk.term("B", i)) for i in d[:3]])
    sols = []
    for op, w in (("and", 1), ("or", 0)):
        r = np.flatnonzero((VBo[:, y == w] == w).all(1) & (VBo != F).all(1))
        _, f = np.unique(hashes(VBo[r]), return_index=True); r = r[np.sort(f)][:400]
        for k, i in enumerate(r):
            z = ap(op, np.broadcast_to(VBo[i], VBo[r[k:]].shape), VBo[r[k:]])
            for j in r[k:][(z == y).all(1)][:2]:
                sols.append((int(1 + S[i] + S[j]), (op, Bk.term("B", i), Bk.term("B", j))))
    return best(sols)

class Learner:
    def __init__(self, tasks):
        self.tasks = tasks                                  # id -> list of (xs, ys)
        self.U = Bank([(X, 1, GRID)], 41, 8)
        self.UI, self.UB = self.U.V["I"], self.U.V["B"]
        self.small = [i for i in range(len(self.U.S["I"])) if 2 <= self.U.S["I"][i] <= 3]
        self.outer = [self.U.term("I", i) for i in self.small]
        self.sol, self.cands = {}, []

    # -------- table solvers
    def unary(self, d, lib):
        x = np.array(sorted(d)); y = np.array([d[k] for k in sorted(d)], np.int64); ix = x + 20
        V = self.UI[:, ix]
        sols = fit_int(self.U, V, self.UB[:, ix], y)
        if sols and sols[0][0] <= 8: return sols
        S = self.U.S["I"]
        for cost, u in [(C.size(o) - 1, o) for o in self.outer] + [(1, t) for k, t in lib if k == "f"]:
            hit = np.flatnonzero((ev(u, [V[:, :1]])[:, 0] == y[0]))
            hit = hit[(ev(u, [V[hit]]) == y).all(1)]
            sols += [(int(S[i]) + cost, sub(u, 0, self.U.term("I", i))) for i in hit[:2]]
        for k, t in lib:
            if k != "f": continue
            fx = ev(t, [x])
            if (fx == F).any(): continue
            Bk = Bank([(X, 1, x), (t, 1, fx)], len(x), 5)
            sols += fit_int(Bk, Bk.V["I"], Bk.V["B"], y)
        return best(sols)

    def binary(self, d, lib, top):
        ks = sorted(d); a, b = np.array(ks, dtype=np.int64).T; y = np.array([d[k] for k in ks], np.int64)
        if np.abs(y).max() > 10 ** 18: return []
        Bk = Bank([(VA, 1, a), (VB, 1, b)], len(ks), top)
        sols = fit_int(Bk, Bk.V["I"], Bk.V["B"], y)
        for k, t in lib:
            if k != "f": continue
            fb = ev(t, [b])
            if (fb == F).any(): continue
            Bk = Bank([(VA, 1, a), (VB, 1, b), (t, 1, fb)], len(ks), 5)
            sols += fit_int(Bk, Bk.V["I"], Bk.V["B"], y)
            sols += [(3, sub(s, 0, t)) for q, s in lib if q == "s" and (ev(s, [fb, a]) == y).all()]
        return best(sols)

    def boolean(self, d):
        x = np.array(sorted(d)); y = np.array([int(d[k]) for k in sorted(d)], np.int64)
        if y.min() == y.max(): return []
        return fit_bool(self.U, self.UB[:, x + 20], y)

    def keepers(self, exs, n_kept):
        """Predicates whose keep-counts match every output length (at most 12 behaviours on the seen inputs)."""
        ok = (self.UB != F).all(1) & (self.UB == 0).any(1)
        for (xs, _), n in zip(exs, n_kept):
            ok &= self.UB[:, np.array(xs, int) + 20].sum(1) == n if xs else n == 0
        r = np.flatnonzero(ok); seen = sorted({v for xs, _ in exs for v in xs})
        if not len(r): return []
        _, f = np.unique(hashes(self.UB[np.ix_(r, np.array(seen) + 20)]), return_index=True)
        return [(int(self.U.S["B"][i]), self.U.term("B", i), self.UB[i]) for i in r[np.sort(f)][:12]]

    # -------- one task
    def solve(self, exs, lib):
        out = []
        def add(cost, prog, fns): out.append((cost, prog, fns))
        for v in VIEWS:
            ex = [(view(v, xs), ys) for xs, ys in exs]; vc = C.size(v); same = all(len(x) == len(y) for x, y in ex)
            if same:
                d = table((x, y) for xs, ys in ex for x, y in zip(xs, ys))
                for c, t in (self.unary(d, lib) if d else []): add(1 + c + vc, ("map", ("lam", 1, t), v), [(1, t)])
            if all(len(y) == len(x) + 1 for x, y in ex) and len({y[0] for _, y in ex}) == 1 and ex[0][1][0] in (0, 1, 2, 3):
                d = table(((ys[i], xs[i]), ys[i + 1]) for xs, ys in ex for i in range(len(xs)))
                for c, t in (self.binary(d, lib, 7) if d else []):
                    add(2 + c + vc, ("scanl", ("lam", 2, t), ("int", ex[0][1][0]), v), [(2, t)])
            if not same and all(len(y) <= len(x) for x, y in ex):
                # filter over the list itself, or over a small / own function of it
                hy = [(0, None)] + [(C.size(t) + 1, t) for t in self.outer] + [(2, t) for k, t in lib if k == "f"]
                for c0, f in hy:
                    fx = [list(xs) if f is None or not xs else ev(f, [np.array(xs)]).tolist() for xs, _ in ex]
                    d = table((x, x in ys) for xs, (_, ys) in zip(fx, ex) for x in xs)
                    if d is None or any([x for x in xs if d[x]] != list(ys) for xs, (_, ys) in zip(fx, ex)): continue
                    if f is None: fit = self.boolean(d)
                    else:
                        ks = np.array(sorted(d)); Bk = Bank([(X, 1, ks)], len(ks), 5, 7)
                        yb = np.array([int(d[k]) for k in sorted(d)]); fit = [] if yb.min() == yb.max() else fit_bool(Bk, Bk.V["B"], yb)
                    for c, t in fit:
                        src = v if f is None else ("map", ("lam", 1, f), v)
                        add(1 + c + c0 + vc, ("filter", ("lam", 1, t), src), [(1, t)] + ([(1, f)] if f else []))
                for c0, q, qv in self.keepers(ex, [len(y) for _, y in ex]):
                    d = table((x, y) for xs, ys in ex for x, y in zip([x for x in xs if qv[x + 20]], ys))
                    if d and any(k != d[k] for k in d):
                        for c, t in self.unary(d, lib):
                            add(2 + c + c0 + vc, ("map", ("lam", 1, t), ("filter", ("lam", 1, q), v)), [(1, t), (1, q)])
            if v == ("xs",) and all(1 <= len(y) <= len(x) + 1 for x, y in ex) and len({y[0] for _, y in ex}) == 1 and ex[0][1][0] in (0, 1, 2, 3):
                for c0, q, qv in self.keepers(ex, [len(y) - 1 for _, y in ex]):
                    d = table(((ys[i], x), ys[i + 1]) for xs, ys in ex for i, x in enumerate([x for x in xs if qv[x + 20]]))
                    for c, t in (self.binary(d, lib, 6) if d else []):
                        add(3 + c + c0 + vc, ("scanl", ("lam", 2, t), ("int", ex[0][1][0]), ("filter", ("lam", 1, q), v)),
                            [(2, t), (1, q)])
        out.sort(key=lambda s: (s[0], repr(s[1])))
        good = [s for s in out if s[0] <= out[0][0] + 1][:4]
        for _, p, _f in good:                               # every claimed program is run on the official interpreter
            fn = C.compile_term(p, None, None, False)
            assert all(C.same_value(C.run(fn, list(xs)), list(ys)) for xs, ys in exs), C.to_str(p)
        return good

    def rank(self):
        """Separate rankings for the three function types (f Int->Int, p Int->Bool, s fold step). Score = supporting tasks x
        (size - 1). Fold steps: whole steps with their input stage factored out come first, then whole steps, then parts."""
        sup, rep, tier = {}, {}, {}
        for tid, sols in self.sol.items():
            for _, _, fns in sols:
                for k, t in fns:
                    core = factor_b(t) if k == 2 else None
                    for c in pieces(k, t) | ({(2, core)} if core else set()):
                        b = beh(c)
                        if b is None: continue
                        sup.setdefault(b, set()).add(tid)
                        tr = 0 if c[0] == 1 or c[1] == core else 1 if c == (k, t) else 2
                        tier[b] = min(tier.get(b, 9), tr)
                        if b not in rep or (C.size(c[1]), repr(c)) < (C.size(rep[b][1]), repr(rep[b])): rep[b] = c
        kinds = {"f": [], "p": [], "s": []}
        for b, c in rep.items():
            kinds["s" if c[0] == 2 else "p" if b[0] == "B" else "f"].append(
                (len(sup[b]) * (C.size(c[1]) - 1), len(sup[b]), c, b))
        for L in kinds.values(): L.sort(key=lambda r: (tier[r[3]], -r[0], -r[1], repr(r[2])))
        self.cands = quota(kinds, K_LIST, (4, 3, 3)) ; n = len(self.cands)
        rest = [r for r in quota(kinds, 60, (24, 18, 18)) if r not in self.cands]
        self.cands += rest
        self.lib = quota(kinds, K_LIB, (8, 6, 6))
        return self.cands

    def run(self, passes=2):
        lib = []
        for _ in range(passes):
            for tid, exs in self.tasks.items():
                s = self.solve(exs, lib)
                if s: self.sol[tid] = s
            self.rank()
            lib = [("s" if c[0] == 2 else "p" if b[0] == "B" else "f", c[1]) for _, _, c, b in self.lib]
        return self.cands

# ------------------------------------------------------------------ pieces of a solved function
def sub(t, i, new):
    """Replace var i by new."""
    if t[0] == "var": return new if t[1] == i else t
    return t if t[0] == "int" else (t[0],) + tuple(sub(c, i, new) for c in t[1:])

def used(t):
    if t[0] == "var": return {t[1]}
    return set() if t[0] == "int" else set().union(*[used(c) for c in t[1:]])

def swap(t, s, new):
    if t == s: return new
    return t if t[0] in ("int", "var") else (t[0],) + tuple(swap(c, s, new) for c in t[1:])

def subterms(t):
    yield t
    if t[0] not in ("int", "var"):
        for c in t[1:]: yield from subterms(c)

def factor_b(t):
    """A fold step with every largest b-only part replaced by b, if b then occurs nowhere else; else None."""
    tops = set()
    def walk(s):
        if s[0] in ("int", "var"): return
        if used(s) == {0}: tops.add(s)
        else:
            for c in s[1:]: walk(c)
    walk(t)
    if len(tops) != 1: return t if not tops else None
    r = swap(t, tops.pop(), ("var", 9))
    return t if 0 in used(r) else sub(r, 9, VB)

def quota(kinds, n, q):
    """First q of each type, then fill up to n by score."""
    out = [r for k, m in zip("fps", q) for r in kinds[k][:m]]
    left = sorted([r for k, m in zip("fps", q) for r in kinds[k][m:]], key=lambda r: (-r[0], repr(r[2])))
    return (out + left[: max(0, n - len(out))])[:n]

def pieces(k, t):
    out, subs = set(), [s for s in subterms(t) if s[0] not in ("int", "var") and used(s)]
    def add(s):
        u = used(s)
        if len(u) == 2: out.add((2, s))
        elif u: out.add((1, sub(s, 1, X) if u == {1} else s))
    for s in subs:
        add(s)
        if len(used(s)) == 1:                               # what is left when s is replaced by its own variable
            i = next(iter(used(s))); hole = ("var", 9)
            for o in subs:
                r = swap(o, s, hole)
                if r != o and r != hole and i not in used(r): add(sub(r, 9, ("var", i)))
    return out

def beh(c):
    k, t = c
    if C.size(t) < 2: return None
    v = ev(t, [GRID] if k == 1 else [B2, A2])
    w = v[v != F]
    if not len(w) or (w == w[0]).all() or (k == 1 and (v == GRID).all()): return None
    ty = "B" if t[0] in ("lt", "gt", "eq", "and", "or", "not") else "I"
    return (ty, k, v.tobytes())
