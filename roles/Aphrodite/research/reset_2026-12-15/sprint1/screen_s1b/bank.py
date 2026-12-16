"""Bottom-up bank of scalar bodies over given points, deduplicated by value (numpy). Matches tfs1.core semantics.
Int values are int64, Bool values 0/1, FAIL = F (absorbing). Bodies are tfs1.core terms, built on demand."""
import numpy as np
F = np.int64(-2 ** 63)
CEIL = 1.0e18
CHUNK = 60_000
_r = np.random.default_rng(12345)
MULT = _r.integers(1, 2 ** 63 - 1, 4096, dtype=np.uint64) | np.uint64(1)

def hashes(v):
    """64-bit hash of each row (wrapping multiply; columns fixed by position)."""
    u = v.astype(np.int64).view(np.uint64)
    u = (u ^ (u >> np.uint64(31))) * np.uint64(0x9E3779B97F4A7C15)
    u = u ^ (u >> np.uint64(29))
    return (u * MULT[: v.shape[1]]).sum(1, dtype=np.uint64)

def ap(op, a, b=None, c=None):
    with np.errstate(all="ignore"):
        bad = (a == F) if b is None else (a == F) | (b == F)
        if op == "neg":
            r = -a
        elif op == "not":
            r = 1 - a
        elif op in ("add", "sub"):
            x, y = np.where(bad, 0, a), np.where(bad, 0, b)
            r = x + y if op == "add" else x - y          # |operands| <= 1e18, so no int64 overflow
            bad = bad | (np.abs(r) > 10 ** 18)
        elif op == "mul":
            x, y = np.where(bad, 0, a), np.where(bad, 0, b)
            r = x * y
            big = np.abs(x.astype(float) * y.astype(float)) > CEIL
            bad = bad | big
        elif op in ("div", "mod"):
            bad = bad | (b == 0)
            y = np.where(bad, 1, b)
            x = np.where(bad, 0, a)
            r = np.floor_divide(x, y) if op == "div" else np.mod(x, y)
        elif op == "gcd":
            r = np.gcd(np.where(bad, 0, a), np.where(bad, 0, b))
        elif op == "pow":
            out = (b < 0) | (b > 32)
            e = np.where(bad | out, 0, b)
            x = np.where(bad | out, 0, a)
            big = np.power(np.abs(x.astype(float)), e) > CEIL
            r = np.where(out, 0, np.power(np.where(big, 0, x), e))
            bad = bad | big
        elif op == "lt":
            r = (a < b).astype(np.int64)
        elif op == "gt":
            r = (a > b).astype(np.int64)
        elif op == "eq":
            r = (a == b).astype(np.int64)
        elif op == "and":
            r = a & b
        elif op == "or":
            r = a | b
        elif op == "if":
            bad = bad | (c == F)
            r = np.where(a == 1, b, c)
        else:
            raise KeyError(op)
    return np.where(bad, F, r)

INT2 = [("add", 1), ("sub", 0), ("mul", 1), ("div", 0), ("mod", 0), ("gcd", 1), ("pow", 0)]
CMP2 = [("lt", 0), ("eq", 1)]                       # gt(a,b) = lt(b,a): same values, same size
BOOL2 = [("and", 1), ("or", 1)]

