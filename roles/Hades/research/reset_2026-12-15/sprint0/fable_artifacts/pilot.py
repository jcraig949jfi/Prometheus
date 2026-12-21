"""Scratch-side diagnostic harness (Fable 5.2 study). Imports the CHIASMA code unchanged.
Run from the worktree root:  python -B <scratch>/pilot.py <out.jsonl> <arms> <caps> <seeds> [procs] [short]
Dev seeds 910001-910010 only. Writes only to the out path given (scratch).
"""
import json, os, sys, time
sys.path.insert(0, os.getcwd())
sys.dont_write_bytecode = True
from multiprocessing import Pool
from chiasma.e1b import arms as arms_mod, run as run_mod
from chiasma.e1b.arms import E1bOrganism
from chiasma.e1b.world_d import WorldSpecD, make_world_d
from chiasma.organisms import Cell
from chiasma.world import popcount, bits

DEV = set(range(910001, 910011))
K_STABLE = 4
F = dict(consolidate=False, seams="none", factor=True)


class Pilot(E1bOrganism):
    ARMS = dict(E1bOrganism.ARMS,
                SXS=dict(neg="proj_insup", **F),    # counterfeit: random k bits drawn INSIDE the support
                SPN=dict(neg="proj_nomax", **F),    # projected bits, FIFO, NO maximality/subsumption filter
                SRFP=dict(neg="raw_fp", **F),       # raw whole objects, admitted only when they caused a false positive
                O0FG=dict(neg="proj_gated", **F),   # projected maximal shadow, only for targets that have had a false positive
                SZS=dict(neg="none", stable=True, **F),
                SUF=dict(neg="none", undo=True, **F),
                SRFO=dict(neg="raw", ulast=True, **F),   # SRF, but U*/INVALID labels processed last in each observation
                O0FO=dict(neg="proj", ulast=True, **F))  # O0F, same order change    # no stored negatives: one-step weld undo + freeze bit on refutation  # no failure memory; welds refused into cells stable for K fires

    def __init__(self, arm, m, cap, seed=0, pevict=False):
        super().__init__(arm, m, cap, seed, pevict)
        self.stable = bool(self.ARMS[arm].get("stable"))
        self.flag = set()
        self.undo = bool(self.ARMS[arm].get("undo"))
        self.refuse_by = {}      # weld refusals caused by failure memory, per target
        self.fp_by = {}
        self.subsumed = 0

    def observe(self, x, labels):
        if not self.ARMS[self.arm].get("ulast"):
            return super().observe(x, labels)
        self.t += 1
        self._update_imp(x)
        for name in sorted(labels, key=lambda n: (n[0] in "UI", n)):
            if name not in self.tid:
                self.tid[name] = len(self.tid)
                self.cells[name] = []
            self._learn(name, x, labels[name])
        self._enforce_cap()

    # -- instrumentation + raw_fp weld test
    def _weld_ok(self, name, inter):
        if self.neg == "raw_fp":
            tid, ok = self.tid[name], True
            for t, n in self.raw:
                self.ops += 1
                if t == tid and inter & n == inter:
                    ok = False
                    break
        else:
            ok = super()._weld_ok(name, inter)
        if not ok:
            self.refuse_by[name] = self.refuse_by.get(name, 0) + 1
        return ok

    def _insert_max(self, name, n):
        lst = self.proj.setdefault(name, [])
        for e in lst:
            self.ops += 1
            if n & e == n:
                return
        keep = [e for e in lst if e & n != e]
        self.ops += len(lst)
        if len(keep) != len(lst):
            dropped = set(lst) - set(keep)
            self.proj_order = [(nm, e) for nm, e in self.proj_order if not (nm == name and e in dropped)]
        keep.append(n)
        self.proj[name] = keep
        self.proj_order.append((name, n))
        self.events["neg_stored"] += 1

    def _support(self, name):
        s = 0
        for c in self.cells[name]:
            s |= c.premise if c.anchor is None else c.anchor
        return s

    def _store_negative(self, name, x):
        if self.neg == "raw_fp":
            return
        if self.neg == "proj_gated":
            if name in self.flag:
                super()._store_negative(name, x)
            return
        if self.neg in ("proj_nomax", "proj_insup"):
            support = self._support(name)
            n = x & support
            if not n:
                return
            if self.neg == "proj_nomax":
                self.proj.setdefault(name, []).append(n)
                self.proj_order.append((name, n))
                self.events["neg_stored"] += 1
                return
            k = popcount(n)
            n = sum(1 << b for b in self.rng.sample(bits(support), k))
            self._insert_max(name, n)
            return
        super()._store_negative(name, x)

    def _on_fp(self, name, x, fired):
        self.fp_by[name] = self.fp_by.get(name, 0) + 1
        if self.neg == "raw_fp":
            self.raw.append((self.tid[name], x))
            self.events["neg_stored"] += 1
        if self.neg == "proj_gated":
            self.flag.add(name)
            Organism_store(self, name, x)
        if self.undo:
            cells = self.cells[name]
            for c in fired:
                if c.undo and (c.undo & ~x):   # restoring the dropped literals excludes this negative
                    c.premise = c.anchor = c.premise | c.undo
                    c.undo, c.frozen = 0, True
                    self.events["repair"] += 1
                else:
                    cells.remove(c)
                    self.events["retract"] += 1
            return
        super()._on_fp(name, x, fired)

    def _maybe_consolidate(self, c):
        if not self.undo:
            return super()._maybe_consolidate(c)
        if c.undo:                             # called when the cell fires on a positive
            c.conf += 1
            if c.conf >= 3:
                c.undo = 0

    def nbytes(self):
        b = super().nbytes()
        if self.undo:
            u = sum(1 + popcount(c.undo) for cells in self.cells.values() for c in cells if c.undo)
            b = dict(b, U=b["U"] + u, total=b["total"] + u)
        if self.flag:
            b = dict(b, N=b["N"] + len(self.flag), total=b["total"] + len(self.flag))
        return b

    # -- SZS: positive-evidence abstention. support = fires since the cell last changed.
    def _on_fn(self, name, x):
        if self.undo:
            cells = self.cells[name]
            for c in sorted(cells, key=lambda c: (-c.support, c.born)):
                if c.frozen:
                    continue
                self.ops += 1
                inter = c.anchor & x
                if inter:
                    c.undo, c.conf = c.premise & ~inter, 0
                    c.anchor = c.premise = inter
                    c.support += 1
                    self.events["weld"] += 1
                    for d in list(cells):
                        self.ops += 1
                        if d is not c and d.premise & inter == inter:
                            cells.remove(d)
                            self.subsumed += 1
                    return
                self.events["weld_refused"] += 1
            cells.append(SCell(x, self.t))
            self.events["new_cell"] += 1
            return
        if not self.stable:
            return super()._on_fn(name, x)
        cells = self.cells[name]
        for c in sorted(cells, key=lambda c: (-c.support, c.born)):
            if c.support > K_STABLE:
                continue                       # stable cell: refuse to generalise it
            self.ops += 1
            inter = c.anchor & x
            if inter:
                c.anchor = c.premise = inter
                c.support = 1
                self.events["weld"] += 1
                for d in list(cells):          # drop cells the welded cell now implies
                    self.ops += 1
                    if d is not c and d.premise & inter == inter:
                        cells.remove(d)
                        self.subsumed += 1
                return
            self.events["weld_refused"] += 1
        cells.append(Cell(x, self.t))
        self.events["new_cell"] += 1


