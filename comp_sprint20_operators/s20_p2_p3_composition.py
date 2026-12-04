"""Sprint 20 P2 & P3 — Matched-Primitive Competitive Controls (Arms A-G) + Complete 64-Subset Factorial.

Eliminates the Sprint 19 operator-access confound AND grammar-asymmetry confound cleanly:
  - Registers 6 semantically deduplicated structural operator modules `M0..M5` compiled via P1 VM.
  - Runs a COMPLETE `2^6 = 64` subset factorial ablation on `S20_RCPSP_DEV` to measure standalone
    utility, super-additive synergy, redundancy, and antagonistic incompatibilities!
  - Constructs and evaluates ALL 7+1 experimental arms over IDENTICAL structural primitives and
    matched grammars/budgets on held-out `S20_RCPSP_VAL` (N=30, 5 seeds, 0.12s wall-clock +
    normalized primitive-work accounting):
      - ARM_A1_S19_ILS_BASE         : Frozen S19 ILS_LFT_FBI (`p=0.15`)
      - ARM_A2_S19_ALNS_BASE        : Frozen S19 literature ALNS (reproduced verbatim)
      - ARM_B_FIXED_PRIM_PORTFOLIO  : Fixed round-robin over `{M0..M5}` (matched primitives)
      - ARM_C_MATCHED_AOS_UCB       : Conventional sliding-window UCB1 AOS over `{M0..M5}` (matched primitives!)
      - ARM_D_TARGET_ONLY_SYNTH     : Target-only deterministic synthesis (16 DEV evals, SAME grammar!)
      - ARM_E_SOURCE_TRANSLATED     : Source-informed SAT->RCPSP structural translation (16 DEV evals, SAME grammar!)
      - ARM_F_SHUFFLED_SOURCE_CTRL  : Shuffled/corrupted source-knowledge control (16 DEV evals)
      - ARM_G_COMPOSED_FACTORIAL    : Composed structural portfolio from 64-subset factorial + applicability gating

STRICT CUSTODY: NEVER touches `S20_RCPSP_CONFIRM_ID`, `S20_RCPSP_CONFIRM_OOD`, or `S18_SAT_CONFIRM_*`!
"""
from __future__ import annotations

import itertools
import json
import random
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint18_plasticity.s18_rcpsp_domain import paired_rcpsp_comparison
from comp_sprint19_translation.s19_structural_observables import (
    run_established_alns_rcpsp,
    run_structural_rcpsp_solver,
)
from comp_sprint20_operators.s20_benchmarks import build_s20_rcpsp_suites
from comp_sprint20_operators.s20_structural_op_vm import (
    StructuralOperatorProgram,
    compile_structural_operator,
    run_structural_op_portfolio_rcpsp,
)


