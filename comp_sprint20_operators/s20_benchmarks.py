"""Sprint 20 — Sequestered Multi-Regime & PSPLIB-Parameterized Benchmarks (RCPSP, SAT, A->B->C->A, 5-Gen CDE).

Preserves ALL Sprint 16-19 suites (including `S18_SAT_CONFIRM_ID` and `S18_SAT_CONFIRM_OOD` 100%
untouched!) and constructs fresh, strictly disjoint Sprint 20 benchmarks:

  1. PSPLIB-Parameterized (`NC` network complexity, `RF` resource factor, `RS` resource strength
     a la Kolisch & Sprecher 1997) + Multi-Topology RCPSP Suites:
       - `S20_RCPSP_DEV`         (N=24, 36..52 jobs, mixed NC/RF/RS)
       - `S20_RCPSP_VAL`         (N=30, 40..60 jobs, mixed NC/RF/RS)
       - `S20_RCPSP_CONFIRM_ID`  (N=36, 40..60 jobs, SEQUESTERED UNTIL P6)
       - `S20_RCPSP_CONFIRM_OOD` (N=32, 60..90 jobs [J60/J90-scale], SEQUESTERED UNTIL P6)
  2. Controlled 4-Phase `A -> B -> C -> A` Multi-Module Partial-Shift Suites (P4 & P6):
       - Regime A (`psplib_tight_bottleneck`): low RS (0.20), high RF (0.85), wide layers
       - Regime B (`psplib_deep_critical`):    high NC (2.4), moderate RS (0.65), deep chains
       - Regime C (`psplib_bimodal_coupled`):  bimodal durations (2..3 vs 14..18), coupled multi-res
       - DEV (`N=16` each) & CONFIRM (`N=20` each, SEQUESTERED UNTIL P6)
  3. 5-Generation Sequential Cumulative Discovery Suites (`S20-CDE-01`, P5 & P6):
       - `S20_CDE_G1`..`S20_CDE_G5`: 5 distinct structural instance families with controlled
         difficulty calibration (N=16 DEV + N=16 EVAL per generation) so we test whether
         verified knowledge retained from G1..G{t-1} reduces compute to reach a frozen quality
         threshold on new family G{t} without future-task leakage!
  4. Fresh Satisfiable SAT Suites (0 overlap with S16-S19):
       - `S20_SAT_DEV` (N=24) & `S20_SAT_VAL` (N=24) across uniform, community, and backbone-chain
         structural dependencies for P1 structural SAT operators & SAT->RCPSP transfer.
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
from comp_sprint19_translation.s19_benchmarks import (
    build_s19_rcpsp_suites,
    build_s19_sat_suites,
    build_s19_shift_suites,
)

S20_SAT_GEN_VER = "s20_sat_v1_structural_fresh"
S20_RCPSP_GEN_VER = "s20_rcpsp_v1_psplib_nc_rf_rs_fresh"


def s20_sat_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    payload = {
        "ver": S20_SAT_GEN_VER,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id, "split": x.split, "family": x.family,
                "n_vars": x.n_vars, "clauses": [list(c) for c in x.clauses],
                "witness_sha256": hashlib.sha256(",".join(str(b) for b in x.planted_assignment[1:]).encode()).hexdigest(),
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def s20_rcpsp_manifest_sha256(instances: Sequence[RCPSPInstance]) -> str:
    payload = {
        "ver": S20_RCPSP_GEN_VER,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id, "split": x.split, "family": x.family, "n_jobs": x.n_jobs,
                "caps": list(x.capacities), "durs": list(x.durations),
                "dems": [list(d) for d in x.demands], "succ": [list(s) for s in x.successors],
                "cpm": x.critical_path_lb,
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _generate_psplib_param_rcpsp(
    task_id: str,
    split: str,
    family: str,
    n_real_jobs: int,
    *,
    nc: float,          # Network Complexity (mean non-redundant out-degree, 1.5..2.5)
    rf: float,          # Resource Factor (fraction of 4 resources used per job, 0.25..1.0)
    rs: float,          # Resource Strength (0.15 = super tight bottleneck .. 0.85 = slack)
    bimodal: bool = False,
    n_layers_div: int = 7,
    rng: random.Random,
) -> RCPSPInstance:
    """Kolisch & Sprecher (1997) PSPLIB-parameterized deterministic RCPSP generator (100% feasible)."""
    n_jobs = n_real_jobs + 2
    n_res = 4
    if bimodal:
        durations = [0] + [rng.choice([2, 3, 4, 13, 15, 18]) for _ in range(n_real_jobs)] + [0]
    else:
        durations = [0] + [rng.randint(2, 12) for _ in range(n_real_jobs)] + [0]

    # Raw demands with Resource Factor `rf`
    raw_dems: List[List[int]] = [[0] * n_res]
    for _ in range(n_real_jobs):
        d = [0] * n_res
        for k in range(n_res):
            if rng.random() < rf:
                d[k] = rng.randint(2, 10)
        if sum(d) == 0:
            d[rng.randrange(n_res)] = rng.randint(2, 8)
        raw_dems.append(d)
    raw_dems.append([0] * n_res)

    # Set capacities via Resource Strength `rs`: R_k = max_demand_k + rs * (peak_est_k - max_demand_k)
    caps_list: List[int] = []
    for k in range(n_res):
        r_min = max(1, max(d[k] for d in raw_dems))
        r_max = max(r_min + 2, int(round(r_min * 2.6)))
        cap_k = int(round(r_min + rs * (r_max - r_min)))
        caps_list.append(max(r_min, cap_k))
    caps = tuple(caps_list)
    demands = tuple(tuple(min(d[k], caps[k]) for k in range(n_res)) for d in raw_dems)

    # Layered DAG with target Network Complexity `nc`
    n_layers = max(4, min(n_real_jobs // 2, max(4, n_real_jobs // n_layers_div)))
    layer_of = [0] + [1 + ((j - 1) * n_layers) // n_real_jobs for j in range(1, n_real_jobs + 1)] + [n_layers + 1]
    by_layer: Dict[int, List[int]] = {}
    for j in range(1, n_real_jobs + 1):
        by_layer.setdefault(layer_of[j], []).append(j)

    succ: List[set[int]] = [set() for _ in range(n_jobs)]
    pred: List[set[int]] = [set() for _ in range(n_jobs)]

    def _add(u: int, v: int) -> None:
        if u < v and v not in succ[u]:
            succ[u].add(v)
            pred[v].add(u)

    # Connect each job to >=1 predecessor in previous layer
    for lyr in range(2, n_layers + 1):
        prev_nodes = by_layer.get(lyr - 1, [])
        for j in by_layer.get(lyr, []):
            if prev_nodes:
                k_in = 1 if rng.random() < max(0.2, 2.0 - nc) else min(len(prev_nodes), 2)
                for p in rng.sample(prev_nodes, k_in):
                    _add(p, j)

    # Add extra cross-layer precedence edges up to target NC
    target_edges = int(round(nc * n_real_jobs))
    cur_edges = sum(len(s) for s in succ)
    attempts = 0
    while cur_edges < target_edges and attempts < target_edges * 4:
        attempts += 1
        u = rng.randint(1, n_real_jobs - 1)
        lu = layer_of[u]
        cand_vs = [v for v in range(u + 1, n_real_jobs + 1) if lu < layer_of[v] <= lu + 2 and v not in succ[u]]
        if cand_vs:
            _add(u, rng.choice(cand_vs))
            cur_edges += 1

    for j in range(1, n_real_jobs + 1):
        if not pred[j]:
            _add(0, j)
        if not succ[j]:
            _add(j, n_jobs - 1)

    succ_t = tuple(tuple(sorted(s)) for s in succ)
    pred_t = tuple(tuple(sorted(p)) for p in pred)
    cpm = _compute_cpm_lb(n_jobs, durations, pred_t)

    inst = RCPSPInstance(
        task_id=task_id, split=split, family=family, n_jobs=n_jobs, n_resources=n_res,
        capacities=caps, durations=tuple(durations), demands=demands,
        successors=succ_t, predecessors=pred_t, critical_path_lb=cpm,
    )
    # Smoke verify sequential schedule
    st = [0] * n_jobs
    cur = 0
    for j in range(n_jobs):
        st[j] = cur
        cur += inst.durations[j]
    ok, _, reason = verify_rcpsp_schedule(inst, st)
    assert ok, f"Invalid S20 RCPSP instance {task_id}: {reason}"
    return inst


def build_s20_rcpsp_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Build fresh PSPLIB-parameterized DEV, VAL, CONFIRM_ID (40..60 jobs) & CONFIRM_OOD (60..90 jobs)."""
    # 4 structural regimes spanning PSPLIB NC x RF x RS space
    fams = (
        ("psplib_tight_bot", dict(nc=1.5, rf=0.85, rs=0.18, bimodal=False, n_layers_div=10)),
        ("psplib_deep_crit", dict(nc=2.3, rf=0.65, rs=0.45, bimodal=False, n_layers_div=4)),
        ("psplib_coupled_mid", dict(nc=1.8, rf=0.90, rs=0.30, bimodal=False, n_layers_div=7)),
        ("psplib_bimodal_mix", dict(nc=1.8, rf=0.75, rs=0.25, bimodal=True, n_layers_div=7)),
    )
    specs = {
        "S20_RCPSP_DEV": (20261204_2001, [36, 42, 46, 52] * 6),
        "S20_RCPSP_VAL": (20261204_2002, [40, 46, 50, 56, 60] * 6),
        "S20_RCPSP_CONFIRM_ID": (20261204_2003, [40, 46, 52, 56, 60, 48] * 6),
        "S20_RCPSP_CONFIRM_OOD": (20261204_2004, [60, 68, 74, 80, 86, 90, 64, 76] * 4),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for sp, (sb, sizes) in specs.items():
        rng = random.Random(sb)
        lst: List[RCPSPInstance] = []
        for idx, nr in enumerate(sizes):
            fname, kw = fams[idx % len(fams)]
            tid = f"{sp.lower()}_{idx:02d}_j{nr}_{fname[7:12]}"
            lst.append(_generate_psplib_param_rcpsp(tid, sp, fname, nr, rng=rng, **kw))
        suites[sp] = lst
    return suites, {k: s20_rcpsp_manifest_sha256(v) for k, v in suites.items()}


def build_s20_shift_abca_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Build 4-phase A -> B -> C -> A partial-shift suites (DEV N=16/regime; CONFIRM N=20/regime)."""
    regimes = {
        "A_TIGHT_BOT": dict(nc=1.4, rf=0.90, rs=0.15, bimodal=False, n_layers_div=11),
        "B_DEEP_SPARSE": dict(nc=2.4, rf=0.50, rs=0.75, bimodal=False, n_layers_div=4),
        "C_BIMODAL_COUPLED": dict(nc=1.8, rf=0.85, rs=0.25, bimodal=True, n_layers_div=7),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for tag, seed_off, sizes in (("DEV", 20261204_2100, [40, 44, 48, 52] * 4), ("CONFIRM", 20261204_2200, [44, 50, 56, 60] * 5)):
        for r_idx, (rname, kw) in enumerate(regimes.items()):
            rng = random.Random(seed_off + r_idx * 17)
            sp = f"S20_SHIFT_{tag}_{rname}"
            lst = [
                _generate_psplib_param_rcpsp(f"{sp.lower()}_{i:02d}_j{nr}", sp, rname.lower(), nr, rng=rng, **kw)
                for i, nr in enumerate(sizes)
            ]
            suites[sp] = lst
    return suites, {k: s20_rcpsp_manifest_sha256(v) for k, v in suites.items()}


def build_s20_cde_5gen_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Build 5 sequential discovery generations (S20-CDE-01) with distinct families & controlled difficulty."""
    gen_specs = [
        ("G1_LAYERED_BOTTLENECK", 20261204_2301, dict(nc=1.5, rf=0.80, rs=0.22, bimodal=False, n_layers_div=8), [42, 46, 50, 54] * 4),
        ("G2_COUPLED_DENSE",      20261204_2302, dict(nc=1.9, rf=0.92, rs=0.28, bimodal=False, n_layers_div=7), [44, 48, 52, 56] * 4),
        ("G3_BIMODAL_TIGHT",      20261204_2303, dict(nc=1.7, rf=0.82, rs=0.20, bimodal=True,  n_layers_div=8), [44, 48, 52, 56] * 4),
        ("G4_DEEP_CHAIN_MOD",     20261204_2304, dict(nc=2.3, rf=0.72, rs=0.35, bimodal=False, n_layers_div=5), [46, 50, 54, 58] * 4),
        ("G5_WIDE_EXTREME_OOD",   20261204_2305, dict(nc=1.4, rf=0.88, rs=0.18, bimodal=True,  n_layers_div=10), [52, 58, 62, 68] * 4),
    ]
    suites: Dict[str, List[RCPSPInstance]] = {}
    for gname, sb, kw, sizes in gen_specs:
        rng = random.Random(sb)
        dev_lst = [
            _generate_psplib_param_rcpsp(f"s20_cde_{gname.lower()}_dev_{i:02d}_j{nr}", f"S20_CDE_{gname}_DEV", gname.lower(), nr, rng=rng, **kw)
            for i, nr in enumerate(sizes[:12])
        ]
        eval_lst = [
            _generate_psplib_param_rcpsp(f"s20_cde_{gname.lower()}_eval_{i:02d}_j{nr}", f"S20_CDE_{gname}_EVAL", gname.lower(), nr, rng=rng, **kw)
            for i, nr in enumerate(sizes)
        ]
        suites[f"S20_CDE_{gname}_DEV"] = dev_lst
        suites[f"S20_CDE_{gname}_EVAL"] = eval_lst
    return suites, {k: s20_rcpsp_manifest_sha256(v) for k, v in suites.items()}


def build_s20_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Fresh satisfiable SAT suites (0 overlap with S16-S19; S18_SAT_CONFIRM_* remain untouched)."""
    specs = {
        "S20_SAT_DEV": (20261204_2401, [(100, 426), (115, 490), (130, 554)] * 8),
        "S20_SAT_VAL": (20261204_2402, [(105, 447), (120, 511), (135, 575)] * 8),
    }
    fams = ("barthel_uniform", "barthel_community", "barthel_hard_backbone")
    suites: Dict[str, List[SATInstance]] = {}
    for sp, (sb, dims) in specs.items():
        rng = random.Random(sb)
        lst: List[SATInstance] = []
        for idx, (nv, nc) in enumerate(dims):
            fam = fams[idx % len(fams)]
            clauses, assign = _generate_planted_3sat(nv, nc, fam, rng)
            inst = SATInstance(f"{sp.lower()}_{idx:02d}_n{nv}_{fam[8:12]}", sp, fam, nv, clauses, assign)
            assert verify_sat_assignment(inst, inst.planted_assignment)
            lst.append(inst)
        suites[sp] = lst
    return suites, {k: s20_sat_manifest_sha256(v) for k, v in suites.items()}


def verify_s20_all_disjoint() -> Dict[str, Any]:
    s16, _ = build_s16_sat_suites()
    s17, _ = build_s17_sat_suites()
    s18_s, _ = build_s18_sat_suites()
    s19_s, _ = build_s19_sat_suites()
    s20_s, m_s = build_s20_sat_suites()

    old_sat = {x.clauses for d in (s16, s17, s18_s, s19_s) for lst in d.values() for x in lst}
    cur_sat = {x.clauses for lst in s20_s.values() for x in lst}
    sat_ov = len(old_sat & cur_sat)

    s18_r, _ = build_s18_rcpsp_suites()
    s19_r, _ = build_s19_rcpsp_suites()
    s19_sh, _ = build_s19_shift_suites()
    s20_r, m_r = build_s20_rcpsp_suites()
    s20_sh, m_sh = build_s20_shift_abca_suites()
    s20_cde, m_cde = build_s20_cde_5gen_suites()

    def _sig(x: RCPSPInstance) -> Tuple[Any, ...]:
        return (x.n_jobs, x.capacities, x.durations, x.demands, x.successors)

    old_rc = {_sig(x) for d in (s18_r, s19_r, s19_sh) for lst in d.values() for x in lst}
    all_cur_rc = [x for d in (s20_r, s20_sh, s20_cde) for lst in d.values() for x in lst]
    cur_rc_set = {_sig(x) for x in all_cur_rc}
    rc_ov = len(old_rc & cur_rc_set)
    rc_internal_unique = len(cur_rc_set) == len(all_cur_rc)

    return {
        "sat_overlap_with_s16_s19": sat_ov,
        "rcpsp_overlap_with_s18_s19": rc_ov,
        "rcpsp_internal_unique": rc_internal_unique,
        "all_disjoint": bool(sat_ov == 0 and rc_ov == 0 and rc_internal_unique),
        "manifests": {**m_s, **m_r, **m_sh, **m_cde},
    }


if __name__ == "__main__":
    info = verify_s20_all_disjoint()
    print(json.dumps(info, indent=2))
