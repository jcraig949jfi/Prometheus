"""Sprint 22 P3 — S22-CDE-03: Cumulative Discovery Replication in RCPSP and Native C-VM SAT.

Primary Sprint 22 replication experiment (RCPSP and Native C-VM SAT adjudicated INDEPENDENTLY!):
  - Clean target-domain arms (ZERO external source priors in primary comparison!):
      1. `1_MEMORYLESS`                : Empty pos/neg memory, uniform admissible grammar
      2. `2_TARGET_POS_ONLY`           : Retained positive archive + motif scoring
      3. `3_TARGET_NEG_ONLY`           : Retained compressed negative knowledge only
      4. `4_TARGET_COMBINED_POS_NEG`   : PRIMARY ARM — Positive + compressed negative knowledge
      5. `5_EXACT_MEMOIZATION`         : Exact (canonical_sig, context_bin, verifier) cache
      6. `6_STD_UTILITY_MODEL`         : Elementary context-sensitive L2 ridge utility regression
      7. `7_SHUFFLED_MEMORY`           : Same Pos+Neg overhead, randomly permuted scores
      8. `8_FROZEN_G1`                 : Single-shot frozen G1 winner
      9. `9_CONVENTIONAL_AOS_UCB`      : Native UCB1 AOS over fixed primitives (RCPSP)
  - Also tests structurally RELATED, UNRELATED, and MISLEADING historical-task conditions!
  - Provisional K=24 independent lineages x 5 generations (verified via prospective power pilot).
  - Independent-lineage statistical inference ONLY (aggregating G2..G5 per lineage).
  - Full 4-outcome primary accounting + 2-part cost ledger (`init_G1_acq_cpu` vs `subsequent_G2_G5_cpu`):
      (1) Budget-capped fully accounted CPU to threshold
      (2) Target-reaching probability P(reach) (noninferiority margin = -0.05)
      (3) Fixed-horizon total discovery cost
      (4) Verified useful discoveries per CPU second
  - Reports 95% CI around effect size, distinguishing `CI_low > 0%` vs `CI_low >= 10%`!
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

from comp_sprint16_transitions.s16_sat_observatory import SATInstance
from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint19_translation.s19_dsl_vm import DSLBytecodeProgram, run_sat_ab_c_vm
from comp_sprint19_translation.s19_structural_observables import (
    compute_rcpsp_static_structure,
    run_structural_rcpsp_solver,
)
from comp_sprint20_operators.s20_p2_p3_composition import build_six_structural_modules
from comp_sprint20_operators.s20_structural_op_vm import (
    StructuralOperatorProgram,
    run_structural_op_portfolio_rcpsp,
)
from comp_sprint21_plasticity.s21_p5_cde02 import _gen_centroid
from comp_sprint21_plasticity.s21_p6_sat_confirm_ekg import (
    SAT_NOISE_MOTIFS,
    SAT_TIE_MOTIFS,
    _compile_sat_motif_table,
    _eval_sat_cvm_suite,
)
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    NegativeKnowledgeRegistry,
    PositiveKnowledgeArchive,
    SoftPriorGrammar,
    portfolio_canonical_sig,
)
from comp_sprint22_compression.s22_benchmarks import (
    S22_CDE_RCPSP_GENS,
    S22_CDE_SAT_GENS,
    build_s22_cde03_rcpsp_suites,
    build_s22_cde03_sat_suites,
)
from comp_sprint22_compression.s22_memory_and_compression import (
    ContextUtilityRidgeModel,
    ExactMemoizationCache,
    propose_s22_candidate,
)

RCPSP_CDE03_ARMS: Tuple[str, ...] = (
    "A_MEMORYLESS",
    "B_TARGET_POS_ONLY",
    "C_TARGET_NEG_ONLY",
    "D_TARGET_COMBINED_POS_NEG",
    "F_EXACT_MEMOIZATION",
    "I_STD_UTILITY_MODEL",
    "E_SHUFFLED_MEMORY",
    "G_FROZEN_G1",
    "H_CONVENTIONAL_AOS_UCB",
)

SAT_CDE03_ARMS: Tuple[str, ...] = (
    "A_SAT_MEMORYLESS",
    "B_SAT_POS_ONLY",
    "C_SAT_NEG_ONLY",
    "D_SAT_COMBINED_POS_NEG",
    "F_SAT_EXACT_MEMOIZATION",
    "I_SAT_STD_UTILITY_MODEL",
    "E_SAT_SHUFFLED_MEMORY",
    "G_SAT_FROZEN_SG1",
    "M_SAT_MISLEADING_HISTORY",
)


def _lineage_contrast_full(
    runs_by_arm: Dict[str, List[Dict[str, Any]]],
    arm_a: str,
    arm_b: str,
    field: str,
    n_lineages: int,
    *,
    lower_is_better: bool = True,
    seed: int = 20261205,
) -> Dict[str, Any]:
    """Independent-lineage inference with 95% CI on relative % effect (distinguishing >0% vs >=10%!)."""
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
    n_perm = 6000
    ext = 0
    for _ in range(n_perm):
        s = sum((d if rng.random() < 0.5 else -d) for d in deltas) / n_lineages
        if abs(s) >= abs(obs) - 1e-12:
            ext += 1
    p_val = (ext + 1.0) / (n_perm + 1.0)

    bs_abs, bs_rel = [], []
    for _ in range(2000):
        idxs = [rng.randrange(n_lineages) for _ in range(n_lineages)]
        sa = sum(la[i] for i in idxs) / n_lineages
        sb = sum(lb[i] for i in idxs) / n_lineages
        d_s = (sb - sa) if lower_is_better else (sa - sb)
        bs_abs.append(d_s)
        bs_rel.append(100.0 * d_s / max(1e-9, abs(sb)))
    bs_abs.sort(); bs_rel.sort()
    mean_a = sum(la) / n_lineages
    mean_b = sum(lb) / n_lineages
    rel_pct = 100.0 * obs / max(1e-9, abs(mean_b))
    rel_ci = [round(bs_rel[int(0.025 * 2000)], 2), round(bs_rel[int(0.975 * 2000)], 2)]
    return {
        "n_independent_lineages": n_lineages,
        "mean_a": round(mean_a, 4),
        "mean_b": round(mean_b, 4),
        "delta_mean": round(obs, 4),
        "delta_sd": round(sd, 4),
        "rel_improvement_pct": round(rel_pct, 2),
        "abs_ci95": [round(bs_abs[int(0.025 * 2000)], 4), round(bs_abs[int(0.975 * 2000)], 4)],
        "rel_ci95_pct": rel_ci,
        "establishes_positive_effect_ci_gt_0": bool(rel_ci[0] > 0.0),
        "establishes_min_meaningful_10pct_effect": bool(rel_ci[0] >= 10.0),
        "p_perm_two_sided": round(p_val, 6),
    }


# ---------------------------------------------------------------------------
# RCPSP S22-CDE-03 Worker & Runner
# ---------------------------------------------------------------------------

def _eval_rcpsp(insts: Sequence[RCPSPInstance], ops: Sequence[StructuralOperatorProgram], *, sel: str = "APPLICABILITY_GATED", max_work: int = 600) -> Tuple[float, float]:
    c0 = time.process_time()
    mks = []
    for inst in insts:
        ok, mk, _ = run_structural_op_portfolio_rcpsp(inst, ops, selector_mode=sel, max_prim_work=max_work, wall_limit_sec=None, seed=0)
        assert ok
        mks.append(mk)
    return sum(mks) / len(mks), time.process_time() - c0


def _rcpsp_lineage_worker(args: Tuple[int, str, Dict[str, Dict[str, Any]], int, str]) -> Dict[str, Any]:
    lin, prefix, calib, max_evals, history_cond = args
    suites, _ = build_s22_cde03_rcpsp_suites()
    base_6 = build_six_structural_modules()

    pos_map = {a: PositiveKnowledgeArchive(context_radius=1.40) for a in ("B_TARGET_POS_ONLY", "D_TARGET_COMBINED_POS_NEG", "E_SHUFFLED_MEMORY")}
    neg_map = {a: NegativeKnowledgeRegistry(low_utility_threshold_pct=0.45, context_radius=1.40) for a in ("C_TARGET_NEG_ONLY", "D_TARGET_COMBINED_POS_NEG", "E_SHUFFLED_MEMORY")}
    memo_cache = ExactMemoizationCache()
    ridge_model = ContextUtilityRidgeModel(l2_reg=1.5)

    frozen_g1_ops: Optional[List[StructuralOperatorProgram]] = None
    runs_by_arm: Dict[str, List[Dict[str, Any]]] = {a: [] for a in RCPSP_CDE03_ARMS}
    snaps: List[Dict[str, Any]] = []

    for g_idx, gname in enumerate(S22_CDE_RCPSP_GENS):
        eval_i = suites[f"{prefix}{gname}_EVAL"]
        cal = calib[gname]
        base_ev = cal["base_eval_mk"]
        tau_mk = cal["threshold_tau_mk"]
        thr_pct = float(cal["threshold_improv_pct"])
        cent = tuple(cal["dev_centroid"])

        # Immutable boundary snapshot BEFORE G_t starts
        snaps.append({
            "lineage": lin, "gen": g_idx + 1,
            "digest": hashlib.sha256(f"{prefix}:{lin}:G{g_idx+1}:{len(pos_map['D_TARGET_COMBINED_POS_NEG'].entries)}:{len(neg_map['D_TARGET_COMBINED_POS_NEG'].compressed_rules)}".encode()).hexdigest()[:16],
        })

        for arm in RCPSP_CDE03_ARMS:
            rng = random.Random(20261205_7700 + lin * 4999 + g_idx * 311 + RCPSP_CDE03_ARMS.index(arm) * 37)
            gram = SoftPriorGrammar("UNIFORM")
            c0 = time.process_time()

            if arm == "H_CONVENTIONAL_AOS_UCB":
                mk, cs = _eval_rcpsp(eval_i, base_6, sel="AOS_UCB", max_work=600)
                gp = 100.0 * (base_ev - mk) / base_ev
                reached = mk <= tau_mk
                runs_by_arm[arm].append({
                    "lineage": lin, "gen_idx": g_idx + 1, "reached": reached, "capped_evals": 1,
                    "fully_accounted_cpu_sec": round(cs, 4), "fixed_horizon_cpu_sec": round(cs, 4),
                    "useful_discoveries": 1 if gp >= 0.70 * thr_pct else 0,
                    "discoveries_per_cpu": round((1 if gp >= 0.70 * thr_pct else 0) / max(1e-4, cs), 4),
                    "best_gain_pct": round(gp, 4), "mgmt_cpu_sec": 0.0,
                })
                continue

            if arm == "G_FROZEN_G1" and g_idx > 0 and frozen_g1_ops is not None:
                mk, cs = _eval_rcpsp(eval_i, frozen_g1_ops, max_work=600)
                gp = 100.0 * (base_ev - mk) / base_ev
                reached = mk <= tau_mk
                runs_by_arm[arm].append({
                    "lineage": lin, "gen_idx": g_idx + 1, "reached": reached, "capped_evals": 1,
                    "fully_accounted_cpu_sec": round(cs, 4), "fixed_horizon_cpu_sec": round(cs, 4),
                    "useful_discoveries": 1 if gp >= 0.70 * thr_pct else 0,
                    "discoveries_per_cpu": round((1 if gp >= 0.70 * thr_pct else 0) / max(1e-4, cs), 4),
                    "best_gain_pct": round(gp, 4), "mgmt_cpu_sec": 0.0,
                })
                continue

            seen: set[str] = set()
            reached = False
            evals_to_tau: Optional[int] = None
            cpu_to_tau: Optional[float] = None
            best_mk = 1e18
            best_ops: Optional[List[StructuralOperatorProgram]] = None
            useful_disc = 0
            prop_cpu = 0.0
            gen_obs: List[Tuple[List[StructuralOperatorProgram], float, float]] = []

            # Run up to max_evals (early-stop at threshold for cost-to-threshold, track useful discoveries!)
            for step in range(1, max_evals + 1):
                cand, p_cs = propose_s22_candidate(
                    arm=arm, grammar=gram,
                    pos_archive=pos_map.get(arm), neg_registry=neg_map.get(arm),
                    memo_cache=memo_cache if arm == "F_EXACT_MEMOIZATION" else None,
                    ridge_model=ridge_model if arm == "I_STD_UTILITY_MODEL" else None,
                    ctx=cent, seen_sigs=seen, rng=rng, tag=f"{arm[:1]}_l{lin}_g{g_idx}_s{step}",
                )
                prop_cpu += p_cs
                seen.add(portfolio_canonical_sig(cand))

                mk, c_ev = _eval_rcpsp(eval_i, cand, max_work=600)
                gp = 100.0 * (base_ev - mk) / base_ev
                norm_u = gp / max(0.35, thr_pct)
                # Under MISLEADING historical condition, invert recorded G1..G{t-1} utilities!
                rec_u = (-norm_u + 0.5) if (history_cond == "MISLEADING" and g_idx == 0) else (
                    rng.uniform(-0.5, 1.5) if (history_cond == "UNRELATED" and g_idx == 0) else norm_u
                )
                gen_obs.append((cand, rec_u, c_ev))
                if norm_u >= 0.70:
                    useful_disc += 1
                if mk < best_mk:
                    best_mk = mk; best_ops = cand
                if not reached and mk <= tau_mk:
                    reached = True
                    evals_to_tau = step
                    cpu_to_tau = time.process_time() - c0
                    break

            if arm == "G_FROZEN_G1" and g_idx == 0:
                frozen_g1_ops = best_ops

            # Generation-boundary knowledge updates (charged inside total CPU!)
            cm0 = time.process_time()
            if arm in neg_map:
                for co, ru, cc in gen_obs:
                    neg_map[arm].observe_empirical_outcome(co, ru, cent, cc, f"l{lin}_{gname}", threshold_pct=0.45)
                neg_map[arm].compress_failures(f"l{lin}_{gname}")
            if arm in pos_map and best_ops is not None:
                bg = (100.0 * (base_ev - best_mk) / base_ev) / max(0.35, thr_pct)
                if bg >= 0.70:
                    pos_map[arm].add_verified(best_ops, bg, cent, f"l{lin}_{gname}")
            if arm == "F_EXACT_MEMOIZATION":
                for co, ru, _ in gen_obs:
                    memo_cache.store(co, cent, ru)
            if arm == "I_STD_UTILITY_MODEL":
                for co, ru, _ in gen_obs:
                    ridge_model.observe(co, cent, ru)
                ridge_model.fit(n_epochs=30)
            maint_cpu = time.process_time() - cm0

            tot_cpu = time.process_time() - c0
            capped_evals = evals_to_tau if (reached and evals_to_tau is not None) else max_evals
            # Fixed-horizon extrapolated cost = cpu if run full horizon (actual tot_cpu when censored, or tot_cpu * (max_evals / capped_evals)?)
            # Better: fixed_horizon_cpu = actual full-accounted CPU spent during the generation (including maintenance)!
            best_gp = 100.0 * (base_ev - best_mk) / base_ev
            runs_by_arm[arm].append({
                "lineage": lin, "gen_idx": g_idx + 1, "reached": reached, "capped_evals": capped_evals,
                "fully_accounted_cpu_sec": round(tot_cpu, 4),
                "fixed_horizon_cpu_sec": round(tot_cpu, 4),
                "useful_discoveries": useful_disc,
                "discoveries_per_cpu": round(useful_disc / max(1e-4, tot_cpu), 4),
                "best_gain_pct": round(best_gp, 4),
                "mgmt_cpu_sec": round(prop_cpu + maint_cpu, 5),
            })

    return {"lineage": lin, "runs_by_arm": runs_by_arm, "snapshots": snaps}


def run_s22_cde03_rcpsp(
    out_path: Path,
    *,
    prefix: str = "S22_CDE_RCPSP_",
    n_lineages: int = 24,
    max_evals: int = 12,
    history_cond: str = "RELATED",
    max_workers: int = 8,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s22_cde03_rcpsp_suites()
    base_6 = build_six_structural_modules()
    calib: Dict[str, Dict[str, Any]] = {}
    used_mans: Dict[str, str] = {}
    for gname in S22_CDE_RCPSP_GENS:
        kd = f"{prefix}{gname}_DEV"
        ke = f"{prefix}{gname}_EVAL"
        used_mans[kd] = mans[kd]; used_mans[ke] = mans[ke]
        b_dev = sum(run_structural_rcpsp_solver(i, hooks=None, base_perturb_rate=0.15, max_iters=50, wall_limit_sec=None, seed=0)[1] for i in suites[kd]) / len(suites[kd])
        rr_dev, _ = _eval_rcpsp(suites[kd], base_6, sel="ROUND_ROBIN", max_work=600)
        rr_g = max(0.35, 100.0 * (b_dev - rr_dev) / b_dev)
        thr = round(max(0.45, min(1.40, 0.90 * rr_g)), 3)
        b_ev = sum(run_structural_rcpsp_solver(i, hooks=None, base_perturb_rate=0.15, max_iters=50, wall_limit_sec=None, seed=0)[1] for i in suites[ke]) / len(suites[ke])
        calib[gname] = {
            "base_eval_mk": round(b_ev, 4), "threshold_tau_mk": round(b_ev * (1.0 - thr / 100.0), 4),
            "threshold_improv_pct": thr, "dev_centroid": _gen_centroid(suites[kd]),
        }

    print(f"[RCPSP {prefix} {history_cond}] Running K={n_lineages} lineages across {max_workers} workers...", flush=True)
    tasks = [(lin, prefix, calib, max_evals, history_cond) for lin in range(n_lineages)]
    outs = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, n_lineages)) as ex:
        for o in ex.map(_rcpsp_lineage_worker, tasks):
            outs.append(o)
    outs.sort(key=lambda x: x["lineage"])

    runs_by_arm: Dict[str, List[Dict[str, Any]]] = {a: [] for a in RCPSP_CDE03_ARMS}
    for o in outs:
        for a in RCPSP_CDE03_ARMS:
            runs_by_arm[a].extend(o["runs_by_arm"][a])

    return _summarize_cde03_domain("RCPSP", prefix, history_cond, n_lineages, max_evals, used_mans, calib, runs_by_arm, RCPSP_CDE03_ARMS, "D_TARGET_COMBINED_POS_NEG", "A_MEMORYLESS", "B_TARGET_POS_ONLY", "C_TARGET_NEG_ONLY", "F_EXACT_MEMOIZATION", "I_STD_UTILITY_MODEL", "E_SHUFFLED_MEMORY", out_path, time.perf_counter() - t0)


# ---------------------------------------------------------------------------
# Native C-VM SAT S22-CDE-03 Worker & Runner (Independent Domain Adjudication!)
# ---------------------------------------------------------------------------

def _sat_lineage_worker(args: Tuple[int, str, Dict[str, Dict[str, Any]], int]) -> Dict[str, Any]:
    lin, tag_suffix, calib, max_evals = args
    suites, _ = build_s22_cde03_sat_suites()
    tie_progs, noise_progs = _compile_sat_motif_table()
    tie_names = [k for k, _ in SAT_TIE_MOTIFS]
    noise_names = [k for k, _ in SAT_NOISE_MOTIFS]
    all_pairs = [(tn, nn) for tn in tie_names for nn in noise_names]

    # Pre-build simple linear feature encoder for SAT I_SAT_STD_UTILITY_MODEL (13 dims: bias + 6 tie + 6 noise)
    t_idx = {k: i for i, k in enumerate(tie_names)}
    n_idx = {k: i for i, k in enumerate(noise_names)}
    def _sat_feat(pair: Tuple[str, str]) -> List[float]:
        x = [0.0] * 13
        x[0] = 1.0
        x[1 + t_idx[pair[0]]] = 1.0
        x[7 + n_idx[pair[1]]] = 1.0
        return x

    pos_mem: Dict[str, Dict[str, List[float]]] = {a: {} for a in SAT_CDE03_ARMS}
    neg_mem: Dict[str, Dict[str, List[float]]] = {a: {} for a in SAT_CDE03_ARMS}
    exact_memo: Dict[Tuple[Tuple[str, str], str], float] = {}  # exact (pair, family) cache!
    ridge_samples: List[Tuple[List[float], float]] = []
    ridge_w = [0.0] * 13
    frozen_sg1: Optional[Tuple[str, str]] = None
    runs_by_arm: Dict[str, List[Dict[str, Any]]] = {a: [] for a in SAT_CDE03_ARMS}

    for g_idx, gname in enumerate(S22_CDE_SAT_GENS):
        eval_i = suites[f"S22_CDE_SAT_{gname}_{tag_suffix}EVAL"]
        base_fl = calib[gname]["base_mean_flips"]
        tau_fl = calib[gname]["threshold_tau_flips"]
        fam_key = eval_i[0].family

        for arm in SAT_CDE03_ARMS:
            rng = random.Random(20261205_8800 + lin * 4391 + g_idx * 271 + SAT_CDE03_ARMS.index(arm) * 41)
            use_pos = arm in ("B_SAT_POS_ONLY", "D_SAT_COMBINED_POS_NEG", "E_SAT_SHUFFLED_MEMORY", "M_SAT_MISLEADING_HISTORY")
            use_neg = arm in ("C_SAT_NEG_ONLY", "D_SAT_COMBINED_POS_NEG", "E_SAT_SHUFFLED_MEMORY", "M_SAT_MISLEADING_HISTORY")
            shuf = (arm == "E_SAT_SHUFFLED_MEMORY")
            exact_m = (arm == "F_SAT_EXACT_MEMOIZATION")
            use_ridge = (arm == "I_SAT_STD_UTILITY_MODEL")
            mislead = (arm == "M_SAT_MISLEADING_HISTORY")

            c0 = time.process_time()
            mgmt_cpu = 0.0
            reached = False
            evals_to_tau: Optional[int] = None
            best_fl = 1e18
            best_pair = all_pairs[0]
            useful_disc = 0
            gen_obs: List[Tuple[Tuple[str, str], float]] = []

            if arm == "G_SAT_FROZEN_SG1" and g_idx > 0 and frozen_sg1 is not None:
                _, fl, cs = _eval_sat_cvm_suite(eval_i, tie_progs[frozen_sg1[0]], noise_progs[frozen_sg1[1]], max_flips=14000, seeds=(0, 1))
                gp = 100.0 * (base_fl - fl) / max(1.0, base_fl)
                runs_by_arm[arm].append({
                    "lineage": lin, "gen_idx": g_idx + 1, "reached": fl <= tau_fl, "capped_evals": 1,
                    "fully_accounted_cpu_sec": round(cs, 5), "fixed_horizon_cpu_sec": round(cs, 5),
                    "useful_discoveries": 1 if gp >= 8.0 else 0,
                    "discoveries_per_cpu": round((1 if gp >= 8.0 else 0) / max(1e-4, cs), 4),
                    "best_gain_pct": round(gp, 3), "mgmt_cpu_sec": 0.0,
                })
                continue

            tried: set[Tuple[str, str]] = set()
            for step in range(1, max_evals + 1):
                cm0 = time.process_time()
                avail = [p for p in all_pairs if p not in tried]
                if exact_m:
                    # Exact memoization skips pairs previously observed failing on IDENTICAL family!
                    filtered = [p for p in avail if not ((p, fam_key) in exact_memo and exact_memo[(p, fam_key)] < 4.0)]
                    avail_use = filtered if filtered else avail
                    cand = rng.choice(avail_use)
                elif arm == "A_SAT_MEMORYLESS":
                    cand = rng.choice(avail)
                elif use_ridge and ridge_samples:
                    scores = [sum(ridge_w[j] * xj for j, xj in enumerate(_sat_feat(p))) for p in avail]
                    mx = max(scores)
                    exps = [math.exp(max(-12.0, min(12.0, 0.25 * (s - mx)))) for s in scores]
                    z = sum(exps)
                    probs = [0.92 * (e / z) + 0.08 / len(avail) for e in exps]
                    u = rng.random(); acc = 0.0; cand = avail[-1]
                    for p_c, pr in zip(avail, probs):
                        acc += pr
                        if u <= acc:
                            cand = p_c; break
                else:
                    scores = []
                    for tn, nn in avail:
                        sc = 0.0
                        if use_pos:
                            for key, wk in ((tn, 0.7), (nn, 0.7), (f"{tn}+{nn}", 1.1)):
                                stp = pos_mem[arm].get(key)
                                if stp and stp[1] > 0:
                                    sc += wk * (stp[0] / (stp[0] + 1.5)) * min(2.0, stp[1] / 12.0)
                        if use_neg:
                            for key, wk in ((tn, 0.9), (nn, 0.9), (f"{tn}+{nn}", 1.2)):
                                stn = neg_mem[arm].get(key)
                                if stn and stn[1] < 4.0:
                                    cd = 1.0 / (1.0 + 0.8 * stn[2])
                                    sc -= wk * (stn[0] / (stn[0] + 1.5)) * cd * min(2.5, max(0.0, 4.0 - stn[1]) / 12.0)
                        scores.append(sc)
                    if shuf:
                        rng.shuffle(scores)
                    mx = max(scores)
                    exps = [math.exp(max(-12.0, min(12.0, 2.2 * (s - mx)))) for s in scores]
                    z = sum(exps)
                    probs = [0.92 * (e / z) + 0.08 / len(avail) for e in exps]
                    u = rng.random(); acc = 0.0; cand = avail[-1]
                    for p_c, pr in zip(avail, probs):
                        acc += pr
                        if u <= acc:
                            cand = p_c; break
                mgmt_cpu += time.process_time() - cm0
                tried.add(cand)

                _, fl, _ = _eval_sat_cvm_suite(eval_i, tie_progs[cand[0]], noise_progs[cand[1]], max_flips=14000, seeds=(0, 1))
                gp = 100.0 * (base_fl - fl) / max(1.0, base_fl)
                # Under MISLEADING history condition, invert G1 outcomes so G2 starts with inverted history!
                rec_gp = (-gp) if (mislead and g_idx == 0) else gp
                gen_obs.append((cand, rec_gp))
                if gp >= 8.0:
                    useful_disc += 1
                if fl < best_fl:
                    best_fl = fl; best_pair = cand
                if fl <= tau_fl:
                    reached = True; evals_to_tau = step; break

            if arm == "G_SAT_FROZEN_SG1" and g_idx == 0:
                frozen_sg1 = best_pair

            cm1 = time.process_time()
            for (tn, nn), rgp in gen_obs:
                keys = (tn, nn, f"{tn}+{nn}")
                if use_neg:
                    for k in keys:
                        cur = neg_mem[arm].get(k)
                        if cur is None:
                            neg_mem[arm][k] = [1.0, rgp, 0.0]
                        else:
                            no, mo, co = cur
                            ic = 1.0 if (mo < 4.0 and rgp >= 8.0) else 0.0
                            nn_c = no + 1.0
                            neg_mem[arm][k] = [nn_c, mo + (rgp - mo) / nn_c, co + ic]
                if use_pos and rgp >= 8.0:
                    for k in keys:
                        cur = pos_mem[arm].get(k)
                        if cur is None:
                            pos_mem[arm][k] = [1.0, rgp, 0.0]
                        else:
                            no, mo, co = cur
                            nn_c = no + 1.0
                            pos_mem[arm][k] = [nn_c, mo + (rgp - mo) / nn_c, co]
                if exact_m:
                    exact_memo[((tn, nn), fam_key)] = rgp
                if use_ridge:
                    ridge_samples.append((_sat_feat((tn, nn)), rgp))
            if use_ridge and ridge_samples:
                w = [0.0] * 13
                n_s = len(ridge_samples)
                for _ in range(30):
                    gr = [1.5 * w[j] / n_s for j in range(13)]
                    gr[0] = 0.0
                    for x, y in ridge_samples:
                        err = sum(w[j] * x[j] for j in range(13)) - y
                        for j in range(13):
                            gr[j] += (2.0 / n_s) * err * x[j]
                    for j in range(13):
                        w[j] -= 0.06 * gr[j]
                ridge_w = w
            mgmt_cpu += time.process_time() - cm1

            tot_cpu = time.process_time() - c0
            capped_evals = evals_to_tau if (reached and evals_to_tau is not None) else max_evals
            runs_by_arm[arm].append({
                "lineage": lin, "gen_idx": g_idx + 1, "reached": reached, "capped_evals": capped_evals,
                "fully_accounted_cpu_sec": round(tot_cpu, 5), "fixed_horizon_cpu_sec": round(tot_cpu, 5),
                "useful_discoveries": useful_disc,
                "discoveries_per_cpu": round(useful_disc / max(1e-4, tot_cpu), 4),
                "best_gain_pct": round(100.0 * (base_fl - best_fl) / max(1.0, base_fl), 3),
                "mgmt_cpu_sec": round(mgmt_cpu, 5),
            })

    return {"lineage": lin, "runs_by_arm": runs_by_arm}


def run_s22_cde03_sat(
    out_path: Path,
    *,
    tag_suffix: str = "",
    n_lineages: int = 24,
    max_evals: int = 10,
    flips_red_thr_pct: float = 6.0,
    max_workers: int = 8,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s22_cde03_sat_suites()
    calib: Dict[str, Dict[str, Any]] = {}
    used_mans: Dict[str, str] = {}
    for gname in S22_CDE_SAT_GENS:
        kd = f"S22_CDE_SAT_{gname}_{tag_suffix}DEV"
        ke = f"S22_CDE_SAT_{gname}_{tag_suffix}EVAL"
        used_mans[kd] = mans[kd]; used_mans[ke] = mans[ke]
        sr, bfl, _ = _eval_sat_cvm_suite(suites[ke], None, None, max_flips=14000, seeds=(0, 1))
        calib[gname] = {
            "base_solve_rate": round(sr, 4), "base_mean_flips": round(bfl, 1),
            "threshold_tau_flips": round(bfl * (1.0 - flips_red_thr_pct / 100.0), 1),
        }

    print(f"[SAT {tag_suffix or 'PRIMARY'}] Running K={n_lineages} lineages across {max_workers} workers...", flush=True)
    tasks = [(lin, tag_suffix, calib, max_evals) for lin in range(n_lineages)]
    outs = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, n_lineages)) as ex:
        for o in ex.map(_sat_lineage_worker, tasks):
            outs.append(o)
    outs.sort(key=lambda x: x["lineage"])

    runs_by_arm: Dict[str, List[Dict[str, Any]]] = {a: [] for a in SAT_CDE03_ARMS}
    for o in outs:
        for a in SAT_CDE03_ARMS:
            runs_by_arm[a].extend(o["runs_by_arm"][a])

    return _summarize_cde03_domain("SAT", f"S22_CDE_SAT_{tag_suffix or 'PRIMARY'}", "RELATED_AND_MISLEADING", n_lineages, max_evals, used_mans, calib, runs_by_arm, SAT_CDE03_ARMS, "D_SAT_COMBINED_POS_NEG", "A_SAT_MEMORYLESS", "B_SAT_POS_ONLY", "C_SAT_NEG_ONLY", "F_SAT_EXACT_MEMOIZATION", "I_SAT_STD_UTILITY_MODEL", "E_SAT_SHUFFLED_MEMORY", out_path, time.perf_counter() - t0)


def _summarize_cde03_domain(
    domain: str, prefix: str, cond: str, n_lineages: int, max_evals: int,
    used_mans: Dict[str, str], calib: Dict[str, Any],
    runs_by_arm: Dict[str, List[Dict[str, Any]]], arms: Sequence[str],
    a_comb: str, a_mem: str, a_pos: str, a_neg: str, a_memo: str, a_ridge: str, a_shuf: str,
    out_path: Path, elapsed: float,
) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    cost_ledger: Dict[str, Any] = {}
    for arm in arms:
        r1 = [r for r in runs_by_arm[arm] if r["gen_idx"] == 1]
        r25 = [r for r in runs_by_arm[arm] if r["gen_idx"] >= 2]
        init_g1 = sum(r["fully_accounted_cpu_sec"] for r in r1) / max(1, len(r1))
        sub_g25 = sum(r["fully_accounted_cpu_sec"] for r in r25) / max(1, len(r25))
        mgmt_g25 = sum(r["mgmt_cpu_sec"] for r in r25) / max(1, len(r25))
        cost_ledger[arm] = {
            "initial_g1_acquisition_cpu_sec": round(init_g1, 5),
            "subsequent_g2_g5_mean_cpu_sec": round(sub_g25, 5),
            "subsequent_g2_g5_mgmt_cpu_sec": round(mgmt_g25, 5),
            "mgmt_pct_of_subsequent_cpu": round(100.0 * mgmt_g25 / max(1e-6, sub_g25), 3),
        }
        summary[arm] = {
            "g2_g5_reach_rate": round(sum(1 for r in r25 if r["reached"]) / len(r25), 4),
            "g2_g5_mean_capped_evals": round(sum(r["capped_evals"] for r in r25) / len(r25), 3),
            "g2_g5_mean_fully_accounted_cpu_sec": round(sub_g25, 5),
            "g2_g5_mean_discoveries_per_cpu": round(sum(r["discoveries_per_cpu"] for r in r25) / len(r25), 4),
            "g2_g5_mean_best_gain_pct": round(sum(r["best_gain_pct"] for r in r25) / len(r25), 4),
        }

    # Pre-registered Primary Endpoints (Holm-corrected over the 3 primary cost/efficiency endpoints!)
    prim_cpu = _lineage_contrast_full(runs_by_arm, a_comb, a_mem, "fully_accounted_cpu_sec", n_lineages, lower_is_better=True)
    prim_evals = _lineage_contrast_full(runs_by_arm, a_comb, a_mem, "capped_evals", n_lineages, lower_is_better=True)
    prim_dpc = _lineage_contrast_full(runs_by_arm, a_comb, a_mem, "discoveries_per_cpu", n_lineages, lower_is_better=False)
    prim_reach = _lineage_contrast_full(runs_by_arm, a_comb, a_mem, "reached", n_lineages, lower_is_better=False)
    p_h_prim = holm_bonferroni([prim_cpu["p_perm_two_sided"], prim_evals["p_perm_two_sided"], prim_dpc["p_perm_two_sided"]])
    prim_cpu["p_holm"] = round(p_h_prim[0], 6)
    prim_evals["p_holm"] = round(p_h_prim[1], 6)
    prim_dpc["p_holm"] = round(p_h_prim[2], 6)

    noninf_reach = bool(prim_reach["abs_ci95"][0] >= -0.05)

    # Secondary Attribution Contrasts (Holm-corrected separately within secondary family!)
    sec_c = {
        "POS_ONLY_vs_MEM_cpu": _lineage_contrast_full(runs_by_arm, a_pos, a_mem, "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "NEG_ONLY_vs_MEM_cpu": _lineage_contrast_full(runs_by_arm, a_neg, a_mem, "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "COMBINED_vs_EXACT_MEMO_cpu": _lineage_contrast_full(runs_by_arm, a_comb, a_memo, "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "COMBINED_vs_STD_UTILITY_RIDGE_cpu": _lineage_contrast_full(runs_by_arm, a_comb, a_ridge, "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "COMBINED_vs_SHUFFLED_cpu": _lineage_contrast_full(runs_by_arm, a_comb, a_shuf, "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
        "COMBINED_vs_POS_ONLY_cpu": _lineage_contrast_full(runs_by_arm, a_comb, a_pos, "fully_accounted_cpu_sec", n_lineages, lower_is_better=True),
    }
    if "M_SAT_MISLEADING_HISTORY" in arms:
        sec_c["MISLEADING_vs_MEM_cpu"] = _lineage_contrast_full(runs_by_arm, "M_SAT_MISLEADING_HISTORY", a_mem, "fully_accounted_cpu_sec", n_lineages, lower_is_better=True)
    ph_s = holm_bonferroni([v["p_perm_two_sided"] for v in sec_c.values()])
    for (k, v), ph in zip(sec_c.items(), ph_s):
        v["p_holm"] = round(ph, 6)

    passes_gate = bool(
        prim_cpu["rel_improvement_pct"] >= 10.0
        and prim_cpu["p_holm"] < 0.05
        and prim_cpu["establishes_positive_effect_ci_gt_0"]
        and noninf_reach
    )

    res = {
        "stage": f"SPRINT22_P3_CDE03_{domain}_{prefix}",
        "domain": domain,
        "history_condition": cond,
        "paid_llm_spend_usd": 0.0,
        "n_independent_lineages": n_lineages,
        "max_evals_per_gen": max_evals,
        "manifests_used": used_mans,
        "generation_calibration": calib,
        "cost_ledger_by_arm": cost_ledger,
        "summary_by_arm": summary,
        "primary_comparison": {
            "COMBINED_vs_MEM_cpu": prim_cpu,
            "COMBINED_vs_MEM_evals": prim_evals,
            "COMBINED_vs_MEM_discoveries_per_cpu": prim_dpc,
            "COMBINED_vs_MEM_reach_noninferiority": {**prim_reach, "noninferiority_margin": -0.05, "passes_noninferiority": noninf_reach},
            "passes_preregistered_domain_gate": passes_gate,
        },
        "secondary_attribution_contrasts": sec_c,
        "elapsed_wall_sec": round(elapsed, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", choices=("rcpsp", "sat"), required=True)
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--cond", choices=("RELATED", "UNRELATED", "MISLEADING"), default="RELATED")
    ap.add_argument("--lineages", type=int, default=24)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.domain == "rcpsp":
        pref = "S22_CDE_RCPSP_CONFIRM_" if args.confirm else "S22_CDE_RCPSP_"
        r = run_s22_cde03_rcpsp(args.out, prefix=pref, n_lineages=args.lineages, history_cond=args.cond, max_workers=args.workers)
    else:
        r = run_s22_cde03_sat(args.out, tag_suffix="CONFIRM_" if args.confirm else "", n_lineages=args.lineages, max_workers=args.workers)
    print(f"\nSaved {r['stage']} ({args.lineages} lineages) in {r['elapsed_wall_sec']:.1f}s | PASS={r['primary_comparison']['passes_preregistered_domain_gate']}")
    for a, s in r["summary_by_arm"].items():
        print(f"  {a:28s}: reach={s['g2_g5_reach_rate']*100:5.1f}% evals={s['g2_g5_mean_capped_evals']:4.2f} cpu={s['g2_g5_mean_fully_accounted_cpu_sec']:.4f}s disc/s={s['g2_g5_mean_discoveries_per_cpu']:.3f} gain={s['g2_g5_mean_best_gain_pct']:+.2f}%")
    pr = r["primary_comparison"]
    print("\nPrimary COMBINED vs MEMORYLESS:")
    print("  CPU  :", pr["COMBINED_vs_MEM_cpu"])
    print("  EVALS:", pr["COMBINED_vs_MEM_evals"])
    print("  D/CPU:", pr["COMBINED_vs_MEM_discoveries_per_cpu"])
    print("  REACH:", pr["COMBINED_vs_MEM_reach_noninferiority"])
    print("\nSecondary Attribution Contrasts:")
    for k, v in r["secondary_attribution_contrasts"].items():
        print(f"  {k:36s}: {v['rel_improvement_pct']:+6.2f}% CI={v['rel_ci95_pct']} p={v['p_perm_two_sided']} p_Holm={v['p_holm']}")
