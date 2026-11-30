"""Sprint 16 Priority 5 (Stage 0 Offline Pilot) — Exact-Verified 3-SAT Transition Observatory.

Transfers the exact same Sprint 16 Transition Observatory + Counterfactual Branching protocol
to an independent real discrete optimization domain: satisfiable 3-SAT near the hard phase
transition (`m / n ≈ 4.15`, `n = 50..75` variables, guaranteed exact planted solution so every
instance is satisfiable and every candidate assignment is exact-verified in O(m)).

Base Solver (`SAT_NAIVE_BASE`, SHA-256 sealed):
  - Picks a uniformly random unsatisfied clause `C = (l1, l2, l3)` and flips a uniformly random
    variable from `C` (NO WalkSAT breakcount, NO Novelty/Tabu age, NO clause weights baked in!).
  - Supports verifier-owned `select_var(state_obs, candidates, rng)` plugin injection with full
    dual resource accounting (`wall_sec`, `cpu_sec`, `flips_used`, `candidate_inspections`, `solved`).
"""
from __future__ import annotations

import hashlib
import inspect
import json
import random
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

SAT_CONTROL_COVARIATES = frozenset({"n_vars", "n_clauses", "unsat_count"})

SAT_MOVE_VARS = frozenset({
    "pos_occ",
    "neg_occ",
    "break_cnt",
    "make_cnt",
    "net_gain",
    "flip_age",
    "flip_count",
    "clause_pos_idx",
})

SAT_TRANSITION_VARS = SAT_CONTROL_COVARIATES | SAT_MOVE_VARS


@dataclass(frozen=True)
class SATInstance:
    task_id: str
    split: str
    n_vars: int
    clauses: Tuple[Tuple[int, int, int], ...]  # 1-indexed signed literals
    planted_assignment: Tuple[int, ...]  # 0/1 of length n_vars + 1 (index 0 unused)


def verify_sat_assignment(inst: SATInstance, assign: Sequence[int]) -> bool:
    """Independent exact O(m) 3-SAT verifier."""
    if len(assign) != inst.n_vars + 1:
        return False
    for a, b, c in inst.clauses:
        va = assign[abs(a)] if a > 0 else (1 - assign[abs(a)])
        vb = assign[abs(b)] if b > 0 else (1 - assign[abs(b)])
        vc = assign[abs(c)] if c > 0 else (1 - assign[abs(c)])
        if not (va or vb or vc):
            return False
    return True


