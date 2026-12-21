"""Falsification check: PW-D with NO disjunctive targets (n_unrel_disj=0, n_invalid_laws=1). Existing code only.
python -B <scratch>/nodisj.py <out.jsonl>   (from the worktree root)"""
import json, os, sys, time
sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
from multiprocessing import Pool
from chiasma.e1b.run import run
from chiasma.e1b.world_d import WorldSpecD, make_world_d

def job(a):
    arm, cap, seed = a
    assert 910001 <= seed <= 910010
    w = make_world_d(WorldSpecD(n_unrel_disj=0, n_invalid_laws=1), seed)
    t0 = time.process_time(); r = run(w, arm, cap, pevict=True); e = r["endpoints"]
    return {"arm": arm, "cap": cap, "seed": seed, "err_CDE": e["err_CDE"], "unrel_CDE": e["unrel_CDE"], "decoy_CDE": e["decoy_CDE"],
            "bytes_peak": e["bytes_peak"], "P_end_E": e["bytes_end"]["E"]["P"], "N_end_E": e["bytes_end"]["E"]["N"], "p_evicted": e["events_phase"]["F"]["p_evicted"],
            "weld_refused": e["events_phase"]["F"]["weld_refused"], "retract": e["events_phase"]["F"]["retract"], "ops": e["ops_total"],
            "n_disj_targets": sum(1 for t in w.targets if len(t.terms) > 1), "cpu_ms": int((time.process_time() - t0) * 1000)}

if __name__ == "__main__":
    assert "fable_scratch" in sys.argv[1].replace("\\", "/")
    jobs = [(a, c, s) for a in ("S0F", "SRF", "O0F", "SXF") for c in (650, 700) for s in range(910001, 910011)]
    rows = []
    with Pool(6) as p, open(sys.argv[1], "w", newline="\n") as fh:
        for r in p.imap_unordered(job, jobs):
            fh.write(json.dumps(r, sort_keys=True) + "\n"); rows.append(r)
    print("jobs", len(rows), "cpu_s", sum(r["cpu_ms"] for r in rows) / 1000.0, "disjunctive targets per world", sorted(set(r["n_disj_targets"] for r in rows)))
    for cap in (650, 700):
        by = {(r["arm"], r["seed"]): r for r in rows if r["cap"] == cap}
        for arm in ("S0F", "SRF", "O0F", "SXF"):
            v = [by[(arm, s)] for s in range(910001, 910011)]
            print(cap, arm, "err_CDE", [x["err_CDE"] for x in v], "identical to S0F on", sum(1 for s in range(910001, 910011) if by[(arm, s)]["err_CDE"] == by[("S0F", s)]["err_CDE"]), "/10",
                  "| unrel_CDE sum", sum(x["unrel_CDE"] for x in v), "retract sum", sum(x["retract"] for x in v), "p_evicted sum", sum(x["p_evicted"] for x in v), "max peak", max(x["bytes_peak"] for x in v), "med P", sorted(x["P_end_E"] for x in v)[5], "med N", sorted(x["N_end_E"] for x in v)[5], "ops M", round(sum(x["ops"] for x in v) / 1e7, 2))