class Bank:
    def __init__(self, variables, n_points, max_int, max_bool=None, lits=(0, 1, 2, 3), cap=400_000):
        """variables: list of (core term, size, values). max_int / max_bool: largest size kept."""
        self.P = n_points
        self.cap = cap
        self.complete = 0
        max_bool = max_int if max_bool is None else max_bool
        self.V, self.S, self.T = {}, {}, {}
        self.lv = {"I": {}, "B": {}}                # type -> size -> (start, stop)
        for t in "IB":
            self.V[t] = np.zeros((0, n_points), np.int64); self.S[t] = np.zeros(0, np.int64); self.T[t] = []
        self.seen = {"I": np.zeros(0, np.uint64), "B": np.zeros(0, np.uint64)}
        self.atoms = {}
        for n in range(1, max(max_int, max_bool) + 1):
            new = {"I": [], "B": []}
            for tm, s, v in variables:
                if s == n:
                    new["I"].append((v[None, :].astype(np.int64), ("atom", tm)))
            if n == 1:
                for l in lits:
                    new["I"].append((np.full((1, n_points), l, np.int64), ("atom", ("int", l))))
            m = n - 1
            if n <= max_int and m >= 1:
                for r in self._un("I", m): new["I"].append((ap("neg", self.V["I"][r[0]:r[1]]), ("neg", r)))
                for op, comm in INT2: self._bin(new["I"], op, comm, "I", m)
                for i in range(1, m - 1):
                    for j in range(1, m - i):
                        self._if(new["I"], i, j, m - i - j)
            if n <= max_bool and m >= 1:
                for r in self._un("B", m): new["B"].append((ap("not", self.V["B"][r[0]:r[1]]), ("not", r)))
                for op, comm in CMP2: self._bin(new["B"], op, comm, "I", m)
                for op, comm in BOOL2: self._bin(new["B"], op, comm, "B", m)
            for t in "IB":
                self._commit(t, n, new[t])
            self.complete = n
            if len(self.S["I"]) > cap:
                break

    def _un(self, t, m):
        return [self.lv[t][m]] if m in self.lv[t] else []

    def _bin(self, out, op, comm, t, m):
        for i in range(1, m):
            j = m - i
            if (comm and i > j) or i not in self.lv[t] or j not in self.lv[t]:
                continue
            (a0, a1), (b0, b1) = self.lv[t][i], self.lv[t][j]
            nb = b1 - b0
            if not nb:
                continue
            step = max(1, CHUNK // nb)
            B = self.V[t][b0:b1]
            for s in range(a0, a1, step):
                e = min(a1, s + step)
                A = self.V[t][s:e]
                r = ap(op, np.repeat(A, nb, 0), np.tile(B, (e - s, 1)))
                self._keep(out, r, (op, s, b0, nb), "B" if op in ("lt", "eq", "and", "or") else "I")

    def _if(self, out, i, j, k):
        if i not in self.lv["B"] or j not in self.lv["I"] or k not in self.lv["I"]:
            return
        (c0, c1), (a0, a1), (b0, b1) = self.lv["B"][i], self.lv["I"][j], self.lv["I"][k]
        nb = b1 - b0
        if not nb:
            return
        step = max(1, CHUNK // nb)
        B = self.V["I"][b0:b1]
        for c in range(c0, c1):
            C = self.V["B"][c]
            for s in range(a0, a1, step):
                e = min(a1, s + step)
                r = ap("if", np.broadcast_to(C, ((e - s) * nb, self.P)), np.repeat(self.V["I"][s:e], nb, 0),
                       np.tile(B, (e - s, 1)))
                self._keep(out, r, ("if", c, s, b0, nb), "I")

    def _keep(self, out, r, how, t):
        """Filter a block against everything seen before storing it (keeps memory down)."""
        h = hashes(r)
        _, first = np.unique(h, return_index=True)
        first.sort()
        ok = ~np.isin(h[first], self.seen[t], assume_unique=True) & (r[first] != F).any(1)
        first = first[ok]
        if len(first):
            out.append((r[first], ("blk", how, first)))

    def _commit(self, t, n, parts):
        start = len(self.S[t])
        if parts:
            v = np.concatenate([p[0] for p in parts])
            src = np.concatenate([np.full(len(p[0]), q) for q, p in enumerate(parts)])
            loc = np.concatenate([np.arange(len(p[0])) for p in parts])
            h = hashes(v)
            _, first = np.unique(h, return_index=True)
            first.sort()
            ok = ~np.isin(h[first], self.seen[t], assume_unique=True) & (v[first] != F).any(1)
            first = first[ok]
            self.V[t] = np.concatenate([self.V[t], v[first]])
            self.S[t] = np.concatenate([self.S[t], np.full(len(first), n)])
            self.seen[t] = np.sort(np.concatenate([self.seen[t], h[first]]))
            self.T[t].append((start, [p[1] for p in parts], src[first], loc[first]))
        self.lv[t][n] = (start, len(self.S[t]))

    def term(self, t, i):
        i = int(i)
        for start, hows, src, loc in reversed(self.T[t]):
            if i >= start and i - start < len(src):
                break
        how, l = hows[src[i - start]], int(loc[i - start])
        if how[0] == "atom":
            return how[1]
        if how[0] in ("neg", "not"):
            return (how[0], self.term("I" if how[0] == "neg" else "B", how[1][0] + l))
        _, h, first = how
        k = int(first[l])
        if h[0] == "if":
            _, c, s, b0, nb = h
            return ("if", self.term("B", c), self.term("I", s + k // nb), self.term("I", b0 + k % nb))
        op, s, b0, nb = h
        at = "B" if op in ("and", "or") else "I"
        return (op, self.term(at, s + k // nb), self.term(at, b0 + k % nb))
