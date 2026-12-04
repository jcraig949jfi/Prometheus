"""Sprint 19 — Independently Sequestered Multi-Regime Benchmarks (RCPSP, SAT, and A->B->A Shift Suites).

Preserves ALL historical Sprint 16-18 suites (including `S18_SAT_CONFIRM_ID` and `S18_SAT_CONFIRM_OOD`
100% untouched) and creates fresh, strictly disjoint Sprint 19 suites with deterministic SHA-256 manifests:

  1. `S19_RCPSP_DEV` (N=24, 36..48 jobs) & `S19_RCPSP_VAL` (N=30, 36..52 jobs):
     Diverse topologies & resource tightness for P2/P3/P4 development & selection.
  2. `S19_RCPSP_CONFIRM_ID` (N=36, 40..56 jobs) & `S19_RCPSP_CONFIRM_OOD` (N=32, 56..80 jobs):
     SEQUESTERED UNTIL P6! Vary instance scale, resource tightness (tight bottleneck vs coupled vs
     slack), precedence topology (deep chains vs wide parallel layers vs random DAGs), and bimodal
     duration landscapes.
  3. `S19_SAT_DEV` (N=24) & `S19_SAT_VAL` (N=30):
     Fresh disjoint Barthel 3-SAT suites (0 overlap with S16, S17, S18) for P1/P2/P3/P4 SAT work.
  4. `S19_SHIFT_DEV_ABA` (Regime A: 18 + Regime B: 18) & `S19_SHIFT_CONFIRM_ABA` (Regime A: 24 + Regime B: 24):
     Controlled opposing structural regimes for P5 & P6 `A -> B -> A` adaptive plasticity and
     graceful unlearning without LLM adjudication:
       - Regime A (`rcpsp_regime_a_bottleneck_rugged`): tight multi-bottleneck, deep precedence
         chains, wide duration variance — strong exploration/disruption helps escape deep resource traps.
       - Regime B (`rcpsp_regime_b_sparse_fragile`): low resource contention, high precedence fan-out,
         tight local critical-path valleys — aggressive disruption destroys good schedules while gentle
         critical-path local refinement preserves structure.
"""
from __future__ import annotations

import hashlib
import json
import random
from typing import Any, Dict, List, Sequence, Tuple

from comp_sprint16_transitions.s16_sat_observatory import (
    SATInstance,
    _generate_planted_3sat,
    build_s16_sat_suites,
    verify_sat_assignment,
)
from comp_sprint17_composition.s17_benchmarks import build_s17_sat_suites
from comp_sprint18_plasticity.s18_benchmarks import (
    RCPSPInstance,
    _compute_cpm_lb,
    build_s18_rcpsp_suites,
    build_s18_sat_suites,
    verify_rcpsp_schedule,
)

S19_SAT_GENERATOR_VERSION = "s19_sat_v1_barthel_zerobias_fresh"
S19_RCPSP_GENERATOR_VERSION = "s19_rcpsp_v1_structural_topologies_fresh"