class SCell(Cell):
    __slots__ = ("undo", "conf", "frozen")

    def __init__(self, x, born):
        super().__init__(x, born)
        self.undo, self.conf, self.frozen = 0, 0, False


def Organism_store(org, name, x):
    from chiasma.organisms import Organism
    Organism._store_negative(org, name, x)


def job(args):
    arm, cap, seed, short = args
    assert seed in DEV
    spec = WorldSpecD(phase_len=(("A", 200), ("B", 200), ("C", 100), ("D", 100), ("E", 100), ("F", 100))) if short else WorldSpecD()
    w = make_world_d(spec, seed)
    holder, pt = {}, {}
    disj = [t for t in w.targets if t.group in ("unrel", "invalid")]

    def mk(a, m, c, s=0, pe=False):
        holder["org"] = Pilot(a, m, c, s, pe)
        return holder["org"]

    orig_score = run_mod._score

    def score(org, w_, prb, phase):
        out = orig_score(org, w_, prb, phase)
        if phase in ("C", "D", "E"):
            q0 = org.ops
            for fam, x in prb:
                if fam != "random":
                    continue
                if w_.invalid.holds(x):
                    ts = [w_.invalid]
                else:
                    ts = disj
                for t in ts:
                    if org.predict(x, t.name) != int(t.holds(x)):
                        key = t.name + ("*" if len(t.terms) > 1 else "")
                        pt[key] = pt.get(key, 0) + 1
            org.ops = q0
        return out

    arms_mod.make, run_mod._score = mk, score
    t0 = time.process_time()
    r = run_mod.run(w, arm, cap, pevict=True)
    cpu_ms = int((time.process_time() - t0) * 1000)
    org = holder["org"]
    e = r["endpoints"]
    grp = {t.name: t.group + ("*" if len(t.terms) > 1 else "") for t in w.targets}
    ref_g, fp_g = {}, {}
    for n, v in org.refuse_by.items():
        ref_g[grp[n]] = ref_g.get(grp[n], 0) + v
    for n, v in org.fp_by.items():
        fp_g[grp[n]] = fp_g.get(grp[n], 0) + v
    rawnames = sorted({n for n, i in org.tid.items() for t, _x in org.raw if t == i})
    projn = {}
    for n, lst in org.proj.items():
        if lst:
            projn[grp[n]] = projn.get(grp[n], 0) + len(lst)
    return {"arm": arm, "cap": cap, "seed": seed, "short": short, "cpu_ms": cpu_ms,
            "world_sha256": r["world_sha256"], "receipt_sha256": r["receipt_sha256"],
            "err_CDE": e["err_CDE"], "ydep_crit_CDE": e["ydep_crit_CDE"], "decoy_CDE": e["decoy_CDE"],
            "unrel_CDE": e["unrel_CDE"], "bet_B": e["bet_B"], "revise_DE": e["revise_DE"], "insert_F": e["insert_F"],
            "bytes_peak": e["bytes_peak"], "bytes_end_E": e["bytes_end"]["E"], "ops_total": e["ops_total"],
            "events_F": e["events_phase"]["F"], "summary_cells": r["summary"]["cells"],
            "per_target_err_CDE_rand": dict(sorted(pt.items())),
            "refusals_by_group": ref_g, "fp_by_group": fp_g, "raw_targets_at_end": rawnames,
            "proj_entries_by_group_at_end": projn, "flags": len(org.flag), "subsumed": org.subsumed}


if __name__ == "__main__":
    out, arms_, caps, seeds = sys.argv[1], sys.argv[2].split(","), [int(c) for c in sys.argv[3].split(",")], [int(s) for s in sys.argv[4].split(",")]
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    short = len(sys.argv) > 6 and sys.argv[6] == "short"
    assert out.replace("\\", "/").find("fable_scratch") >= 0
    jobs = [(a, c, s, short) for a in arms_ for c in caps for s in seeds]
    tot = 0
    with Pool(procs) as pool, open(out, "a", encoding="utf-8", newline="\n") as fh:
        for row in pool.imap_unordered(job, jobs):
            fh.write(json.dumps(row, sort_keys=True) + "\n")
            fh.flush()
            tot += row["cpu_ms"]
    print("jobs", len(jobs), "cpu_s", tot / 1000.0)