def build_s16_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Build deterministic planted-satisfiable 3-SAT suites near the hard phase transition."""
    specs = {
        "SAT_DEV": (20261130_61, [(50, 208), (60, 250), (70, 290)] * 5),
        "SAT_VAL": (20261130_62, [(50, 208), (60, 250), (70, 290)] * 6),
        "SAT_SEALED_ID": (20261130_63, [(50, 208), (60, 250), (70, 290)] * 10),
        "SAT_SEALED_OOD": (20261130_64, [(80, 332), (90, 374)] * 10),
    }
    suites: Dict[str, List[SATInstance]] = {}
    for sp, (seed_base, dims) in specs.items():
        rng = random.Random(seed_base)
        lst: List[SATInstance] = []
        for idx, (nv, nc) in enumerate(dims):
            assign = [0] + [rng.randrange(2) for _ in range(nv)]
            clauses: List[Tuple[int, int, int]] = []
            seen = set()
            while len(clauses) < nc:
                vs = rng.sample(range(1, nv + 1), 3)
                lits = [v if rng.randrange(2) else -v for v in vs]
                # Ensure planted assignment satisfies the clause (standard planted 3-SAT)
                sat = any((assign[abs(l)] == 1 if l > 0 else assign[abs(l)] == 0) for l in lits)
                if not sat:
                    k = rng.randrange(3)
                    lits[k] = -lits[k]
                key = tuple(sorted(lits))
                if key in seen:
                    continue
                seen.add(key)
                clauses.append((lits[0], lits[1], lits[2]))
            inst = SATInstance(
                task_id=f"{sp.lower()}_{idx:02d}_n{nv}_m{nc}",
                split=sp,
                n_vars=nv,
                clauses=tuple(clauses),
                planted_assignment=tuple(assign),
            )
            assert verify_sat_assignment(inst, inst.planted_assignment)
            lst.append(inst)
        suites[sp] = lst

    manifests = {
        sp: hashlib.sha256(
            json.dumps(
                [{"id": x.task_id, "nv": x.n_vars, "m": len(x.clauses), "c0": x.clauses[:3]} for x in lst],
                sort_keys=True,
                separators=(",", ":"),
            ).encode("ascii")
        ).hexdigest()
        for sp, lst in suites.items()
    }
    return suites, manifests


class _SATState:
    def __init__(self, inst: SATInstance, assign: List[int]) -> None:
        self.inst = inst
        self.assign = list(assign)
        self.n_vars = inst.n_vars
        self.n_clauses = len(inst.clauses)
        self.pos_occ: List[List[int]] = [[] for _ in range(self.n_vars + 1)]
        self.neg_occ: List[List[int]] = [[] for _ in range(self.n_vars + 1)]
        self.sat_cnt: List[int] = [0] * self.n_clauses
        self.unsat_set: set[int] = set()
        self.last_flip_step: List[int] = [0] * (self.n_vars + 1)
        self.flip_count: List[int] = [0] * (self.n_vars + 1)
        self.step: int = 0

        for ci, (a, b, c) in enumerate(inst.clauses):
            cnt = 0
            for lit in (a, b, c):
                v = abs(lit)
                if lit > 0:
                    self.pos_occ[v].append(ci)
                    if self.assign[v] == 1:
                        cnt += 1
                else:
                    self.neg_occ[v].append(ci)
                    if self.assign[v] == 0:
                        cnt += 1
            self.sat_cnt[ci] = cnt
            if cnt == 0:
                self.unsat_set.add(ci)

    def clone(self) -> "_SATState":
        c = _SATState.__new__(_SATState)
        c.inst = self.inst
        c.assign = list(self.assign)
        c.n_vars = self.n_vars
        c.n_clauses = self.n_clauses
        c.pos_occ = self.pos_occ
        c.neg_occ = self.neg_occ
        c.sat_cnt = list(self.sat_cnt)
        c.unsat_set = set(self.unsat_set)
        c.last_flip_step = list(self.last_flip_step)
        c.flip_count = list(self.flip_count)
        c.step = self.step
        return c

    def candidate_features(self, var: int, clause_pos_idx: int) -> Dict[str, int]:
        cur = self.assign[var]
        # Clauses currently satisfied by `var` that will lose 1 sat literal when flipped
        cur_sat_clauses = self.pos_occ[var] if cur == 1 else self.neg_occ[var]
        cur_unsat_clauses = self.neg_occ[var] if cur == 1 else self.pos_occ[var]
        brk = sum(1 for ci in cur_sat_clauses if self.sat_cnt[ci] == 1)
        mk = sum(1 for ci in cur_unsat_clauses if self.sat_cnt[ci] == 0)
        return {
            "n_vars": self.n_vars,
            "n_clauses": self.n_clauses,
            "unsat_count": len(self.unsat_set),
            "pos_occ": len(self.pos_occ[var]),
            "neg_occ": len(self.neg_occ[var]),
            "break_cnt": brk,
            "make_cnt": mk,
            "net_gain": mk - brk,
            "flip_age": self.step - self.last_flip_step[var],
            "flip_count": self.flip_count[var],
            "clause_pos_idx": clause_pos_idx,
        }

    def flip(self, var: int) -> None:
        self.step += 1
        cur = self.assign[var]
        dec_list = self.pos_occ[var] if cur == 1 else self.neg_occ[var]
        inc_list = self.neg_occ[var] if cur == 1 else self.pos_occ[var]
        for ci in dec_list:
            self.sat_cnt[ci] -= 1
            if self.sat_cnt[ci] == 0:
                self.unsat_set.add(ci)
        for ci in inc_list:
            if self.sat_cnt[ci] == 0:
                self.unsat_set.discard(ci)
            self.sat_cnt[ci] += 1
        self.assign[var] = 1 - cur
        self.last_flip_step[var] = self.step
        self.flip_count[var] += 1


def sat_naive_base_solver(
    inst: SATInstance,
    *,
    max_flips: int = 3000,
    wall_limit_sec: Optional[float] = None,
    seed: int = 0,
    select_var_fn: Optional[Callable[[Sequence[Dict[str, int]], random.Random], int]] = None,
) -> Tuple[bool, Dict[str, Any]]:
    """SHA-256-sealed naive local-search 3-SAT solver with verifier-owned `select_var_fn` injection."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    deadline = (t0 + wall_limit_sec) if wall_limit_sec is not None else None
    rng = random.Random(seed * 1000003 + inst.n_vars * 97 + len(inst.clauses))
    init_a = [0] + [rng.randrange(2) for _ in range(inst.n_vars)]
    st = _SATState(inst, init_a)
    best_unsat = len(st.unsat_set)
    inspections = 0

    for step in range(max_flips):
        if not st.unsat_set:
            break
        if deadline is not None and (step & 31) == 0 and time.perf_counter() >= deadline:
            break
        ci = rng.choice(tuple(st.unsat_set))
        c_vars = [abs(l) for l in inst.clauses[ci]]
        if select_var_fn is not None:
            feats = [st.candidate_features(v, idx) for idx, v in enumerate(c_vars)]
            inspections += len(feats)
            pick = select_var_fn(feats, rng)
            var = c_vars[pick] if isinstance(pick, int) and 0 <= pick < 3 else rng.choice(c_vars)
        else:
            var = rng.choice(c_vars)
        st.flip(var)
        if len(st.unsat_set) < best_unsat:
            best_unsat = len(st.unsat_set)

    solved = (len(st.unsat_set) == 0) and verify_sat_assignment(inst, st.assign)
    return solved, {
        "sat_base_sha256": SAT_NAIVE_BASE_SHA256,
        "solved": solved,
        "best_unsat": best_unsat,
        "flips_used": st.step,
        "candidate_inspections": inspections,
        "wall_sec": round(time.perf_counter() - t0, 5),
        "cpu_sec": round(time.process_time() - c0, 5),
    }


