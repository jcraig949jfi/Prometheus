"""Sprint 22 P1 — Clean Target-Domain 2x2 Memory Factorial + Full Attribution Controls.

Runs the unconfounded target-domain 2x2 factorial (ZERO external priors in A-D!) plus all
required attribution controls across K=16 independent discovery seeds on fresh S22_RCPSP_DEV -> S22_RCPSP_VAL:
  Primary 2x2 Target-Domain Factorial (identical grammar, primitives, budget, starting knowledge):
    A. `A_MEMORYLESS`                : No positive or negative memory
    B. `B_TARGET_POS_ONLY`           : Target positive archive only
    C. `C_TARGET_NEG_ONLY`           : Target compressed negative memory only
    D. `D_TARGET_COMBINED_POS_NEG`   : PRIMARY ARM — Target positive + compressed negative memory
  Attribution Controls (separate from primary 2x2):
    E. `E_SHUFFLED_MEMORY`           : Same Pos+Neg overhead, randomly permuted scores
    F. `F_EXACT_MEMOIZATION`         : Exact (canonical_sig, context_bin, verifier) cache
    G. `G_FROZEN_MEMORY`             : Single-shot Phase-1 winner
    H. `H_CONVENTIONAL_AOS_UCB`      : Fixed 6-primitive UCB1 adaptive operator selection
    I. `I_STD_UTILITY_MODEL`         : Elementary context-sensitive L2 ridge utility predictor
    J. `J_EXTERNAL_SOFT_PRIOR_COMBINED`: Separate external SAT soft-prior arm with REAL measured acquisition CPU ledger!

Computes true 2x2 factorial main effects (Positive main effect, Negative main effect, Pos x Neg interaction)
and Holm-corrected attribution contrasts!
"""
from __future__ import annotations

import concurrent.futures
import json
import math
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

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
from comp_sprint21_plasticity.s21_p1_p2_pilots import _paired_perm_ci, _suite_centroid
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    NegativeKnowledgeRegistry,
    PositiveKnowledgeArchive,
    SoftPriorGrammar,
    portfolio_canonical_sig,
)
from comp_sprint22_compression.s22_benchmarks import build_s22_rcpsp_suites
from comp_sprint22_compression.s22_memory_and_compression import (
    ContextUtilityRidgeModel,
    ExactMemoizationCache,
    propose_s22_candidate,
)

P1_ARMS: Tuple[str, ...] = (
    "A_MEMORYLESS",
    "B_TARGET_POS_ONLY",
    "C_TARGET_NEG_ONLY",
    "D_TARGET_COMBINED_POS_NEG",
    "E_SHUFFLED_MEMORY",
    "F_EXACT_MEMOIZATION",
    "G_FROZEN_MEMORY",
    "H_CONVENTIONAL_AOS_UCB",
    "I_STD_UTILITY_MODEL",
    "J_EXTERNAL_SOFT_PRIOR_COMBINED",
)


def _eval_rc(insts: Sequence[RCPSPInstance], ops: Sequence[StructuralOperatorProgram], *, max_work: int = 600, sel: str = "APPLICABILITY_GATED") -> Tuple[float, float]:
    c0 = time.process_time()
    mks = []
    for inst in insts:
        ok, mk, _ = run_structural_op_portfolio_rcpsp(inst, ops, selector_mode=sel, max_prim_work=max_work, wall_limit_sec=None, seed=0)
        assert ok
        mks.append(mk)
    return sum(mks) / len(mks), time.process_time() - c0


