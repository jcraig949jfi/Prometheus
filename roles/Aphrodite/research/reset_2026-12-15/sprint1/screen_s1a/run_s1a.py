"""S1a runner. usage: run_s1a.py all [workers] | one WORLD FAMILY | report. Plan: ../SCREEN_S1A_PLAN.md"""
import collections, ctypes, json, os, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
B04 = HERE.parents[3] / "beta04"
sys.path.insert(0, str(B04))
os.environ["PYTHONHASHSEED"] = "0"
WORLDS = ["Wb49b6a5f", "Wd1490fbb", "W6eb945cc"]
CPU_CAP, MEM_CAP, TOTAL_CAP = 300.0, 2.5e9, 6 * 3600.0
PROD = B04 / "foundry" / "production"
OUT = HERE / "rows"

def families():
    out = []
    for w in WORLDS:
        for l in open(PROD / w / "FINAL.jsonl", encoding="utf8"):
            q = json.loads(l)
            if q["rung"] in ("R2", "R3") and q.get("small"):
                out.append((w, q["family_id"], q["rung"]))
    return out

def rss():
    class P(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("pf", ctypes.c_ulong)] + [(n, ctypes.c_size_t) for n in "abcdefgh"]
    p = P(); p.cb = ctypes.sizeof(p)
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    ok = k.K32GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(p), p.cb)
    return p.b if ok else -1          # WorkingSetSize

def save(row):
    OUT.mkdir(exist_ok=True)
    (OUT / (row["family_id"] + ".json")).write_text(json.dumps(row, indent=1, sort_keys=True))

def one(w, fid):
    from tfs1.e3 import e3_known_positive as K
    from tfs1.e3 import worlds as WD
    t = json.loads((PROD / "evaluator" / w / (fid + ".json")).read_text())
    row = {"world": w, "family_id": fid, "rung": t["rung"], "output_type": t["output_type"], "peak_rss": 0}
    def watch():
        while True:
            m = rss(); row["peak_rss"] = max(row["peak_rss"], m)
            c = time.process_time()
            if c > CPU_CAP or m > MEM_CAP:
                save(dict(row, status="CENSORED", why="cpu" if c > CPU_CAP else "mem", cpu_s=round(c, 1)))
                os._exit(0)
            time.sleep(1)
    threading.Thread(target=watch, daemon=True).start()
    r = K._search({k: t[k] for k in ("dev", "output_type", "family_id")}, None, 0, 1_000_000, True)
    row.update(status="DEV_HIT" if r["hit"] else "NOT_FOUND_AT_BUDGET", program=r["program"], charges=r["charges"],
               cpu_s=r["cpu_s"], complete_through_size=r["complete_through_size"])
    if r["hit"]:
        row["verdict"] = WD.judge(r["program"], t)
    save(row)

def run_all(n):
    def job(x):
        w, fid, _ = x
        if (OUT / (fid + ".json")).exists():
            return
        used = sum(json.loads(p.read_text()).get("cpu_s", 0) for p in OUT.glob("*.json")) if OUT.exists() else 0
        if used > TOTAL_CAP:
            return
        p = subprocess.run([sys.executable, __file__, "one", w, fid], capture_output=True, text=True)
        if p.returncode or not (OUT / (fid + ".json")).exists():
            save({"world": w, "family_id": fid, "rung": x[2], "status": "ERROR", "stderr": p.stderr[-1500:]})
    with ThreadPoolExecutor(n) as ex:
        list(ex.map(job, families()))
    report()

def cuts(program):
    from tfs1 import core as C
    from tfs1.e3 import e3_known_positive as K
    from tfs1.library import references_xs
    out = []
    for lam, _ty in K.lambdas_in(C.parse(program), 0, None):
        if K.body_refs_param(lam) and not references_xs(lam) and C.size(lam[2]) >= 2:
            out.append((C.to_str(lam), behaviour(lam)))
    return out

def behaviour(lam):
    """Outputs of the function body on a fixed integer grid. env holds the lambda's arguments, last one innermost."""
    from tfs1 import core as C
    grid = [(a,) for a in range(-20, 21)] if lam[1] == 1 else [(a, b) for a in range(-6, 7) for b in range(-6, 7)]
    f, sig = C.compile_term(lam[2], None, None, False), []
    for g in grid:
        try:
            sig.append(repr(f(g)))
        except C.Fail:
            sig.append("FAIL")
    return "%d|%s" % (lam[1], ",".join(sig))

def report():
    rows = [json.loads(p.read_text()) for p in sorted(OUT.glob("*.json"))]
    res = {"expected": len(families()), "rows": len(rows),
           "core_hours": round(sum(r.get("cpu_s", 0) for r in rows) / 3600, 2), "by_rung": {}, "worlds": {}}
    for g in ("R2", "R3"):
        res["by_rung"][g] = dict(collections.Counter(
            r["status"] + ("" if "verdict" not in r else ":right" if r["verdict"]["qualified"] else ":wrong")
            for r in rows if r["rung"] == g))
    for w in WORLDS:
        for name, rungs in (("R3", ("R3",)), ("R2+R3", ("R2", "R3"))):
            seen, hits = collections.defaultdict(dict), []
            for r in rows:
                if r["world"] == w and r["rung"] in rungs and r["status"] == "DEV_HIT":
                    cs = cuts(r["program"])
                    hits.append([r["family_id"], r["program"], [c[0] for c in cs]])
                    for s, b in cs:
                        seen[b][r["family_id"]] = s
            res["worlds"].setdefault(w, {})[name] = {"hits": hits,
                "recurring": [v for v in seen.values() if len(v) >= 2], "censored": sum(
                    r["world"] == w and r["rung"] in rungs and r["status"] in ("CENSORED", "ERROR") for r in rows)}
    (HERE / "RESULT.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))

if __name__ == "__main__":
    a = sys.argv[1]
    one(*sys.argv[2:4]) if a == "one" else report() if a == "report" else run_all(int(sys.argv[2]))
