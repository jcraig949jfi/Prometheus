"""Sprint 19 P4 — Controlled 7-Arm Structural Knowledge Transfer Experiment (DEV Selection + VAL Evaluation).

Implements and compares all 7 mandated arms under matched target-domain search spaces, observables,
screening budgets, and equalized execution budgets (including observable extraction & hook evaluation):

  - ARM_A_NATIVE_BASE         : Frozen strong native ILS_LFT_FBI baseline (`base_perturb_rate = 0.15`)
  - ARM_B_CONST_TUNED         : Best constant-tuned native ILS_LFT_FBI (`p in [0.06..0.45]`, DEV-selected)
  - ARM_C_ESTABLISHED_ADAPTIVE: Strongest established native adaptive heuristic from literature
                                (best of `ESTABLISHED_AOS_UCB_RCPSP` and `ESTABLISHED_ALNS_RCPSP` on DEV)
  - ARM_D_LITERAL_TRANSFER    : Literal Sprint 18 SAT rule transfer (uncalibrated polarity, fixed 30-iter restart)
  - ARM_E_CONTEXT_TRANSLATION : Context-sensitive abstract knowledge transfer (16 P3 local-correspondence SKOs)
  - ARM_F_SHUFFLED_IRRELEVANT : Shuffled / polarity-corrupted / irrelevant knowledge control (matched 16 DEV evals)
  - ARM_G_TARGET_ONLY_16      : Target-only deterministic DSL discovery with ZERO source knowledge (matched 16 evals)
  - ARM_G_TARGET_ONLY_32      : Target-only discovery at 2x target budget (32 evals, sample-efficiency curve)

Evaluates all frozen DEV-selected arm winners on held-out `S19_RCPSP_VAL` (N=30, 5 seeds = 150 runs/arm,
0.10s wall-clock with anytime traces at 0.02s / 0.05s / 0.10s), measures negative-transfer rates,
computational overhead, reversible hook ablations of Arm E, and accounts separately for source
acquisition, translation, and target screening CPU costs.

STRICT CUSTODY: NEVER touches `S19_RCPSP_CONFIRM_ID`, `S19_RCPSP_CONFIRM_OOD`, or `S18_SAT_CONFIRM_*`!
"""
from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint18_plasticity.s18_rcpsp_domain import evaluate_rcpsp_suite, paired_rcpsp_comparison
from comp_sprint19_translation.s19_benchmarks import build_s19_rcpsp_suites
from comp_sprint19_translation.s19_dsl_vm import compile_dsl_to_vm
from comp_sprint19_translation.s19_structural_knowledge import synthesize_translated_rcpsp_candidates
from comp_sprint19_translation.s19_structural_observables import (
    S19_RCPSP_HOOK_SCHEMAS,
    S19RCPSPHookBundle,
    run_established_alns_rcpsp,
    run_established_aos_ucb_rcpsp,
    run_structural_rcpsp_solver,
)


def _eval_candidate_dev(
    insts: Sequence[RCPSPInstance],
    hooks: Optional[Mapping[str, str]],
    *,
    base_perturb_rate: float = 0.15,
    wall_limit_sec: float = 0.05,
    seeds: Sequence[int] = (0, 1),
) -> Tuple[float, float]:
    """Quick deterministic DEV screener returning (mean_makespan, cpu_sec)."""
    c0 = time.process_time()
    bundle = S19RCPSPHookBundle.from_dsl_expressions(hooks) if hooks else None
    mks: List[int] = []
    for inst in insts:
        for sd in seeds:
            ok, mk, _ = run_structural_rcpsp_solver(
                inst, hooks=bundle, base_perturb_rate=base_perturb_rate, wall_limit_sec=wall_limit_sec, seed=sd
            )
            assert ok
            mks.append(mk)
    return sum(mks) / len(mks), time.process_time() - c0


