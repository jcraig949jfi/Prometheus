"""S1b. usage: run_s1b.py learn WORLD... | score SET   (SET = dev | gate). Learning reads dev examples of List R2/R3 only."""
import json, sys, time, random
from pathlib import Path
import numpy as np
import deduce as D
from deduce import C, F
HERE = Path(__file__).resolve().parent
PROD = HERE.parents[3] / "beta04" / "foundry" / "production"
DEV = ["Wb49b6a5f", "Wd1490fbb", "W6eb945cc"]
ALL = sorted(p.name for p in PROD.glob("W*") if p.is_dir())
GATE = [w for w in ALL if w not in DEV]
OUT = HERE / "lists"

def early(w):
    out = {}
    for l in open(PROD / w / "FINAL.jsonl", encoding="utf8"):
        q = json.loads(l)
        if q["rung"] in ("R2", "R3") and q.get("small"):
            t = json.loads((PROD / "evaluator" / w / (q["family_id"] + ".json")).read_text())
            if t["output_type"] == "List": out[q["family_id"]] = [(i, o) for i, o in t["dev"]]
    return out

def learn(w):
    t0 = time.process_time(); L = D.Learner(early(w)); c = L.run()
    OUT.mkdir(exist_ok=True)
    rec = {"world": w, "n_tasks": len(L.tasks), "cpu_s": round(time.process_time() - t0, 1),
           "solutions": {k: [[s[0], C.to_str(s[1])] for s in L.sol.get(k, [])] for k in L.tasks},
           "ranked": [{"score": s, "support": n, "type": b[0], "arity": k, "term": t, "text": C.to_str(("lam", k, t))}
                      for s, n, (k, t), b in c[:60]]}
    t1 = time.process_time(); rec["partial"] = partial(L); rec["partial_cpu_s"] = round(time.process_time() - t1, 1)
    (OUT / (w + ".json")).write_text(json.dumps(rec, indent=1))
    print(w, "tasks", len(L.tasks), "solved on dev", sum(bool(x) for x in rec["solutions"].values()), "cpu", rec["cpu_s"], rec["partial_cpu_s"], flush=True)

def partial(L):
    """Comparison (a): rank bank bodies by points matched over all early tables, beyond the best constant or input copy."""
    out = []
    ux, by, sx, sy = [], [], [], []
    for exs in L.tasks.values():
        if all(len(x) == len(y) for x, y in exs):
            d = D.table((x, y) for xs, ys in exs for x, y in zip(xs, ys))
            if d: ux.append((np.array(sorted(d)), np.array([d[k] for k in sorted(d)])))
        elif all(len(y) == len(x) + 1 for x, y in exs):
            d = D.table(((ys[i], xs[i]), ys[i + 1]) for xs, ys in exs for i in range(len(xs)))
            if d: sx.append(np.array(sorted(d))); sy.append(np.array([d[k] for k in sorted(d)]))
        else:
            d = D.table((x, x in ys) for xs, ys in exs for x in xs)
            if d: by.append((np.array(sorted(d)), np.array([int(d[k]) for k in sorted(d)])))
    def top(Bk, ty, k, tabs, V):
        if not tabs: return
        s = np.zeros(len(V))
        o = 0
        for x, y in tabs:
            cols = (x + 20) if k == 1 else np.arange(o, o + len(y)); o += len(y)
            base = max((y == v).mean() for v in set(y.tolist()))
            s += np.maximum(0, (V[:, cols] == y).mean(1) - base)
        for i in np.argsort(-s - 1e-6 * (Bk.S[ty] < 3), kind="stable")[:10]:
            if s[i] > 0: out.append([round(float(s[i]), 4), k, ty, Bk.term(ty, i)])
    top(L.U, "I", 1, ux, L.UI); top(L.U, "B", 1, by, L.UB)
    if sx:
        p = np.concatenate(sx).astype(np.int64)
        Bk = D.Bank([(D.VA, 1, p[:, 0]), (D.VB, 1, p[:, 1])], len(p), 7)
        top(Bk, "I", 2, list(zip(sx, sy)), Bk.V["I"])
    out.sort(key=lambda r: -r[0])
    return out[:10]

# ------------------------------------------------------------------ scoring (after the lists exist)
def tup(t): return tuple(tup(c) if isinstance(c, list) else c for c in t)
def vals(k, t): return D.ev(t, [D.GRID] if k == 1 else [D.B2, D.A2])
def ptype(t): return "B" if t[0] in ("lt", "gt", "eq", "and", "or", "not") else "I"

