"""Sprint 18 P3 — Controlled 5-Arm Deterministic Cumulative Plasticity Factorial ($0.00 Stage 0 Spend).

Compares FIVE arms across K = 6 INDEPENDENT seeded lineages x 3 successive discovery cycles (S0 -> S1 -> S2 -> S3)
under STRICTLY MATCHED TOTAL CPU BUDGETS (explicitly deducting observation-generation CPU cost from each
cycle's search budget!):
  - `ARM_A_MEMORYLESS_FRESH`   : Memoryless (resets executable to S0, no prior catalog) + Fresh observations
  - `ARM_B_ACCUMULATED_FROZEN` : Accumulated executable knowledge + Frozen S0 observations (0 refresh cost!)
  - `ARM_C_ACCUMULATED_FRESH`  : Accumulated executable knowledge (no plasticity decay/pruning) + Fresh obs
  - `ARM_D_ADAPTIVE_FRESH`     : Adaptive Knowledge Plasticity (decay/prune/revive/compress) + Adaptive fresh obs
  - `ARM_R_RESET_EXPLANATORY`  : Reset-lineage control — retains explanatory memory & fresh obs, resets executable to S0

Statistical Discipline:
  - Every arm comparison uses INDEPENDENT LINEAGES (`N = 6` lineages/arm, `924` exact permutations) as the
    sole unit of statistical inference — NEVER pooling dependent cycles within a lineage!
  - Evaluates all 30 lineages on fresh `S18_SAT_VAL` (`0.12s` + fixed `20k` flips) with zero touch to CONFIRM splits.
"""
from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_benchmarks import SATInstance
from comp_sprint17_composition.s17_deterministic_discovery import _screen_on_dev
from comp_sprint17_composition.s17_ekg import build_frozen_s17_ekg
from comp_sprint17_composition.s17_expression_dsl import DSLValidationError, compile_dsl_expression
from comp_sprint17_composition.s17_modular_solver import (
    DEFAULT_BASE_NOISE,
    HOOK_SCHEMAS,
    ResidualHookBundle,
    evaluate_solver_suite,
    run_modular_sat_solver,
)
from comp_sprint18_plasticity.s18_adaptive_observatory import (
    AdaptiveTransitionObservatory,
    OBS_HOOKS,
)
from comp_sprint18_plasticity.s18_benchmarks import build_s18_sat_suites
from comp_sprint18_plasticity.s18_knowledge_plasticity import PlasticKnowledgeGraph
from comp_sprint18_plasticity.s18_p0_closure import exact_mann_whitney_u, exact_two_sample_permutation_p

P3_ARMS = (
    "ARM_A_MEMORYLESS_FRESH",
    "ARM_B_ACCUMULATED_FROZEN",
    "ARM_C_ACCUMULATED_FRESH",
    "ARM_D_ADAPTIVE_FRESH",
    "ARM_R_RESET_EXPLANATORY",
)


# ---------------------------------------------------------------------------
# Observation-Guided Deterministic DSL Candidate Generator (Seeded per Lineage)
# ---------------------------------------------------------------------------

