"""Solver for Int-output tasks (S1b2). Same solver for every arm; `lib` is the only difference. Reads dev examples only.
Bodies: unary x = var 0; fold step a = var 1 (accumulator), b = var 0 (element). See ../SCREEN_S1B2_PLAN.md."""
import sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "screen_s1b")); sys.path.insert(0, str(HERE.parents[3] / "beta04"))
import numpy as np
import deduce as D
from bank import Bank, F, ap, hashes
from deduce import C, GRID, X, VA, VB, VIEWS, ev, view, sub
XS = ("xs",)
OPS = ["atom", "neg", "not", "add", "sub", "mul", "div", "mod", "gcd", "pow", "lt", "eq", "and", "or", "if"]
OC = {o: i for i, o in enumerate(OPS)}

class Dag:
    """A Bank's bodies as index arrays, so they can be evaluated again on new points."""
    def __init__(self, Bk):
        self.B = Bk
        self.op, self.ch, self.atom = {}, {}, {}
        for t in "IB":
            N = len(Bk.S[t]); op = np.zeros(N, np.int16); ch = np.zeros((N, 3), np.int64); at = {}
            for start, hows, src, loc in Bk.T[t]:
                for q in np.unique(src):
                    how, w = hows[q], np.flatnonzero(src == q); ids, l = start + w, loc[w]
                    if how[0] == "atom":
                        for i in ids: at[int(i)] = how[1]
                        continue
                    if how[0] in ("neg", "not"): op[ids] = OC[how[0]]; ch[ids, 0] = how[1][0] + l; continue
                    _, h, first = how; k = first[l]
                    if h[0] == "if": op[ids] = OC["if"]; ch[ids] = np.stack([np.full(len(k), h[1]), h[2] + k // h[4], h[3] + k % h[4]], 1)
                    else: op[ids] = OC[h[0]]; ch[ids, 0] = h[1] + k // h[3]; ch[ids, 1] = h[2] + k % h[3]
            self.op[t], self.ch[t], self.atom[t] = op, ch, at
        self.groups = []
        for n in range(1, Bk.complete + 1):
            for t in "IB":
                if n not in Bk.lv[t]: continue
                s, e = Bk.lv[t][n]
                for o in np.unique(self.op[t][s:e]):
                    self.groups.append((n, t, int(o), s + np.flatnonzero(self.op[t][s:e] == o)))
        self._rows = {}

    def points(self, cols, t="I", top=99):
        """Values of every body of size <= top on shared points (cols[i] = var i). Rows beyond top are dropped."""
        P = len(cols[0]); V = {k: np.full((len(self.B.S[k]), P), F, np.int64) for k in "IB"}
        for n, k, o, ids in self.groups:
            if n > top: break
            if o == 0:
                for i in ids: V[k][i] = ev(self.atom[k][int(i)], cols)
                continue
            c = self.ch[k][ids]; a = "B" if OPS[o] in ("not", "and", "or", "if") else "I"
            args = [V[a][c[:, 0]]]
            if OPS[o] not in ("neg", "not"): args.append(V["I" if OPS[o] == "if" else a][c[:, 1]])
            if OPS[o] == "if": args.append(V["I"][c[:, 2]])
            V[k][ids] = ap(OPS[o], *args)
        return V[t]

    def rows(self, top):
        """Postorder slot programs of the Int bodies of size <= top, for evaluation with a different input per body."""
        if top in self._rows: return self._rows[top]
        N = int((self.B.S["I"] <= top).sum()); prog = {}
        size = {k: self.B.S[k] for k in "IB"}
        op = np.full((N, top), -1, np.int16); ch = np.zeros((N, top, 3), np.int16); ref = np.zeros((N, top), np.int64); ty = np.zeros((N, top), bool)
        # unfold: node (type, id) is placed at its last slot; children fill the slots before it
        stack = [(np.arange(N), np.arange(N), np.zeros(N, bool), size["I"][:N] - 1)]
        while stack:
            r, ids, isb, pos = stack.pop()
            for k in "IB":
                m = isb == (k == "B")
                if not m.any(): continue
                rr, ii, pp = r[m], ids[m], pos[m]; o = self.op[k][ii]
                op[rr, pp] = o; ref[rr, pp] = ii
                for oo in np.unique(o):
                    if oo == 0: continue
                    w = o == oo; rw, pw, c = rr[w], pp[w], self.ch[k][ii[w]]
                    nm = OPS[oo]; ar = 1 if nm in ("neg", "not") else 3 if nm == "if" else 2; p = pw - 1
                    for j in range(ar - 1, -1, -1):
                        cb = (nm in ("not", "and", "or")) or (nm == "if" and j == 0)
                        ch[rw, pw, j] = p
                        stack.append((rw, c[:, j], np.full(len(rw), cb), p.copy()))
                        p = p - size["B" if cb else "I"][c[:, j]]
        av = {}                                             # atoms: ('a'), ('b') or a literal, by id
        for i, t in self.atom["I"].items(): av[i] = t
        self._rows[top] = (N, op, ch, ref, av, self._plan(op, ref, av))
        return self._rows[top]

    @staticmethod
    def _plan(op, ref, av):
        pl = []
        for s in range(op.shape[1]):
            for o in np.unique(op[:, s]):
                if o < 0: continue
                w = np.flatnonzero(op[:, s] == o)
                if o == 0:
                    for i in np.unique(ref[w, s]): pl.append((s, 0, w[ref[w, s] == i], av[int(i)]))
                else: pl.append((s, int(o), w, None))
        return pl

    def step(self, top, acc, b, sel=None):
        """One fold step for each body: acc = its own accumulator, b = the element (a number, or one per body)."""
        N, op, ch, ref, av, plan = self.rows(top)
        if sel is not None: op, ch, plan = op[sel], ch[sel], self._plan(op[sel], ref[sel], av)
        n = len(op); R = np.full((n, op.shape[1]), F, np.int64); b = np.broadcast_to(np.asarray(b, np.int64), (n,))
        for s, o, w, t in plan:
            if o == 0: R[w, s] = t[1] if t[0] == "int" else (acc[w] if t == VA else b[w]) if t[0] == "var" else ev(t, [b[w], acc[w]])
            else:
                ar = 1 if OPS[o] in ("neg", "not") else 3 if OPS[o] == "if" else 2
                R[w, s] = ap(OPS[o], *[R[w, ch[w, s, j]] for j in range(ar)])
        last = (self.B.S["I"][:N] if sel is None else self.B.S["I"][:N][sel]) - 1
        r = R[np.arange(n), last]
        return np.where((acc == F) | (b == F), F, r)

UBANK = Bank([(X, 1, GRID)], 41, 8)
UD = Dag(UBANK)
_g = np.random.default_rng(11)
_a = np.concatenate([_g.integers(-25, 26, 70), _g.integers(-10 ** 6, 10 ** 6, 26)]); _b = _g.integers(-20, 21, 96)
SBANK = Bank([(VA, 1, _a), (VB, 1, _b)], 96, 7)
SD = Dag(SBANK)
UI, UB, US, UBS, SS = UBANK.V["I"], UBANK.V["B"], UBANK.S["I"], UBANK.S["B"], SBANK.S["I"]
POST = [(0, X)] + [(int(US[i]) - 1, UBANK.term("I", i)) for i in range(len(US)) if 2 <= US[i] <= 3]   # size added, body
SMALL_S = [(int(SS[i]), SBANK.term("I", i)) for i in range(len(SS)) if SS[i] == 3 and D.used(SBANK.term("I", i)) == {0, 1}]
N5 = int((US <= 5).sum()); S5 = int((SS <= 5).sum()); N7 = int((US <= 7).sum())
RED = ("sum", "max", "min")

def lam(k, t): return ("lam", k, t)
def Map(t, l): return l if t == X else ("map", lam(1, t), l)
def Filt(t, l): return ("filter", lam(1, t), l)

class Stop(Exception): pass

class Solver:
    def __init__(self, exs, lib=(), cap=40.0):
        self.exs = [(list(x), y) for x, y in exs]; self.y = np.array([y for _, y in exs], np.int64)
        self.lib = list(lib); self.cap = cap; self.t0 = time.process_time(); self.hits = []
        self.order = np.argsort([len(x) for x, _ in exs], kind="stable")
        self.reward = {t: C.size(t) - 1 for _, t in self.lib}       # a library function counts as size 1
        seen = np.array(sorted({v for x, _ in exs for v in x})) + 20
        ok = (UB != F).all(1) & (UB == 0).any(1) & (UB == 1).any(1); r = np.flatnonzero(ok)
        _, f = np.unique(hashes(UB[np.ix_(r, seen)]), return_index=True)
        self.preds = [(int(UBS[i]), UBANK.term("B", i), UB[i]) for i in r[np.sort(f)]]
        self.preds = [(1, t, ev(t, [GRID])) for k, t in self.lib if k == "p"] + self.preds[:300]
        self.fs = [t for k, t in self.lib if k == "f"]; self.ss = [t for k, t in self.lib if k == "s"]

    def tick(self):
        if time.process_time() - self.t0 > self.cap: raise Stop

    def hit(self, size, prog):
        fn = C.compile_term(prog, None, None, False)
        if all(C.same_value(C.run(fn, list(x)), y) for x, y in self.exs): self.hits.append((int(size), prog))

    def take(self, idx, sizes, build, extra, n=3):
        for i in idx[np.argsort(sizes[idx], kind="stable")][:n]: self.hit(int(sizes[i]) + extra, build(int(i)))

    def match(self, Z, sizes, build, extra, post=True):
        """Z: rows of 12 values. Finds rows equal to y, directly or after a small outer function (own functions included)."""
        self.tick()
        outs = (POST if post else POST[:1]) + ([(1, t) for t in self.fs] if post else [])
        for c, u in outs:
            z = Z[:, :1] if u == X else ev(u, [Z[:, :1]])
            r = np.flatnonzero(z[:, 0] == self.y[0])
            if len(r):
                W = Z[r] if u == X else ev(u, [Z[r]])
                self.take(r[(W == self.y).all(1)], sizes, lambda i: sub(u, 0, build(i)), extra + c)

    # ---- values of "reducer of a mapped list" for every unary body
    def agg(self, V, lists, red):
        """V: bodies x len(pos); lists: per example, column indices into V."""
        Z = np.full((len(V), len(lists)), F, np.int64)
        for q, ix in enumerate(lists):
            if not len(ix):
                if red == "sum": Z[:, q] = 0
                continue
            W = V[:, ix]; bad = (W == F).any(1)
            if red == "sum":
                big = np.abs(np.where(W == F, 0, W).astype(float)).sum(1) > 1e18
                Z[:, q] = np.where(bad | big, F, np.where(W == F, 0, W).sum(1))
            else: Z[:, q] = np.where(bad, F, W.max(1) if red == "max" else W.min(1))
        return Z

    def lazy(self, V, lists, red, sizes, build, extra, post=True):
        """match(agg(V, lists, red)) with rows rejected on the shortest example first. V: bodies x points."""
        self.tick()
        qs = sorted(range(len(lists)), key=lambda q: (len(lists[q]) == 0, len(lists[q])))
        z0 = self.agg(V, [lists[qs[0]]], red)[:, 0]
        outs = (POST if post else POST[:1]) + ([(1, t) for t in self.fs] if post else [])
        for c, u in outs:
            r = np.flatnonzero((z0 if u == X else ev(u, [z0])) == self.y[qs[0]])
            for q in qs[1:]:
                if not len(r): break
                z = self.agg(V[r], [lists[q]], red)[:, 0]
                r = r[(z if u == X else ev(u, [z])) == self.y[q]]
            self.take(r, sizes, lambda i: sub(u, 0, build(i)), extra + c)

    def lazy_folds(self, lists, src, extra):
        """Every fold step over one list per example, with a small outer function."""
        N = SD.rows(7)[0]; qs = sorted(range(len(lists)), key=lambda q: (len(lists[q]) == 0, len(lists[q])))
        for c in (0, 1):
            self.tick(); z0 = np.full(N, c, np.int64)
            for b in lists[qs[0]]: z0 = SD.step(7, z0, int(b))
            for cu, u in POST + [(1, t) for t in self.fs]:
                r = np.flatnonzero((z0 if u == X else ev(u, [z0])) == self.y[qs[0]])
                for q in qs[1:]:
                    if not len(r): break
                    z = np.full(len(r), c, np.int64)
                    for b in lists[q]: z = SD.step(7, z, int(b), r)
                    r = r[(z if u == X else ev(u, [z])) == self.y[q]]
                self.take(r, SS, lambda i: sub(u, 0, ("foldl", lam(2, SBANK.term("I", i)), ("int", c), src)), 2 + extra + cu)

    def folds(self, top, lists, c, full=False):
        """Final accumulators of every fold step over one list per example. full: no pruning, returns all values."""
        o = self.order; N = SD.rows(top)[0]
        if full:
            Z = np.full((N, len(lists)), F, np.int64)
            for q, l in enumerate(lists):
                acc = np.full(N, c, np.int64)
                for b in l: acc = SD.step(top, acc, int(b))
                Z[:, q] = acc
            return Z
        sel = None
        for q in sorted(range(len(lists)), key=lambda q: (len(lists[q]) == 0, len(lists[q]))):
            l = lists[q]
            if sel is None:
                key = (top, c, tuple(int(v) for v in l), int(self.y[q]))
                if key not in self.cache:
                    self.tick(); acc = np.full(N, c, np.int64)
                    for b in l: acc = SD.step(top, acc, int(b))
                    self.cache[key] = np.flatnonzero(acc == self.y[q])
                sel = self.cache[key]
            else:
                acc = np.full(len(sel), c, np.int64)
                for b in l: acc = SD.step(top, acc, int(b), sel)
                sel = sel[acc == self.y[q]]
            if not len(sel): break
        return sel

    def fold_over(self, lists, src, extra, top=7):
        self.tick()
        for c in (0, 1):
            sel = self.folds(top, lists, c)
            self.take(sel, SS, lambda i: ("foldl", lam(2, SBANK.term("I", i)), ("int", c), src), 2 + extra)

    # ---- phases
    def solve(self):
        self.cache = {}; phase = 0
        try:
            for phase, f in enumerate((self.p1, self.p2, self.p3, self.p4), 1):
                f()
                if self.hits: break
            status = "HIT" if self.hits else "EXHAUSTED"
        except Stop:
            status = "HIT" if self.hits else "CAP"
        best = min(self.hits, key=lambda h: (h[0], repr(h[1]))) if self.hits else None
        return {"status": status, "phase": phase, "program": best and C.to_str(best[1]), "size": best and best[0],
                "cpu_s": round(time.process_time() - self.t0, 2)}

    def p1(self):
        """One stage."""
        y = self.y
        for v in VIEWS:
            L = [view(v, x) for x, _ in self.exs]; vc = C.size(v) - 1
            for r in ("head", "last"):
                if v != XS and (r == "last" or v[0] != "drop"): continue
                if any(not l for l in L): continue
                d = D.table((l[0] if r == "head" else l[-1], int(t)) for l, t in zip(L, y))
                if d:
                    k = np.array(sorted(d)); t = np.array([d[j] for j in sorted(d)], np.int64)
                    sols = D.fit_int(UBANK, UI[:, k + 20], UB[:, k + 20], t)
                    for f in self.fs:
                        fx = ev(f, [k])
                        if (fx != F).all():
                            B = Bank([(X, 1, k), (f, 1, fx)], len(k), 5); sols += D.fit_int(B, B.V["I"], B.V["B"], t)
                    for c, b in sols: self.hit(c + 1 + vc, sub(b, 0, (r, v)))
            ix = [np.array(l, int) + 20 for l in L]
            for r in RED:
                if r != "sum" and any(not l for l in L): continue
                self.lazy(UI, ix, r, US, lambda i, r=r: (r, Map(UBANK.term("I", i), v)), 2 + vc)
                for f in self.fs:
                    self.match(self.agg(ev(f, [GRID])[None], ix, r), np.ones(1, int), lambda i, r=r: (r, Map(f, v)), 2 + vc)
            self.filters(UI[:1 + int(np.flatnonzero((UI == GRID).all(1))[0])][-1:], [X], [0], ix, v, vc)
            self.lazy_folds(L, v, vc) if v == XS else self.fold_over(L, v, vc)
            self.libfold(L, v, vc)

    def libfold(self, L, src, extra):
        for s in self.ss:
            for c in (0, 1):
                Z = np.full((1, len(L)), F, np.int64)
                for q, l in enumerate(L):
                    acc = np.array([c], np.int64)
                    for b in l: acc = np.where(acc == F, F, ev(s, [np.array([int(b)], np.int64), acc]))
                    Z[0, q] = acc[0]
                self.match(Z, np.ones(1, int), lambda i: ("foldl", lam(2, s), ("int", c), src), 2 + extra)

    def filters(self, G, terms, sizes, ix, v, vc):
        """len / sum of a filter over a mapped list, for every predicate. G: mapped values on the grid, one row per map."""
        for g, t, s in zip(G, terms, sizes):
            if (g[np.concatenate(ix).astype(int)] == F).any(): continue
            if t == X: Q = np.stack([p[2] for p in self.preds]); T = [p[1] for p in self.preds]; S = np.array([p[0] for p in self.preds])
            else:
                self.tick(); vals = np.unique(g[np.concatenate(ix).astype(int)]); pos = np.searchsorted(vals, g).clip(0, len(vals) - 1)
                A = UD.points([vals], "B", 5); r = np.flatnonzero((UBS <= 5) & (A != F).all(1) & (A == 0).any(1) & (A == 1).any(1))
                lp = [p for k, p in self.lib if k == "p"]
                Q = np.concatenate([ev(p, [vals])[None] for p in lp] + [A[r]])[:, pos]
                T = lp + list(r); S = np.array([1] * len(lp) + UBS[r].tolist())
            bt = lambda i: T[i] if isinstance(T[i], tuple) else UBANK.term("B", T[i])
            for red in ("len", "sum"):
                w = np.ones(41, np.int64) if red == "len" else g
                Z = np.stack([(Q[:, i] * w[i]).sum(1) if len(i) else np.zeros(len(Q), np.int64) for i in ix], 1)
                self.match(Z, S, lambda i: (red, Filt(bt(i), Map(t, v))), 2 + vc + s)

    def p2(self):
        """Two stages with a library function, or with one of the two small."""
        L = [x for x, _ in self.exs]; ix = [np.array(l, int) + 20 for l in L]
        # own maps as the first stage; own fold steps over any map
        for f in self.fs:
            g = ev(f, [GRID]); M = [g[i] for i in ix]
            if any((m == F).any() for m in M): continue
            self.two_after_map(f, g, M, ix, 1)
            self.fold_over(M, Map(f, XS), 2)
            W = ev(f, [UI])
            for r in RED: self.lazy(W, ix, r, US, lambda i, r=r: (r, Map(sub(f, 0, UBANK.term("I", i)), XS)), 3)
        for s in self.ss: self.step_over_maps(s, 1, ix)
        # a filter first: then a fold step, or a sum of a map
        for c0, q, qv in self.preds:
            K = [[v for v in l if qv[v + 20]] for l in L]
            self.fold_over(K, Filt(q, XS), c0 + 1)
            self.lazy(UI, [np.array(k, int) + 20 for k in K], "sum", US, lambda i: ("sum", Map(UBANK.term("I", i), Filt(q, XS))), 3 + c0, False)
            self.libfold(K, Filt(q, XS), c0 + 1)
        for n, s in SMALL_S: self.step_over_maps(s, n, ix)

    def two_after_map(self, f, g, M, ix, cost):
        vals = np.unique(np.concatenate(M)); U = UD.points([vals], "I", 7)[:N7]; px = [np.searchsorted(vals, m) for m in M]
        for r in RED: self.lazy(U, px, r, US[:N7], lambda i, r=r: (r, Map(UBANK.term("I", i), Map(f, XS))), 3 + cost, False)
        self.filters([g], [f], [cost + 1], ix, XS, 0)

    def step_over_maps(self, s, cost, ix):
        """One known fold step over map g, for every unary body g."""
        for c in (0, 1):
            self.tick(); sel = np.arange(len(UI))
            for q in self.order:
                acc = np.full(len(sel), c, np.int64)
                for i in ix[q]:
                    b = UI[sel, i]; acc = np.where((acc == F) | (b == F), F, ev(s, [b, acc]))
                sel = sel[acc == self.y[q]]
                if not len(sel): break
            self.take(sel, US, lambda i: ("foldl", lam(2, s), ("int", c), Map(UBANK.term("I", i), XS)), 3 + cost)

    def p3(self):
        """Small or own fold steps over a scan; guarded maps; larger outer functions; small maps before a map or filter."""
        L = [x for x, _ in self.exs]; ix = [np.array(l, int) + 20 for l in L]
        self.scan_then([(1, s) for s in self.ss] + SMALL_S, L)
        for s in self.ss:
            for c in (0, 1):
                T = self.traj(s, c, L)
                if T: self.fold_over(T, ("scanl", lam(2, s), ("int", c), XS), 4)
        for c0, q, qv in self.preds:                        # map (if q then f else x)
            for r in RED:
                W = np.where(qv == 1, UI, GRID); self.lazy(W, ix, r, US, lambda i, r=r: (r, Map(("if", q, UBANK.term("I", i), X), XS)), 4 + c0, False)
        for c in (0, 1):                                    # u (foldl s) with u up to size 7, s up to size 5
            self.outer(self.folds(5, L, c, full=True), SS, lambda i: ("foldl", lam(2, SBANK.term("I", i)), ("int", c), XS), 2)
        for r in RED:
            self.outer(self.agg(UI[:N5], ix, r), US, lambda i, r=r: (r, Map(UBANK.term("I", i), XS)), 2)
        for i in range(N5):
            if US[i] in (2, 3) and D.used(UBANK.term("I", i)):
                g = UI[i]; M = [g[j] for j in ix]
                if not any((m == F).any() for m in M): self.two_after_map(UBANK.term("I", i), g, M, ix, int(US[i]))

    def outer(self, Z, sizes, build, extra):
        ok = np.flatnonzero((Z != F).all(1))
        _, f = np.unique(hashes(Z[ok]), return_index=True); ok = ok[np.sort(f)]
        for a in range(0, len(ok), 100):
            self.tick(); r = ok[a:a + 100]; V = UD.points([Z[r, 0]], "I", 7)[:N7]
            for k in range(len(r)):
                for j in np.flatnonzero(V[:, k] == self.y[0])[:400]:
                    u = UBANK.term("I", j)
                    if (ev(u, [Z[r[k]]]) == self.y).all(): self.hit(int(US[j] + sizes[r[k]]) + extra - 1, sub(u, 0, build(int(r[k])))); break

    def traj(self, s, c, L):
        out = []
        for l in L:
            acc = [c]
            for b in l:
                v = int(ev(s, [np.array([b], np.int64), np.array([acc[-1]], np.int64)])[0])
                if v == int(F): return None
                acc.append(v)
            out.append(acc)
        return out

    def scan_then(self, steps, L):
        """foldl s1 over scanl s2 for a few given s1 and every s2."""
        N = SD.rows(7)[0]
        for c2 in (0, 1):
            live = {(k, c): None for k in range(len(steps)) for c in (0, 1)}
            for q in self.order[:2]:
                self.tick(); tr = [np.full(N, c2, np.int64)]
                for b in L[q]: tr.append(SD.step(7, tr[-1], int(b)))
                for key in live:
                    k, c = key; s = steps[k][1]; sel = live[key] if live[key] is not None else np.arange(N)
                    acc = np.full(len(sel), c, np.int64)
                    for b in tr:
                        b = b[sel]; acc = np.where((acc == F) | (b == F), F, ev(s, [b, acc]))
                    live[key] = sel[acc == self.y[q]]
            for (k, c), sel in live.items():
                for i in sel[:300]:
                    s2 = SBANK.term("I", int(i)); T = self.traj(s2, c2, L)
                    if T and self.one_fold(steps[k][1], c, T):
                        self.hit(4 + steps[k][0] + int(SS[i]), ("foldl", lam(2, steps[k][1]), ("int", c), ("scanl", lam(2, s2), ("int", c2), XS))); break

    def one_fold(self, s, c, T):
        for l, y in zip(T, self.y):
            a = c
            for b in l:
                a = int(ev(s, [np.array([b], np.int64), np.array([a], np.int64)])[0])
                if a == int(F): return False
            if a != y: return False
        return True

    def p4(self):
        """Until the cap: every fold step over maps, and over scans, smallest first."""
        L = [x for x, _ in self.exs]; ix = [np.array(l, int) + 20 for l in L]; seen = set()
        n5 = [i for i in range(N7) if US[i] >= 2]; j = 0
        scans = [i for i in range(S5) if D.used(SBANK.term("I", i)) == {0, 1}]
        for n, i in enumerate(n5):
            M = [UI[i][k] for k in ix]; key = tuple(np.concatenate(M).tolist())
            if key in seen or int(F) in key: continue
            seen.add(key); self.fold_over(M, Map(UBANK.term("I", i), XS), int(US[i]) + 1)
            if j < len(scans):
                s2 = SBANK.term("I", scans[j]); j += 1
                for c in (0, 1):
                    T = self.traj(s2, c, L)
                    if T and max(abs(v) for l in T for v in l) < 10 ** 15: self.fold_over(T, ("scanl", lam(2, s2), ("int", c), XS), int(SS[scans[j - 1]]) + 3)
            if self.hits: return
