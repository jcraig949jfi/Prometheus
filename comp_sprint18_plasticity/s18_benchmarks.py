"""Sprint 18 P0/P4 — Fresh Disjoint SAT Suites + Non-SAT Resource-Constrained Project Scheduling (RCPSP) Suites.

Provides two independently verified, fully content-hashed benchmark domains:
  1. Fresh Barthel Zero-Bias 3-SAT suites (`S18_SAT_DEV`, `S18_SAT_VAL`, `S18_SAT_CONFIRM_ID`,
     `S18_SAT_CONFIRM_OOD`) with verified 0 overlap against BOTH Sprint 16 and Sprint 17 suites.
  2. Non-SAT Resource-Constrained Project Scheduling Problem (RCPSP) suites (`S18_RCPSP_DEV`,
     `S18_RCPSP_VAL`, `S18_RCPSP_CONFIRM_ID`, `S18_RCPSP_CONFIRM_OOD`) across three structural
     families (`rcpsp_layered_dag`, `rcpsp_bottleneck`, `rcpsp_coupled_dense`) with an exact
     independent O(V + E + T) precedence + renewable-resource feasibility verifier.

LOCK POLICY: `S18_SAT_CONFIRM_*` and `S18_RCPSP_CONFIRM_*` MUST remain 100% untouched in Stage 0!
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from comp_sprint16_transitions.s16_sat_observatory import (
    SATInstance,
    _generate_planted_3sat,
    build_s16_sat_suites,
    verify_sat_assignment,
)
from comp_sprint17_composition.s17_benchmarks import build_s17_sat_suites

S18_SAT_GENERATOR_VERSION = "s18_sat_v1_barthel_zerobias_fresh"
S18_RCPSP_GENERATOR_VERSION = "s18_rcpsp_v1_renewable_dag_fresh"


# ---------------------------------------------------------------------------
# 1. Fresh Sprint 18 SAT Suites (0 Overlap With S16 & S17)
# ---------------------------------------------------------------------------

def s18_sat_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    payload = {
        "generator_version": S18_SAT_GENERATOR_VERSION,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id,
                "split": x.split,
                "family": x.family,
                "n_vars": x.n_vars,
                "n_clauses": len(x.clauses),
                "clauses": [list(c) for c in x.clauses],
                "witness_sha256": hashlib.sha256(
                    ",".join(str(b) for b in x.planted_assignment[1:]).encode("ascii")
                ).hexdigest(),
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def build_s18_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    specs = {
        "S18_SAT_DEV": (20261202_811, [(100, 426), (115, 490), (130, 554)] * 8),
        "S18_SAT_VAL": (20261202_821, [(100, 426), (115, 490), (130, 554)] * 10),
        "S18_SAT_CONFIRM_ID": (20261202_831, [(105, 447), (120, 511), (135, 575)] * 12),
        "S18_SAT_CONFIRM_OOD": (20261202_841, [(145, 618), (160, 682), (180, 767)] * 10),
    }
    families = ("barthel_uniform", "barthel_community", "barthel_hard_backbone")
    suites: Dict[str, List[SATInstance]] = {}
    for sp, (seed_base, dims) in specs.items():
        rng = random.Random(seed_base)
        lst: List[SATInstance] = []
        for idx, (nv, nc) in enumerate(dims):
            fam = families[idx % len(families)]
            clauses, assign = _generate_planted_3sat(nv, nc, fam, rng)
            inst = SATInstance(
                task_id=f"{sp.lower()}_{idx:02d}_n{nv}_{fam[8:12]}",
                split=sp,
                family=fam,
                n_vars=nv,
                clauses=clauses,
                planted_assignment=assign,
            )
            assert verify_sat_assignment(inst, inst.planted_assignment)
            lst.append(inst)
        suites[sp] = lst
    manifests = {sp: s18_sat_manifest_sha256(lst) for sp, lst in suites.items()}
    return suites, manifests


def verify_s18_sat_disjoint_from_s16_and_s17() -> Tuple[bool, int]:
    s16, _ = build_s16_sat_suites()
    s17, _ = build_s17_sat_suites()
    s18, _ = build_s18_sat_suites()
    old = {x.clauses for d in (s16, s17) for lst in d.values() for x in lst}
    cur = {x.clauses for lst in s18.values() for x in lst}
    ov = len(old & cur)
    return ov == 0, ov


# ---------------------------------------------------------------------------
# 2. Non-SAT Optimization Domain: Resource-Constrained Project Scheduling (RCPSP)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RCPSPInstance:
    """Exact renewable-resource constrained project scheduling instance (0-indexed jobs 0..n_jobs-1).

    Job 0 is dummy source (dur=0, req=0); Job n_jobs-1 is dummy sink (dur=0, req=0).
    All precedence edges `(u, v)` satisfy `u < v` (acyclic topological ordering guaranteed).
    """

    task_id: str
    split: str
    family: str
    n_jobs: int
    n_resources: int
    capacities: Tuple[int, ...]               # R_k > 0 for k in 0..n_resources-1
    durations: Tuple[int, ...]                # d_j >= 0 (0 only for source/sink)
    demands: Tuple[Tuple[int, ...], ...]      # r_{j,k} in [0, R_k]
    successors: Tuple[Tuple[int, ...], ...]   # directed DAG adjacency list (u -> v with u < v)
    predecessors: Tuple[Tuple[int, ...], ...] # reverse DAG adjacency list
    critical_path_lb: int                     # exact precedence-only lower bound (CPM makespan)


def verify_rcpsp_schedule(inst: RCPSPInstance, start_times: Sequence[Any]) -> Tuple[bool, int, str]:
    """Independent exact O(V + E + T) RCPSP verifier checking types, precedence, and capacities.

    Returns `(is_valid, makespan, reason)`.
    """
    if len(start_times) != inst.n_jobs:
        return False, -1, f"Length mismatch: expected {inst.n_jobs}, got {len(start_times)}"
    starts: List[int] = []
    for j, st in enumerate(start_times):
        if type(st) is not int or st < 0:
            return False, -1, f"Invalid non-int or negative start time at job {j}: {st!r}"
        starts.append(st)

    # 1. Exact precedence check: s_v >= s_u + d_u for every directed edge (u, v)
    for u in range(inst.n_jobs):
        fin_u = starts[u] + inst.durations[u]
        for v in inst.successors[u]:
            if starts[v] < fin_u:
                return False, -1, f"Precedence violation: job {u} finishes at {fin_u} > job {v} start {starts[v]}"

    makespan = max(starts[j] + inst.durations[j] for j in range(inst.n_jobs))
    if makespan < inst.critical_path_lb:
        return False, -1, f"Impossible makespan {makespan} < CPM lower bound {inst.critical_path_lb}"
    if makespan > 100000:
        return False, -1, f"Absurd makespan overflow: {makespan}"

    # 2. Exact time-indexed renewable resource capacity check across [0, makespan)
    # Using difference-array sweep in O(n_jobs * n_resources + makespan * n_resources)
    n_res = inst.n_resources
    caps = inst.capacities
    diff = [[0] * (makespan + 1) for _ in range(n_res)]
    for j in range(inst.n_jobs):
        d_j = inst.durations[j]
        if d_j == 0:
            continue
        s_j = starts[j]
        e_j = s_j + d_j
        dem = inst.demands[j]
        for k in range(n_res):
            rk = dem[k]
            if rk > 0:
                diff[k][s_j] += rk
                diff[k][e_j] -= rk

    for k in range(n_res):
        cap_k = caps[k]
        cur = 0
        dk = diff[k]
        for t in range(makespan):
            cur += dk[t]
            if cur > cap_k:
                return False, -1, f"Resource {k} capacity violation at t={t}: usage {cur} > cap {cap_k}"

    return True, makespan, "valid"


def _compute_cpm_lb(n_jobs: int, durations: Sequence[int], predecessors: Sequence[Sequence[int]]) -> int:
    es = [0] * n_jobs
    for j in range(n_jobs):
        if predecessors[j]:
            es[j] = max(es[p] + durations[p] for p in predecessors[j])
    return max(es[j] + durations[j] for j in range(n_jobs))


def _generate_rcpsp_instance(
    task_id: str,
    split: str,
    family: str,
    n_real_jobs: int,
    rng: random.Random,
) -> RCPSPInstance:
    """Generate a challenging, tightly resource-constrained RCPSP instance with guaranteed feasibility."""
    n_jobs = n_real_jobs + 2  # 0 = source, n_jobs-1 = sink
    n_res = 4
    if family == "rcpsp_bottleneck":
        caps = (10, 10, 12, 12)
    elif family == "rcpsp_coupled_dense":
        caps = (12, 12, 14, 14)
    else:  # rcpsp_layered_dag
        caps = (12, 14, 14, 16)

    durations = [0] + [rng.randint(2, 12) for _ in range(n_real_jobs)] + [0]
    demands: List[Tuple[int, ...]] = [(0,) * n_res]

    for j in range(1, n_real_jobs + 1):
        d_vec = [0] * n_res
        if family == "rcpsp_bottleneck":
            # Heavy contention on resources 0 & 1 (orbital tug / heavy assembly crane bottleneck)
            d_vec[0] = rng.randint(2, 7) if rng.random() < 0.78 else 0
            d_vec[1] = rng.randint(2, 7) if rng.random() < 0.72 else 0
            d_vec[2] = rng.randint(1, 6) if rng.random() < 0.55 else 0
            d_vec[3] = rng.randint(1, 6) if rng.random() < 0.55 else 0
        elif family == "rcpsp_coupled_dense":
            # Multi-resource coupled tasks requiring 2-4 simultaneous resources
            for k in range(n_res):
                d_vec[k] = rng.randint(2, 7) if rng.random() < 0.70 else 0
        else:
            # Layered construction tasks with diverse resource profiles
            for k in range(n_res):
                d_vec[k] = rng.randint(1, 8) if rng.random() < 0.65 else 0
        # Ensure every real job uses at least one resource and never exceeds capacity
        if sum(d_vec) == 0:
            k_pick = rng.randrange(n_res)
            d_vec[k_pick] = rng.randint(2, min(6, caps[k_pick]))
        for k in range(n_res):
            d_vec[k] = min(d_vec[k], caps[k])
        demands.append(tuple(d_vec))
    demands.append((0,) * n_res)

    # Construct DAG edges (u < v)
    succ: List[set[int]] = [set() for _ in range(n_jobs)]
    pred: List[set[int]] = [set() for _ in range(n_jobs)]

    def _add_edge(u: int, v: int) -> None:
        if u < v and v not in succ[u]:
            succ[u].add(v)
            pred[v].add(u)

    if family == "rcpsp_layered_dag":
        # 5-6 parallel stages with cross-stage dependencies (representative of modular assembly DAGs)
        n_layers = max(5, n_real_jobs // 7)
        layer_of = [0] * n_jobs
        for j in range(1, n_real_jobs + 1):
            layer_of[j] = 1 + ((j - 1) * n_layers) // n_real_jobs
        layer_of[n_jobs - 1] = n_layers + 1
        by_layer: Dict[int, List[int]] = {}
        for j in range(1, n_real_jobs + 1):
            by_layer.setdefault(layer_of[j], []).append(j)
        for j in range(1, n_real_jobs + 1):
            ly = layer_of[j]
            if ly == 1:
                _add_edge(0, j)
            else:
                prev_nodes = by_layer.get(ly - 1, [])
                prev2_nodes = by_layer.get(ly - 2, [])
                k_in = min(len(prev_nodes), rng.randint(1, 3))
                for p in rng.sample(prev_nodes, k_in):
                    _add_edge(p, j)
                if prev2_nodes and rng.random() < 0.25:
                    _add_edge(rng.choice(prev2_nodes), j)
    else:
        # General precedence network with controlled order strength
        max_preds = 3 if family == "rcpsp_coupled_dense" else 2
        for j in range(1, n_real_jobs + 1):
            if j <= 4:
                _add_edge(0, j)
            else:
                lo = max(1, j - (10 if family == "rcpsp_coupled_dense" else 14))
                cands = list(range(lo, j))
                k_in = min(len(cands), rng.randint(1, max_preds))
                for p in rng.sample(cands, k_in):
                    _add_edge(p, j)

    # Connect all source-less real jobs to 0 and all sink-less real jobs to n_jobs - 1
    for j in range(1, n_real_jobs + 1):
        if not pred[j]:
            _add_edge(0, j)
        if not succ[j]:
            _add_edge(j, n_jobs - 1)

    succ_t = tuple(tuple(sorted(s)) for s in succ)
    pred_t = tuple(tuple(sorted(p)) for p in pred)
    cpm = _compute_cpm_lb(n_jobs, durations, pred_t)

    return RCPSPInstance(
        task_id=task_id,
        split=split,
        family=family,
        n_jobs=n_jobs,
        n_resources=n_res,
        capacities=caps,
        durations=tuple(durations),
        demands=tuple(demands),
        successors=succ_t,
        predecessors=pred_t,
        critical_path_lb=cpm,
    )


def s18_rcpsp_manifest_sha256(instances: Sequence[RCPSPInstance]) -> str:
    payload = {
        "generator_version": S18_RCPSP_GENERATOR_VERSION,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id,
                "split": x.split,
                "family": x.family,
                "n_jobs": x.n_jobs,
                "capacities": list(x.capacities),
                "durations": list(x.durations),
                "demands": [list(r) for r in x.demands],
                "successors": [list(s) for s in x.successors],
                "critical_path_lb": x.critical_path_lb,
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def build_s18_rcpsp_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Build four fresh, disjoint RCPSP suites (ID: 36..52 jobs, OOD: 56..72 jobs)."""
    specs = {
        "S18_RCPSP_DEV": (20261202_911, [36, 42, 48] * 8),
        "S18_RCPSP_VAL": (20261202_921, [36, 42, 48] * 10),
        "S18_RCPSP_CONFIRM_ID": (20261202_931, [40, 46, 52] * 12),
        "S18_RCPSP_CONFIRM_OOD": (20261202_941, [56, 64, 72] * 10),
    }
    families = ("rcpsp_layered_dag", "rcpsp_bottleneck", "rcpsp_coupled_dense")
    suites: Dict[str, List[RCPSPInstance]] = {}
    for sp, (seed_base, sizes) in specs.items():
        rng = random.Random(seed_base)
        lst: List[RCPSPInstance] = []
        for idx, n_real in enumerate(sizes):
            fam = families[idx % len(families)]
            inst = _generate_rcpsp_instance(
                f"{sp.lower()}_{idx:02d}_j{n_real}_{fam[6:10]}", sp, fam, n_real, rng
            )
            lst.append(inst)
        suites[sp] = lst
    manifests = {sp: s18_rcpsp_manifest_sha256(lst) for sp, lst in suites.items()}
    return suites, manifests


__all__ = [
    "RCPSPInstance",
    "S18_RCPSP_GENERATOR_VERSION",
    "S18_SAT_GENERATOR_VERSION",
    "SATInstance",
    "build_s18_rcpsp_suites",
    "build_s18_sat_suites",
    "s18_rcpsp_manifest_sha256",
    "s18_sat_manifest_sha256",
    "verify_rcpsp_schedule",
    "verify_s18_sat_disjoint_from_s16_and_s17",
    "verify_sat_assignment",
]