def _propose_deterministic_candidates(
    rng: random.Random,
    *,
    obs_top_weights: Mapping[str, Sequence[Tuple[str, float]]],
    base_hooks: Mapping[str, str],
    tried_fingerprints: set[Tuple[Tuple[str, str], ...]],
    good_explanations: Sequence[Tuple[str, str]],
    max_candidates: int,
    allow_pruning: bool,
) -> List[Tuple[str, Dict[str, str]]]:
    """Generate deterministic + observation-guided DSL hook perturbations from `base_hooks`."""
    # Build per-hook candidate pool grounded in observation weights + compact templates
    pool: Dict[str, List[str]] = {
        "tie_break": [
            "flip_age + 10.0 * make_cnt",
            "(-100.0 * flip_count) + flip_age",
            "sdiv(flip_age, 1.0 + flip_count)",
            "100.0 * clause_weight_gain + flip_age",
        ],
        "exploration_schedule": [
            "clamp(0.22 + 0.0025 * stag_steps, 0.2, 0.6)",
            "clamp(0.25 + 0.6 * inv1p(unsat_count), 0.2, 0.65)",
            "clamp(0.45 - 0.1 * (max_break - min_break), 0.15, 0.6)",
            "ite(stag_steps > 50.0, 0.50, 0.24)",
            "0.25",
            "0.35",
        ],
        "clause_weight": [
            "stag_steps >= 40.0",
            "stag_steps >= 60.0",
            "stag_steps >= 100.0",
            "stag_steps >= 40.0 and unsat_count <= 10.0",
        ],
        "restart_policy": [
            "steps_since_restart >= 1200.0",
            "steps_since_restart >= 1500.0",
            "steps_since_restart >= 2200.0",
            "stag_steps >= 600.0",
            "unsat_gap >= 3.0 and unsat_count >= 10.0",
            "unsat_gap >= 3.0 and weight_bumps == 0.0",
        ],
        "multi_step_escape": [
            "(2.0 * net_gain) + log1p_pos(flip_age)",
            "(2.0 * clause_weight_gain) + log1p_pos(flip_age)",
            "0.0 - flip_count",
            "log1p_pos(flip_age) - 0.5 * flip_count",
            "(2.0 * make_cnt) - break_cnt + log1p_pos(flip_age)",
        ],
    }

    # Inject observation-synthesized linear DSL candidates from current observatory weights!
    for hname in OBS_HOOKS:
        ws = obs_top_weights.get(hname, ())
        if not ws:
            continue
        f0, w0 = ws[0]
        sign = 1.0 if w0 >= 0 else -1.0
        if hname in ("tie_break", "multi_step_escape") and f0 in HOOK_SCHEMAS[hname].input_types:
            expr = f"({sign * 2.0} * {f0}) + log1p_pos(flip_age)" if hname == "multi_step_escape" else f"({sign * 50.0} * {f0}) + flip_age"
            pool[hname].insert(0, expr)
        elif hname == "restart_policy" and f0 in HOOK_SCHEMAS[hname].input_types:
            op = ">=" if w0 >= 0 else "<="
            thr = 3.0 if "gap" in f0 else (10.0 if "unsat" in f0 else 1500.0)
            pool[hname].insert(0, f"({f0} {op} {thr}) and (steps_since_restart >= 500.0)")
        elif hname == "exploration_schedule" and f0 in HOOK_SCHEMAS[hname].input_types:
            pool[hname].insert(0, f"clamp(0.28 + ({round(sign * 0.05, 3)} * inv1p({f0})), 0.15, 0.60)")

    # Prioritize explanatory memory items if provided (without copying full executable unless base_hooks has them)
    for gh, gsrc in good_explanations:
        if gh in pool and gsrc not in pool[gh]:
            pool[gh].insert(0, gsrc)

    proposals: List[Tuple[str, Dict[str, str]]] = []
    seen_local: set[Tuple[Tuple[str, str], ...]] = set()

    def _add_prop(tag: str, hmap: Dict[str, str]) -> None:
        # Canonicalize all hooks
        canon: Dict[str, str] = {}
        for k, v in sorted(hmap.items()):
            try:
                ce = compile_dsl_expression(v, HOOK_SCHEMAS[k])
                canon[k] = ce.canonical_source
            except DSLValidationError:
                return
        key = tuple(sorted(canon.items()))
        if not canon or key in seen_local or key in tried_fingerprints:
            return
        seen_local.add(key)
        proposals.append((tag, canon))

    # 1. Plasticity pruning candidate (if allowed and >= 2 hooks active, test dropping each weak hook!)
    if allow_pruning and len(base_hooks) >= 2:
        for drop_h in sorted(base_hooks.keys()):
            pruned = {k: v for k, v in base_hooks.items() if k != drop_h}
            _add_prop(f"prune_{drop_h}", pruned)

    # 2. Explanatory-memory recombination (useful for Reset Control R and Adaptive D)
    if good_explanations:
        for gh, gsrc in good_explanations[:3]:
            h2 = dict(base_hooks)
            h2[gh] = gsrc
            _add_prop(f"mem_{gh}", h2)
        if len(good_explanations) >= 2:
            h_combo = dict(base_hooks)
            for gh, gsrc in good_explanations[:2]:
                h_combo[gh] = gsrc
            _add_prop("mem_combo2", h_combo)

    # 3. Single-slot additions / refinements sampled stochastically per lineage seed
    hook_order = list(OBS_HOOKS)
    rng.shuffle(hook_order)
    for h in hook_order:
        cands_h = list(pool[h])
        # Keep top observation-derived candidate first, shuffle remaining for lineage diversity
        head = cands_h[:1]
        tail = cands_h[1:]
        rng.shuffle(tail)
        for src in head + tail[:3]:
            h_new = dict(base_hooks)
            h_new[h] = src
            _add_prop(f"add_{h}", h_new)
            if len(proposals) >= max_candidates * 2:
                break

    # 4. Pairwise multi-hook proposal when base_hooks is empty (helps memoryless/reset explore 2-hook synergies)
    if not base_hooks:
        for _ in range(4):
            h1, h2 = rng.sample(list(OBS_HOOKS), 2)
            s1 = rng.choice(pool[h1][:3])
            s2 = rng.choice(pool[h2][:3])
            _add_prop(f"pair_{h1}_{h2}", {h1: s1, h2: s2})

    return proposals[:max_candidates]