def lams(t):
    if t[0] == "lam" and D.used(t[2]): yield (t[1], t[2])
    for c in C.children(t): yield from lams(c)

def mechanisms(w):
    """The world's mechanisms from its R1 intended answers: map/filter/fold lambdas, or a body over one list readout."""
    seen = {}
    for l in open(PROD / w / "FINAL.jsonl", encoding="utf8"):
        q = json.loads(l); p = PROD / "evaluator" / w / (q["family_id"] + ".json")
        if q["rung"] != "R1" or not p.exists(): continue
        t = C.parse(json.loads(p.read_text())["witness"]); ls = list(lams(t))
        if not ls:
            for r in ("head", "last", "max", "min", "sum"):
                s = D.swap(t, (r, ("xs",)), D.X)
                if s != t: ls = [(1, s)]
        for k, b in ls:
            seen.setdefault((ptype(b), k, vals(k, b).tobytes()), (k, b))
    return list(seen.values())

def same(c, m):
    """Equal wherever the mechanism m is defined."""
    if c[0] != m[0] or ptype(c[1]) != ptype(m[1]): return False
    a, b = vals(*c), vals(*m); d = b != F
    return bool((a[d] == b[d]).all())

def recovered(lst, ms): return [C.to_str(("lam",) + m) for m in ms if any(same(c, m) for c in lst)]

def score(name):
    ws = DEV if name == "dev" else GATE
    M = {w: mechanisms(w) for w in ALL}; rng = random.Random(0); res = {}
    U = D.Learner({}).U; pt = np.random.default_rng(3).integers(-20, 21, (60, 2))
    S2 = D.Bank([(D.VA, 1, pt[:, 0]), (D.VB, 1, pt[:, 1])], 60, 7)
    for w in ws:
        r = json.loads((OUT / (w + ".json")).read_text())
        rk = [(x["arity"], tup(x["term"])) for x in r["ranked"]]; top = rk[:D.K_LIST]
        pa = [(x[1], tup(x[3])) for x in r["partial"]]
        wit = [json.loads((PROD / "evaluator" / w / (f + ".json")).read_text())["witness"] for f in r["solutions"]]
        inl = []
        for s in wit:
            for k, b in lams(C.parse(s)): inl += list(D.pieces(k, b))
        draws = []
        for _ in range(100):
            c = []
            for k, t in top:
                Bk, ty = (U if k == 1 else S2), ptype(t)
                idx = np.flatnonzero(Bk.S[ty] == min(C.size(t), 8 if k == 1 else 7))
                c.append((k, Bk.term(ty, rng.choice(idx))))
            draws.append(len(recovered(c, M[w])))
        res[w] = {"n_mech": len(M[w]), "tasks": r["n_tasks"], "dev_solved": sum(bool(x) for x in r["solutions"].values()),
                  "top10": recovered(top, M[w]), "top60": len(recovered(rk, M[w])), "partial": recovered(pa, M[w]),
                  "present_in_early": len(recovered(inl, M[w])), "mechanisms": [C.to_str(("lam",) + m) for m in M[w]],
                  "sham_other_worlds": float(np.mean([len(recovered(top, M[v])) for v in ALL if v != w])),
                  "sham_size_matched": float(np.mean(draws)), "cpu_s": r["cpu_s"]}
    mean = lambda f: round(float(np.mean([f(x) for x in res.values()])), 3)
    summ = {"set": name, "worlds": len(res), "top10": mean(lambda x: len(x["top10"])), "partial": mean(lambda x: len(x["partial"])),
            "top60": mean(lambda x: x["top60"]), "present_in_early": mean(lambda x: x["present_in_early"]),
            "sham_other_worlds": mean(lambda x: x["sham_other_worlds"]), "sham_size_matched": mean(lambda x: x["sham_size_matched"]),
            "dev_solved": [sum(x["dev_solved"] for x in res.values()), sum(x["tasks"] for x in res.values())]}
    (HERE / ("SCORE_%s.json" % name)).write_text(json.dumps({"summary": summ, "worlds": res}, indent=1))
    print(json.dumps(summ, indent=1))
    for w, x in res.items(): print(w, "of", x["n_mech"], "present", x["present_in_early"], "got", len(x["top10"]), "top60", x["top60"], "partial", len(x["partial"]), "solved %d/%d" % (x["dev_solved"], x["tasks"]))

if __name__ == "__main__":
    if sys.argv[1] == "learn":
        for w in (DEV if sys.argv[2] == "dev" else GATE if sys.argv[2] == "gate" else sys.argv[2:]): learn(w)
    else: score(sys.argv[2])
