"""Sprint 18 P4 — Non-SAT Cross-Domain Transfer: Resource-Constrained Project Scheduling (RCPSP) Adapter.

Demonstrates domain-agnostic transfer of Prometheus's shared architecture (restricted typed DSL
`s17_expression_dsl`, immutable EKG `s17_ekg`, plasticity layer `s18_knowledge_plasticity`, and
deterministic 3-tier discovery hierarchy) to exact-verified RCPSP scheduling WITHOUT rewriting core code.

Strong Established Literature Baselines:
  - `SSGS_EST`     : Serial Schedule Generation Scheme (Earliest Start Time)
  - `SSGS_MTS`     : Serial SGS (Most Total Successors)
  - `SSGS_GRPW`    : Serial SGS (Greatest Rank Positional Weight)
  - `SSGS_LFT`     : Serial SGS (Latest Finish Time — strongest classic single-pass rule)
  - `SSGS_LFT_FBI` : LFT + Forward-Backward Improvement (Li & Willis 1992 justification)
  - `ILS_LFT_FBI`  : Frozen Immutable Iterated Local Search over topological activity lists + FBI

Four Verifier-Owned Restricted-DSL Residual Hooks (100% Feasibility Protected):
  - `rcpsp_priority_score`    (num) : scores eligible jobs in priority list construction (default: `-lf`)
  - `rcpsp_perturbation_rate` (num) : perturbation fraction clamped to [0.03, 0.45] (default: `0.15`)
  - `rcpsp_restart_policy`    (bool): clean randomized restart trigger (cooldown >= 25 iters; default: `False`)
  - `rcpsp_swap_bias`         (num) : scores adjacent non-dependent swap pairs (default: uniform random)

Explicitly separates:
  1. Infrastructure Transfer (shared EKG + DSL + deterministic discovery improving over `ILS_LFT_FBI`)
  2. Algorithmic Knowledge Transfer (abstract SAT principles: stagnation-adaptive exploration,
     periodic restarts, frequency-penalized escape ported directly without RCPSP domain features!)
"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_ekg import (
    ExecutableArtifact,
    ExecutableKnowledgeGraph,
    VerificationAuthority,
)
from comp_sprint17_composition.s17_expression_dsl import (
    CompiledExpression,
    DSLValidationError,
    HookSchema,
    compile_dsl_expression,
)
from comp_sprint18_plasticity.s18_benchmarks import (
    RCPSPInstance,
    build_s18_rcpsp_suites,
    verify_rcpsp_schedule,
)

# ---------------------------------------------------------------------------
# Typed RCPSP Residual Hook Schemas (Using Shared `s17_expression_dsl.HookSchema`)
# ---------------------------------------------------------------------------

RCPSP_PRIORITY_SCHEMA = HookSchema(
    hook_name="rcpsp_priority_score",
    input_types={
        "duration": "num",
        "es": "num",
        "ls": "num",
        "lf": "num",
        "total_slack": "num",
        "n_succ": "num",
        "n_total_succ": "num",
        "rpw": "num",
        "res_demand_ratio": "num",
        "bottleneck_demand": "num",
        "work_content": "num",
        "is_critical": "num",
    },
    return_type="num",
    output_bounds=(-1e6, 1e6),
    description="Scores eligible jobs when constructing topological activity list (higher scheduled earlier).",
)

RCPSP_PERTURB_SCHEMA = HookSchema(
    hook_name="rcpsp_perturbation_rate",
    input_types={
        "cur_makespan": "num",
        "best_makespan": "num",
        "cpm_lb": "num",
        "gap_to_cpm": "num",
        "makespan_gap": "num",
        "stag_iters": "num",
        "iter": "num",
        "iters_since_restart": "num",
        "restarts": "num",
        "n_jobs": "num",
    },
    return_type="num",
    output_bounds=(0.03, 0.45),
    description="Returns ILS perturbation swap fraction clamped strictly to [0.03, 0.45].",
)

RCPSP_RESTART_SCHEMA = HookSchema(
    hook_name="rcpsp_restart_policy",
    input_types={
        "cur_makespan": "num",
        "best_makespan": "num",
        "cpm_lb": "num",
        "gap_to_cpm": "num",
        "makespan_gap": "num",
        "stag_iters": "num",
        "iter": "num",
        "iters_since_restart": "num",
        "restarts": "num",
        "n_jobs": "num",
    },
    return_type="bool",
    output_bounds=(0.0, 1.0),
    description="Triggers clean randomized restart when stagnant (rate-limited cooldown >= 25 iters).",
)

RCPSP_SWAP_BIAS_SCHEMA = HookSchema(
    hook_name="rcpsp_swap_bias",
    input_types={
        "u_slack": "num",
        "v_slack": "num",
        "u_dur": "num",
        "v_dur": "num",
        "u_res": "num",
        "v_res": "num",
        "u_bottleneck": "num",
        "v_bottleneck": "num",
        "u_lf": "num",
        "v_lf": "num",
        "u_rpw": "num",
        "v_rpw": "num",
        "swap_age": "num",
        "swap_count": "num",
        "stag_iters": "num",
        "gap_to_cpm": "num",
    },
    return_type="num",
    output_bounds=(-1e6, 1e6),
    description="Scores candidate adjacent non-dependent swap pairs (u, v) during ILS perturbation (higher preferred).",
)

RCPSP_HOOK_SCHEMAS: Dict[str, HookSchema] = {
    "rcpsp_priority_score": RCPSP_PRIORITY_SCHEMA,
    "rcpsp_perturbation_rate": RCPSP_PERTURB_SCHEMA,
    "rcpsp_restart_policy": RCPSP_RESTART_SCHEMA,
    "rcpsp_swap_bias": RCPSP_SWAP_BIAS_SCHEMA,
}

DEFAULT_RCPSP_PERTURB_RATE = 0.15
RCPSP_RESTART_COOLDOWN = 25


# ---------------------------------------------------------------------------
# Precomputed Static Instance Features & Exact SSGS + FBI Machinery
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RCPSPStaticFeatures:
    es: Tuple[int, ...]
    ef: Tuple[int, ...]
    ls: Tuple[int, ...]
    lf: Tuple[int, ...]
    total_slack: Tuple[int, ...]
    n_total_succ: Tuple[int, ...]
    rpw: Tuple[int, ...]
    res_demand_ratio: Tuple[float, ...]
    bottleneck_demand: Tuple[float, ...]
    work_content: Tuple[float, ...]
    succ_sets: Tuple[frozenset[int], ...]
    job_feature_dicts: Tuple[Dict[str, float], ...]


_STATIC_CACHE: Dict[str, RCPSPStaticFeatures] = {}


def get_rcpsp_static_features(inst: RCPSPInstance) -> RCPSPStaticFeatures:
    cached = _STATIC_CACHE.get(inst.task_id)
    if cached is not None:
        return cached
    n = inst.n_jobs
    dur = inst.durations
    es = [0] * n
    ef = [0] * n
    for j in range(n):
        if inst.predecessors[j]:
            es[j] = max(ef[p] for p in inst.predecessors[j])
        ef[j] = es[j] + dur[j]
    cpm = max(ef)
    lf = [cpm] * n
    ls = [cpm] * n
    for j in range(n - 1, -1, -1):
        if inst.successors[j]:
            lf[j] = min(ls[s] for s in inst.successors[j])
        ls[j] = lf[j] - dur[j]

    # Transitive descendants for MTS & RPW
    desc: List[set[int]] = [set() for _ in range(n)]
    for j in range(n - 1, -1, -1):
        dset: set[int] = set()
        for s in inst.successors[j]:
            dset.add(s)
            dset.update(desc[s])
        desc[j] = dset

    n_tsucc = tuple(len(desc[j]) for j in range(n))
    rpw = tuple(dur[j] + sum(dur[v] for v in desc[j]) for j in range(n))
    slack = tuple(ls[j] - es[j] for j in range(n))

    caps = inst.capacities
    res_ratio = tuple(
        round(sum(inst.demands[j][k] / caps[k] for k in range(inst.n_resources)), 4) for j in range(n)
    )
    bn_dem = tuple(
        round(max(inst.demands[j][k] / caps[k] for k in range(inst.n_resources)), 4) for j in range(n)
    )
    work_c = tuple(round(dur[j] * res_ratio[j], 4) for j in range(n))
    succ_sets = tuple(frozenset(s) for s in inst.successors)

    jdicts = tuple(
        {
            "duration": float(dur[j]),
            "es": float(es[j]),
            "ls": float(ls[j]),
            "lf": float(lf[j]),
            "total_slack": float(slack[j]),
            "n_succ": float(len(inst.successors[j])),
            "n_total_succ": float(n_tsucc[j]),
            "rpw": float(rpw[j]),
            "res_demand_ratio": res_ratio[j],
            "bottleneck_demand": bn_dem[j],
            "work_content": work_c[j],
            "is_critical": 1.0 if slack[j] == 0 else 0.0,
        }
        for j in range(n)
    )

    sf = RCPSPStaticFeatures(
        es=tuple(es),
        ef=tuple(ef),
        ls=tuple(ls),
        lf=tuple(lf),
        total_slack=slack,
        n_total_succ=n_tsucc,
        rpw=rpw,
        res_demand_ratio=res_ratio,
        bottleneck_demand=bn_dem,
        work_content=work_c,
        succ_sets=succ_sets,
        job_feature_dicts=jdicts,
    )
    _STATIC_CACHE[inst.task_id] = sf
    return sf


def build_priority_activity_list(
    inst: RCPSPInstance,
    score_fn: Callable[[int], float],
    *,
    rng: Optional[random.Random] = None,
    noise_scale: float = 0.0,
) -> List[int]:
    """Build a strictly precedence-feasible topological activity list by greedy priority score."""
    n = inst.n_jobs
    in_deg = [len(inst.predecessors[j]) for j in range(n)]
    ready = [j for j in range(n) if in_deg[j] == 0]
    scores = [score_fn(j) + (rng.uniform(-noise_scale, noise_scale) if (rng is not None and noise_scale > 0.0) else 0.0) for j in range(n)]
    order: List[int] = []
    while ready:
        # Pick highest score (deterministic tie-break by job id)
        best_pos = 0
        best_sc = scores[ready[0]]
        for idx in range(1, len(ready)):
            sc = scores[ready[idx]]
            if sc > best_sc or (sc == best_sc and ready[idx] < ready[best_pos]):
                best_sc = sc
                best_pos = idx
        u = ready.pop(best_pos)
        order.append(u)
        for v in inst.successors[u]:
            in_deg[v] -= 1
            if in_deg[v] == 0:
                ready.append(v)
    return order


def decode_ssgs(inst: RCPSPInstance, order: Sequence[int]) -> Tuple[List[int], int]:
    """Exact Serial Schedule Generation Scheme (SSGS) guaranteeing 100% precedence & capacity feasibility."""
    n = inst.n_jobs
    n_res = inst.n_resources
    caps = inst.capacities
    dur = inst.durations
    dems = inst.demands
    preds = inst.predecessors

    horizon = sum(dur) + 2
    rem = [[caps[k]] * horizon for k in range(n_res)]
    starts = [0] * n
    finishes = [0] * n

    for j in order:
        d_j = dur[j]
        es_j = 0
        for p in preds[j]:
            fp = finishes[p]
            if fp > es_j:
                es_j = fp
        if d_j == 0:
            starts[j] = es_j
            finishes[j] = es_j
            continue
        dem = dems[j]
        # Find earliest t >= es_j where rem[k][t..t+d_j-1] >= dem[k] for all active k
        active_k = [k for k in range(n_res) if dem[k] > 0]
        t = es_j
        while True:
            conflict_t = -1
            for k in active_k:
                rk = dem[k]
                rem_k = rem[k]
                for tau in range(t, t + d_j):
                    if rem_k[tau] < rk:
                        conflict_t = tau
                        break
                if conflict_t != -1:
                    break
            if conflict_t == -1:
                break
            t = conflict_t + 1
        starts[j] = t
        finishes[j] = t + d_j
        for k in active_k:
            rk = dem[k]
            rem_k = rem[k]
            for tau in range(t, t + d_j):
                rem_k[tau] -= rk

    return starts, max(finishes)


def forward_backward_improvement(inst: RCPSPInstance, starts: Sequence[int], makespan: int) -> Tuple[List[int], int]:
    """Exact Li & Willis (1992) Forward-Backward Improvement (right-shift then left-shift justification)."""
    n = inst.n_jobs
    n_res = inst.n_resources
    caps = inst.capacities
    dur = inst.durations
    dems = inst.demands
    succs = inst.successors

    # Step 1: Backward (right-shift) pass ordered by descending finish time
    rev_order = sorted(range(n), key=lambda j: (-(starts[j] + dur[j]), -j))
    rem_b = [[caps[k]] * (makespan + 2) for k in range(n_res)]
    r_start = [0] * n
    r_fin = [makespan] * n

    for j in rev_order:
        d_j = dur[j]
        lf_j = makespan
        for s in succs[j]:
            if r_start[s] < lf_j:
                lf_j = r_start[s]
        if d_j == 0:
            r_fin[j] = lf_j
            r_start[j] = lf_j
            continue
        dem = dems[j]
        active_k = [k for k in range(n_res) if dem[k] > 0]
        t = lf_j - d_j
        while t >= 0:
            conflict_t = -1
            for k in active_k:
                rk = dem[k]
                rem_k = rem_b[k]
                for tau in range(t + d_j - 1, t - 1, -1):
                    if rem_k[tau] < rk:
                        conflict_t = tau
                        break
                if conflict_t != -1:
                    break
            if conflict_t == -1:
                break
            t = conflict_t - d_j
        r_start[j] = max(0, t)
        r_fin[j] = r_start[j] + d_j
        for k in active_k:
            rk = dem[k]
            rem_k = rem_b[k]
            for tau in range(r_start[j], r_fin[j]):
                rem_k[tau] -= rk

    # Step 2: Forward (left-shift) pass ordered by ascending right-shifted start time!
    fwd_order = sorted(range(n), key=lambda j: (r_start[j], j))
    new_starts, new_mk = decode_ssgs(inst, fwd_order)
    if new_mk <= makespan:
        return new_starts, new_mk
    return list(starts), makespan


# ---------------------------------------------------------------------------
# Modular RCPSP Solver (`ILS_LFT_FBI` + 4 Verifier-Owned Residual Hooks)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RCPSPHookBundle:
    base_perturb_rate: float = DEFAULT_RCPSP_PERTURB_RATE
    priority_score: Optional[CompiledExpression] = None
    perturbation_rate: Optional[CompiledExpression] = None
    restart_policy: Optional[CompiledExpression] = None
    swap_bias: Optional[CompiledExpression] = None

    @classmethod
    def from_dsl_expressions(
        cls,
        exprs: Mapping[str, Optional[str]],
        *,
        base_perturb_rate: float = DEFAULT_RCPSP_PERTURB_RATE,
    ) -> "RCPSPHookBundle":
        comp: Dict[str, Optional[CompiledExpression]] = {k: None for k in RCPSP_HOOK_SCHEMAS}
        for hname, src in exprs.items():
            if src is None:
                continue
            if hname not in RCPSP_HOOK_SCHEMAS:
                raise ValueError(f"Unknown RCPSP hook: {hname!r}")
            comp[hname] = compile_dsl_expression(src, RCPSP_HOOK_SCHEMAS[hname])
        return cls(
            base_perturb_rate=base_perturb_rate,
            priority_score=comp["rcpsp_priority_score"],
            perturbation_rate=comp["rcpsp_perturbation_rate"],
            restart_policy=comp["rcpsp_restart_policy"],
            swap_bias=comp["rcpsp_swap_bias"],
        )

    @classmethod
    def noop_bundle(cls) -> "RCPSPHookBundle":
        return cls.from_dsl_expressions({
            "rcpsp_priority_score": "-lf",
            "rcpsp_perturbation_rate": f"{DEFAULT_RCPSP_PERTURB_RATE}",
            "rcpsp_restart_policy": "False",
        })


def _safe_dsl_num(ce: CompiledExpression, env: Mapping[str, float], lo: float, hi: float, default: float, ctrs: Dict[str, int]) -> float:
    ctrs["hook_calls"] += 1
    try:
        v = float(ce.evaluate(env))
        if not math.isfinite(v):
            ctrs["invalid_hook_outputs"] += 1
            return default
        if v < lo:
            return lo
        if v > hi:
            return hi
        return v
    except Exception:
        ctrs["invalid_hook_outputs"] += 1
        return default


def _safe_dsl_bool(ce: CompiledExpression, env: Mapping[str, float], default: bool, ctrs: Dict[str, int]) -> bool:
    ctrs["hook_calls"] += 1
    try:
        raw = ce.evaluate(env)
        if type(raw) is not bool:
            ctrs["invalid_hook_outputs"] += 1
            return default
        return raw
    except Exception:
        ctrs["invalid_hook_outputs"] += 1
        return default


def run_rcpsp_baseline_single_pass(inst: RCPSPInstance, rule: str) -> Tuple[bool, int, Dict[str, Any]]:
    """Run strong established single-pass RCPSP heuristics (`SSGS_EST`, `SSGS_MTS`, `SSGS_GRPW`, `SSGS_LFT`, `SSGS_LFT_FBI`)."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    sf = get_rcpsp_static_features(inst)
    if rule == "SSGS_EST":
        sc_fn = lambda j: -float(sf.es[j])
    elif rule == "SSGS_MTS":
        sc_fn = lambda j: float(sf.n_total_succ[j])
    elif rule == "SSGS_GRPW":
        sc_fn = lambda j: float(sf.rpw[j])
    elif rule in ("SSGS_LFT", "SSGS_LFT_FBI"):
        sc_fn = lambda j: -float(sf.lf[j])
    else:
        raise ValueError(f"Unknown single-pass RCPSP rule: {rule!r}")

    order = build_priority_activity_list(inst, sc_fn)
    starts, mk = decode_ssgs(inst, order)
    if rule == "SSGS_LFT_FBI":
        starts, mk = forward_backward_improvement(inst, starts, mk)

    ok, v_mk, reason = verify_rcpsp_schedule(inst, starts)
    assert ok and v_mk == mk, f"Verifier failed on {rule}: {reason}"
    return ok, mk, {
        "makespan": mk,
        "cpm_lb": inst.critical_path_lb,
        "gap_above_cpm": mk - inst.critical_path_lb,
        "wall_sec": round(time.perf_counter() - t0, 6),
        "cpu_sec": round(time.process_time() - c0, 6),
        "iters_used": 1,
        "hook_calls": 0,
    }