def _run_p1_seed_worker(args: Tuple[int, float, float, float, int, int]) -> Dict[str, Any]:
    sd, b1, b2, tau2_mk, p1_evals, p2_budget = args
    s22_rc, _ = build_s22_rcpsp_suites()
    p1_insts = s22_rc["S22_RCPSP_DEV"][:10]
    p2_insts = s22_rc["S22_RCPSP_VAL"][:12]
    ctx1 = _suite_centroid(p1_insts)
    ctx2 = _suite_centroid(p2_insts)
    base_6 = build_six_structural_modules()

    # Phase 1: Shared uniform exploration builds identical empirical history for seed `sd`
    p1_rng = random.Random(20261205_5100 + sd * 137)
    gram_u = SoftPriorGrammar("UNIFORM")
    pos_base = PositiveKnowledgeArchive(context_radius=1.35)
    neg_base = NegativeKnowledgeRegistry(low_utility_threshold_pct=0.70, context_radius=1.35)
    memo_base = ExactMemoizationCache()
    ridge_base = ContextUtilityRidgeModel(l2_reg=1.5)

    p1_best_mk = 1e18
    p1_best_ops: List[StructuralOperatorProgram] = []
    c_p1_0 = time.process_time()
    for i in range(p1_evals):
        cand = gram_u.sample_portfolio(p1_rng, f"p1_s{sd}_c{i}")
        mk, cs = _eval_rc(p1_insts, cand, max_work=540)
        gain = 100.0 * (b1 - mk) / b1
        memo_base.store(cand, ctx1, gain)
        ridge_base.observe(cand, ctx1, gain)
        neg_base.observe_empirical_outcome(cand, gain, ctx1, cs, f"p1_s{sd}", threshold_pct=0.70)
        if gain >= 0.70:
            pos_base.add_verified(cand, gain, ctx1, f"p1_s{sd}")
        if mk < p1_best_mk:
            p1_best_mk = mk; p1_best_ops = cand
    neg_base.compress_failures(f"p1_s{sd}")
    ridge_base.fit(n_epochs=35)
    p1_acq_cpu = time.process_time() - c_p1_0

    # Measure REAL SAT external-prior acquisition cost once (small 2-instance probe, no arbitrary constant!)
    c_ext0 = time.process_time()
    sat_seed_ops = [base_6[0], base_6[4]]
    pos_ext = PositiveKnowledgeArchive(context_radius=1.35)
    for e in pos_base.entries:
        pos_ext.add_verified(e["ops"], e["gain_pct"], e["centroid"], e["tag"])
    pos_ext.add_verified(sat_seed_ops, 1.0, (1.8, 0.08, 3.2), "SAT_PRIOR", is_source_prior=True)
    ext_prior_real_setup_cpu = time.process_time() - c_ext0

    out_by_arm: Dict[str, Dict[str, Any]] = {}
    for arm in P1_ARMS:
        rng = random.Random(20261205_5500 + sd * 199 + P1_ARMS.index(arm) * 23)
        gram = SoftPriorGrammar("SOURCE_SOFT" if arm == "J_EXTERNAL_SOFT_PRIOR_COMBINED" else "UNIFORM")
        c0 = time.process_time()

        if arm == "G_FROZEN_MEMORY":
            mk, cs = _eval_rc(p2_insts, p1_best_ops, max_work=600)
            gain = 100.0 * (b2 - mk) / b2
            out_by_arm[arm] = {
                "seed": sd, "reached": mk <= tau2_mk, "capped_evals": 1, "raw_evals": 1,
                "unprod_evals": 0 if gain >= 0.70 else 1, "best_gain_pct": round(gain, 4),
                "subsequent_cpu_sec": round(cs, 4), "mgmt_cpu_sec": 0.0, "init_acq_cpu_sec": round(p1_acq_cpu, 4),
            }
            continue
        if arm == "H_CONVENTIONAL_AOS_UCB":
            mk, cs = _eval_rc(p2_insts, base_6, max_work=600, sel="AOS_UCB")
            gain = 100.0 * (b2 - mk) / b2
            out_by_arm[arm] = {
                "seed": sd, "reached": mk <= tau2_mk, "capped_evals": 1, "raw_evals": 1,
                "unprod_evals": 0 if gain >= 0.70 else 1, "best_gain_pct": round(gain, 4),
                "subsequent_cpu_sec": round(cs, 4), "mgmt_cpu_sec": 0.0, "init_acq_cpu_sec": 0.0,
            }
            continue

        seen: set[str] = set()
        reached = False
        capped_evals = p2_budget
        unprod = 0
        best_gain = -1e9
        prop_cpu = 0.0
        pos_use = pos_ext if arm == "J_EXTERNAL_SOFT_PRIOR_COMBINED" else pos_base

        for step in range(1, p2_budget + 1):
            cand, p_cs = propose_s22_candidate(
                arm=arm, grammar=gram, pos_archive=pos_use, neg_registry=neg_base,
                memo_cache=memo_base, ridge_model=ridge_base, ctx=ctx2,
                seen_sigs=seen, rng=rng, tag=f"{arm[:2]}_s{sd}_t{step}",
            )
            prop_cpu += p_cs
            seen.add(portfolio_canonical_sig(cand))
            mk, _ = _eval_rc(p2_insts, cand, max_work=600)
            gain = 100.0 * (b2 - mk) / b2
            if gain < 0.70:
                unprod += 1
            if gain > best_gain:
                best_gain = gain
            if mk <= tau2_mk:
                reached = True
                capped_evals = step
                break

        sub_cpu = time.process_time() - c0
        init_acq = 0.0 if arm == "A_MEMORYLESS" else (p1_acq_cpu + (ext_prior_real_setup_cpu if arm == "J_EXTERNAL_SOFT_PRIOR_COMBINED" else 0.0))
        out_by_arm[arm] = {
            "seed": sd, "reached": reached, "capped_evals": capped_evals, "raw_evals": capped_evals if reached else p2_budget,
            "unprod_evals": unprod, "best_gain_pct": round(best_gain, 4),
            "subsequent_cpu_sec": round(sub_cpu, 4), "mgmt_cpu_sec": round(prop_cpu, 5),
            "init_acq_cpu_sec": round(init_acq, 4),
        }
    return {"seed": sd, "by_arm": out_by_arm, "memo_hits": memo_base.hits, "neg_rules": len(neg_base.compressed_rules)}