SAT_NAIVE_BASE_SHA256 = hashlib.sha256(inspect.getsource(sat_naive_base_solver).encode("utf-8")).hexdigest()


def collect_sat_counterfactual_dataset(
    instances: Sequence[SATInstance],
    *,
    states_per_inst: int = 8,
    followup_flips: int = 40,
    seed_base: int = 20261130,
) -> List[Dict[str, Any]]:
    """Verifier-owned counterfactual branching on 3-SAT: clone exact state, test all 3 literals in an unsat clause!"""
    records: List[Dict[str, Any]] = []
    for idx_i, inst in enumerate(instances):
        rng = random.Random(seed_base + idx_i * 4099)
        init_a = [0] + [rng.randrange(2) for _ in range(inst.n_vars)]
        st = _SATState(inst, init_a)
        for s_idx in range(states_per_inst):
            for _ in range(25):
                if not st.unsat_set:
                    break
                ci = rng.choice(tuple(st.unsat_set))
                st.flip(abs(rng.choice(inst.clauses[ci])))
            if not st.unsat_set:
                break
            ci = rng.choice(tuple(st.unsat_set))
            c_vars = [abs(l) for l in inst.clauses[ci]]
            base_unsat = len(st.unsat_set)
            gid = f"{inst.task_id}_s{s_idx}"
            shared_seed = seed_base ^ (idx_i * 7919 + s_idx * 97)

            for pos_i, var in enumerate(c_vars):
                feats = st.candidate_features(var, pos_i)
                child = st.clone()
                child.flip(var)
                crng = random.Random(shared_seed)
                min_u = len(child.unsat_set)
                for _ in range(followup_flips):
                    if not child.unsat_set:
                        min_u = 0
                        break
                    c2 = crng.choice(tuple(child.unsat_set))
                    child.flip(abs(crng.choice(inst.clauses[c2])))
                    if len(child.unsat_set) < min_u:
                        min_u = len(child.unsat_set)

                records.append({
                    "task_id": inst.task_id,
                    "branch_group_id": gid,
                    "base_unsat": base_unsat,
                    "min_unsat_after": min_u,
                    "improved_unsat": 1 if min_u < base_unsat else 0,
                    "features": feats,
                })
    return records