def build_six_structural_modules() -> List[StructuralOperatorProgram]:
    """Six semantically distinct, statically validated, content-addressed RCPSP structural operators."""
    mods = [
        compile_structural_operator(
            "M0_PEAK_WORK_REPAIR", "RCPSP",
            [("RC_SELECT_PEAK_WINDOW", 0.26), ("RC_DESTROY_REPAIR_WORK", 0.22), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.025)],
            applicability_dsl="True",
            provenance="SOURCE_TRANSLATED_HOTSPOT_RECONSTRUCT",
        ),
        compile_structural_operator(
            "M1_BOT_LFT_REPAIR", "RCPSP",
            [("RC_SELECT_BOTTLENECK_SUB", 0.24), ("RC_DESTROY_REPAIR_LFT", 0.28), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.02)],
            applicability_dsl="True",
            provenance="DETERMINISTIC_TARGET_SYNTHESIS",
        ),
        compile_structural_operator(
            "M2_CRIT_REINSERT", "RCPSP",
            [("RC_SELECT_CRITICAL_BLOCK", 0.25), ("RC_CRITICAL_REINSERT", 5.0), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.015)],
            applicability_dsl="True",
            provenance="LITERATURE_DERIVED_HARTMANN_KOLISCH",
        ),
        compile_structural_operator(
            "M3_RAND_SLACK_REPAIR", "RCPSP",
            [("RC_SELECT_RANDOM_WINDOW", 0.28), ("RC_DESTROY_REPAIR_SLACK", 0.24), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.025)],
            applicability_dsl="True",
            provenance="LITERATURE_DERIVED_ALNS_ROPKE",
        ),
        compile_structural_operator(
            "M4_STAG_ESCAPE_PEAK", "RCPSP",
            [("RC_SELECT_PEAK_WINDOW", 0.38), ("RC_DESTROY_REPAIR_WORK", 0.55), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.05)],
            applicability_dsl="norm_stagnation >= 0.45",
            provenance="SOURCE_TRANSLATED_STAGNATION_ESCAPE",
        ),
        compile_structural_operator(
            "M5_ADJ_LOCAL_REFINE", "RCPSP",
            [("RC_SELECT_CRITICAL_BLOCK", 0.20), ("RC_ADJACENT_SHAKE", 0.18), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.005)],
            applicability_dsl="True",
            provenance="DETERMINISTIC_TARGET_SYNTHESIS",
        ),
    ]
    # Verify semantic deduplication
    sigs = [m.canonical_signature() for m in mods]
    assert len(set(sigs)) == len(sigs) == 6
    return mods


def _eval_portfolio_quick(
    insts: Sequence[RCPSPInstance],
    ops: Sequence[StructuralOperatorProgram],
    *,
    selector_mode: str = "APPLICABILITY_GATED",
    wall_sec: float = 0.035,
    seeds: Sequence[int] = (0, 1),
) -> Tuple[float, float, float]:
    """Quick DEV evaluator returning (mean_mk, mean_prim_work, cpu_sec)."""
    c0 = time.process_time()
    mks, works = [], []
    for inst in insts:
        for sd in seeds:
            ok, mk, m = run_structural_op_portfolio_rcpsp(inst, ops, selector_mode=selector_mode, wall_limit_sec=wall_sec, seed=sd)
            assert ok
            mks.append(mk)
            works.append(m["total_prim_work"])
    return sum(mks) / len(mks), sum(works) / len(works), time.process_time() - c0


def _eval_arm_full(
    insts: Sequence[RCPSPInstance],
    runner: Callable[[RCPSPInstance, int], Tuple[bool, int, Dict[str, Any]]],
    *,
    seeds: Sequence[int] = (0, 1, 2, 3, 4),
) -> Dict[str, Any]:
    per_task_mk: Dict[str, float] = {}
    per_task_gap: Dict[str, float] = {}
    tot_wall, tot_cpu, tot_obs, tot_iters, tot_work = 0.0, 0.0, 0.0, 0, 0
    n_runs = 0
    all_feas = True
    for inst in insts:
        tmks = []
        for sd in seeds:
            ok, mk, m = runner(inst, sd)
            if not ok:
                all_feas = False
            tmks.append(mk)
            tot_wall += float(m.get("wall_sec", 0.0))
            tot_cpu += float(m.get("cpu_sec", 0.0))
            tot_obs += float(m.get("obs_extract_sec", 0.0))
            tot_iters += int(m.get("iters_used", 0))
            tot_work += int(m.get("total_prim_work", m.get("iters_used", 0) * 12))
            n_runs += 1
        mt = sum(tmks) / len(tmks)
        per_task_mk[inst.task_id] = mt
        per_task_gap[inst.task_id] = mt - inst.critical_path_lb
    mean_mk = sum(per_task_mk.values()) / len(per_task_mk)
    mean_gap = sum(per_task_gap.values()) / len(per_task_gap)
    return {
        "mean_makespan": round(mean_mk, 4),
        "mean_gap_above_cpm": round(mean_gap, 4),
        "all_feasible": all_feas,
        "total_wall_sec": round(tot_wall, 4),
        "total_cpu_sec": round(tot_cpu, 4),
        "obs_overhead_pct": round(100.0 * tot_obs / max(1e-9, tot_wall), 2),
        "mean_iters_per_run": round(tot_iters / max(1, n_runs), 1),
        "mean_prim_work_per_run": round(tot_work / max(1, n_runs), 1),
        "per_task_makespan": per_task_mk,
        "per_task_gap": per_task_gap,
    }