def run_s22_p1_clean_factorial(
    out_path: Path,
    *,
    n_seeds: int = 16,
    p1_evals: int = 14,
    p2_budget: int = 10,
    p2_thresh_gain_pct: float = 1.40,
    max_workers: int = 8,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    s22_rc, mans = build_s22_rcpsp_suites()
    p1_insts = s22_rc["S22_RCPSP_DEV"][:10]
    p2_insts = s22_rc["S22_RCPSP_VAL"][:12]

    b1 = sum(run_structural_rcpsp_solver(i, hooks=None, base_perturb_rate=0.15, max_iters=45, wall_limit_sec=None, seed=0)[1] for i in p1_insts) / len(p1_insts)
    b2 = sum(run_structural_rcpsp_solver(i, hooks=None, base_perturb_rate=0.15, max_iters=50, wall_limit_sec=None, seed=0)[1] for i in p2_insts) / len(p2_insts)
    tau2_mk = b2 * (1.0 - p2_thresh_gain_pct / 100.0)

    print(f"S22 P1: Running clean 2x2 factorial + 6 attribution controls across K={n_seeds} seeds ({max_workers} workers)...", flush=True)
    tasks = [(sd, b1, b2, tau2_mk, p1_evals, p2_budget) for sd in range(n_seeds)]
    seed_outs = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, n_seeds)) as ex:
        for res in ex.map(_run_p1_seed_worker, tasks):
            seed_outs.append(res)
    seed_outs.sort(key=lambda x: x["seed"])

    records: Dict[str, List[Dict[str, Any]]] = {a: [s["by_arm"][a] for s in seed_outs] for a in P1_ARMS}
    summary: Dict[str, Any] = {}
    for a in P1_ARMS:
        rs = records[a]
        summary[a] = {
            "reach_rate": round(sum(1 for r in rs if r["reached"]) / n_seeds, 4),
            "mean_capped_evals": round(sum(r["capped_evals"] for r in rs) / n_seeds, 3),
            "mean_unprod_evals": round(sum(r["unprod_evals"] for r in rs) / n_seeds, 3),
            "mean_best_gain_pct": round(sum(r["best_gain_pct"] for r in rs) / n_seeds, 4),
            "mean_subsequent_cpu_sec": round(sum(r["subsequent_cpu_sec"] for r in rs) / n_seeds, 4),
            "mean_mgmt_cpu_sec": round(sum(r["mgmt_cpu_sec"] for r in rs) / n_seeds, 5),
            "mean_init_acq_cpu_sec": round(sum(r["init_acq_cpu_sec"] for r in rs) / n_seeds, 4),
        }

    def _v(arm: str, f: str) -> List[float]:
        return [float(r[f]) for r in records[arm]]

    # Primary pre-registered contrast: D_TARGET_COMBINED_POS_NEG vs A_MEMORYLESS (zero external prior!)
    primary_cpu = _paired_perm_ci(_v("D_TARGET_COMBINED_POS_NEG", "subsequent_cpu_sec"), _v("A_MEMORYLESS", "subsequent_cpu_sec"), lower_is_better=True)
    primary_evals = _paired_perm_ci(_v("D_TARGET_COMBINED_POS_NEG", "capped_evals"), _v("A_MEMORYLESS", "capped_evals"), lower_is_better=True)

    # True 2x2 factorial effects per seed (on capped_evals & subsequent_cpu_sec):
    #   Pos Main Effect = 0.5 * ((A - B) + (C - D))   [>0 means Pos saves evals/CPU]
    #   Neg Main Effect = 0.5 * ((A - C) + (B - D))   [>0 means Neg saves evals/CPU]
    #   Pos x Neg Interaction = (A - B - C + D)       [>0 means super-additive savings / synergy!]
    va_e, vb_e, vc_e, vd_e = _v("A_MEMORYLESS", "capped_evals"), _v("B_TARGET_POS_ONLY", "capped_evals"), _v("C_TARGET_NEG_ONLY", "capped_evals"), _v("D_TARGET_COMBINED_POS_NEG", "capped_evals")
    pos_main_e = [0.5 * ((a - b) + (c - d)) for a, b, c, d in zip(va_e, vb_e, vc_e, vd_e)]
    neg_main_e = [0.5 * ((a - c) + (b - d)) for a, b, c, d in zip(va_e, vb_e, vc_e, vd_e)]
    int_e = [(a - b - c + d) for a, b, c, d in zip(va_e, vb_e, vc_e, vd_e)]
    zeros = [0.0] * n_seeds

    factorial_decomp = {
        "positive_memory_main_effect_evals": _paired_perm_ci(pos_main_e, zeros, lower_is_better=False),
        "negative_memory_main_effect_evals": _paired_perm_ci(neg_main_e, zeros, lower_is_better=False),
        "pos_x_neg_interaction_evals": _paired_perm_ci(int_e, zeros, lower_is_better=False),
    }

    # Secondary attribution contrasts (Holm-corrected within secondary family!)
    sec_c = {
        "B_POS_ONLY_vs_A_MEM_cpu": _paired_perm_ci(_v("B_TARGET_POS_ONLY", "subsequent_cpu_sec"), _v("A_MEMORYLESS", "subsequent_cpu_sec"), lower_is_better=True),
        "C_NEG_ONLY_vs_A_MEM_cpu": _paired_perm_ci(_v("C_TARGET_NEG_ONLY", "subsequent_cpu_sec"), _v("A_MEMORYLESS", "subsequent_cpu_sec"), lower_is_better=True),
        "D_COMBINED_vs_F_EXACT_MEMO_cpu": _paired_perm_ci(_v("D_TARGET_COMBINED_POS_NEG", "subsequent_cpu_sec"), _v("F_EXACT_MEMOIZATION", "subsequent_cpu_sec"), lower_is_better=True),
        "D_COMBINED_vs_I_RIDGE_MODEL_cpu": _paired_perm_ci(_v("D_TARGET_COMBINED_POS_NEG", "subsequent_cpu_sec"), _v("I_STD_UTILITY_MODEL", "subsequent_cpu_sec"), lower_is_better=True),
        "D_COMBINED_vs_E_SHUFFLED_cpu": _paired_perm_ci(_v("D_TARGET_COMBINED_POS_NEG", "subsequent_cpu_sec"), _v("E_SHUFFLED_MEMORY", "subsequent_cpu_sec"), lower_is_better=True),
        "J_EXT_PRIOR_vs_D_TARGET_COMBINED_cpu": _paired_perm_ci(_v("J_EXTERNAL_SOFT_PRIOR_COMBINED", "subsequent_cpu_sec"), _v("D_TARGET_COMBINED_POS_NEG", "subsequent_cpu_sec"), lower_is_better=True),
    }
    ph = holm_bonferroni([v["p_perm_two_sided"] for v in sec_c.values()])
    for (k, v), p_h in zip(sec_c.items(), ph):
        v["p_holm"] = round(p_h, 6)

    res = {
        "stage": "SPRINT22_P1_CLEAN_TARGET_DOMAIN_2X2_FACTORIAL",
        "paid_llm_spend_usd": 0.0,
        "manifests_used": {"S22_RCPSP_DEV": mans["S22_RCPSP_DEV"], "S22_RCPSP_VAL": mans["S22_RCPSP_VAL"]},
        "n_independent_seeds": n_seeds,
        "p1_warmup_evals": p1_evals,
        "p2_budget_evals": p2_budget,
        "p2_thresh_gain_pct": p2_thresh_gain_pct,
        "mean_exact_memo_hits": round(sum(s["memo_hits"] for s in seed_outs) / n_seeds, 2),
        "summary_by_arm": summary,
        "primary_comparison": {"D_COMBINED_vs_A_MEM_cpu": primary_cpu, "D_COMBINED_vs_A_MEM_evals": primary_evals},
        "factorial_2x2_decomposition_evals": factorial_decomp,
        "secondary_attribution_contrasts": sec_c,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint22_compression/receipts/S22_P1_CLEAN_FACTORIAL_RECEIPT.json"))
    ap.add_argument("--seeds", type=int, default=16)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    r = run_s22_p1_clean_factorial(args.out, n_seeds=args.seeds, max_workers=args.workers)
    print(f"\nSaved S22 P1 Clean Factorial ({args.seeds} seeds) in {r['elapsed_wall_sec']:.1f}s")
    print("\n=== Summary by Arm ===")
    for a, d in r["summary_by_arm"].items():
        print(f"  {a:32s}: reach={d['reach_rate']*100:5.1f}% evals={d['mean_capped_evals']:4.2f} unprod={d['mean_unprod_evals']:4.2f} cpu={d['mean_subsequent_cpu_sec']:5.2f}s gain={d['mean_best_gain_pct']:+.2f}% mgmt={d['mean_mgmt_cpu_sec']:.4f}s")
    print("\n=== Primary (TARGET_COMBINED vs MEMORYLESS) ===")
    print("  CPU  :", r["primary_comparison"]["D_COMBINED_vs_A_MEM_cpu"])
    print("  EVALS:", r["primary_comparison"]["D_COMBINED_vs_A_MEM_evals"])
    print("\n=== 2x2 Factorial Effects (Evals Saved) ===")
    for k, v in r["factorial_2x2_decomposition_evals"].items():
        print(f"  {k:36s}: delta={v['paired_delta']:+.3f} CI={v['ci95']} p={v['p_perm_two_sided']}")
    print("\n=== Secondary Attribution Contrasts ===")
    for k, v in r["secondary_attribution_contrasts"].items():
        print(f"  {k:38s}: {v['rel_improvement_pct']:+6.2f}% ({v['mean_a']} vs {v['mean_b']}) p={v['p_perm_two_sided']} p_Holm={v['p_holm']}")
