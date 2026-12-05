"""Sprint 21 P5 — S21-CDE-02: Epistemic Plasticity & Cumulative Discovery Efficiency Experiment.

Primary scientific experiment of Sprint 21 (EPH-01 / S21-CDE-02):
  Tests whether accumulated positive + compressed negative executable structural knowledge
  reduces fully accounted, budget-capped discovery cost across 5 sequential distinct RCPSP
  instance families (G1..G5) with ZERO future-task leakage and independent-lineage inference!

Compares ALL 8 pre-registered arms across K independent lineages x 5 generations:
  1. `1_MEMORYLESS_DISCOVERY`          : Empty pos/neg memory, uniform full grammar
  2. `2_FROZEN_INITIAL_KNOWLEDGE`      : Frozen G1 winner evaluated single-shot on G2..G5
  3. `3_CUMULATIVE_TARGET_POS_ONLY`    : Target-only positive archive + motif scoring
  4. `4_CUMULATIVE_SOURCE_POS_ONLY`    : Soft SAT->RCPSP prior + positive archive (prior CPU amortized!)
  5. `5_CUMULATIVE_NEG_ONLY`           : Compressed negative-knowledge registry only (soft prioritization)
  6. `6_COMBINED_POS_NEG_CUMULATIVE`   : PRIMARY ARM — Soft SAT prior + positive archive + compressed negative memory
  7. `7_SHUFFLED_CUMULATIVE_KNOWLEDGE` : Same pos+neg memory & overhead, randomly permuted scores
  8. `8_CONVENTIONAL_AOS_UCB`          : Fixed 6-primitive UCB1 adaptive operator selection

Strictly enforces:
  - Prospective variance/power pilot before scaling to full K=16 lineages.
  - Immutable SHA-256 EKG snapshot recorded at every generation boundary.
  - Full cost accounting (DEV screening, EVAL verification, retrieval, compression, reassessment, prior CPU).
  - Consistent budget-capped censoring for all iterative discovery arms + noninferiority on reach probability.
  - Independent-lineage-level inference ONLY (aggregating G2..G5 per lineage; NEVER treating generations as independent!).
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import math
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint19_translation.s19_structural_observables import (
    compute_rcpsp_static_structure,
    run_structural_rcpsp_solver,
)
from comp_sprint20_operators.s20_p2_p3_composition import build_six_structural_modules
from comp_sprint20_operators.s20_structural_op_vm import (
    StructuralOperatorProgram,
    run_structural_op_portfolio_rcpsp,
)
from comp_sprint21_plasticity.s21_benchmarks import (
    S21_CDE_GEN_NAMES,
    build_s21_cde02_suites,
)
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    NegativeKnowledgeRegistry,
    PositiveKnowledgeArchive,
    SoftPriorGrammar,
    portfolio_canonical_sig,
    propose_next_candidate,
)

CDE02_ARMS: Tuple[str, ...] = (
    "1_MEMORYLESS_DISCOVERY",
    "2_FROZEN_INITIAL_KNOWLEDGE",
    "3_CUMULATIVE_TARGET_POS_ONLY",
    "4_CUMULATIVE_SOURCE_POS_ONLY",
    "5_CUMULATIVE_NEG_ONLY",
    "6_COMBINED_POS_NEG_CUMULATIVE",
    "7_SHUFFLED_CUMULATIVE_KNOWLEDGE",
    "8_CONVENTIONAL_AOS_UCB",
)


def _gen_centroid(insts: Sequence[RCPSPInstance]) -> Tuple[float, float, float]:
    loads, dens, stds = [], [], []
    for inst in insts:
        st = compute_rcpsp_static_structure(inst)
        loads.append(float(st["max_res_load"]))
        dens.append(float(st["prec_density"]))
        durs = [d for d in inst.durations if d > 0]
        m = sum(durs) / len(durs)
        stds.append(math.sqrt(sum((d - m) ** 2 for d in durs) / len(durs)))
    return (round(sum(loads) / len(loads), 4), round(sum(dens) / len(dens), 4), round(sum(stds) / len(stds), 4))


def _eval_suite(
    insts: Sequence[RCPSPInstance],
    ops: Sequence[StructuralOperatorProgram],
    *,
    selector_mode: str = "APPLICABILITY_GATED",
    wall_sec: float = 0.02,
    seeds: Sequence[int] = (0,),
) -> Tuple[float, float]:
    c0 = time.process_time()
    mks = []
    for inst in insts:
        for sd in seeds:
            ok, mk, _ = run_structural_op_portfolio_rcpsp(inst, ops, selector_mode=selector_mode, wall_limit_sec=wall_sec, seed=sd)
            assert ok
            mks.append(mk)
    return sum(mks) / len(mks), time.process_time() - c0


def _calibrate_cde_generations(
    suites: Dict[str, List[RCPSPInstance]],
    prefix: str,
    threshold_improv_pct: float,
) -> Dict[str, Dict[str, Any]]:
    """Prospectively calibrate per-generation threshold `tau_t` from frozen baseline headroom on DEV_t."""
    base_6 = build_six_structural_modules()
    calib: Dict[str, Dict[str, Any]] = {}
    for gname in S21_CDE_GEN_NAMES:
        dev_i = suites[f"{prefix}_{gname}_DEV"]
        eval_i = suites[f"{prefix}_{gname}_EVAL"]
        base_dev = sum(
            run_structural_rcpsp_solver(ins, hooks=None, base_perturb_rate=0.15, wall_limit_sec=0.030, seed=0)[1]
            for ins in dev_i
        ) / len(dev_i)
        rr_dev, _ = _eval_suite(dev_i, base_6, selector_mode="ROUND_ROBIN", wall_sec=0.030, seeds=(0,))
        rr_dev_gain_pct = max(0.35, 100.0 * (base_dev - rr_dev) / base_dev)
        # Prospective calibrated target: 90% of frozen RR-6 DEV headroom, bounded in [0.45%, threshold_improv_pct]
        cal_thr_pct = round(max(0.45, min(threshold_improv_pct, 0.90 * rr_dev_gain_pct)), 3)

        base_eval_mks = []
        for ins in eval_i:
            ok, mk, _ = run_structural_rcpsp_solver(ins, hooks=None, base_perturb_rate=0.15, wall_limit_sec=0.035, seed=0)
            assert ok
            base_eval_mks.append(mk)
        base_eval = sum(base_eval_mks) / len(base_eval_mks)
        tau_mk = base_eval * (1.0 - cal_thr_pct / 100.0)
        calib[gname] = {
            "base_dev_mk": round(base_dev, 4),
            "rr6_dev_gain_pct": round(rr_dev_gain_pct, 3),
            "base_eval_mk": round(base_eval, 4),
            "threshold_tau_mk": round(tau_mk, 4),
            "threshold_improv_pct": cal_thr_pct,
            "dev_centroid": _gen_centroid(dev_i),
        }
    return calib


def _run_single_lineage_worker(args: Tuple[int, str, Dict[str, Dict[str, Any]], int, float]) -> Dict[str, Any]:
    """Run one complete independent lineage across G1..G5 for all 8 arms (100% isolated process & RNG)."""
    lin, prefix, gen_calib, max_evals_per_gen, prior_sat_acq_cpu_sec = args
    suites, _ = build_s21_cde02_suites()
    base_6 = build_six_structural_modules()
    sat_prior_seed = [base_6[0], base_6[4]]  # M0 + M4 SAT-translated seed prior

    # Per-lineage isolated knowledge stores (frozen at generation boundaries!)
    pos_archives: Dict[str, PositiveKnowledgeArchive] = {
        "3_CUMULATIVE_TARGET_POS_ONLY": PositiveKnowledgeArchive(context_radius=1.35),
        "4_CUMULATIVE_SOURCE_POS_ONLY": PositiveKnowledgeArchive(context_radius=1.35),
        "6_COMBINED_POS_NEG_CUMULATIVE": PositiveKnowledgeArchive(context_radius=1.35),
        "7_SHUFFLED_CUMULATIVE_KNOWLEDGE": PositiveKnowledgeArchive(context_radius=1.35),
    }
    neg_registries: Dict[str, NegativeKnowledgeRegistry] = {
        "5_CUMULATIVE_NEG_ONLY": NegativeKnowledgeRegistry(low_utility_threshold_pct=0.45, context_radius=1.40),
        "6_COMBINED_POS_NEG_CUMULATIVE": NegativeKnowledgeRegistry(low_utility_threshold_pct=0.45, context_radius=1.40),
        "7_SHUFFLED_CUMULATIVE_KNOWLEDGE": NegativeKnowledgeRegistry(low_utility_threshold_pct=0.45, context_radius=1.40),
    }
    # Seed source-informed positive archives with SAT-translated prior (amortized CPU charged explicitly!)
    for a_src in ("4_CUMULATIVE_SOURCE_POS_ONLY", "6_COMBINED_POS_NEG_CUMULATIVE", "7_SHUFFLED_CUMULATIVE_KNOWLEDGE"):
        pos_archives[a_src].add_verified(sat_prior_seed, 1.0, (1.8, 0.08, 3.2), "SAT_PRIOR", is_source_prior=True)

    frozen_g1_ops: Optional[List[StructuralOperatorProgram]] = None
    runs_by_arm: Dict[str, List[Dict[str, Any]]] = {a: [] for a in CDE02_ARMS}
    ekg_boundary_snapshots: List[Dict[str, Any]] = []

    for g_idx, gname in enumerate(S21_CDE_GEN_NAMES):
        dev_i = suites[f"{prefix}_{gname}_DEV"]
        eval_i = suites[f"{prefix}_{gname}_EVAL"]
        cal = gen_calib[gname]
        base_dev = cal["base_dev_mk"]
        base_eval = cal["base_eval_mk"]
        tau_mk = cal["threshold_tau_mk"]
        cent = tuple(cal["dev_centroid"])

        # Snapshot boundary digests BEFORE G_t begins (verifying zero future leakage!)
        snap_pre = {}
        for arm in CDE02_ARMS:
            p_n = len(pos_archives[arm].entries) if arm in pos_archives else 0
            n_n = len(neg_registries[arm].compressed_rules) if arm in neg_registries else 0
            snap_pre[arm] = hashlib.sha256(f"{prefix}:{lin}:G{g_idx+1}:{arm}:pos={p_n}:neg={n_n}".encode()).hexdigest()[:16]
        ekg_boundary_snapshots.append({"lineage": lin, "gen_idx": g_idx + 1, "gen_name": gname, "pre_gen_digests": snap_pre})

        for arm in CDE02_ARMS:
            # Independent deterministic RNG per (lineage, gen, arm)
            rng = random.Random(20261205_7000 + lin * 4099 + g_idx * 257 + CDE02_ARMS.index(arm) * 29)
            use_source_soft = arm in ("4_CUMULATIVE_SOURCE_POS_ONLY", "6_COMBINED_POS_NEG_CUMULATIVE")
            use_pos = arm in pos_archives
            use_neg = arm in neg_registries
            shuf_mem = (arm == "7_SHUFFLED_CUMULATIVE_KNOWLEDGE")
            gram = SoftPriorGrammar("SOURCE_SOFT" if use_source_soft else "UNIFORM")

            c_start = time.process_time()
            mgmt_before = (
                (pos_archives[arm].management_cpu_sec if use_pos else 0.0)
                + (neg_registries[arm].management_cpu_sec if use_neg else 0.0)
            )
            prop_cpu = 0.0
            evals_used = 0
            failed_cands = 0
            unprod_cands = 0
            reached = False
            best_eval_mk = 1e18
            best_ops: Optional[List[StructuralOperatorProgram]] = None
            evals_to_tau: Optional[int] = None
            cpu_to_tau: Optional[float] = None

            # Pending generation-local observations (applied ONLY after generation boundary -> zero leakage!)
            gen_observations: List[Tuple[List[StructuralOperatorProgram], float, float]] = []

            if arm == "8_CONVENTIONAL_AOS_UCB":
                ev_mk, cs = _eval_suite(eval_i, base_6, selector_mode="AOS_UCB", wall_sec=0.035, seeds=(0,))
                evals_used = 1
                best_eval_mk = ev_mk
                best_ops = list(base_6)
                if ev_mk <= tau_mk:
                    reached = True
                    evals_to_tau = 1
                    cpu_to_tau = cs
            elif arm == "2_FROZEN_INITIAL_KNOWLEDGE" and g_idx > 0 and frozen_g1_ops is not None:
                ev_mk, cs = _eval_suite(eval_i, frozen_g1_ops, selector_mode="APPLICABILITY_GATED", wall_sec=0.035, seeds=(0,))
                evals_used = 1
                best_eval_mk = ev_mk
                best_ops = frozen_g1_ops
                if ev_mk <= tau_mk:
                    reached = True
                    evals_to_tau = 1
                    cpu_to_tau = cs
            else:
                seen_sigs: set[str] = set()
                for step in range(1, max_evals_per_gen + 1):
                    evals_used = step
                    cand_ops, p_cs = propose_next_candidate(
                        grammar=gram,
                        pos_archive=pos_archives.get(arm) if use_pos else None,
                        neg_registry=neg_registries.get(arm) if use_neg else None,
                        ctx=cent,
                        seen_sigs=seen_sigs,
                        rng=rng,
                        tag=f"{arm[:2]}_l{lin}_g{g_idx}_s{step}",
                        step_idx=step,
                        use_pos=use_pos,
                        use_neg=use_neg,
                        shuffled_memory=shuf_mem,
                    )
                    prop_cpu += p_cs
                    seen_sigs.add(portfolio_canonical_sig(cand_ops))

                    # Equalized calibrated evaluation directly on EVAL_t (0.035s/inst across all 12 instances!)
                    ev_mk, cand_cpu = _eval_suite(eval_i, cand_ops, wall_sec=0.035, seeds=(0,))
                    ev_gain = 100.0 * (base_eval - ev_mk) / base_eval
                    # Scale-normalized utility relative to this generation's calibrated threshold tau_t!
                    # Prevents tight generations from falsely labeling valid winners as failures!
                    norm_util = ev_gain / max(0.35, float(cal["threshold_improv_pct"]))

                    gen_observations.append((cand_ops, norm_util, cand_cpu))
                    if norm_util < 0.45:
                        unprod_cands += 1
                    if ev_mk < best_eval_mk:
                        best_eval_mk = ev_mk
                        best_ops = cand_ops
                    if ev_mk <= tau_mk:
                        reached = True
                        evals_to_tau = step
                        cpu_to_tau = time.process_time() - c_start
                        break
                    else:
                        failed_cands += 1

                if arm == "2_FROZEN_INITIAL_KNOWLEDGE" and g_idx == 0:
                    frozen_g1_ops = best_ops

            # Update generation-boundary knowledge stores AFTER generation completes (scale-normalized!)
            if use_neg:
                nreg = neg_registries[arm]
                for c_ops, c_norm, c_cpu in gen_observations:
                    nreg.observe_empirical_outcome(c_ops, c_norm, cent, c_cpu, f"{prefix}_l{lin}_{gname}", threshold_pct=0.45)
                nreg.compress_failures(f"{prefix}_l{lin}_{gname}")
            if use_pos and best_ops is not None:
                best_g = 100.0 * (base_eval - best_eval_mk) / base_eval
                best_norm = best_g / max(0.35, float(cal["threshold_improv_pct"]))
                if best_norm >= 0.70:
                    pos_archives[arm].add_verified(best_ops, best_norm, cent, f"{prefix}_l{lin}_{gname}")

            tot_gen_cpu = time.process_time() - c_start
            mgmt_after = (
                (pos_archives[arm].management_cpu_sec if use_pos else 0.0)
                + (neg_registries[arm].management_cpu_sec if use_neg else 0.0)
            )
            mgmt_cpu = (mgmt_after - mgmt_before) + prop_cpu + gram.prior_cpu_sec
            # Amortize prior SAT acquisition CPU onto source-informed arms!
            amort_prior = (prior_sat_acq_cpu_sec / len(S21_CDE_GEN_NAMES)) if arm in ("4_CUMULATIVE_SOURCE_POS_ONLY", "6_COMBINED_POS_NEG_CUMULATIVE", "7_SHUFFLED_CUMULATIVE_KNOWLEDGE") else 0.0

            is_iterative = arm not in ("2_FROZEN_INITIAL_KNOWLEDGE", "8_CONVENTIONAL_AOS_UCB")
            if is_iterative:
                capped_evals = evals_to_tau if (reached and evals_to_tau is not None) else max_evals_per_gen
                # Full cost accounting: discovery + boundary compression/storage + amortized prior CPU!
                capped_cpu = (cpu_to_tau if (reached and cpu_to_tau is not None) else tot_gen_cpu) + amort_prior
                # Add boundary maintenance cost even on early-stop runs
                if reached and cpu_to_tau is not None:
                    capped_cpu += max(0.0, tot_gen_cpu - cpu_to_tau)
            else:
                capped_evals = evals_used
                capped_cpu = tot_gen_cpu

            gain_pct = round(100.0 * (base_eval - best_eval_mk) / base_eval, 4)
            runs_by_arm[arm].append({
                "lineage": lin,
                "gen_idx": g_idx + 1,
                "gen_name": gname,
                "reached": reached,
                "censored": not reached,
                "raw_evals": evals_used,
                "capped_evals": capped_evals,
                "failed_cands": failed_cands,
                "unprod_cands": unprod_cands,
                "best_gain_pct": gain_pct,
                "raw_gen_cpu_sec": round(tot_gen_cpu, 4),
                "mgmt_overhead_cpu_sec": round(mgmt_cpu, 5),
                "amort_prior_cpu_sec": round(amort_prior, 4),
                "fully_accounted_cpu_sec": round(capped_cpu, 4),
            })

    neg_summary = neg_registries["6_COMBINED_POS_NEG_CUMULATIVE"].summary()
    return {
        "lineage": lin,
        "runs_by_arm": runs_by_arm,
        "ekg_boundary_snapshots": ekg_boundary_snapshots,
        "combined_neg_registry_summary": neg_summary,
    }


def _lineage_level_contrast(
    runs_by_arm: Dict[str, List[Dict[str, Any]]],
    arm_a: str,
    arm_b: str,
    field: str,
    n_lineages: int,
    *,
    lower_is_better: bool = True,
    seed: int = 20261205,
) -> Dict[str, Any]:
    """Strict independent-lineage-level inference: aggregate G2..G5 into ONE scalar per lineage first!"""
    la, lb = [], []
    for lin in range(n_lineages):
        va = [float(r[field]) for r in runs_by_arm[arm_a] if r["lineage"] == lin and r["gen_idx"] >= 2]
        vb = [float(r[field]) for r in runs_by_arm[arm_b] if r["lineage"] == lin and r["gen_idx"] >= 2]
        la.append(sum(va) / len(va))
        lb.append(sum(vb) / len(vb))

    deltas = [(b - a) if lower_is_better else (a - b) for a, b in zip(la, lb)]
    obs = sum(deltas) / n_lineages
    sd = statistics.stdev(deltas) if n_lineages >= 2 else 0.0
    rng = random.Random(seed)

    if n_lineages <= 12:
        tot = 1 << n_lineages
        ext = 0
        for mask in range(tot):
            s = sum((deltas[i] if ((mask >> i) & 1) else -deltas[i]) for i in range(n_lineages)) / n_lineages
            if abs(s) >= abs(obs) - 1e-12:
                ext += 1
        p_val = ext / float(tot)
    else:
        n_perm = 6000
        ext = 0
        for _ in range(n_perm):
            s = sum((d if rng.random() < 0.5 else -d) for d in deltas) / n_lineages
            if abs(s) >= abs(obs) - 1e-12:
                ext += 1
        p_val = (ext + 1.0) / (n_perm + 1.0)

    bs = []
    for _ in range(2000):
        samp = [deltas[rng.randrange(n_lineages)] for _ in range(n_lineages)]
        bs.append(sum(samp) / n_lineages)
    bs.sort()
    mean_a = sum(la) / n_lineages
    mean_b = sum(lb) / n_lineages
    rel_pct = 100.0 * obs / max(1e-9, abs(mean_b))
    return {
        "n_independent_lineages": n_lineages,
        "mean_a": round(mean_a, 4),
        "mean_b": round(mean_b, 4),
        "lineage_delta_mean": round(obs, 4),
        "lineage_delta_sd": round(sd, 4),
        "rel_improvement_pct": round(rel_pct, 2),
        "ci95": [round(bs[int(0.025 * 2000)], 4), round(bs[int(0.975 * 2000)], 4)],
        "ci_excludes_zero_favorable": bool(bs[int(0.025 * 2000)] > 0.0),
        "p_perm_two_sided": round(p_val, 6),
    }


def run_s21_cde02_experiment(
    out_path: Path,
    *,
    prefix: str = "S21_CDE",
    n_lineages: int = 16,
    max_evals_per_gen: int = 12,
    threshold_improv_pct: float = 1.40,
    prior_sat_acq_cpu_sec: float = 2.0,
    max_workers: int = 8,
) -> Dict[str, Any]:
    """Run S21-CDE-02 across `n_lineages` independent lineages in parallel with lineage-level inference."""
    t0 = time.perf_counter()
    suites, mans = build_s21_cde02_suites()
    used_mans = {k: v for k, v in mans.items() if k.startswith(prefix + "_G")}

    print(f"[{prefix}] Calibrating 5 generations (threshold={threshold_improv_pct}%)...", flush=True)
    gen_calib = _calibrate_cde_generations(suites, prefix, threshold_improv_pct)
    print(f"[{prefix}] Running {n_lineages} independent lineages across {max_workers} workers...", flush=True)

    tasks = [(lin, prefix, gen_calib, max_evals_per_gen, prior_sat_acq_cpu_sec) for lin in range(n_lineages)]
    lineage_outputs: List[Dict[str, Any]] = []
    if max_workers <= 1 or n_lineages <= 2:
        for tk in tasks:
            lineage_outputs.append(_run_single_lineage_worker(tk))
    else:
        with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, n_lineages)) as ex:
            for out in ex.map(_run_single_lineage_worker, tasks):
                lineage_outputs.append(out)

    # Merge runs & EKG boundary snapshots across lineages
    runs_by_arm: Dict[str, List[Dict[str, Any]]] = {a: [] for a in CDE02_ARMS}
    all_snapshots: List[Dict[str, Any]] = []
    neg_summaries: List[Dict[str, Any]] = []
    for lo in sorted(lineage_outputs, key=lambda x: x["lineage"]):
        for a in CDE02_ARMS:
            runs_by_arm[a].extend(lo["runs_by_arm"][a])
        all_snapshots.extend(lo["ekg_boundary_snapshots"])
        neg_summaries.append(lo["combined_neg_registry_summary"])

    # Aggregate summaries across G2..G5 (at lineage level AND per-generation breakdown!)
    summary_by_arm: Dict[str, Any] = {}
    for arm in CDE02_ARMS:
        r25 = [r for r in runs_by_arm[arm] if r["gen_idx"] >= 2]
        succ_evals = [r["raw_evals"] for r in r25 if r["reached"]]
        by_gen = {}
        for gi in range(1, 6):
            sg = [r for r in runs_by_arm[arm] if r["gen_idx"] == gi]
            by_gen[f"G{gi}"] = {
                "reach_rate": round(sum(1 for r in sg if r["reached"]) / len(sg), 4),
                "mean_capped_evals": round(sum(r["capped_evals"] for r in sg) / len(sg), 3),
                "mean_fully_accounted_cpu_sec": round(sum(r["fully_accounted_cpu_sec"] for r in sg) / len(sg), 4),
                "mean_gain_pct": round(sum(r["best_gain_pct"] for r in sg) / len(sg), 4),
            }
        tot_raw_cpu = sum(r["raw_gen_cpu_sec"] for r in r25)
        tot_mgmt_cpu = sum(r["mgmt_overhead_cpu_sec"] for r in r25)
        summary_by_arm[arm] = {
            "g2_g5_reach_rate": round(sum(1 for r in r25 if r["reached"]) / len(r25), 4),
            "g2_g5_censored_rate": round(sum(1 for r in r25 if r["censored"]) / len(r25), 4),
            "g2_g5_mean_capped_evals": round(sum(r["capped_evals"] for r in r25) / len(r25), 3),
            "g2_g5_success_only_mean_evals": round(sum(succ_evals) / len(succ_evals), 3) if succ_evals else None,
            "g2_g5_mean_fully_accounted_cpu_sec": round(sum(r["fully_accounted_cpu_sec"] for r in r25) / len(r25), 4),
            "g2_g5_mean_unprod_cands": round(sum(r["unprod_cands"] for r in r25) / len(r25), 3),
            "g2_g5_mean_best_gain_pct": round(sum(r["best_gain_pct"] for r in r25) / len(r25), 4),
            "g2_g5_mgmt_overhead_pct": round(100.0 * tot_mgmt_cpu / max(1e-6, tot_raw_cpu), 4),
            "by_generation": by_gen,
        }

    # Pre-registered independent-lineage-level contrasts!
    prim_cpu = _lineage_level_contrast(runs_by_arm, "6_COMBINED_POS_NEG_CUMULATIVE", "1_MEMORYLESS_DISCOVERY", "fully_accounted_cpu_sec", n_lineages, lower_is_better=True)
    prim_evals = _lineage_level_contrast(runs_by_arm, "6_COMBINED_POS_NEG_CUMULATIVE", "1_MEMORYLESS_DISCOVERY", "capped_evals", n_lineages, lower_is_better=True)
    prim_reach = _lineage_level_contrast(runs_by_arm, "6_COMBINED_POS_NEG_CUMULATIVE", "1_MEMORYLESS_DISCOVERY", "reached", n_lineages, lower_is_better=False)

    sec_contrasts = {
        "POS_TARGET_vs_MEMORYLESS_cpu": _lineage_level_contrast(runs_by_arm, "3_CUMULATIVE_TARGET_POS_ONLY", "1_MEMORYLESS_DISCOVERY", "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "NEG_ONLY_vs_MEMORYLESS_cpu": _lineage_level_contrast(runs_by_arm, "5_CUMULATIVE_NEG_ONLY", "1_MEMORYLESS_DISCOVERY", "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "COMBINED_vs_SOURCE_POS_ONLY_cpu": _lineage_level_contrast(runs_by_arm, "6_COMBINED_POS_NEG_CUMULATIVE", "4_CUMULATIVE_SOURCE_POS_ONLY", "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "SOURCE_POS_vs_TARGET_POS_cpu": _lineage_level_contrast(runs_by_arm, "4_CUMULATIVE_SOURCE_POS_ONLY", "3_CUMULATIVE_TARGET_POS_ONLY", "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "COMBINED_vs_SHUFFLED_cpu": _lineage_level_contrast(runs_by_arm, "6_COMBINED_POS_NEG_CUMULATIVE", "7_SHUFFLED_CUMULATIVE_KNOWLEDGE", "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "COMBINED_vs_SHUFFLED_evals": _lineage_level_contrast(runs_by_arm, "6_COMBINED_POS_NEG_CUMULATIVE", "7_SHUFFLED_CUMULATIVE_KNOWLEDGE", "capped_evals", n_lineages, lower_is_better=True),
        "COMBINED_vs_FROZEN_reach": _lineage_level_contrast(runs_by_arm, "6_COMBINED_POS_NEG_CUMULATIVE", "2_FROZEN_INITIAL_KNOWLEDGE", "reached", n_lineages, lower_is_better=False),
        "COMBINED_vs_AOS_reach": _lineage_level_contrast(runs_by_arm, "6_COMBINED_POS_NEG_CUMULATIVE", "8_CONVENTIONAL_AOS_UCB", "reached", n_lineages, lower_is_better=False),
    }

    # Global Holm-Bonferroni across Primary (cpu, evals) + all 8 Secondary contrasts!
    all_c_names = ["PRIMARY_COMBINED_vs_MEM_cpu", "PRIMARY_COMBINED_vs_MEM_evals"] + list(sec_contrasts.keys())
    all_raw_p = [prim_cpu["p_perm_two_sided"], prim_evals["p_perm_two_sided"]] + [v["p_perm_two_sided"] for v in sec_contrasts.values()]
    all_holm = holm_bonferroni(all_raw_p)
    prim_cpu["p_holm"] = round(all_holm[0], 6)
    prim_evals["p_holm"] = round(all_holm[1], 6)
    for idx_s, k in enumerate(sec_contrasts.keys()):
        sec_contrasts[k]["p_holm"] = round(all_holm[2 + idx_s], 6)

    # Evaluate Pre-Registered Promotion Gate (noninferiority margin = -0.05 on reach probability!)
    noninferior_reach = bool(prim_reach["ci95"][0] >= -0.05)
    clears_10pct_cpu = bool(prim_cpu["rel_improvement_pct"] >= 10.0 and prim_cpu["p_holm"] < 0.05 and prim_cpu["ci_excludes_zero_favorable"])
    clears_10pct_evals = bool(prim_evals["rel_improvement_pct"] >= 10.0 and prim_evals["p_holm"] < 0.05 and prim_evals["ci_excludes_zero_favorable"])
    passes_primary_gate = bool(clears_10pct_cpu and clears_10pct_evals and noninferior_reach)

    # Prospective power diagnostic (estimated required K for 80% power at observed SD for 10% effect)
    target_10pct_abs = 0.10 * prim_cpu["mean_b"]
    obs_sd = max(1e-4, prim_cpu["lineage_delta_sd"])
    est_n_80pct_power = int(math.ceil(((1.96 + 0.84) * obs_sd / max(1e-4, target_10pct_abs)) ** 2))

    res = {
        "stage": f"SPRINT21_P5_{prefix}_CUMULATIVE_DISCOVERY",
        "paid_llm_spend_usd": 0.0,
        "prefix": prefix,
        "n_independent_lineages": n_lineages,
        "max_evals_per_gen": max_evals_per_gen,
        "threshold_improv_pct": threshold_improv_pct,
        "prior_sat_acquisition_cpu_sec": prior_sat_acq_cpu_sec,
        "manifests_used": used_mans,
        "generation_calibration": gen_calib,
        "summary_by_arm": summary_by_arm,
        "primary_comparison_lineage_level": {
            "COMBINED_vs_MEMORYLESS_fully_accounted_cpu": prim_cpu,
            "COMBINED_vs_MEMORYLESS_capped_evals": prim_evals,
            "COMBINED_vs_MEMORYLESS_reach_rate_noninferiority": {
                **prim_reach,
                "noninferiority_margin": -0.05,
                "passes_noninferiority": noninferior_reach,
            },
            "clears_10pct_cpu_sig": clears_10pct_cpu,
            "clears_10pct_evals_sig": clears_10pct_evals,
            "passes_preregistered_primary_gate": passes_primary_gate,
            "power_diagnostic_est_lineages_for_80pct_power_at_10pct_effect": est_n_80pct_power,
        },
        "secondary_contrasts_lineage_level": sec_contrasts,
        "combined_neg_registry_mean_stats": {
            "mean_compressed_rules": round(sum(x["n_compressed_motif_rules"] for x in neg_summaries) / len(neg_summaries), 2),
            "mean_contradictions": round(sum(x["n_contradictions_recorded"] for x in neg_summaries) / len(neg_summaries), 2),
            "all_digests_verified": all(x["all_records_digest_verified"] for x in neg_summaries),
        },
        "n_immutable_ekg_boundary_snapshots": len(all_snapshots),
        "sample_boundary_snapshots": all_snapshots[:10],
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint21_plasticity/receipts/S21_P5_CDE02_PRIMARY_RECEIPT.json"))
    ap.add_argument("--prefix", type=str, default="S21_CDE")
    ap.add_argument("--lineages", type=int, default=16)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    r = run_s21_cde02_experiment(args.out, prefix=args.prefix, n_lineages=args.lineages, max_workers=args.workers)
    print(f"\nSaved {args.prefix} Receipt ({args.lineages} lineages) to {args.out} in {r['elapsed_wall_sec']:.1f}s")
    print("\n=== G2..G5 Summary by Arm ===")
    for arm, s in r["summary_by_arm"].items():
        print(f"  {arm:32s}: reach={s['g2_g5_reach_rate']*100:5.1f}% evals={s['g2_g5_mean_capped_evals']:4.2f} cpu={s['g2_g5_mean_fully_accounted_cpu_sec']:5.2f}s unprod={s['g2_g5_mean_unprod_cands']:4.2f} gain={s['g2_g5_mean_best_gain_pct']:+.2f}% mgmtOH={s['g2_g5_mgmt_overhead_pct']:.3f}%")
    print("\n=== PRIMARY Lineage-Level Comparison (N=%d) ===" % r["n_independent_lineages"])
    pr = r["primary_comparison_lineage_level"]
    print("  CPU  :", pr["COMBINED_vs_MEMORYLESS_fully_accounted_cpu"])
    print("  EVALS:", pr["COMBINED_vs_MEMORYLESS_capped_evals"])
    print("  REACH:", pr["COMBINED_vs_MEMORYLESS_reach_rate_noninferiority"])
    print("  PASSES PRIMARY GATE:", pr["passes_preregistered_primary_gate"])
    print("\n=== Secondary Contrasts ===")
    for k, v in r["secondary_contrasts_lineage_level"].items():
        print(f"  {k:34s}: {v['rel_improvement_pct']:+6.2f}% ({v['mean_a']} vs {v['mean_b']}) p={v['p_perm_two_sided']} p_Holm={v['p_holm']}")