def s19_sat_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    payload = {
        "generator_version": S19_SAT_GENERATOR_VERSION,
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


def s19_rcpsp_manifest_sha256(instances: Sequence[RCPSPInstance]) -> str:
    payload = {
        "generator_version": S19_RCPSP_GENERATOR_VERSION,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id,
                "split": x.split,
                "family": x.family,
                "n_jobs": x.n_jobs,
                "capacities": list(x.capacities),
                "durations": list(x.durations),
                "demands": [list(d) for d in x.demands],
                "successors": [list(s) for s in x.successors],
                "cpm_lb": x.critical_path_lb,
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def build_s19_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Fresh SAT DEV/VAL suites disjoint from S16, S17, S18 (S18_SAT_CONFIRM_* remain untouched)."""
    specs = {
        "S19_SAT_DEV": (20261204_911, [(100, 426), (115, 490), (130, 554)] * 8),
        "S19_SAT_VAL": (20261204_921, [(100, 426), (115, 490), (130, 554)] * 10),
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
    manifests = {sp: s19_sat_manifest_sha256(lst) for sp, lst in suites.items()}
    return suites, manifests


def _generate_s19_rcpsp_instance(
    task_id: str,
    split: str,
    family: str,
    n_real_jobs: int,
    rng: random.Random,
) -> RCPSPInstance:
    """Generate structurally diverse RCPSP instances across tightness, topology, and duration regimes."""
    n_jobs = n_real_jobs + 2
    n_res = 4

    if family == "rcpsp_tight_bottleneck":
        caps = (10, 10, 12, 12)
        durations = [0] + [rng.randint(2, 14) for _ in range(n_real_jobs)] + [0]
    elif family == "rcpsp_deep_chain":
        caps = (12, 12, 14, 14)
        durations = [0] + [rng.randint(3, 12) for _ in range(n_real_jobs)] + [0]
    elif family == "rcpsp_wide_parallel":
        caps = (11, 11, 13, 13)
        durations = [0] + [rng.randint(2, 11) for _ in range(n_real_jobs)] + [0]
    elif family == "rcpsp_bimodal_coupled":
        caps = (12, 12, 12, 12)
        durations = [0] + [
            rng.choice([2, 3, 4, 12, 14, 16]) for _ in range(n_real_jobs)
        ] + [0]
    elif family == "rcpsp_regime_a_bottleneck_rugged":
        # Extreme renewable contention + wide parallel competition -> heavy local traps
        caps = (8, 8, 10, 10)
        durations = [0] + [rng.randint(3, 15) for _ in range(n_real_jobs)] + [0]
    elif family == "rcpsp_regime_b_sparse_fragile":
        # Moderate contention + dense tight precedence mesh -> high disruption destroys good orderings
        caps = (16, 16, 18, 18)
        durations = [0] + [rng.randint(2, 10) for _ in range(n_real_jobs)] + [0]
    else:
        raise ValueError(f"Unknown S19 RCPSP family: {family!r}")

    demands: List[Tuple[int, ...]] = [(0,) * n_res]
    for j in range(1, n_real_jobs + 1):
        d_vec = [0] * n_res
        if family in ("rcpsp_tight_bottleneck", "rcpsp_regime_a_bottleneck_rugged"):
            d_vec[0] = rng.randint(3, caps[0] - 1) if rng.random() < 0.85 else 0
            d_vec[1] = rng.randint(3, caps[1] - 1) if rng.random() < 0.80 else 0
            d_vec[2] = rng.randint(2, min(7, caps[2] - 1)) if rng.random() < 0.65 else 0
            d_vec[3] = rng.randint(1, min(6, caps[3] - 1)) if rng.random() < 0.60 else 0
        elif family == "rcpsp_regime_b_sparse_fragile":
            # Mild resource pressure across all 4 resources, occasionally spiking on 1 resource
            for k in range(n_res):
                d_vec[k] = rng.randint(2, 7) if rng.random() < 0.55 else 0
        elif family == "rcpsp_bimodal_coupled":
            for k in range(n_res):
                d_vec[k] = rng.randint(3, 8) if rng.random() < 0.72 else 0
        elif family == "rcpsp_wide_parallel":
            for k in range(n_res):
                d_vec[k] = rng.randint(2, 7) if rng.random() < 0.75 else 0
        else:  # rcpsp_deep_chain
            for k in range(n_res):
                d_vec[k] = rng.randint(2, 7) if rng.random() < 0.68 else 0
        if sum(d_vec) == 0:
            k_pick = rng.randrange(n_res)
            d_vec[k_pick] = rng.randint(2, min(6, caps[k_pick]))
        for k in range(n_res):
            d_vec[k] = min(d_vec[k], caps[k])
        demands.append(tuple(d_vec))
    demands.append((0,) * n_res)

    succ: List[set[int]] = [set() for _ in range(n_jobs)]
    pred: List[set[int]] = [set() for _ in range(n_jobs)]

    def _add(u: int, v: int) -> None:
        if u < v and v not in succ[u]:
            succ[u].add(v)
            pred[v].add(u)

    if family == "rcpsp_wide_parallel" or family == "rcpsp_regime_a_bottleneck_rugged":
        # Fewer layers -> very wide parallelism -> severe resource contention & rugged landscape
        n_layers = max(4, n_real_jobs // 11)
        layer_of = [0] + [1 + ((j - 1) * n_layers) // n_real_jobs for j in range(1, n_real_jobs + 1)] + [n_layers + 1]
        by_layer: Dict[int, List[int]] = {}
        for j in range(1, n_real_jobs + 1):
            by_layer.setdefault(layer_of[j], []).append(j)
        for lyr in range(2, n_layers + 1):
            prev_nodes = by_layer.get(lyr - 1, [])
            for j in by_layer.get(lyr, []):
                if prev_nodes:
                    k_in = min(len(prev_nodes), rng.choice([1, 1, 2]))
                    for p in rng.sample(prev_nodes, k_in):
                        _add(p, j)
    elif family == "rcpsp_deep_chain":
        # Many narrow layers -> high precedence criticality
        n_layers = max(9, n_real_jobs // 4)
        layer_of = [0] + [1 + ((j - 1) * n_layers) // n_real_jobs for j in range(1, n_real_jobs + 1)] + [n_layers + 1]
        by_layer = {}
        for j in range(1, n_real_jobs + 1):
            by_layer.setdefault(layer_of[j], []).append(j)
        for lyr in range(2, n_layers + 1):
            prev_nodes = by_layer.get(lyr - 1, [])
            for j in by_layer.get(lyr, []):
                if prev_nodes:
                    k_in = min(len(prev_nodes), rng.choice([1, 2, 2]))
                    for p in rng.sample(prev_nodes, k_in):
                        _add(p, j)
            if lyr >= 3 and rng.random() < 0.35:
                skip_nodes = by_layer.get(lyr - 2, [])
                if skip_nodes and by_layer.get(lyr):
                    _add(rng.choice(skip_nodes), rng.choice(by_layer[lyr]))
    elif family == "rcpsp_regime_b_sparse_fragile":
        # Medium-deep interconnected DAG where local swaps matter strongly & heavy disruption ruins feasibility order
        n_layers = max(7, n_real_jobs // 6)
        layer_of = [0] + [1 + ((j - 1) * n_layers) // n_real_jobs for j in range(1, n_real_jobs + 1)] + [n_layers + 1]
        by_layer = {}
        for j in range(1, n_real_jobs + 1):
            by_layer.setdefault(layer_of[j], []).append(j)
        for lyr in range(2, n_layers + 1):
            prev_nodes = by_layer.get(lyr - 1, [])
            for j in by_layer.get(lyr, []):
                if prev_nodes:
                    k_in = min(len(prev_nodes), rng.choice([1, 2]))
                    for p in rng.sample(prev_nodes, k_in):
                        _add(p, j)
    else:  # rcpsp_tight_bottleneck | rcpsp_bimodal_coupled
        n_layers = max(5, n_real_jobs // 7)
        layer_of = [0] + [1 + ((j - 1) * n_layers) // n_real_jobs for j in range(1, n_real_jobs + 1)] + [n_layers + 1]
        by_layer = {}
        for j in range(1, n_real_jobs + 1):
            by_layer.setdefault(layer_of[j], []).append(j)
        for lyr in range(2, n_layers + 1):
            prev_nodes = by_layer.get(lyr - 1, [])
            for j in by_layer.get(lyr, []):
                if prev_nodes:
                    k_in = min(len(prev_nodes), rng.choice([1, 2, 2]))
                    for p in rng.sample(prev_nodes, k_in):
                        _add(p, j)
            if lyr >= 3:
                skip_nodes = by_layer.get(lyr - 2, [])
                for j in by_layer.get(lyr, []):
                    if skip_nodes and rng.random() < 0.20:
                        _add(rng.choice(skip_nodes), j)

    # Connect source (0) to all nodes without predecessors, and all nodes without successors to sink (n_jobs-1)
    for j in range(1, n_real_jobs + 1):
        if not pred[j]:
            _add(0, j)
        if not succ[j]:
            _add(j, n_jobs - 1)

    succ_t = tuple(tuple(sorted(s)) for s in succ)
    pred_t = tuple(tuple(sorted(p)) for p in pred)
    cpm = _compute_cpm_lb(n_jobs, durations, pred_t)

    inst = RCPSPInstance(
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
    # Smoke-verify trivial sequential schedule feasibility
    starts = [0] * n_jobs
    cur = 0
    for j in range(n_jobs):
        starts[j] = cur
        cur += inst.durations[j]
    ok, _, reason = verify_rcpsp_schedule(inst, starts)
    assert ok, f"Generated invalid S19 RCPSP instance {task_id}: {reason}"
    return inst


def build_s19_rcpsp_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Build fresh Sprint 19 RCPSP DEV/VAL and sequestered CONFIRM_ID / CONFIRM_OOD suites."""
    main_fams = (
        "rcpsp_tight_bottleneck",
        "rcpsp_deep_chain",
        "rcpsp_wide_parallel",
        "rcpsp_bimodal_coupled",
    )
    specs = {
        "S19_RCPSP_DEV": (20261204_951, [36, 40, 44, 48] * 6),
        "S19_RCPSP_VAL": (20261204_961, [36, 42, 46, 50, 52] * 6),
        "S19_RCPSP_CONFIRM_ID": (20261204_971, [40, 44, 48, 52, 56, 44] * 6),
        "S19_RCPSP_CONFIRM_OOD": (20261204_981, [56, 62, 68, 74, 80, 60, 66, 72] * 4),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for sp, (seed_base, sizes) in specs.items():
        rng = random.Random(seed_base)
        lst: List[RCPSPInstance] = []
        for idx, n_real in enumerate(sizes):
            fam = main_fams[idx % len(main_fams)]
            tid = f"{sp.lower()}_{idx:02d}_j{n_real}_{fam[6:11]}"
            lst.append(_generate_s19_rcpsp_instance(tid, sp, fam, n_real, rng))
        suites[sp] = lst
    manifests = {sp: s19_rcpsp_manifest_sha256(lst) for sp, lst in suites.items()}
    return suites, manifests


def build_s19_shift_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Build controlled A -> B -> A regime-shift suites (DEV for P5, CONFIRM sequestered until P6)."""
    specs = {
        "S19_SHIFT_DEV_A": (20261204_991, "rcpsp_regime_a_bottleneck_rugged", [40, 44, 48] * 6),
        "S19_SHIFT_DEV_B": (20261204_992, "rcpsp_regime_b_sparse_fragile", [40, 44, 48] * 6),
        "S19_SHIFT_CONFIRM_A": (20261204_993, "rcpsp_regime_a_bottleneck_rugged", [44, 50, 56] * 8),
        "S19_SHIFT_CONFIRM_B": (20261204_994, "rcpsp_regime_b_sparse_fragile", [44, 50, 56] * 8),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for sp, (seed_base, fam, sizes) in specs.items():
        rng = random.Random(seed_base)
        lst: List[RCPSPInstance] = []
        for idx, n_real in enumerate(sizes):
            tid = f"{sp.lower()}_{idx:02d}_j{n_real}"
            lst.append(_generate_s19_rcpsp_instance(tid, sp, fam, n_real, rng))
        suites[sp] = lst
    manifests = {sp: s19_rcpsp_manifest_sha256(lst) for sp, lst in suites.items()}
    return suites, manifests


def verify_s19_all_disjoint() -> Dict[str, Any]:
    """Verify strict 0-overlap of S19 SAT & RCPSP suites against all historical S16-S18 suites."""
    s16, _ = build_s16_sat_suites()
    s17, _ = build_s17_sat_suites()
    s18_sat, _ = build_s18_sat_suites()
    s19_sat, m_sat = build_s19_sat_suites()

    old_sat = {x.clauses for d in (s16, s17, s18_sat) for lst in d.values() for x in lst}
    cur_sat = {x.clauses for lst in s19_sat.values() for x in lst}
    sat_ov = len(old_sat & cur_sat)

    s18_rc, _ = build_s18_rcpsp_suites()
    s19_rc, m_rc = build_s19_rcpsp_suites()
    s19_sh, m_sh = build_s19_shift_suites()

    def _rc_sig(x: RCPSPInstance) -> Tuple[Any, ...]:
        return (x.n_jobs, x.capacities, x.durations, x.demands, x.successors)

    old_rc = {_rc_sig(x) for lst in s18_rc.values() for x in lst}
    cur_rc = {_rc_sig(x) for d in (s19_rc, s19_sh) for lst in d.values() for x in lst}
    rc_ov = len(old_rc & cur_rc)

    # Also check internal disjointness across splits
    all_rc_list = [x for d in (s19_rc, s19_sh) for lst in d.values() for x in lst]
    rc_internal_unique = len({_rc_sig(x) for x in all_rc_list}) == len(all_rc_list)

    return {
        "sat_overlap_with_s16_s17_s18": sat_ov,
        "rcpsp_overlap_with_s18": rc_ov,
        "rcpsp_internal_unique": rc_internal_unique,
        "all_disjoint": (sat_ov == 0 and rc_ov == 0 and rc_internal_unique),
        "manifests": {**m_sat, **m_rc, **m_sh},
    }


if __name__ == "__main__":
    info = verify_s19_all_disjoint()
    print(json.dumps(info, indent=2))