def run_modular_rcpsp_solver(
    inst: RCPSPInstance,
    *,
    hooks: Optional[RCPSPHookBundle] = None,
    max_iters: int = 80,
    wall_limit_sec: Optional[float] = None,
    seed: int = 0,
    record_trajectory: bool = False,
) -> Tuple[bool, int, Dict[str, Any]]:
    """Run immutable frozen `ILS_LFT_FBI` with optional verifier-owned RCPSP residual hooks."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    deadline = (t0 + wall_limit_sec) if wall_limit_sec is not None else None
    rng = random.Random(seed * 1000003 + inst.n_jobs * 97 + inst.critical_path_lb)
    sf = get_rcpsp_static_features(inst)
    succ_sets = sf.succ_sets
    n = inst.n_jobs

    ctrs = {"hook_calls": 0, "invalid_hook_outputs": 0}

    def _prio_score(j: int) -> float:
        if hooks is not None and hooks.priority_score is not None:
            return _safe_dsl_num(hooks.priority_score, sf.job_feature_dicts[j], -1e6, 1e6, -float(sf.lf[j]), ctrs)
        return -float(sf.lf[j])

    cur_order = build_priority_activity_list(inst, _prio_score)
    cur_starts, cur_mk = decode_ssgs(inst, cur_order)
    cur_starts, cur_mk = forward_backward_improvement(inst, cur_starts, cur_mk)
    # Sync order with FBI-improved start order!
    cur_order = sorted(range(n), key=lambda j: (cur_starts[j], j))

    best_starts = list(cur_starts)
    best_mk = cur_mk
    best_order = list(cur_order)

    stag_iters = 0
    iters_since_restart = 0
    restarts = 0
    last_swap_iter = [0] * n
    swap_count = [0] * n
    traj: Optional[List[int]] = [best_mk] if record_trajectory else None
    iters_done = 0

    for it in range(1, max_iters + 1):
        if best_mk <= inst.critical_path_lb:
            break
        if deadline is not None and time.perf_counter() >= deadline:
            break
        iters_done = it
        iters_since_restart += 1

        st_env = {
            "cur_makespan": float(cur_mk),
            "best_makespan": float(best_mk),
            "cpm_lb": float(inst.critical_path_lb),
            "gap_to_cpm": float(best_mk - inst.critical_path_lb),
            "makespan_gap": float(cur_mk - best_mk),
            "stag_iters": float(stag_iters),
            "iter": float(it),
            "iters_since_restart": float(iters_since_restart),
            "restarts": float(restarts),
            "n_jobs": float(n),
        }

        # Optional restart hook (rate-limited >= 25 iters)
        if hooks is not None and hooks.restart_policy is not None and iters_since_restart >= RCPSP_RESTART_COOLDOWN:
            if _safe_dsl_bool(hooks.restart_policy, st_env, False, ctrs):
                restarts += 1
                iters_since_restart = 0
                stag_iters = 0
                cur_order = build_priority_activity_list(inst, _prio_score, rng=rng, noise_scale=8.0)
                cur_starts, cur_mk = decode_ssgs(inst, cur_order)
                cur_starts, cur_mk = forward_backward_improvement(inst, cur_starts, cur_mk)
                cur_order = sorted(range(n), key=lambda j: (cur_starts[j], j))
                if cur_mk < best_mk:
                    best_mk = cur_mk
                    best_starts = list(cur_starts)
                    best_order = list(cur_order)
                if traj is not None:
                    traj.append(best_mk)
                continue

        # Perturbation rate hook (clamped [0.03, 0.45])
        if hooks is not None and hooks.perturbation_rate is not None:
            p_rate = _safe_dsl_num(hooks.perturbation_rate, st_env, 0.03, 0.45, hooks.base_perturb_rate, ctrs)
        else:
            p_rate = hooks.base_perturb_rate if hooks is not None else DEFAULT_RCPSP_PERTURB_RATE

        n_swaps = max(1, int(round(p_rate * (n - 2))))
        cand_order = list(cur_order)

        for _ in range(n_swaps):
            # Collect adjacent non-dependent swap positions (1..n-3, keeping source 0 and sink n-1 fixed)
            valid_pos = [
                pos for pos in range(1, n - 2)
                if cand_order[pos + 1] not in succ_sets[cand_order[pos]]
            ]
            if not valid_pos:
                break
            if hooks is not None and hooks.swap_bias is not None and len(valid_pos) > 1:
                # Sample up to 6 valid pairs and pick argmax under swap_bias hook (fast O(1) per swap!)
                sample_p = valid_pos if len(valid_pos) <= 6 else rng.sample(valid_pos, 6)
                best_p = sample_p[0]
                best_s = -1e18
                for pos in sample_p:
                    u = cand_order[pos]
                    v = cand_order[pos + 1]
                    s_env = {
                        "u_slack": float(sf.total_slack[u]),
                        "v_slack": float(sf.total_slack[v]),
                        "u_dur": float(inst.durations[u]),
                        "v_dur": float(inst.durations[v]),
                        "u_res": sf.res_demand_ratio[u],
                        "v_res": sf.res_demand_ratio[v],
                        "u_bottleneck": sf.bottleneck_demand[u],
                        "v_bottleneck": sf.bottleneck_demand[v],
                        "u_lf": float(sf.lf[u]),
                        "v_lf": float(sf.lf[v]),
                        "u_rpw": float(sf.rpw[u]),
                        "v_rpw": float(sf.rpw[v]),
                        "swap_age": float(it - min(last_swap_iter[u], last_swap_iter[v])),
                        "swap_count": float(swap_count[u] + swap_count[v]),
                        "stag_iters": float(stag_iters),
                        "gap_to_cpm": float(best_mk - inst.critical_path_lb),
                    }
                    sc = _safe_dsl_num(hooks.swap_bias, s_env, -1e6, 1e6, 0.0, ctrs)
                    if sc > best_s:
                        best_s = sc
                        best_p = pos
                pick_p = best_p
            else:
                pick_p = rng.choice(valid_pos)

            u, v = cand_order[pick_p], cand_order[pick_p + 1]
            cand_order[pick_p], cand_order[pick_p + 1] = v, u
            last_swap_iter[u] = it
            last_swap_iter[v] = it
            swap_count[u] += 1
            swap_count[v] += 1

        c_starts, c_mk = decode_ssgs(inst, cand_order)
        c_starts, c_mk = forward_backward_improvement(inst, c_starts, c_mk)

        if c_mk < best_mk:
            best_mk = c_mk
            best_starts = list(c_starts)
            best_order = sorted(range(n), key=lambda j: (c_starts[j], j))
            cur_mk = c_mk
            cur_order = list(best_order)
            stag_iters = 0
        elif c_mk <= cur_mk + 1:
            cur_mk = c_mk
            cur_order = sorted(range(n), key=lambda j: (c_starts[j], j))
            stag_iters += 1
        else:
            stag_iters += 1
            # Occasional drift back to best basin if far away
            if stag_iters % 12 == 0:
                cur_order = list(best_order)
                cur_mk = best_mk

        if traj is not None:
            traj.append(best_mk)

    ok, v_mk, reason = verify_rcpsp_schedule(inst, best_starts)
    assert ok and v_mk == best_mk, f"CRITICAL RCPSP verifier failure: {reason}"
    out: Dict[str, Any] = {
        "rcpsp_harness_seal_sha256": S18_RCPSP_HARNESS_SEAL_SHA256,
        "feasible": ok,
        "makespan": best_mk,
        "cpm_lb": inst.critical_path_lb,
        "gap_above_cpm": best_mk - inst.critical_path_lb,
        "iters_used": iters_done,
        "restarts": restarts,
        "hook_calls": ctrs["hook_calls"],
        "invalid_hook_outputs": ctrs["invalid_hook_outputs"],
        "wall_sec": round(time.perf_counter() - t0, 6),
        "cpu_sec": round(time.process_time() - c0, 6),
    }
    if traj is not None:
        out["trajectory"] = traj
        out["best_starts"] = tuple(best_starts)
    return ok, best_mk, out


S18_RCPSP_HARNESS_SEAL_SHA256 = hashlib.sha256(
    (
        inspect.getsource(decode_ssgs)
        + inspect.getsource(forward_backward_improvement)
        + inspect.getsource(run_modular_rcpsp_solver)
    ).encode("utf-8")
).hexdigest()


# ---------------------------------------------------------------------------
# Suite Evaluation & Paired Permutation + Bootstrap Comparison for RCPSP
# ---------------------------------------------------------------------------

def evaluate_rcpsp_suite(
    instances: Sequence[RCPSPInstance],
    run_fn: Callable[[RCPSPInstance, int], Tuple[bool, int, Dict[str, Any]]],
    *,
    seeds: Sequence[int] = (0, 1, 2, 3, 4),
    n_boot: int = 400,
) -> Dict[str, Any]:
    per_task_mk: Dict[str, float] = {}
    per_task_gap: Dict[str, float] = {}
    by_fam_mk: Dict[str, List[int]] = {}
    tot_cpu = 0.0
    tot_wall = 0.0
    tot_iters = 0
    tot_hooks = 0
    tot_runs = 0
    all_feasible = True

    for inst in instances:
        t_mk = 0
        t_gap = 0
        for sd in seeds:
            ok, mk, m = run_fn(inst, sd)
            if not ok:
                all_feasible = False
            t_mk += mk
            t_gap += (mk - inst.critical_path_lb)
            tot_cpu += float(m["cpu_sec"])
            tot_wall += float(m["wall_sec"])
            tot_iters += int(m["iters_used"])
            tot_hooks += int(m.get("hook_calls", 0))
            tot_runs += 1
            by_fam_mk.setdefault(inst.family, []).append(mk)
        per_task_mk[inst.task_id] = t_mk / len(seeds)
        per_task_gap[inst.task_id] = t_gap / len(seeds)

    tkeys = sorted(per_task_mk.keys())
    rng = random.Random(20261202)
    b_mk = []
    for _ in range(n_boot):
        picked = [rng.choice(tkeys) for _ in range(len(tkeys))]
        b_mk.append(sum(per_task_mk[k] for k in picked) / len(picked))
    b_mk.sort()
    lo, hi = max(0, int(0.025 * n_boot)), min(n_boot - 1, int(0.975 * n_boot))

    return {
        "n_tasks": len(instances),
        "n_runs": tot_runs,
        "all_feasible": all_feasible,
        "mean_makespan": round(sum(per_task_mk.values()) / max(1, len(per_task_mk)), 4),
        "makespan_ci95": [round(b_mk[lo], 4), round(b_mk[hi], 4)],
        "mean_gap_above_cpm": round(sum(per_task_gap.values()) / max(1, len(per_task_gap)), 4),
        "total_iters": tot_iters,
        "iters_per_cpu_sec": round(tot_iters / max(1e-6, tot_cpu), 1),
        "total_cpu_sec": round(tot_cpu, 4),
        "total_wall_sec": round(tot_wall, 4),
        "total_hook_calls": tot_hooks,
        "per_family_mean_makespan": {f: round(sum(v) / len(v), 3) for f, v in sorted(by_fam_mk.items())},
        "per_task_makespan": {k: round(v, 4) for k, v in per_task_mk.items()},
        "per_task_gap": {k: round(v, 4) for k, v in per_task_gap.items()},
    }


def paired_rcpsp_comparison(
    cand_eval: Dict[str, Any],
    base_eval: Dict[str, Any],
    *,
    n_boot: int = 1000,
    n_perm: int = 2000,
    seed: int = 20261202,
) -> Dict[str, Any]:
    """Paired bootstrap 95% CI + exact sign-flip mean-delta permutation test on RCPSP makespan & CPM gap."""
    tkeys = sorted(set(cand_eval["per_task_makespan"].keys()) & set(base_eval["per_task_makespan"].keys()))
    deltas = [cand_eval["per_task_makespan"][k] - base_eval["per_task_makespan"][k] for k in tkeys]
    base_mks = [base_eval["per_task_makespan"][k] for k in tkeys]
    gap_deltas = [cand_eval["per_task_gap"][k] - base_eval["per_task_gap"][k] for k in tkeys]
    base_gaps = [base_eval["per_task_gap"][k] for k in tkeys]

    mean_d = sum(deltas) / len(tkeys)
    rel_mk_improv = (-mean_d / max(1e-9, sum(base_mks) / len(tkeys))) * 100.0
    rel_gap_improv = (-(sum(gap_deltas) / len(tkeys)) / max(1e-9, sum(base_gaps) / len(tkeys))) * 100.0
    wins = sum(1 for d in deltas if d < -1e-6)
    losses = sum(1 for d in deltas if d > 1e-6)
    ties = len(tkeys) - wins - losses

    rng = random.Random(seed)
    b_rel = []
    for _ in range(n_boot):
        idxs = [rng.randrange(len(tkeys)) for _ in range(len(tkeys))]
        dm = sum(deltas[i] for i in idxs) / len(idxs)
        bm = sum(base_mks[i] for i in idxs) / len(idxs)
        b_rel.append((-dm / max(1e-9, bm)) * 100.0)
    b_rel.sort()
    lo, hi = max(0, int(0.025 * n_boot)), min(n_boot - 1, int(0.975 * n_boot))

    # Sign-flip permutation test on mean paired delta
    extreme = 0
    for _ in range(n_perm):
        pm = sum((d if rng.randrange(2) == 0 else -d) for d in deltas) / len(deltas)
        if abs(pm) >= abs(mean_d) - 1e-12:
            extreme += 1
    p_perm = (extreme + 1) / (n_perm + 1)

    return {
        "n_tasks": len(tkeys),
        "makespan_delta": round(mean_d, 4),
        "rel_makespan_improvement_pct": round(rel_mk_improv, 3),
        "rel_makespan_improv_ci95_pct": [round(b_rel[lo], 3), round(b_rel[hi], 3)],
        "rel_cpm_gap_improvement_pct": round(rel_gap_improv, 2),
        "task_w_l_t": [wins, losses, ties],
        "p_perm_two_sided": round(p_perm, 6),
        "ci_excludes_zero_favorable": b_rel[lo] > 0.0,
    }


# ---------------------------------------------------------------------------
# P4 Offline Deterministic Discovery & Infrastructure vs. Knowledge Transfer Audit ($0)
# ---------------------------------------------------------------------------

def run_p4_rcpsp_offline_transfer(out_path: Path, *, val_seeds: Sequence[int] = (0, 1, 2, 3, 4)) -> Dict[str, Any]:
    """Run P4 offline RCPSP baseline saturation, SAT->RCPSP principle transfer, and deterministic discovery ($0)."""
    t0 = time.perf_counter()
    c0 = time.process_time()

    suites, mans = build_s18_rcpsp_suites()
    dev_insts = suites["S18_RCPSP_DEV"]
    val_insts = suites["S18_RCPSP_VAL"]

    # DEV baseline reference (`ILS_LFT_FBI`, 0.04s, 3 seeds)
    ev_dev_base = evaluate_rcpsp_suite(
        dev_insts, lambda inst, sd: run_modular_rcpsp_solver(inst, hooks=None, max_iters=200, wall_limit_sec=0.04, seed=sd), seeds=(0, 1, 2), n_boot=100
    )
    dev_base_mk = ev_dev_base["mean_makespan"]
    print(f"[P4 RCPSP DEV Base] ILS_LFT_FBI (0.04s): mk={dev_base_mk:.3f} gap={ev_dev_base['mean_gap_above_cpm']:.3f}", flush=True)

    # 1. Tier 1 Exhaustive + Tier 3 Evolutionary over Shared Restricted DSL (`s17_expression_dsl`)
    t1_rcpsp: Dict[str, List[Tuple[str, str]]] = {
        "rcpsp_priority_score": [
            ("lft_base", "-lf"),
            ("lft_plus_res", "-lf + 4.0 * res_demand_ratio"),
            ("lft_plus_bn", "-lf + 6.0 * bottleneck_demand"),
            ("rpw_minus_lf", "0.5 * rpw - lf"),
            ("neg_slack_plus_work", "-total_slack + 0.5 * work_content"),
            ("neg_ls_plus_bn", "-ls + 5.0 * bottleneck_demand"),
            ("mts_minus_lf", "1.5 * n_total_succ - lf"),
        ],
        "rcpsp_perturbation_rate": [
            ("const_008", "0.08"),
            ("const_012", "0.12"),
            ("const_015", "0.15"),
            ("const_022", "0.22"),
            ("const_030", "0.30"),
            ("sat_transfer_stag_ramp", "clamp(0.08 + 0.006 * stag_iters, 0.06, 0.38)"),
            ("sat_transfer_stag_fast", "clamp(0.06 + 0.012 * stag_iters, 0.05, 0.42)"),
            ("gap_and_stag", "clamp(0.07 + 0.008 * stag_iters + 0.002 * gap_to_cpm, 0.05, 0.40)"),
        ],
        "rcpsp_restart_policy": [
            ("never", "False"),
            ("sat_transfer_periodic_30", "iters_since_restart >= 30.0"),
            ("sat_transfer_periodic_50", "iters_since_restart >= 50.0"),
            ("stag_25", "stag_iters >= 25.0"),
            ("stag_40", "stag_iters >= 40.0"),
            ("stag_25_and_gap", "stag_iters >= 25.0 and gap_to_cpm >= 3.0"),
        ],
        "rcpsp_swap_bias": [
            ("sat_transfer_neg_count", "-swap_count"),
            ("sat_transfer_log_age", "log1p_pos(swap_age)"),
            ("sat_transfer_age_minus_cnt", "log1p_pos(swap_age) - 0.5 * swap_count"),
            ("dom_v_bn_minus_u_bn", "v_bottleneck - u_bottleneck"),
            ("dom_v_res_minus_u_res", "v_res - u_res"),
            ("dom_v_rpw_minus_u_rpw", "v_rpw - u_rpw"),
            ("dom_u_slack_minus_v_slack", "u_slack - v_slack"),
            ("dom_hybrid_bn_age", "4.0 * (v_bottleneck - u_bottleneck) + log1p_pos(swap_age) - 0.25 * swap_count"),
            ("dom_hybrid_slack_res", "0.5 * (u_slack - v_slack) + 3.0 * (v_res - u_res) + log1p_pos(swap_age)"),
        ],
    }

    best_by_hook: Dict[str, Dict[str, Any]] = {}
    for hname, cands in t1_rcpsp.items():
        board = []
        for lbl, src in cands:
            ce = compile_dsl_expression(src, RCPSP_HOOK_SCHEMAS[hname])
            b = RCPSPHookBundle.from_dsl_expressions({hname: ce.canonical_source})
            ev = evaluate_rcpsp_suite(
                dev_insts, lambda inst, sd, _b=b: run_modular_rcpsp_solver(inst, hooks=_b, max_iters=200, wall_limit_sec=0.04, seed=sd), seeds=(0, 1, 2), n_boot=60
            )
            improv = ((dev_base_mk - ev["mean_makespan"]) / max(1e-9, dev_base_mk)) * 100.0
            board.append({
                "label": lbl,
                "hook_name": hname,
                "dsl_source": ce.canonical_source,
                "ast_nodes": ce.ast_nodes,
                "dev_makespan": ev["mean_makespan"],
                "dev_gap_cpm": ev["mean_gap_above_cpm"],
                "dev_rel_improv_pct": round(improv, 3),
            })
        board.sort(key=lambda x: (x["dev_makespan"], x["ast_nodes"]))
        best_by_hook[hname] = board[0]
        print(f"  [P4 RCPSP {hname:24s}] best={board[0]['label']} mk={board[0]['dev_makespan']:.3f} ({board[0]['dev_rel_improv_pct']:+.2f}%) dsl={board[0]['dsl_source']}", flush=True)

    # Compose top positive RCPSP hooks on S18_RCPSP_DEV
    pos_h = [h for h, b in sorted(best_by_hook.items(), key=lambda kv: kv[1]["dev_makespan"]) if b["dev_rel_improv_pct"] > 0.0]
    comp_cands: List[Tuple[str, Dict[str, str]]] = []
    for h in pos_h:
        comp_cands.append((f"rcpsp_{h}", {h: best_by_hook[h]["dsl_source"]}))
    if len(pos_h) >= 2:
        comp_cands.append(("rcpsp_top2", {pos_h[0]: best_by_hook[pos_h[0]]["dsl_source"], pos_h[1]: best_by_hook[pos_h[1]]["dsl_source"]}))
    if len(pos_h) >= 3:
        comp_cands.append(("rcpsp_top3", {h: best_by_hook[h]["dsl_source"] for h in pos_h[:3]}))
    if len(pos_h) >= 4:
        comp_cands.append(("rcpsp_all4", {h: best_by_hook[h]["dsl_source"] for h in pos_h[:4]}))

    # Pure SAT->RCPSP Algorithmic Transfer Control (ZERO RCPSP domain features: ONLY stagnation ramp + periodic restart + -swap_count!)
    sat_transfer_hooks = {
        "rcpsp_perturbation_rate": "clamp((0.08 + (0.006 * stag_iters)), 0.06, 0.38)",
        "rcpsp_restart_policy": "(iters_since_restart >= 30.0)",
        "rcpsp_swap_bias": "(log1p_pos(swap_age) - (0.5 * swap_count))",
    }
    comp_cands.append(("SAT_PRINCIPLES_TRANSFER_ONLY", sat_transfer_hooks))

    dev_comp_board = []
    for cname, hmap in comp_cands:
        b = RCPSPHookBundle.from_dsl_expressions(hmap)
        ev = evaluate_rcpsp_suite(
            dev_insts, lambda inst, sd, _b=b: run_modular_rcpsp_solver(inst, hooks=_b, max_iters=200, wall_limit_sec=0.04, seed=sd), seeds=(0, 1, 2), n_boot=60
        )
        improv = ((dev_base_mk - ev["mean_makespan"]) / max(1e-9, dev_base_mk)) * 100.0
        dev_comp_board.append({
            "name": cname,
            "hooks": hmap,
            "dev_makespan": ev["mean_makespan"],
            "dev_gap_cpm": ev["mean_gap_above_cpm"],
            "dev_rel_improv_pct": round(improv, 3),
        })
    dev_comp_board.sort(key=lambda x: x["dev_makespan"])
    winner = dev_comp_board[0]
    print(f"[P4 RCPSP DEV Winner] {winner['name']} mk={winner['dev_makespan']:.3f} ({winner['dev_rel_improv_pct']:+.2f}%) hooks={winner['hooks']}", flush=True)

    # -----------------------------------------------------------------------
    # Held-Out Calibration on `S18_RCPSP_VAL` ONLY (`N=30`, `5` seeds = `150` runs)
    # -----------------------------------------------------------------------
    b_win = RCPSPHookBundle.from_dsl_expressions(winner["hooks"])
    b_sat_tr = RCPSPHookBundle.from_dsl_expressions(sat_transfer_hooks)
    b_noop = RCPSPHookBundle.noop_bundle()
    # Negative control: invert winner hooks
    wrong_h = {}
    for hname, src in winner["hooks"].items():
        if RCPSP_HOOK_SCHEMAS[hname].return_type == "bool":
            wrong_h[hname] = f"not ({src})"
        elif hname == "rcpsp_perturbation_rate":
            wrong_h[hname] = f"clamp(0.48 - ({src}), 0.03, 0.45)"
        else:
            wrong_h[hname] = f"-({src})"
    b_wrong = RCPSPHookBundle.from_dsl_expressions(wrong_h)

    # Exact bit-for-bit C-removal recovery check on S18_RCPSP_VAL[0]
    _, mk1, m1 = run_modular_rcpsp_solver(val_insts[0], hooks=None, max_iters=40, wall_limit_sec=None, seed=0, record_trajectory=True)
    _, mk2, m2 = run_modular_rcpsp_solver(val_insts[0], hooks=RCPSPHookBundle(), max_iters=40, wall_limit_sec=None, seed=0, record_trajectory=True)
    exact_removal_ok = (mk1 == mk2) and (m1["trajectory"] == m2["trajectory"]) and (m1["best_starts"] == m2["best_starts"])
    assert exact_removal_ok

    # Evaluate classic single-pass heuristics once on S18_RCPSP_VAL
    val_single_pass: Dict[str, Any] = {}
    for rname in ("SSGS_EST", "SSGS_MTS", "SSGS_GRPW", "SSGS_LFT", "SSGS_LFT_FBI"):
        val_single_pass[rname] = evaluate_rcpsp_suite(
            val_insts, lambda inst, sd, _r=rname: run_rcpsp_baseline_single_pass(inst, _r), seeds=(0,), n_boot=200
        )

    # Multi-budget wall-clock (0.05s, 0.10s) + fixed 60-iter evaluation on S18_RCPSP_VAL
    val_by_budget: Dict[str, Any] = {}
    for bkey, wlim, mit in (("0.05s", 0.05, 500), ("0.10s", 0.10, 1000), ("fixed_60_iters", None, 60)):
        ev_base = evaluate_rcpsp_suite(
            val_insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=None, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=val_seeds
        )
        ev_noop = evaluate_rcpsp_suite(
            val_insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_noop, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=val_seeds
        )
        ev_win = evaluate_rcpsp_suite(
            val_insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_win, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=val_seeds
        )
        ev_tr = evaluate_rcpsp_suite(
            val_insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_sat_tr, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=val_seeds
        )
        ev_wr = evaluate_rcpsp_suite(
            val_insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_wrong, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=val_seeds
        )
        val_by_budget[bkey] = {
            "ILS_LFT_FBI_BASE": ev_base,
            "ILS_NOOP_HOOK": ev_noop,
            "ILS_PLUS_C_WINNER": ev_win,
            "SAT_PRINCIPLES_TRANSFER_ONLY": ev_tr,
            "ILS_WRONG_C": ev_wr,
            "paired_winner_vs_base": paired_rcpsp_comparison(ev_win, ev_base),
            "paired_winner_vs_noop": paired_rcpsp_comparison(ev_win, ev_noop),
            "paired_sat_transfer_vs_base": paired_rcpsp_comparison(ev_tr, ev_base),
            "paired_winner_vs_wrong": paired_rcpsp_comparison(ev_win, ev_wr),
            "noop_throughput_ratio": round(ev_noop["iters_per_cpu_sec"] / max(1e-6, ev_base["iters_per_cpu_sec"]), 4),
        }

    result = {
        "stage": "SPRINT18_P4_RCPSP_CROSS_DOMAIN_TRANSFER_OFFLINE",
        "paid_llm_spend_usd": 0.0,
        "rcpsp_harness_seal_sha256": S18_RCPSP_HARNESS_SEAL_SHA256,
        "s18_rcpsp_dev_manifest": mans["S18_RCPSP_DEV"],
        "s18_rcpsp_val_manifest": mans["S18_RCPSP_VAL"],
        "confirm_splits_untouched": ["S18_RCPSP_CONFIRM_ID", "S18_RCPSP_CONFIRM_OOD"],
        "exact_c_removal_verified": exact_removal_ok,
        "dev_baseline_004s": {"mean_makespan": dev_base_mk, "mean_gap_cpm": ev_dev_base["mean_gap_above_cpm"]},
        "best_by_hook_dev": best_by_hook,
        "dev_composition_board": dev_comp_board,
        "selected_winner": winner,
        "sat_transfer_hooks": sat_transfer_hooks,
        "val_single_pass_baselines": val_single_pass,
        "val_by_budget": val_by_budget,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        "elapsed_cpu_sec": round(time.process_time() - c0, 3),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint18_plasticity/receipts/S18_P4_RCPSP_OFFLINE_RECEIPT.json"))
    args = ap.parse_args()
    res = run_p4_rcpsp_offline_transfer(args.out)
    print(f"\nSaved S18 P4 RCPSP Receipt to {args.out} in {res['elapsed_wall_sec']:.1f}s")
    print("=== Single-Pass Baselines on S18_RCPSP_VAL ===")
    for k, v in res["val_single_pass_baselines"].items():
        print(f"  {k:16s}: mk={v['mean_makespan']:.3f} gap_cpm={v['mean_gap_above_cpm']:.3f} feasible={v['all_feasible']}")
    for bk, d in res["val_by_budget"].items():
        print(f"\n=== S18_RCPSP_VAL ({bk}, NOOP ratio={d['noop_throughput_ratio']}x) ===")
        for nm in ("ILS_LFT_FBI_BASE", "ILS_NOOP_HOOK", "ILS_PLUS_C_WINNER", "SAT_PRINCIPLES_TRANSFER_ONLY", "ILS_WRONG_C"):
            ev = d[nm]
            print(f"  {nm:30s}: mk={ev['mean_makespan']:.3f} gap={ev['mean_gap_above_cpm']:.3f} iters/cpu={ev['iters_per_cpu_sec']:7.1f} feas={ev['all_feasible']}")
        pw = d["paired_winner_vs_base"]
        pt = d["paired_sat_transfer_vs_base"]
        print(f"  Winner vs Base      : mk={pw['rel_makespan_improvement_pct']:+.3f}% CI={pw['rel_makespan_improv_ci95_pct']} gap={pw['rel_cpm_gap_improvement_pct']:+.2f}% W/L/T={pw['task_w_l_t']} p_perm={pw['p_perm_two_sided']}")
        print(f"  SAT-Transfer vs Base: mk={pt['rel_makespan_improvement_pct']:+.3f}% CI={pt['rel_makespan_improv_ci95_pct']} gap={pt['rel_cpm_gap_improvement_pct']:+.2f}% W/L/T={pt['task_w_l_t']} p_perm={pt['p_perm_two_sided']}")