def _build_arm_f_shuffled_pool() -> List[Dict[str, Any]]:
    """16 shuffled / polarity-corrupted / irrelevant-feature hook candidates (exact same budget as Arm E)."""
    p_shuf = [
        ("F_SHUF_1", "ite(prec_density >= 0.05, clamp(0.16 - 0.12 * structure_preservation + 0.04 * marginal_improvement, 0.05, 0.42), 0.12)"),
        ("F_SHUF_2", "clamp(0.10 + 0.08 * inv1p(constraint_pressure) + 0.05 * min(marginal_improvement, 2.0), 0.05, 0.40)"),
        ("F_SHUF_3", "ite(neighborhood_mobility <= 0.40, 0.35, clamp(0.08 + 0.02 * inv1p(norm_stagnation), 0.05, 0.25))"),
        ("F_SHUF_4", "clamp(0.20 - 0.10 * resource_load_peak + 0.06 * inv1p(stag_iters), 0.05, 0.42)"),
    ]
    rst_shuf = "(marginal_improvement >= 0.5) and (iters_since_restart >= 25.0)"
    acc_shuf = "ite(marginal_improvement >= 0.3, 0.04, 0.0)"
    swp_shuf = "(u_bot_w - v_bot_w) + 0.5 * (v_slack - u_slack)"  # inverted criticality

    pool: List[Dict[str, Any]] = []
    for lbl, pdsl in p_shuf:
        pool.append({"label": lbl, "hooks": {"s19_perturb_strength": pdsl}})
        pool.append({"label": f"{lbl}+ACC", "hooks": {"s19_perturb_strength": pdsl, "s19_accept_margin": acc_shuf}})
        pool.append({"label": f"{lbl}+RST", "hooks": {"s19_perturb_strength": pdsl, "s19_restart_gate": rst_shuf}})
        pool.append({"label": f"{lbl}+ACC+SWP", "hooks": {"s19_perturb_strength": pdsl, "s19_accept_margin": acc_shuf, "s19_swap_selector": swp_shuf}})
    # Validate all via P1 VM compiler
    for item in pool:
        for hn, dsl in item["hooks"].items():
            compile_dsl_to_vm(dsl, S19_RCPSP_HOOK_SCHEMAS[hn])
    assert len(pool) == 16
    return pool


def _build_arm_g_target_only_pool() -> List[Dict[str, Any]]:
    """32 deterministic target-only grammar candidates (ZERO source knowledge; pure RCPSP DSL search)."""
    rng = random.Random(20261204_77)
    p_vars = ["constraint_pressure", "resource_load_peak", "cpm_gap_ratio", "norm_stagnation",
              "neighborhood_mobility", "structure_preservation", "marginal_improvement", "structural_criticality"]
    p_consts = [0.06, 0.12, 0.18, 0.24, 0.30, 0.36]
    coeffs = [-0.15, -0.08, 0.08, 0.15, 0.22]

    pool: List[Dict[str, Any]] = []
    seen = set()
    # Deterministic grammar search: linear/clamped/conditional expressions over native RCPSP observables
    while len(pool) < 32:
        c0 = rng.choice(p_consts)
        v1 = rng.choice(p_vars)
        a1 = rng.choice(coeffs)
        v2 = rng.choice(p_vars)
        a2 = rng.choice(coeffs)
        kind = len(pool) % 4
        if kind == 0:
            pdsl = f"clamp({c0} + ({a1} * {v1}), 0.04, 0.46)"
            hooks = {"s19_perturb_strength": pdsl}
        elif kind == 1:
            pdsl = f"clamp({c0} + ({a1} * {v1}) + ({a2} * inv1p({v2})), 0.04, 0.46)"
            hooks = {"s19_perturb_strength": pdsl}
        elif kind == 2:
            pdsl = f"clamp({c0} + ({a1} * {v1}), 0.04, 0.46)"
            acc_v = rng.choice(["norm_stagnation", "constraint_pressure", "structure_preservation"])
            acc_th = rng.choice([0.3, 0.6, 1.0])
            acc_m = rng.choice([0.015, 0.03, 0.05])
            hooks = {"s19_perturb_strength": pdsl, "s19_accept_margin": f"ite({acc_v} >= {acc_th}, {acc_m}, 0.0)"}
        else:
            pdsl = f"clamp({c0} + ({a1} * {v1}), 0.04, 0.46)"
            swp_c = rng.choice([
                "(v_bot_w - u_bot_w)",
                "(u_slack - v_slack)",
                "(v_delay - u_delay)",
                "(v_bot_w - u_bot_w) + 0.5 * (u_slack - v_slack)",
            ])
            hooks = {"s19_perturb_strength": pdsl, "s19_swap_selector": swp_c}
        sig = json.dumps(hooks, sort_keys=True)
        if sig in seen:
            continue
        seen.add(sig)
        for hn, dsl in hooks.items():
            compile_dsl_to_vm(dsl, S19_RCPSP_HOOK_SCHEMAS[hn])
        pool.append({"label": f"G_TARGET_CAND_{len(pool):02d}", "hooks": hooks})
    return pool


