"""After scoring. (1) Are the deduced programs right on hidden tests? (2) Comparison (b): solve R2, keep every cut.
(3) Near matches of the top 10: equal on at least 95% of the grid points where the mechanism is defined."""
import json, sys
import numpy as np
import run_s1b as R
from run_s1b import C, D, F
from tfs1.e3 import worlds as WD

LISTY = {"xs", "lam", "map", "filter", "foldl", "scanl", "zipw", "len", "head", "last", "sum", "max", "min", "rev", "take", "drop"}
def scalar(t): return t[0] not in LISTY and (t[0] in ("int", "var") or all(scalar(c) for c in t[1:]))
def cutset(p): return [c for k, b in R.lams(C.parse(p)) if scalar(b) for c in D.pieces(k, b)]
out = {}
for w in R.ALL:
    if not (R.OUT / (w + ".json")).exists(): continue
    ms = R.mechanisms(w); r = json.loads((R.OUT / (w + ".json")).read_text()); ok = {}
    for f, s in r["solutions"].items():
        if s: ok[f] = WD.judge(s[0][1], json.loads((R.PROD / "evaluator" / w / (f + ".json")).read_text()))["qualified"]
    old, n_old = [], 0
    for l in open(R.PROD / w / "FINAL.jsonl", encoding="utf8"):
        q = json.loads(l)
        if q["rung"] != "R2": continue
        p = (q.get("base1e6") or {}).get("first_dev_consistent") or (q.get("small") or {}).get("found")
        if isinstance(p, str) and p.startswith("("): n_old += 1; old += cutset(p)
    s1a = []
    for p in (R.HERE.parent / "screen_s1a" / "rows").glob(w + "-*-R2.json"):
        x = json.loads(p.read_text())
        if x["status"] == "DEV_HIT": s1a += cutset(x["program"])
    top = [(x["arity"], R.tup(x["term"])) for x in r["ranked"]][:D.K_LIST]
    def near(m):
        b = R.vals(*m); d = b != F
        return any(c[0] == m[0] and R.ptype(c[1]) == R.ptype(m[1]) and (R.vals(*c)[d] == b[d]).mean() >= .95 for c in top)
    out[w] = {"set": "dev" if w in R.DEV else "gate", "tasks": r["n_tasks"], "dev_solved": len(ok), "right": sum(ok.values()),
              "wrong": [f for f, v in ok.items() if not v], "near95": sum(near(m) for m in ms), "old_R2_hits": n_old,
              "old_R2_recovered": len(R.recovered(old, ms)), "s1a_R2_recovered": len(R.recovered(s1a, ms)) if w in R.DEV else None}
(R.HERE / "COMPARE.json").write_text(json.dumps(out, indent=1))
for w, x in out.items(): print(w, x)
