"""S1b2. usage: run_s1b2.py run dev|gate WORKERS ARMS | world W ARMS | report dev|gate"""
import collections, json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import later as L
from later import C, D, HERE
import run_s1b as R
from tfs1.e3 import worlds as WD
EVERY = "--every" in sys.argv                        # S1b3: memory arms on every task, not only where None failed
kind = lambda k, t: "s" if k == 2 else "p" if R.ptype(t) == "B" else "f"

def tasks(w):
    for l in open(R.PROD / w / "FINAL.jsonl", encoding="utf8"):
        q = json.loads(l)
        if q["rung"] in ("R2", "R3") and q.get("small"):
            t = json.loads((R.PROD / "evaluator" / w / (q["family_id"] + ".json")).read_text())
            if t["output_type"] == "Int": yield t

def learned(w):
    r = json.loads((R.OUT / (w + ".json")).read_text())["ranked"][:D.K_LIST]
    return [(kind(x["arity"], R.tup(x["term"])), R.tup(x["term"])) for x in r]

def world(w, arms, cap=40.0, out="rows"):
    """Adds the named arms; arms already on disk are kept, never rerun."""
    f = HERE / out / (w + ".json"); old = {r["family_id"]: r["arms"] for r in json.loads(f.read_text())["rows"]} if f.exists() else {}
    ws = R.DEV if w in R.DEV else R.GATE; other = ws[(ws.index(w) + 1) % len(ws)]
    libs = {"Author": [(kind(k, t), t) for k, t in R.mechanisms(w)], "Own": learned(w), "Sham": learned(other)}
    rows = []
    for t in tasks(w):
        dev = [(i, o) for i, o in t["dev"]]; row = {"world": w, "family_id": t["family_id"], "rung": t["rung"], "arms": old.get(t["family_id"], {})}
        for arm in arms:
            if arm in row["arms"]: continue
            if arm != "None" and row["arms"]["None"]["program"] and not EVERY: continue
            r = L.Solver(dev, libs.get(arm, ()), cap).solve()
            r["right"] = bool(r["program"] and WD.judge(r["program"], t)["qualified"]); row["arms"][arm] = r
        row["witness"] = t["witness"]; rows.append(row)
    (HERE / out).mkdir(exist_ok=True)
    (HERE / out / (w + ".json")).write_text(json.dumps({"world": w, "sham_from": other, "cap": cap, "rows": rows}, indent=1))

def report(name, out="rows"):
    ws = R.DEV if name == "dev" else R.GATE; S = collections.Counter(); per = {}; left = collections.Counter(); cpu = 0
    for w in ws:
        rows = json.loads((HERE / out / (w + ".json")).read_text())["rows"]; c = collections.Counter()
        for r in rows:
            n = r["arms"]["None"]; cpu += sum(a["cpu_s"] for a in r["arms"].values())
            k = "right" if n["right"] else "wrong" if n["program"] else "nothing"
            S[r["rung"], k] += 1; c["none_" + k] += 1
            if k == "nothing":
                for a in ("Author", "Own", "Sham"):
                    if a not in r["arms"]: continue
                    c[a] += r["arms"][a]["right"]; c[a + "_wrong"] += bool(r["arms"][a]["program"]) and not r["arms"][a]["right"]
        per[w] = dict(c, tasks=len(rows)); print(w, per[w])
    m = lambda k: round(sum(p.get(k, 0) for p in per.values()) / len(ws), 2)
    s = {"set": name, "none_by_rung": {"%s %s" % k: v for k, v in sorted(S.items())}, "per_world_mean": {k: m(k) for k in ("tasks", "none_right", "none_wrong", "none_nothing", "Author", "Own", "Sham", "Own_wrong", "Sham_wrong")},
         "worlds_with_headroom": sum(p.get("Author", 0) > 0 for p in per.values()), "core_h": round(cpu / 3600, 2)}
    ran = {x for w in ws for r in json.loads((HERE / out / (w + ".json")).read_text())["rows"] for x in r["arms"]}
    for k in list(s["per_world_mean"]):
        if k.split("_")[0] in ("Own", "Sham", "Author") and k.split("_")[0] not in ran: s["per_world_mean"][k] = "NOT RUN"
    (HERE / ("SCORE_%s.json" % name)).write_text(json.dumps({"summary": s, "worlds": per}, indent=1)); print(json.dumps(s, indent=1))

if __name__ == "__main__":
    a = sys.argv
    if a[1] == "world": world(a[2], a[3].split(","))
    elif a[1] == "report": report(a[2])
    else:
        ws = R.DEV if a[2] == "dev" else R.GATE
        def job(w):
            p = subprocess.run([sys.executable, __file__, "world", w, a[4]] + (["--every"] if EVERY else []), capture_output=True, text=True)
            print(w, "ERROR " + p.stderr[-1500:] if p.returncode else "ok", flush=True)
        with ThreadPoolExecutor(int(a[3])) as ex: list(ex.map(job, ws))
        report(a[2])