def _screen_dev_flips(
    instances: Sequence[SATInstance],
    hooks_raw: Mapping[str, str],
    *,
    max_flips: int = 12000,
    seeds: Sequence[int] = (0, 1),
) -> Tuple[float, float]:
    """Deterministic penalized-flips (PAR-2 flips) screening on DEV (eliminates 0.05s Python jitter during search)."""
    bundle = (
        ResidualHookBundle.from_dsl_expressions(hooks_raw, base_noise=DEFAULT_BASE_NOISE)
        if hooks_raw
        else ResidualHookBundle(base_noise=DEFAULT_BASE_NOISE)
    )
    tot_p2_flips = 0.0
    tot_sol = 0
    tot_runs = 0
    for inst in instances:
        for sd in seeds:
            ok, m = run_modular_sat_solver(inst, hooks=bundle, max_flips=max_flips, wall_limit_sec=None, seed=sd)
            tot_sol += int(ok)
            tot_p2_flips += float(m["flips_used"]) if ok else float(2 * max_flips)
            tot_runs += 1
    return round(tot_p2_flips / max(1, tot_runs), 2), round(tot_sol / max(1, tot_runs), 4)

def _run_p3_single_lineage(
    *,
    arm: str,
    lineage_idx: int,
    dev_insts: Sequence[SATInstance],
    dev_manifest: str,
    dev_base_par2: float,
    dev_base_sr: float,
    n_cycles: int = 3,
    per_cycle_total_cpu_budget_sec: float = 3.2,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()
    arm_id = P3_ARMS.index(arm)
    lin_seed = 18300 + arm_id * 1000 + lineage_idx * 53
    rng = random.Random(lin_seed)

    ekg, ids = build_frozen_s17_ekg(base_noise=DEFAULT_BASE_NOISE)
    pkg = PlasticKnowledgeGraph(ekg, dormancy_threshold=0.25)

    obs_mode = {
        "ARM_A_MEMORYLESS_FRESH": "PARTIAL_REFRESH",
        "ARM_B_ACCUMULATED_FROZEN": "FROZEN_OBS",
        "ARM_C_ACCUMULATED_FRESH": "FULL_REFRESH",
        "ARM_D_ADAPTIVE_FRESH": "ADAPTIVE_REFRESH",
        "ARM_R_RESET_EXPLANATORY": "ADAPTIVE_REFRESH",
    }[arm]
    retain_exec = arm in ("ARM_B_ACCUMULATED_FROZEN", "ARM_C_ACCUMULATED_FRESH", "ARM_D_ADAPTIVE_FRESH")
    retain_memory = arm in ("ARM_B_ACCUMULATED_FROZEN", "ARM_C_ACCUMULATED_FRESH", "ARM_D_ADAPTIVE_FRESH", "ARM_R_RESET_EXPLANATORY")
    use_plasticity = arm in ("ARM_D_ADAPTIVE_FRESH", "ARM_R_RESET_EXPLANATORY")

    observatory = AdaptiveTransitionObservatory("barthel_3sat", dev_manifest, drift_threshold=0.07)
    obs_probe_insts = dev_insts[:10]

    # Frontier executable state S_t
    exec_hooks: Dict[str, str] = {}
    exec_par2 = dev_base_par2
    exec_sr = dev_base_sr

    # Best-ever discovered across the lineage (for fair final evaluation of memoryless/reset arms)
    best_ever_hooks: Dict[str, str] = {}
    best_ever_par2 = dev_base_par2
    best_ever_sr = dev_base_sr

    tried_fingerprints: set[Tuple[Tuple[str, str], ...]] = set()
    good_explanations: List[Tuple[str, str]] = []
    registered_hook_ids: Dict[Tuple[str, str], str] = {}

    tot_obs_cpu = 0.0
    tot_search_cpu = 0.0
    n_verified_impr = 0
    n_regressions = 0
    n_evals_total = 0
    n_reused_slots = 0
    n_reuse_opps = 0
    n_dormant_revivals = 0
    cycle_logs: List[Dict[str, Any]] = []

    for cyc in range(1, n_cycles + 1):
        cyc_c0 = time.process_time()

        # Working base for this cycle: retained frontier for B/C/D; reset to S_0 for A and Reset-Control R!
        cycle_base_hooks = dict(exec_hooks) if retain_exec else {}
        cycle_base_par2 = exec_par2 if retain_exec else dev_base_par2
        screen_insts = dev_insts[:16]
        cycle_screen_base_par2, _ = _screen_dev_flips(screen_insts, cycle_base_hooks, max_flips=12000, seeds=(0, 1))

        # 1. Observation step (charging exact CPU time against per_cycle_total_cpu_budget_sec!)
        snap, ov_drift, _ = observatory.observe(
            obs_probe_insts,
            cycle_base_hooks,
            mode=obs_mode,
            seed_base=lin_seed + cyc * 19,
            samples_per_inst=3,
        )
        obs_cpu = snap.observation_cpu_sec
        tot_obs_cpu += obs_cpu

        # 2. Plasticity context retrieval & dormant revival check (for D and R)
        active_explanations = list(good_explanations) if retain_memory else []
        if use_plasticity:
            has_w_reader = any("clause_weight" in v or "w_" in v for v in cycle_base_hooks.values())
            ctx = ["domain:sat", f"has_weight_reader:{has_w_reader}", "horizon:medium_long"]
            ret = pkg.retrieve_for_context(ctx, top_k=4, include_dormant_revivals=True)
            for item in ret:
                if item["revival_candidate"]:
                    pkg.revive_artifact(item["artifact_id"], reason=f"Context match in cycle {cyc}")
                    n_dormant_revivals += 1
                pair = (item["hook_name"], item["canonical_dsl"])
                if pair not in active_explanations:
                    active_explanations.insert(0, pair)

        # 3. Propose & screen candidates strictly within REMAINING CPU budget for this cycle!
        proposals = _propose_deterministic_candidates(
            rng,
            obs_top_weights=snap.hook_top_weights,
            base_hooks=cycle_base_hooks,
            tried_fingerprints=tried_fingerprints if retain_memory else set(),
            good_explanations=active_explanations,
            max_candidates=12,
            allow_pruning=use_plasticity,
        )

        cyc_best: Optional[Dict[str, Any]] = None
        cyc_evals = 0
        cyc_rejs = 0
        s_c0 = time.process_time()

        for tag, hmap in proposals:
            elapsed_cyc_cpu = (time.process_time() - cyc_c0)
            if elapsed_cyc_cpu >= per_cycle_total_cpu_budget_sec and cyc_evals >= 2:
                break
            tried_fingerprints.add(tuple(sorted(hmap.items())))
            p2_s, sr_s = _screen_dev_flips(screen_insts, hmap, max_flips=12000, seeds=(0, 1))
            cyc_evals += 1
            n_evals_total += 1
            gain_rel = (cycle_screen_base_par2 - p2_s) / max(1e-9, cycle_screen_base_par2)

            # Register / update plasticity metadata for each hook tested
            if retain_memory:
                for hk, dsl_s in hmap.items():
                    key_h = (hk, dsl_s)
                    if key_h not in registered_hook_ids:
                        preconds = ["has_weight_reader:True"] if hk == "clause_weight" else []
                        art = pkg.register_plastic_hook(
                            name=f"{arm}_L{lineage_idx}_c{cyc}_{hk}_{len(registered_hook_ids)}",
                            hook_name=hk,
                            dsl_source=dsl_s,
                            claim=f"Cycle {cyc} {tag}",
                            dependencies=[ids["AB"]],
                            activation_preconditions=preconds,
                        )
                        registered_hook_ids[key_h] = art.artifact_id
                    if use_plasticity:
                        pkg.update_relevance(
                            registered_hook_ids[key_h],
                            empirical_gain=gain_rel,
                            context_snapshot=["domain:sat", f"cycle:{cyc}"],
                        )

            if p2_s < cycle_screen_base_par2 - 1e-2:
                if cyc_best is None or p2_s < cyc_best["dev_par2_flips"]:
                    cyc_best = {"tag": tag, "hooks": hmap, "dev_par2_flips": p2_s, "dev_solve_rate": sr_s}
            else:
                cyc_rejs += 1
                n_regressions += 1

        search_cpu = round(time.process_time() - s_c0, 4)
        tot_search_cpu += search_cpu

        # Verify winning candidate on FULL S18_SAT_DEV (24 tasks, 3 seeds, 12k flips) before accepting into frontier!
        accepted = False
        if cyc_best is not None:
            full_p2, full_sr = _screen_dev_flips(dev_insts, cyc_best["hooks"], max_flips=12000, seeds=(0, 1, 2))
            if full_p2 < cycle_base_par2 - 1e-2:
                accepted = True
                n_verified_impr += 1
                if retain_exec and exec_hooks:
                    n_reuse_opps += len(exec_hooks)
                    for hk, prev_src in exec_hooks.items():
                        if cyc_best["hooks"].get(hk) == prev_src:
                            n_reused_slots += 1
                if retain_memory:
                    for hk, dsl_s in cyc_best["hooks"].items():
                        if (hk, dsl_s) not in good_explanations:
                            good_explanations.insert(0, (hk, dsl_s))
                if retain_exec:
                    exec_hooks = dict(cyc_best["hooks"])
                    exec_par2 = full_p2
                    exec_sr = full_sr
                if full_p2 < best_ever_par2 - 1e-5:
                    best_ever_hooks = dict(cyc_best["hooks"])
                    best_ever_par2 = full_p2
                    best_ever_sr = full_sr

        cycle_logs.append({
            "cycle": cyc,
            "obs_mode_taken": snap.refresh_mode,
            "overall_drift": ov_drift,
            "obs_cpu_sec": round(obs_cpu, 4),
            "search_cpu_sec": search_cpu,
            "candidates_evaluated": cyc_evals,
            "regressions_rejected": cyc_rejs,
            "accepted_improvement": accepted,
            "best_ever_dev_par2": round(best_ever_par2, 5),
            "best_ever_dev_sr": round(best_ever_sr, 4),
        })

    tot_cpu = round(time.process_time() - c0, 4)
    return {
        "lineage_id": f"{arm}_L{lineage_idx:02d}",
        "arm": arm,
        "lineage_seed": lin_seed,
        "total_cpu_sec": tot_cpu,
        "total_obs_cpu_sec": round(tot_obs_cpu, 4),
        "total_search_cpu_sec": round(tot_search_cpu, 4),
        "total_wall_sec": round(time.perf_counter() - t0, 4),
        "n_evals_total": n_evals_total,
        "n_verified_improvements": n_verified_impr,
        "n_regressions_rejected": n_regressions,
        "regression_rate": round(n_regressions / max(1, n_evals_total), 4),
        "discoveries_per_cpu_hour": round(n_verified_impr / max(1e-4, tot_cpu / 3600.0), 2),
        "knowledge_reuse_ratio": round(n_reused_slots / max(1, n_reuse_opps), 3) if n_reuse_opps > 0 else None,
        "dormant_revivals": n_dormant_revivals,
        "final_dev_par2_sec": round(best_ever_par2, 5),
        "final_dev_solve_rate": round(best_ever_sr, 4),
        "final_hooks_raw": dict(best_ever_hooks),
        "cycles": cycle_logs,
    }


def run_p3_offline_cumulative_factorial(
    out_path: Path,
    *,
    lineages_per_arm: int = 6,
    n_cycles: int = 3,
    val_seeds: Sequence[int] = (0, 1, 2, 3, 4),
) -> Dict[str, Any]:
    t_all = time.perf_counter()
    c_all = time.process_time()

    suites, mans = build_s18_sat_suites()
    dev_insts = suites["S18_SAT_DEV"]
    val_insts = suites["S18_SAT_VAL"]

    dev_base_par2, dev_base_sr = _screen_dev_flips(dev_insts, {}, max_flips=12000, seeds=(0, 1, 2))
    print(f"[P3 Offline DEV Base] FROZEN_AB (12k flips): sol={dev_base_sr*100:.1f}% PAR2_flips={dev_base_par2:.1f}", flush=True)

    all_lineages: List[Dict[str, Any]] = []
    for arm in P3_ARMS:
        for l_idx in range(1, lineages_per_arm + 1):
            lin = _run_p3_single_lineage(
                arm=arm,
                lineage_idx=l_idx,
                dev_insts=dev_insts,
                dev_manifest=mans["S18_SAT_DEV"],
                dev_base_par2=dev_base_par2,
                dev_base_sr=dev_base_sr,
                n_cycles=n_cycles,
                per_cycle_total_cpu_budget_sec=3.5,
            )
            all_lineages.append(lin)
        arm_lins = [x for x in all_lineages if x["arm"] == arm]
        m_dev = sum(x["final_dev_par2_sec"] for x in arm_lins) / len(arm_lins)
        m_imp = sum(x["n_verified_improvements"] for x in arm_lins) / len(arm_lins)
        m_obs = sum(x["total_obs_cpu_sec"] for x in arm_lins) / len(arm_lins)
        print(f"  [P3 {arm:26s}] K={len(arm_lins)} mean_impr={m_imp:.2f} mean_obs_cpu={m_obs:.2f}s mean_DEV_PAR2={m_dev:.4f}s", flush=True)

    # Evaluate ALL 30 independent lineages on held-out `S18_SAT_VAL` (`0.12s`, `5` seeds = `150` runs!)
    val_ab_12 = evaluate_solver_suite(
        val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=None, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=val_seeds
    )
    # Cache identical canonical hook sets on VAL to avoid redundant deterministic runs while scoring EVERY lineage identically
    val_cache: Dict[Tuple[Tuple[str, str], ...], Dict[str, Any]] = {(): val_ab_12}
    for lin in all_lineages:
        key = tuple(sorted(lin["final_hooks_raw"].items()))
        if key not in val_cache:
            b = ResidualHookBundle.from_dsl_expressions(lin["final_hooks_raw"], base_noise=DEFAULT_BASE_NOISE)
            val_cache[key] = evaluate_solver_suite(
                val_insts, lambda inst, sd, _b=b: run_modular_sat_solver(inst, hooks=_b, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=val_seeds
            )
        ev12 = val_cache[key]
        lin["val_012s_par2"] = ev12["par2_sec"]
        lin["val_012s_sol"] = ev12["solve_rate"]
        lin["val_rel_par2_improv_vs_ab_pct"] = round(((val_ab_12["par2_sec"] - ev12["par2_sec"]) / max(1e-9, val_ab_12["par2_sec"])) * 100.0, 2)

    # Independent Lineage-Level Arm Summaries & Exact Permutation Contrasts (N = 6 vs N = 6!)
    arm_summaries: Dict[str, Any] = {}
    by_arm: Dict[str, List[Dict[str, Any]]] = {}
    for arm in P3_ARMS:
        lins = [x for x in all_lineages if x["arm"] == arm]
        by_arm[arm] = lins
        arm_summaries[arm] = {
            "n_independent_lineages": len(lins),
            "mean_verified_improvements": round(sum(x["n_verified_improvements"] for x in lins) / len(lins), 3),
            "mean_discoveries_per_cpu_hour": round(sum(x["discoveries_per_cpu_hour"] for x in lins) / len(lins), 1),
            "mean_obs_cpu_sec": round(sum(x["total_obs_cpu_sec"] for x in lins) / len(lins), 3),
            "mean_total_cpu_sec": round(sum(x["total_cpu_sec"] for x in lins) / len(lins), 3),
            "mean_regression_rate": round(sum(x["regression_rate"] for x in lins) / len(lins), 4),
            "total_dormant_revivals": sum(x["dormant_revivals"] for x in lins),
            "mean_final_dev_par2": round(sum(x["final_dev_par2_sec"] for x in lins) / len(lins), 5),
            "mean_val_012s_par2": round(sum(x["val_012s_par2"] for x in lins) / len(lins), 5),
            "mean_val_012s_sol": round(sum(x["val_012s_sol"] for x in lins) / len(lins), 4),
            "mean_val_rel_improv_pct": round(sum(x["val_rel_par2_improv_vs_ab_pct"] for x in lins) / len(lins), 2),
            "lineage_val_par2_list": [x["val_012s_par2"] for x in lins],
            "best_lineage_id": min(lins, key=lambda x: x["final_dev_par2_sec"])["lineage_id"],
        }

    # Pre-registered Independent Lineage-Level Contrasts (N = 6 vs N = 6, 924 exact permutations!)
    contrasts: Dict[str, Any] = {}
    for label, a_name, b_name in (
        ("D_vs_A_adaptive_vs_memoryless", "ARM_D_ADAPTIVE_FRESH", "ARM_A_MEMORYLESS_FRESH"),
        ("D_vs_B_adaptive_vs_frozen_obs", "ARM_D_ADAPTIVE_FRESH", "ARM_B_ACCUMULATED_FROZEN"),
        ("D_vs_C_adaptive_vs_accum_fresh", "ARM_D_ADAPTIVE_FRESH", "ARM_C_ACCUMULATED_FRESH"),
        ("D_vs_R_exec_vs_reset_explanatory", "ARM_D_ADAPTIVE_FRESH", "ARM_R_RESET_EXPLANATORY"),
        ("C_vs_B_fresh_vs_frozen_obs", "ARM_C_ACCUMULATED_FRESH", "ARM_B_ACCUMULATED_FROZEN"),
    ):
        contrasts[label] = {
            "val_012s_par2_perm": exact_two_sample_permutation_p(
                [x["val_012s_par2"] for x in by_arm[a_name]],
                [x["val_012s_par2"] for x in by_arm[b_name]],
            ),
            "val_012s_par2_mw": exact_mann_whitney_u(
                [x["val_012s_par2"] for x in by_arm[a_name]],
                [x["val_012s_par2"] for x in by_arm[b_name]],
            ),
            "discoveries_per_cpu_hr_perm": exact_two_sample_permutation_p(
                [x["discoveries_per_cpu_hour"] for x in by_arm[a_name]],
                [x["discoveries_per_cpu_hour"] for x in by_arm[b_name]],
            ),
        }

    result = {
        "stage": "SPRINT18_P3_OFFLINE_DETERMINISTIC_CUMULATIVE_FACTORIAL",
        "paid_llm_spend_usd": 0.0,
        "s18_sat_dev_manifest": mans["S18_SAT_DEV"],
        "s18_sat_val_manifest": mans["S18_SAT_VAL"],
        "confirm_splits_untouched": ["S18_SAT_CONFIRM_ID", "S18_SAT_CONFIRM_OOD"],
        "val_frozen_ab_012s": {"par2_sec": val_ab_12["par2_sec"], "solve_rate": val_ab_12["solve_rate"]},
        "arm_summaries": arm_summaries,
        "independent_lineage_contrasts": contrasts,
        "all_lineages": all_lineages,
        "elapsed_wall_sec": round(time.perf_counter() - t_all, 3),
        "elapsed_cpu_sec": round(time.process_time() - c_all, 3),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint18_plasticity/receipts/S18_P3_OFFLINE_FACTORIAL_RECEIPT.json"))
    ap.add_argument("--lineages-per-arm", type=int, default=6)
    args = ap.parse_args()
    res = run_p3_offline_cumulative_factorial(args.out, lineages_per_arm=args.lineages_per_arm)
    print(f"\nSaved S18 P3 Offline Factorial Receipt to {args.out} in {res['elapsed_wall_sec']:.1f}s")
    print(f"FROZEN_AB S18_SAT_VAL 0.12s: PAR2={res['val_frozen_ab_012s']['par2_sec']:.4f}s sol={res['val_frozen_ab_012s']['solve_rate']*100:.1f}%")
    for arm, s in res["arm_summaries"].items():
        print(
            f"  {arm:26s}: impr={s['mean_verified_improvements']:.2f} disc/cpu-hr={s['mean_discoveries_per_cpu_hour']:5.1f} | "
            f"VAL 0.12s={s['mean_val_012s_par2']:.4f}s ({s['mean_val_012s_sol']*100:.1f}%, {s['mean_val_rel_improv_pct']:+.2f}%) | obs={s['mean_obs_cpu_sec']:.2f}s"
        )
    print("\n=== Independent Lineage-Level Permutation Contrasts (N=6 vs N=6) ===")
    for k, v in res["independent_lineage_contrasts"].items():
        p1 = v["val_012s_par2_perm"]
        p2 = v["discoveries_per_cpu_hr_perm"]
        print(f"  {k:34s}: VAL PAR2 diff={p1['mean_diff_a_minus_b']:+.5f}s (p={p1['exact_two_sided_p']:.4f}) | disc/hr diff={p2['mean_diff_a_minus_b']:+.1f} (p={p2['exact_two_sided_p']:.4f})")