def _evaluate_arm_val_with_anytime(
    insts: Sequence[RCPSPInstance],
    runner: Callable[[RCPSPInstance, int], Tuple[bool, int, Dict[str, Any]]],
    *,
    seeds: Sequence[int] = (0, 1, 2, 3, 4),
    checkpoints: Sequence[float] = (0.02, 0.05, 0.10),
) -> Dict[str, Any]:
    """Evaluate arm on VAL with full anytime curve, overhead accounting, and exact feasibility check."""
    per_task_mk: Dict[str, float] = {}
    per_task_gap: Dict[str, float] = {}
    cp_sums = {cp: 0.0 for cp in checkpoints}
    n_runs = 0
    tot_wall = 0.0
    tot_cpu = 0.0
    tot_obs = 0.0
    tot_iters = 0
    tot_hooks = 0
    all_feas = True

    for inst in insts:
        t_mks: List[int] = []
        for sd in seeds:
            ok, mk, m = runner(inst, sd)
            if not ok:
                all_feas = False
            t_mks.append(mk)
            tot_wall += float(m.get("wall_sec", 0.0))
            tot_cpu += float(m.get("cpu_sec", 0.0))
            tot_obs += float(m.get("obs_extract_sec", 0.0))
            tot_iters += int(m.get("iters_used", 0))
            tot_hooks += int(m.get("hook_calls", 0))
            trace = m.get("anytime_trace", [(0.0, mk)])
            for cp in checkpoints:
                val_at_cp = trace[0][1]
                for ts, bmk in trace:
                    if ts <= cp + 1e-6:
                        val_at_cp = bmk
                    else:
                        break
                cp_sums[cp] += val_at_cp
            n_runs += 1
        mean_t = sum(t_mks) / len(t_mks)
        per_task_mk[inst.task_id] = mean_t
        per_task_gap[inst.task_id] = mean_t - inst.critical_path_lb

    mean_mk = sum(per_task_mk.values()) / len(per_task_mk)
    mean_gap = sum(per_task_gap.values()) / len(per_task_gap)
    anytime_means = {f"{cp:.2f}s": round(cp_sums[cp] / max(1, n_runs), 3) for cp in checkpoints}
    # Anytime AUC (trapezoidal mean makespan across checkpoints — lower is better)
    anytime_auc = round(sum(cp_sums[cp] / max(1, n_runs) for cp in checkpoints) / len(checkpoints), 3)

    return {
        "mean_makespan": round(mean_mk, 4),
        "mean_gap_above_cpm": round(mean_gap, 4),
        "all_feasible": all_feas,
        "anytime_makespan": anytime_means,
        "anytime_mean_mk": anytime_auc,
        "total_wall_sec": round(tot_wall, 4),
        "total_cpu_sec": round(tot_cpu, 4),
        "obs_extract_cpu_sec": round(tot_obs, 4),
        "obs_overhead_pct": round(100.0 * tot_obs / max(1e-9, tot_wall), 2),
        "iters_per_cpu_sec": round(tot_iters / max(1e-9, tot_cpu), 1),
        "mean_iters_per_run": round(tot_iters / max(1, n_runs), 1),
        "mean_hook_calls_per_run": round(tot_hooks / max(1, n_runs), 1),
        "per_task_makespan": per_task_mk,
        "per_task_gap": per_task_gap,
    }