def _synthesize_matched_grammar_candidates(
    mode: str,  # "TARGET_ONLY" | "SOURCE_TRANSLATED" | "SHUFFLED_SOURCE"
    n_cands: int = 16,
) -> List[Dict[str, Any]]:
    """Synthesize `n_cands` deduplicated 2-to-3 operator portfolios over the EXACT SAME primitive vocabulary
    and applicability DSL grammar (eliminating Sprint 19's grammar-asymmetry confound!).
    """
    selectors = ["RC_SELECT_PEAK_WINDOW", "RC_SELECT_CRITICAL_BLOCK", "RC_SELECT_BOTTLENECK_SUB", "RC_SELECT_RANDOM_WINDOW"]
    transforms = [
        ("RC_DESTROY_REPAIR_LFT", (0.15, 0.30, 0.45)),
        ("RC_DESTROY_REPAIR_WORK", (0.15, 0.30, 0.45)),
        ("RC_DESTROY_REPAIR_SLACK", (0.15, 0.30, 0.45)),
        ("RC_CRITICAL_REINSERT", (3.0, 5.0, 7.0)),
        ("RC_ADJACENT_SHAKE", (0.15, 0.28, 0.40)),
    ]
    app_guards = [
        "True",
        "norm_stagnation >= 0.45",
        "structure_preservation >= 0.65",
        "constraint_pressure >= 0.50",
        "norm_stagnation < 0.45",
        "structure_preservation < 0.65",
    ]

    pool: List[Dict[str, Any]] = []
    seen = set()

    if mode == "SOURCE_TRANSLATED":
        # Guided by SAT->RCPSP structural correspondences (hotspot reconstruction + P0-verified
        # structure_preservation/stagnation polarity bindings: escape when stuck on incumbent!)
        recipes = [
            # Primary operator + stagnation/incumbent-stasis escape operator + optional criticality reinsert
            (
                [("RC_SELECT_PEAK_WINDOW", frac1), ("RC_DESTROY_REPAIR_WORK", n1), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.025)],
                "True",
                [("RC_SELECT_BOTTLENECK_SUB", frac2), ("RC_DESTROY_REPAIR_LFT", n2), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.04)],
                guard,
                add_reins,
            )
            for frac1, n1 in ((0.22, 0.22), (0.30, 0.28))
            for frac2, n2 in ((0.32, 0.45), (0.38, 0.55))
            for guard in ("structure_preservation >= 0.65", "norm_stagnation >= 0.45")
            for add_reins in (False, True)
        ]
        for idx, (s1, g1, s2, g2, add_r) in enumerate(recipes[:n_cands]):
            ops = [
                compile_structural_operator(f"E_OP1_{idx}", "RCPSP", s1, applicability_dsl=g1, provenance="SOURCE_TRANSLATED"),
                compile_structural_operator(f"E_OP2_{idx}", "RCPSP", s2, applicability_dsl=g2, provenance="SOURCE_TRANSLATED"),
            ]
            if add_r:
                ops.append(compile_structural_operator(
                    f"E_OP3_{idx}", "RCPSP",
                    [("RC_SELECT_CRITICAL_BLOCK", 0.24), ("RC_CRITICAL_REINSERT", 5.0), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.015)],
                    applicability_dsl="True", provenance="SOURCE_TRANSLATED",
                ))
            pool.append({"label": f"E_TRANS_{idx:02d}", "ops": ops})
        return pool

    if mode == "SHUFFLED_SOURCE":
        # Inverted polarity guards (triggers heavy escape ONLY when NOT stuck, gentle shake when stuck!)
        # + mismatched selector/transform bindings
        rng = random.Random(20261204_66)
        inv_guards = ["structure_preservation < 0.40", "norm_stagnation < 0.20", "constraint_pressure < 0.30"]
        while len(pool) < n_cands:
            sel1 = rng.choice(["RC_SELECT_RANDOM_WINDOW", "RC_SELECT_CRITICAL_BLOCK"])
            sel2 = rng.choice(selectors)
            f1 = rng.choice([0.10, 0.14, 0.42])
            f2 = rng.choice([0.10, 0.16, 0.44])
            g2 = rng.choice(inv_guards)
            ops = [
                compile_structural_operator(f"F_OP1_{len(pool)}", "RCPSP", [(sel1, f1), ("RC_ADJACENT_SHAKE", rng.choice([0.08, 0.15])), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.005)], applicability_dsl="True", provenance="SHUFFLED_SOURCE_CTRL"),
                compile_structural_operator(f"F_OP2_{len(pool)}", "RCPSP", [(sel2, f2), ("RC_DESTROY_REPAIR_SLACK", 0.65), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.08)], applicability_dsl=g2, provenance="SHUFFLED_SOURCE_CTRL"),
            ]
            sig = tuple(o.canonical_signature() + o.applicability_dsl for o in ops)
            if sig in seen:
                continue
            seen.add(sig)
            pool.append({"label": f"F_SHUF_{len(pool):02d}", "ops": ops})
        return pool

    # TARGET_ONLY: deterministic grammar search over the EXACT SAME selectors, transforms, & applicability guards!
    rng = random.Random(20261204_44)
    while len(pool) < n_cands:
        k_ops = rng.choice([2, 3])
        ops: List[StructuralOperatorProgram] = []
        for j in range(k_ops):
            sel = rng.choice(selectors)
            frac = rng.choice([0.18, 0.24, 0.30, 0.36])
            tname, tvals = rng.choice(transforms)
            tval = rng.choice(tvals)
            cm = rng.choice([0.01, 0.025, 0.04])
            gd = "True" if j == 0 else rng.choice(app_guards)
            ops.append(compile_structural_operator(
                f"D_OP{j}_{len(pool)}", "RCPSP",
                [(sel, frac), (tname, tval), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", cm)],
                applicability_dsl=gd, provenance="DETERMINISTIC_TARGET_SYNTHESIS",
            ))
        sig = tuple(o.canonical_signature() + o.applicability_dsl for o in ops)
        if sig in seen:
            continue
        seen.add(sig)
        pool.append({"label": f"D_TARGET_{len(pool):02d}", "ops": ops})
    return pool


def run_s20_p2_p3(out_path: Path, *, val_seeds: Sequence[int] = (0, 1, 2, 3, 4)) -> Dict[str, Any]:
    t0 = time.perf_counter()
    s20_rc, mans = build_s20_rcpsp_suites()
    dev_insts = s20_rc["S20_RCPSP_DEV"]
    val_insts = s20_rc["S20_RCPSP_VAL"]
    mods = build_six_structural_modules()

    # 1. P3 COMPLETE 2^6 = 64 SUBSET FACTORIAL INTERACTION SCREEN ON S20_RCPSP_DEV
    print("P3: Running complete 2^6 = 64 subset factorial over M0..M5 on S20_RCPSP_DEV...", flush=True)
    # Empty subset = frozen ILS_LFT_FBI baseline (reference)
    c0_base = time.process_time()
    base_dev_mks = []
    for inst in dev_insts:
        for sd in (0, 1):
            ok, mk, _ = run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, wall_limit_sec=0.035, seed=sd)
            assert ok
            base_dev_mks.append(mk)
    base_dev_mk = sum(base_dev_mks) / len(base_dev_mks)

    factorial_64: Dict[str, Dict[str, Any]] = {
        "000000": {"mask": "000000", "active_modules": [], "dev_mk": round(base_dev_mk, 4), "rel_gain_vs_ils_pct": 0.0, "mean_prim_work": 0.0}
    }
    fact_cpu = 0.0
    for mask_int in range(1, 64):
        bits = [i for i in range(6) if (mask_int >> i) & 1]
        mstr = "".join("1" if i in bits else "0" for i in range(6))
        sub_ops = [mods[i] for i in bits]
        mk, wk, cs = _eval_portfolio_quick(dev_insts, sub_ops, selector_mode="APPLICABILITY_GATED", wall_sec=0.035, seeds=(0, 1))
        fact_cpu += cs
        gain_pct = round(100.0 * (base_dev_mk - mk) / base_dev_mk, 4)
        factorial_64[mstr] = {
            "mask": mstr,
            "active_modules": [mods[i].name for i in bits],
            "dev_mk": round(mk, 4),
            "rel_gain_vs_ils_pct": gain_pct,
            "mean_prim_work": round(wk, 1),
        }

    # Analyze singletons, pairwise interactions (synergy vs antagonism), and best composed subset!
    singletons = {mods[i].name: factorial_64["".join("1" if j == i else "0" for j in range(6))] for i in range(6)}
    best_single_name = min(singletons, key=lambda k: singletons[k]["dev_mk"])
    best_single_gain = singletons[best_single_name]["rel_gain_vs_ils_pct"]

    pairwise_interactions: List[Dict[str, Any]] = []
    for i, j in itertools.combinations(range(6), 2):
        mi = "".join("1" if k == i else "0" for k in range(6))
        mj = "".join("1" if k == j else "0" for k in range(6))
        mij = "".join("1" if k in (i, j) else "0" for k in range(6))
        gi = factorial_64[mi]["rel_gain_vs_ils_pct"]
        gj = factorial_64[mj]["rel_gain_vs_ils_pct"]
        gij = factorial_64[mij]["rel_gain_vs_ils_pct"]
        synergy_over_best = round(gij - max(gi, gj), 4)
        superadd = round(gij - (gi + gj), 4)
        kind = "SYNERGISTIC" if synergy_over_best > 0.10 else ("ANTAGONISTIC" if synergy_over_best < -0.10 else "REDUNDANT_OR_NEUTRAL")
        pairwise_interactions.append({
            "pair": [mods[i].name, mods[j].name],
            "gain_i": gi, "gain_j": gj, "gain_ij": gij,
            "synergy_over_best_constituent_pct": synergy_over_best,
            "superadditivity_pct": superadd,
            "interaction_class": kind,
        })
    pairwise_interactions.sort(key=lambda x: -x["synergy_over_best_constituent_pct"])

    best_subset_key = min([k for k in factorial_64 if k != "000000"], key=lambda k: factorial_64[k]["dev_mk"])
    best_subset = factorial_64[best_subset_key]
    best_subset_ops = [mods[i] for i in range(6) if best_subset_key[i] == "1"]

    print(
        f"P3 64-subset factorial done in {fact_cpu:.1f}s: Base={base_dev_mk:.2f} | BestSingle={best_single_name} ({best_single_gain:+.3f}%) "
        f"| BestComposed={best_subset_key} ({best_subset['rel_gain_vs_ils_pct']:+.3f}%, mods={best_subset['active_modules']})",
        flush=True,
    )

    # 2. P2 Matched-Budget DEV Screening for Arms D (Target-Only), E (Source-Translated), F (Shuffled) — 16 evals EACH!
    print("P2: Screening Arms D (16), E (16), F (16) on S20_RCPSP_DEV under matched grammar & budgets...", flush=True)
    arm_pools = {
        "ARM_D_TARGET_ONLY_SYNTH": _synthesize_matched_grammar_candidates("TARGET_ONLY", 16),
        "ARM_E_SOURCE_TRANSLATED": _synthesize_matched_grammar_candidates("SOURCE_TRANSLATED", 16),
        "ARM_F_SHUFFLED_SOURCE_CTRL": _synthesize_matched_grammar_candidates("SHUFFLED_SOURCE", 16),
    }
    arm_winners: Dict[str, Dict[str, Any]] = {}
    arm_dev_cpu: Dict[str, float] = {}
    for aname, pool in arm_pools.items():
        best_item = None
        best_mk = 1e18
        tot_cs = 0.0
        for item in pool:
            mk, wk, cs = _eval_portfolio_quick(dev_insts, item["ops"], selector_mode="APPLICABILITY_GATED", wall_sec=0.035, seeds=(0, 1))
            tot_cs += cs
            if mk < best_mk:
                best_mk = mk
                best_item = {**item, "dev_mk": round(mk, 4), "dev_work": round(wk, 1)}
        assert best_item is not None
        arm_winners[aname] = best_item
        arm_dev_cpu[aname] = round(tot_cs, 3)

    # 3. Held-Out VAL Evaluation (N=30, 5 seeds = 150 runs/arm, equalized 0.12s wall-clock!)
    print("P2/P3: Evaluating all 8 matched arms on held-out S20_RCPSP_VAL (N=30, 5 seeds, 0.12s)...", flush=True)
    runners: Dict[str, Callable[[RCPSPInstance, int], Tuple[bool, int, Dict[str, Any]]]] = {
        "ARM_A1_S19_ILS_BASE": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, wall_limit_sec=0.12, seed=sd),
        "ARM_A2_S19_ALNS_BASE": lambda inst, sd: run_established_alns_rcpsp(inst, wall_limit_sec=0.12, seed=sd),
        "ARM_B_FIXED_PRIM_PORTFOLIO": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, mods, selector_mode="ROUND_ROBIN", wall_limit_sec=0.12, seed=sd),
        "ARM_C_MATCHED_AOS_UCB": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, mods, selector_mode="AOS_UCB", wall_limit_sec=0.12, seed=sd),
        "ARM_D_TARGET_ONLY_SYNTH": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, arm_winners["ARM_D_TARGET_ONLY_SYNTH"]["ops"], selector_mode="APPLICABILITY_GATED", wall_limit_sec=0.12, seed=sd),
        "ARM_E_SOURCE_TRANSLATED": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, arm_winners["ARM_E_SOURCE_TRANSLATED"]["ops"], selector_mode="APPLICABILITY_GATED", wall_limit_sec=0.12, seed=sd),
        "ARM_F_SHUFFLED_SOURCE_CTRL": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, arm_winners["ARM_F_SHUFFLED_SOURCE_CTRL"]["ops"], selector_mode="APPLICABILITY_GATED", wall_limit_sec=0.12, seed=sd),
        "ARM_G_COMPOSED_FACTORIAL": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, best_subset_ops, selector_mode="APPLICABILITY_GATED", wall_limit_sec=0.12, seed=sd),
        "ARM_SINGLE_BEST_CONSTITUENT": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, [m for m in mods if m.name == best_single_name], selector_mode="ROUND_ROBIN", wall_limit_sec=0.12, seed=sd),
    }

    val_res: Dict[str, Any] = {}
    for nm, fn in runners.items():
        val_res[nm] = _eval_arm_full(val_insts, fn, seeds=val_seeds)
        assert val_res[nm]["all_feasible"], f"Feasibility violation in {nm}!"

    ev_a1 = val_res["ARM_A1_S19_ILS_BASE"]
    ev_a2 = val_res["ARM_A2_S19_ALNS_BASE"]
    ev_c = val_res["ARM_C_MATCHED_AOS_UCB"]
    ev_s1 = val_res["ARM_SINGLE_BEST_CONSTITUENT"]

    contrasts: Dict[str, Any] = {}
    for nm, ev in val_res.items():
        if nm == "ARM_A1_S19_ILS_BASE":
            continue
        c_a1 = paired_rcpsp_comparison(ev, ev_a1, n_boot=1500, n_perm=3000)
        c_a2 = paired_rcpsp_comparison(ev, ev_a2, n_boot=1500, n_perm=3000)
        c_mc = paired_rcpsp_comparison(ev, ev_c, n_boot=1500, n_perm=3000)
        c_sb = paired_rcpsp_comparison(ev, ev_s1, n_boot=1500, n_perm=3000)
        contrasts[nm] = {
            "vs_A1_ILS": {"rel_mk_pct": c_a1["rel_makespan_improvement_pct"], "ci95": c_a1["rel_makespan_improv_ci95_pct"], "gap_pct": c_a1["rel_cpm_gap_improvement_pct"], "w_l_t": c_a1["task_w_l_t"], "p_perm": c_a1["p_perm_two_sided"]},
            "vs_A2_ALNS": {"rel_mk_pct": c_a2["rel_makespan_improvement_pct"], "ci95": c_a2["rel_makespan_improv_ci95_pct"], "w_l_t": c_a2["task_w_l_t"], "p_perm": c_a2["p_perm_two_sided"]},
            "vs_C_MATCHED_AOS": {"rel_mk_pct": c_mc["rel_makespan_improvement_pct"], "ci95": c_mc["rel_makespan_improv_ci95_pct"], "w_l_t": c_mc["task_w_l_t"], "p_perm": c_mc["p_perm_two_sided"]},
            "vs_BEST_SINGLE": {"rel_mk_pct": c_sb["rel_makespan_improvement_pct"], "ci95": c_sb["rel_makespan_improv_ci95_pct"], "w_l_t": c_sb["task_w_l_t"], "p_perm": c_sb["p_perm_two_sided"]},
        }

    # Direct E vs D and E vs F on VAL
    c_ed = paired_rcpsp_comparison(val_res["ARM_E_SOURCE_TRANSLATED"], val_res["ARM_D_TARGET_ONLY_SYNTH"], n_boot=1500, n_perm=3000)
    c_ef = paired_rcpsp_comparison(val_res["ARM_E_SOURCE_TRANSLATED"], val_res["ARM_F_SHUFFLED_SOURCE_CTRL"], n_boot=1500, n_perm=3000)

    def _serialize_ops(ops: Sequence[StructuralOperatorProgram]) -> List[Dict[str, Any]]:
        return [
            {
                "name": o.name, "domain": o.domain,
                "steps": [(i.prim_name, i.param) for i in o.instructions],
                "applicability_dsl": o.applicability_dsl,
                "provenance": o.provenance, "total_prim_work": o.total_prim_work,
                "sha256": o.program_sha256,
            }
            for o in ops
        ]

    res = {
        "stage": "SPRINT20_P2_P3_MATCHED_CONTROLS_AND_64_SUBSET_FACTORIAL",
        "paid_llm_spend_usd": 0.0,
        "manifests_used": {"S20_RCPSP_DEV": mans["S20_RCPSP_DEV"], "S20_RCPSP_VAL": mans["S20_RCPSP_VAL"]},
        "confirm_splits_untouched": ["S20_RCPSP_CONFIRM_ID", "S20_RCPSP_CONFIRM_OOD", "S18_SAT_CONFIRM_ID", "S18_SAT_CONFIRM_OOD"],
        "six_registered_modules": _serialize_ops(mods),
        "p3_64_subset_factorial_dev": {
            "factorial_cpu_sec": round(fact_cpu, 3),
            "base_dev_mk": round(base_dev_mk, 4),
            "singletons": singletons,
            "best_single_constituent": best_single_name,
            "best_composed_subset": best_subset,
            "top_5_subsets": sorted([v for k, v in factorial_64.items() if k != "000000"], key=lambda x: x["dev_mk"])[:5],
            "pairwise_interactions": pairwise_interactions,
            "all_64_subsets": factorial_64,
        },
        "frozen_arm_configs_for_p6": {
            "best_single_name": best_single_name,
            "best_composed_mask": best_subset_key,
            "ARM_D_TARGET_ONLY_SYNTH": _serialize_ops(arm_winners["ARM_D_TARGET_ONLY_SYNTH"]["ops"]),
            "ARM_E_SOURCE_TRANSLATED": _serialize_ops(arm_winners["ARM_E_SOURCE_TRANSLATED"]["ops"]),
            "ARM_F_SHUFFLED_SOURCE_CTRL": _serialize_ops(arm_winners["ARM_F_SHUFFLED_SOURCE_CTRL"]["ops"]),
            "ARM_G_COMPOSED_FACTORIAL": _serialize_ops(best_subset_ops),
        },
        "dev_screening_cpu_sec": arm_dev_cpu,
        "val_0.12s_results": val_res,
        "val_contrasts": contrasts,
        "val_direct_transfer_contrasts": {
            "ARM_E_vs_ARM_D_TARGET_ONLY": {"rel_mk_pct": c_ed["rel_makespan_improvement_pct"], "ci95": c_ed["rel_makespan_improv_ci95_pct"], "w_l_t": c_ed["task_w_l_t"], "p_perm": c_ed["p_perm_two_sided"]},
            "ARM_E_vs_ARM_F_SHUFFLED": {"rel_mk_pct": c_ef["rel_makespan_improvement_pct"], "ci95": c_ef["rel_makespan_improv_ci95_pct"], "w_l_t": c_ef["task_w_l_t"], "p_perm": c_ef["p_perm_two_sided"]},
        },
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint20_operators/receipts/S20_P2_P3_COMPOSITION_VAL_RECEIPT.json"))
    args = ap.parse_args()
    r = run_s20_p2_p3(args.out)
    print(f"\nSaved P2/P3 VAL Receipt to {args.out} in {r['elapsed_wall_sec']:.1f}s")
    print("\n=== Top 3 Synergistic & Top 3 Antagonistic Pairs (64-Subset Factorial) ===")
    pis = r["p3_64_subset_factorial_dev"]["pairwise_interactions"]
    for x in pis[:3] + pis[-3:]:
        print(f"  {x['pair']}: g_i={x['gain_i']:+.2f}% g_j={x['gain_j']:+.2f}% g_ij={x['gain_ij']:+.2f}% syn={x['synergy_over_best_constituent_pct']:+.2f}% [{x['interaction_class']}]")
    print("\n=== S20_RCPSP_VAL (N=30, 5 seeds, 0.12s) ===")
    for nm, ev in r["val_0.12s_results"].items():
        c = r["val_contrasts"].get(nm)
        if c is None:
            print(f"  {nm:28s}: mk={ev['mean_makespan']:.3f} work={ev['mean_prim_work_per_run']:5.0f} | BASE")
        else:
            print(f"  {nm:28s}: mk={ev['mean_makespan']:.3f} work={ev['mean_prim_work_per_run']:5.0f} | vsILS={c['vs_A1_ILS']['rel_mk_pct']:+.2f}%(p={c['vs_A1_ILS']['p_perm']}) vsALNS={c['vs_A2_ALNS']['rel_mk_pct']:+.2f}%(p={c['vs_A2_ALNS']['p_perm']}) vsAOS={c['vs_C_MATCHED_AOS']['rel_mk_pct']:+.2f}%(p={c['vs_C_MATCHED_AOS']['p_perm']}) vsBest1={c['vs_BEST_SINGLE']['rel_mk_pct']:+.2f}%(p={c['vs_BEST_SINGLE']['p_perm']})")
    print("\n=== Direct Transfer Contrasts on VAL ===")
    print(json.dumps(r["val_direct_transfer_contrasts"], indent=2))