def run_s19_p4_experiment(
    out_path: Path,
    p2_receipt_path: Path,
    *,
    val_seeds: Sequence[int] = (0, 1, 2, 3, 4),
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    p2 = json.loads(p2_receipt_path.read_text(encoding="utf-8"))
    s19_rc, mans = build_s19_rcpsp_suites()
    dev_insts = s19_rc["S19_RCPSP_DEV"]
    val_insts = s19_rc["S19_RCPSP_VAL"]

    # 1. DEV Screening & Selection (Strictly DEV-only, metered target evaluations!)
    print("P4 DEV screening Arms B, C, E (16), F (16), G (16 & 32)...", flush=True)
    dev_base_mk, _ = _eval_candidate_dev(dev_insts, None, base_perturb_rate=0.15)

    # Arm B: constant scalar sweep on DEV (9 values)
    b_sweep: List[Dict[str, Any]] = []
    b_cpu = 0.0
    for p_val in (0.06, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45):
        mk, cs = _eval_candidate_dev(dev_insts, None, base_perturb_rate=p_val)
        b_cpu += cs
        b_sweep.append({"p_perturb": p_val, "dev_mk": round(mk, 4)})
    best_b = min(b_sweep, key=lambda x: x["dev_mk"])
    arm_b_p = float(best_b["p_perturb"])

    # Arm C: select strongest established adaptive literature heuristic on DEV
    c_dev_res = {}
    for cname, rfn in (("ESTABLISHED_AOS_UCB_RCPSP", run_established_aos_ucb_rcpsp), ("ESTABLISHED_ALNS_RCPSP", run_established_alns_rcpsp)):
        mks = []
        for inst in dev_insts:
            for sd in (0, 1):
                ok, mk, _ = rfn(inst, wall_limit_sec=0.05, seed=sd)
                assert ok
                mks.append(mk)
        c_dev_res[cname] = round(sum(mks) / len(mks), 4)
    best_c_name = min(c_dev_res, key=lambda k: c_dev_res[k])
    best_c_fn = run_established_alns_rcpsp if best_c_name == "ESTABLISHED_ALNS_RCPSP" else run_established_aos_ucb_rcpsp

    # Arm D: literal Sprint 18 SAT transfer rule (0 target tuning evals — literal copy!)
    arm_d_hooks = {
        "s19_perturb_strength": "clamp((0.08 + (0.006 * stag_iters)), 0.06, 0.38)",
        "s19_restart_gate": "(iters_since_restart >= 30.0)",
        "s19_swap_selector": "(log1p_pos(swap_age) - (0.5 * swap_count))",
    }

    # Arm E: 16 P3 context-sensitive translated candidates
    e_pool, sko_store, e_compile_sec = synthesize_translated_rcpsp_candidates(
        p2, source_acquisition_cpu_sec=float(p2["elapsed_wall_sec"])
    )
    e_trace: List[Dict[str, Any]] = []
    e_screen_cpu = 0.0
    e_best_so_far = 1e18
    e_curve: Dict[int, float] = {}
    for idx, item in enumerate(e_pool, 1):
        mk, cs = _eval_candidate_dev(dev_insts, item["hooks"])
        e_screen_cpu += cs
        if mk < e_best_so_far:
            e_best_so_far = mk
        if idx in (4, 8, 12, 16):
            e_curve[idx] = round(e_best_so_far, 4)
        e_trace.append({"eval_idx": idx, "label": item["label"], "dev_mk": round(mk, 4), "hooks": item["hooks"], "sko_ids": item["sko_ids"]})
    best_e = min(e_trace, key=lambda x: x["dev_mk"])

    # Arm F: 16 shuffled / irrelevant candidates (matched DEV budget)
    f_pool = _build_arm_f_shuffled_pool()
    f_trace: List[Dict[str, Any]] = []
    f_screen_cpu = 0.0
    for idx, item in enumerate(f_pool, 1):
        mk, cs = _eval_candidate_dev(dev_insts, item["hooks"])
        f_screen_cpu += cs
        f_trace.append({"eval_idx": idx, "label": item["label"], "dev_mk": round(mk, 4), "hooks": item["hooks"]})
    best_f = min(f_trace, key=lambda x: x["dev_mk"])

    # Arm G: 32 target-only deterministic DSL candidates (track BOTH matched-16 and full-32!)
    g_pool = _build_arm_g_target_only_pool()
    g_trace: List[Dict[str, Any]] = []
    g_screen_cpu_16 = 0.0
    g_screen_cpu_32 = 0.0
    g_best_so_far = 1e18
    g_curve: Dict[int, float] = {}
    for idx, item in enumerate(g_pool, 1):
        mk, cs = _eval_candidate_dev(dev_insts, item["hooks"])
        g_screen_cpu_32 += cs
        if idx <= 16:
            g_screen_cpu_16 += cs
        if mk < g_best_so_far:
            g_best_so_far = mk
        if idx in (4, 8, 12, 16, 24, 32):
            g_curve[idx] = round(g_best_so_far, 4)
        g_trace.append({"eval_idx": idx, "label": item["label"], "dev_mk": round(mk, 4), "hooks": item["hooks"]})
    best_g16 = min(g_trace[:16], key=lambda x: x["dev_mk"])
    best_g32 = min(g_trace, key=lambda x: x["dev_mk"])

    print(
        f"DEV winners: Base={dev_base_mk:.2f} | B(p={arm_b_p})={best_b['dev_mk']:.2f} | C({best_c_name})={c_dev_res[best_c_name]:.2f} "
        f"| E({best_e['label']})={best_e['dev_mk']:.2f} | F={best_f['dev_mk']:.2f} | G16={best_g16['dev_mk']:.2f} | G32={best_g32['dev_mk']:.2f}",
        flush=True,
    )

    # 2. Held-Out Evaluation on S19_RCPSP_VAL (N=30, 5 seeds = 150 runs/arm, 0.10s equalized wall-clock!)
    print("Evaluating all 7+1 frozen DEV winners on S19_RCPSP_VAL (N=30, 5 seeds, 0.10s)...", flush=True)
    b_d = S19RCPSPHookBundle.from_dsl_expressions(arm_d_hooks)
    b_e = S19RCPSPHookBundle.from_dsl_expressions(best_e["hooks"])
    b_f = S19RCPSPHookBundle.from_dsl_expressions(best_f["hooks"])
    b_g16 = S19RCPSPHookBundle.from_dsl_expressions(best_g16["hooks"])
    b_g32 = S19RCPSPHookBundle.from_dsl_expressions(best_g32["hooks"])

    arm_runners: Dict[str, Callable[[RCPSPInstance, int], Tuple[bool, int, Dict[str, Any]]]] = {
        "ARM_A_NATIVE_BASE": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, wall_limit_sec=0.10, seed=sd, record_anytime=True),
        "ARM_B_CONST_TUNED": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=arm_b_p, wall_limit_sec=0.10, seed=sd, record_anytime=True),
        "ARM_C_ESTABLISHED_ADAPTIVE": lambda inst, sd: best_c_fn(inst, wall_limit_sec=0.10, seed=sd, record_anytime=True),
        "ARM_C2_ESTABLISHED_AOS_UCB": lambda inst, sd: run_established_aos_ucb_rcpsp(inst, wall_limit_sec=0.10, seed=sd, record_anytime=True),
        "ARM_D_LITERAL_TRANSFER": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_d, base_perturb_rate=0.15, wall_limit_sec=0.10, seed=sd, record_anytime=True),
        "ARM_E_CONTEXT_TRANSLATION": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_e, base_perturb_rate=0.15, wall_limit_sec=0.10, seed=sd, record_anytime=True),
        "ARM_F_SHUFFLED_IRRELEVANT": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_f, base_perturb_rate=0.15, wall_limit_sec=0.10, seed=sd, record_anytime=True),
        "ARM_G_TARGET_ONLY_16": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_g16, base_perturb_rate=0.15, wall_limit_sec=0.10, seed=sd, record_anytime=True),
        "ARM_G_TARGET_ONLY_32": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_g32, base_perturb_rate=0.15, wall_limit_sec=0.10, seed=sd, record_anytime=True),
    }

    val_results: Dict[str, Any] = {}
    for aname, rfn in arm_runners.items():
        val_results[aname] = _evaluate_arm_val_with_anytime(val_insts, rfn, seeds=val_seeds)
        assert val_results[aname]["all_feasible"], f"Feasibility violation in {aname}!"

    # Compute paired contrasts vs ARM_A and key cross-arm contrasts for ARM_E
    ev_a = val_results["ARM_A_NATIVE_BASE"]
    ev_e = val_results["ARM_E_CONTEXT_TRANSLATION"]

    vs_arm_a: Dict[str, Any] = {}
    for aname, ev in val_results.items():
        if aname == "ARM_A_NATIVE_BASE":
            continue
        c = paired_rcpsp_comparison(ev, ev_a, n_boot=1500, n_perm=3000)
        neg_rate = round(c["task_w_l_t"][1] / float(len(val_insts)), 4)
        vs_arm_a[aname] = {
            "rel_makespan_improvement_pct": c["rel_makespan_improvement_pct"],
            "ci95_pct": c["rel_makespan_improv_ci95_pct"],
            "rel_cpm_gap_improvement_pct": c["rel_cpm_gap_improvement_pct"],
            "task_w_l_t": c["task_w_l_t"],
            "negative_transfer_rate": neg_rate,
            "p_perm": c["p_perm_two_sided"],
        }

    arm_e_head_to_head: Dict[str, Any] = {}
    for comp_name in ("ARM_B_CONST_TUNED", "ARM_C_ESTABLISHED_ADAPTIVE", "ARM_C2_ESTABLISHED_AOS_UCB",
                      "ARM_D_LITERAL_TRANSFER", "ARM_F_SHUFFLED_IRRELEVANT", "ARM_G_TARGET_ONLY_16", "ARM_G_TARGET_ONLY_32"):
        c = paired_rcpsp_comparison(ev_e, val_results[comp_name], n_boot=1500, n_perm=3000)
        arm_e_head_to_head[f"ARM_E_vs_{comp_name}"] = {
            "rel_makespan_improvement_pct": c["rel_makespan_improvement_pct"],
            "ci95_pct": c["rel_makespan_improv_ci95_pct"],
            "task_w_l_t": c["task_w_l_t"],
            "p_perm": c["p_perm_two_sided"],
        }

    # 3. Reversible Ablations & Provenance Attribution of ARM_E Winner on VAL (fixed 60 iters for exact attribution)
    e_hooks = dict(best_e["hooks"])
    ablation_e: Dict[str, Any] = {}
    # Bit-for-bit empty-bundle recovery check on val_insts[0]
    _, mk_n, m_n = run_structural_rcpsp_solver(val_insts[0], hooks=None, max_iters=50, wall_limit_sec=None, seed=0)
    _, mk_emp, m_emp = run_structural_rcpsp_solver(val_insts[0], hooks=S19RCPSPHookBundle(), max_iters=50, wall_limit_sec=None, seed=0)
    exact_removal_ok = (mk_n == mk_emp) and (m_n["best_starts"] == m_emp["best_starts"])
    assert exact_removal_ok

    ev_e_fixed = evaluate_rcpsp_suite(
        val_insts, lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_e, max_iters=60, wall_limit_sec=None, seed=sd),
        seeds=(0, 1, 2), n_boot=500,
    )
    ev_a_fixed = evaluate_rcpsp_suite(
        val_insts, lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, max_iters=60, wall_limit_sec=None, seed=sd),
        seeds=(0, 1, 2), n_boot=500,
    )
    ablation_e["exact_removal_verified"] = exact_removal_ok
    ablation_e["full_arm_e_fixed_60_mk"] = ev_e_fixed["mean_makespan"]
    ablation_e["base_arm_a_fixed_60_mk"] = ev_a_fixed["mean_makespan"]
    ablation_e["leave_one_hook_out"] = {}
    for h_drop in sorted(e_hooks.keys()):
        rem_h = {k: v for k, v in e_hooks.items() if k != h_drop}
        b_rem = S19RCPSPHookBundle.from_dsl_expressions(rem_h) if rem_h else None
        ev_rem = evaluate_rcpsp_suite(
            val_insts, lambda inst, sd, _b=b_rem: run_structural_rcpsp_solver(inst, hooks=_b, max_iters=60, wall_limit_sec=None, seed=sd),
            seeds=(0, 1, 2), n_boot=500,
        )
        c_drop = paired_rcpsp_comparison(ev_e_fixed, ev_rem, n_boot=800, n_perm=1500)
        ablation_e["leave_one_hook_out"][f"drop_{h_drop}"] = {
            "remaining_hooks": sorted(rem_h.keys()),
            "mean_makespan_without_hook": ev_rem["mean_makespan"],
            "marginal_contribution_of_hook_pct": c_drop["rel_makespan_improvement_pct"],
            "p_perm": c_drop["p_perm_two_sided"],
        }

    res = {
        "stage": "SPRINT19_P4_CONTROLLED_7_ARM_TRANSFER_EXPERIMENT",
        "paid_llm_spend_usd": 0.0,
        "s19_rcpsp_manifests_used": {"S19_RCPSP_DEV": mans["S19_RCPSP_DEV"], "S19_RCPSP_VAL": mans["S19_RCPSP_VAL"]},
        "confirm_splits_untouched": ["S19_RCPSP_CONFIRM_ID", "S19_RCPSP_CONFIRM_OOD", "S18_SAT_CONFIRM_ID", "S18_SAT_CONFIRM_OOD"],
        "selected_arm_configs_frozen_for_p6": {
            "ARM_A_NATIVE_BASE": {"base_perturb_rate": 0.15, "hooks": {}},
            "ARM_B_CONST_TUNED": {"base_perturb_rate": arm_b_p, "hooks": {}},
            "ARM_C_ESTABLISHED_ADAPTIVE": {"algorithm": best_c_name, "provenance": "ESTABLISHED_LITERATURE_HUMAN_CONTROL"},
            "ARM_D_LITERAL_TRANSFER": {"hooks": arm_d_hooks, "provenance": "LITERAL_S18_SAT_RULE_COPY"},
            "ARM_E_CONTEXT_TRANSLATION": {"label": best_e["label"], "hooks": best_e["hooks"], "sko_ids": best_e["sko_ids"], "provenance": "P3_LOCAL_CORRESPONDENCE_TRANSLATION"},
            "ARM_F_SHUFFLED_IRRELEVANT": {"label": best_f["label"], "hooks": best_f["hooks"], "provenance": "SHUFFLED_CORRUPTED_CONTROL"},
            "ARM_G_TARGET_ONLY_16": {"label": best_g16["label"], "hooks": best_g16["hooks"], "provenance": "TARGET_ONLY_DSL_SEARCH_16"},
            "ARM_G_TARGET_ONLY_32": {"label": best_g32["label"], "hooks": best_g32["hooks"], "provenance": "TARGET_ONLY_DSL_SEARCH_32"},
        },
        "separate_cost_accounting": {
            "source_acquisition_cpu_sec": float(p2["elapsed_wall_sec"]),
            "p3_translation_compile_sec": e_compile_sec,
            "arm_b_dev_tuning_cpu_sec": round(b_cpu, 3),
            "arm_e_target_dev_screening_cpu_sec_16_evals": round(e_screen_cpu, 3),
            "arm_f_target_dev_screening_cpu_sec_16_evals": round(f_screen_cpu, 3),
            "arm_g_target_dev_screening_cpu_sec_16_evals": round(g_screen_cpu_16, 3),
            "arm_g_target_dev_screening_cpu_sec_32_evals": round(g_screen_cpu_32, 3),
        },
        "dev_sample_efficiency_curves": {
            "dev_base_mk": round(dev_base_mk, 4),
            "arm_b_sweep": b_sweep,
            "arm_c_dev_comparison": c_dev_res,
            "arm_e_best_mk_by_evals": e_curve,
            "arm_g_best_mk_by_evals": g_curve,
        },
        "val_0.10s_results": val_results,
        "val_contrasts_vs_arm_a": vs_arm_a,
        "val_arm_e_head_to_head": arm_e_head_to_head,
        "arm_e_reversible_ablations": ablation_e,
        "p3_sko_store": sko_store.to_dict(),
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint19_translation/receipts/S19_P4_TRANSFER_VAL_RECEIPT.json"))
    ap.add_argument("--p2", type=Path, default=Path(r"C:\Users\jcrai\.gemini\antigravity-cli\brain\0504bf4a-bea6-4a5e-a975-bebf56220986\scratch\S19_P2_OBSERVABILITY_RECEIPT.json"))
    args = ap.parse_args()
    r = run_s19_p4_experiment(args.out, args.p2)
    print(f"\nSaved P4 Transfer VAL Receipt to {args.out} in {r['elapsed_wall_sec']:.1f}s ($0.00 spend)")
    print("\n=== S19_RCPSP_VAL (N=30, 5 seeds, 0.10s) ===")
    for nm, ev in r["val_0.10s_results"].items():
        c = r["val_contrasts_vs_arm_a"].get(nm)
        cstr = "BASE" if c is None else f"{c['rel_makespan_improvement_pct']:+.3f}% CI={c['ci95_pct']} W/L/T={c['task_w_l_t']} neg={c['negative_transfer_rate']:.2f} p={c['p_perm']}"
        print(f"  {nm:28s}: mk={ev['mean_makespan']:.3f} auc={ev['anytime_mean_mk']:.3f} obs={ev['obs_overhead_pct']:4.1f}% | {cstr}")
    print("\n=== ARM E Head-to-Head on VAL ===")
    for k, v in r["val_arm_e_head_to_head"].items():
        print(f"  {k:40s}: {v['rel_makespan_improvement_pct']:+.3f}% CI={v['ci95_pct']} W/L/T={v['task_w_l_t']} p={v['p_perm']}")
    print("\n=== ARM E Reversible Leave-One-Hook-Out Ablation ===")
    print(json.dumps(r["arm_e_reversible_ablations"], indent=2))
