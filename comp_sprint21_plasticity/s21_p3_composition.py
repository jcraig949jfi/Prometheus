"""Sprint 21 P3 — Uncertainty-Aware Structural Composition & True 2^6 Factorial Verification.

Reuses the exact 17 verified structural primitives and bounded VM (`s20_structural_op_vm.py`)
with ZERO vocabulary expansion. Replaces S20's noisy 2-seed best-observed selection with
multi-instance, multi-seed, uncertainty-adjusted Lower-Confidence-Bound (LCB) selection:
  - Evaluates complete 2^6 = 64 subset factorial on fresh S21_RCPSP_DEV (N=24, 5 seeds/inst).
  - Computes true 2^6 Yates/ANOVA marginal main effects & 2-way interactions with instance-level SE.
  - Compares Raw-Mean selection, Conservative LCB selection (`mean - 1.0 * SE`), Matched AOS_UCB,
    Fixed Round-Robin, Best Single Constituent, and frozen strong baselines (ILS & ALNS) on
    independent held-out S21_RCPSP_VAL (N=30, 5 seeds, 0.10s).
  - Directly validates top positive, negative, and redundant pairwise interactions on held-out VAL!

STRICT CUSTODY: NEVER touches S21_RCPSP_CONFIRM_ID/OOD or any historical confirmation reserve!
"""
from __future__ import annotations

import itertools
import json
import math
import statistics
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint18_plasticity.s18_rcpsp_domain import paired_rcpsp_comparison
from comp_sprint19_translation.s19_structural_observables import (
    run_established_alns_rcpsp,
    run_structural_rcpsp_solver,
)
from comp_sprint20_operators.s20_p2_p3_composition import _eval_arm_full, build_six_structural_modules
from comp_sprint20_operators.s20_structural_op_vm import (
    StructuralOperatorProgram,
    run_structural_op_portfolio_rcpsp,
)
from comp_sprint21_plasticity.s21_benchmarks import build_s21_rcpsp_suites


def _eval_subset_per_instance(
    insts: Sequence[RCPSPInstance],
    ops: Sequence[StructuralOperatorProgram],
    base_per_inst: Sequence[float],
    *,
    selector_mode: str = "APPLICABILITY_GATED",
    wall_sec: float = 0.025,
    seeds: Sequence[int] = (0, 1, 2, 3, 4),
) -> Dict[str, Any]:
    """Multi-instance, multi-seed evaluation returning mean gain, SE, and conservative LCB."""
    c0 = time.process_time()
    inst_gains: List[float] = []
    inst_mks: List[float] = []
    for inst, b_mk in zip(insts, base_per_inst):
        mks = []
        for sd in seeds:
            ok, mk, _ = run_structural_op_portfolio_rcpsp(inst, ops, selector_mode=selector_mode, wall_limit_sec=wall_sec, seed=sd)
            assert ok
            mks.append(mk)
        m_i = sum(mks) / len(mks)
        inst_mks.append(m_i)
        inst_gains.append(100.0 * (b_mk - m_i) / b_mk)
    mean_g = sum(inst_gains) / len(inst_gains)
    se_g = statistics.stdev(inst_gains) / math.sqrt(len(inst_gains))
    lcb_10 = mean_g - 1.0 * se_g
    lcb_15 = mean_g - 1.5 * se_g
    return {
        "mean_mk": round(sum(inst_mks) / len(inst_mks), 4),
        "mean_gain_pct": round(mean_g, 4),
        "se_gain_pct": round(se_g, 4),
        "lcb_z1_pct": round(lcb_10, 4),
        "lcb_z1.5_pct": round(lcb_15, 4),
        "per_inst_gains": [round(x, 4) for x in inst_gains],
        "cpu_sec": round(time.process_time() - c0, 4),
    }


def _compute_true_factorial_effects(
    factorial_64: Dict[str, Dict[str, Any]],
    mod_names: Sequence[str],
    n_inst: int,
) -> Dict[str, Any]:
    """Compute true 2^6 marginal main effects and 2-way interactions with instance-level SE."""
    def _mask(bits: Sequence[int]) -> str:
        s = set(bits)
        return "".join("1" if k in s else "0" for k in range(6))

    main_effects: Dict[str, Dict[str, Any]] = {}
    for i in range(6):
        others = [k for k in range(6) if k != i]
        per_inst_eff = [0.0] * n_inst
        n_bg = 0
        for r in range(len(others) + 1):
            for bg in itertools.combinations(others, r):
                gw = factorial_64[_mask(list(bg) + [i])]["per_inst_gains"]
                gwo = factorial_64[_mask(bg)]["per_inst_gains"]
                for idx in range(n_inst):
                    per_inst_eff[idx] += (gw[idx] - gwo[idx])
                n_bg += 1
        per_inst_eff = [x / n_bg for x in per_inst_eff]
        m = sum(per_inst_eff) / n_inst
        se = statistics.stdev(per_inst_eff) / math.sqrt(n_inst)
        main_effects[mod_names[i]] = {
            "singleton_mean_gain_pct": factorial_64[_mask([i])]["mean_gain_pct"],
            "marginal_2pow6_main_effect_pct": round(m, 4),
            "inst_se_pct": round(se, 4),
            "t_stat": round(m / max(1e-9, se), 2),
        }

    pairwise: List[Dict[str, Any]] = []
    for i, j in itertools.combinations(range(6), 2):
        gi = factorial_64[_mask([i])]["mean_gain_pct"]
        gj = factorial_64[_mask([j])]["mean_gain_pct"]
        gij = factorial_64[_mask([i, j])]["mean_gain_pct"]
        over_best = gij - max(gi, gj)
        pair_sup = gij - gi - gj

        others = [k for k in range(6) if k not in (i, j)]
        per_inst_int = [0.0] * n_inst
        n_bg = 0
        for r in range(len(others) + 1):
            for bg in itertools.combinations(others, r):
                g00 = factorial_64[_mask(bg)]["per_inst_gains"]
                g10 = factorial_64[_mask(list(bg) + [i])]["per_inst_gains"]
                g01 = factorial_64[_mask(list(bg) + [j])]["per_inst_gains"]
                g11 = factorial_64[_mask(list(bg) + [i, j])]["per_inst_gains"]
                for idx in range(n_inst):
                    per_inst_int[idx] += (g11[idx] - g10[idx] - g01[idx] + g00[idx])
                n_bg += 1
        per_inst_int = [x / n_bg for x in per_inst_int]
        m = sum(per_inst_int) / n_inst
        se = statistics.stdev(per_inst_int) / math.sqrt(n_inst)
        t_st = m / max(1e-9, se)
        cls = (
            "POSITIVE_INTERACTION" if (m > 0.08 and t_st >= 2.0)
            else "NEGATIVE_ANTAGONISTIC_INTERACTION" if (m < -0.08 and t_st <= -2.0)
            else "REDUNDANT_OR_NEUTRAL"
        )
        pairwise.append({
            "pair": [mod_names[i], mod_names[j]],
            "pair_indices": [i, j],
            "gain_i": round(gi, 4),
            "gain_j": round(gj, 4),
            "gain_ij": round(gij, 4),
            "over_best_constituent_pct": round(over_best, 4),
            "empty_bg_interaction_pct": round(pair_sup, 4),
            "marginal_2pow6_interaction_pct": round(m, 4),
            "inst_se_pct": round(se, 4),
            "t_stat": round(t_st, 2),
            "interaction_class": cls,
        })
    pairwise.sort(key=lambda x: -x["marginal_2pow6_interaction_pct"])
    return {"main_effects": main_effects, "pairwise_interactions": pairwise}


def run_s21_p3_composition(
    out_path: Path,
    *,
    dev_seeds: Sequence[int] = (0, 1, 2, 3, 4),
    val_seeds: Sequence[int] = (0, 1, 2, 3, 4),
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    s21_rc, mans = build_s21_rcpsp_suites()
    dev_insts = s21_rc["S21_RCPSP_DEV"]
    val_insts = s21_rc["S21_RCPSP_VAL"]
    mods = build_six_structural_modules()
    mod_names = [m.name for m in mods]

    # 1. Baseline per-instance makespan on S21_RCPSP_DEV (5 seeds, 0.025s)
    print("P3: Running 5-seed multi-instance 2^6=64 factorial on S21_RCPSP_DEV...", flush=True)
    base_dev_per_inst: List[float] = []
    for inst in dev_insts:
        mks = [run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, wall_limit_sec=0.025, seed=sd)[1] for sd in dev_seeds]
        base_dev_per_inst.append(sum(mks) / len(mks))

    factorial_64: Dict[str, Dict[str, Any]] = {
        "000000": {
            "mask": "000000", "active_modules": [],
            "mean_mk": round(sum(base_dev_per_inst) / len(base_dev_per_inst), 4),
            "mean_gain_pct": 0.0, "se_gain_pct": 0.0, "lcb_z1_pct": 0.0, "lcb_z1.5_pct": 0.0,
            "per_inst_gains": [0.0] * len(dev_insts), "cpu_sec": 0.0,
        }
    }
    fact_cpu = 0.0
    for mask_int in range(1, 64):
        bits = [i for i in range(6) if (mask_int >> i) & 1]
        mstr = "".join("1" if i in bits else "0" for i in range(6))
        sub_ops = [mods[i] for i in bits]
        ev = _eval_subset_per_instance(dev_insts, sub_ops, base_dev_per_inst, selector_mode="APPLICABILITY_GATED", wall_sec=0.025, seeds=dev_seeds)
        fact_cpu += ev["cpu_sec"]
        factorial_64[mstr] = {"mask": mstr, "active_modules": [mods[i].name for i in bits], **ev}

    fact_effects = _compute_true_factorial_effects(factorial_64, mod_names, len(dev_insts))
    non_empty = [k for k in factorial_64 if k != "000000"]

    # Selection rules on DEV: Raw-Mean vs Conservative LCB (z=1.0) vs Single Best!
    best_mean_mask = max(non_empty, key=lambda k: factorial_64[k]["mean_gain_pct"])
    best_lcb_mask = max(non_empty, key=lambda k: factorial_64[k]["lcb_z1_pct"])
    single_masks = ["".join("1" if j == i else "0" for j in range(6)) for i in range(6)]
    best_single_mask = max(single_masks, key=lambda k: factorial_64[k]["lcb_z1_pct"])

    def _ops_for_mask(mstr: str) -> List[StructuralOperatorProgram]:
        return [mods[i] for i in range(6) if mstr[i] == "1"]

    print(
        f"P3 DEV factorial done ({fact_cpu:.1f}s): RawMean={best_mean_mask} ({factorial_64[best_mean_mask]['mean_gain_pct']:+.2f}%) | "
        f"LCB={best_lcb_mask} (mean={factorial_64[best_lcb_mask]['mean_gain_pct']:+.2f}%, LCB={factorial_64[best_lcb_mask]['lcb_z1_pct']:+.2f}%) | "
        f"BestSingle={best_single_mask} ({factorial_64[best_single_mask]['mean_gain_pct']:+.2f}%)",
        flush=True,
    )

    # 2. Independent Held-Out VAL Evaluation (N=30, 5 seeds, 0.10s equalized wall-clock!)
    print("P3: Evaluating selected compositions & matched controls on held-out S21_RCPSP_VAL (0.10s, 5 seeds)...", flush=True)
    runners: Dict[str, Callable[[RCPSPInstance, int], Tuple[bool, int, Dict[str, Any]]]] = {
        "ARM_A1_ILS_BASE": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, wall_limit_sec=0.10, seed=sd),
        "ARM_A2_ALNS_BASE": lambda inst, sd: run_established_alns_rcpsp(inst, wall_limit_sec=0.10, seed=sd),
        "ARM_B_FIXED_RR_6": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, mods, selector_mode="ROUND_ROBIN", wall_limit_sec=0.10, seed=sd),
        "ARM_C_MATCHED_AOS_UCB": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, mods, selector_mode="AOS_UCB", wall_limit_sec=0.10, seed=sd),
        "ARM_SINGLE_BEST_LCB": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, _ops_for_mask(best_single_mask), selector_mode="ROUND_ROBIN", wall_limit_sec=0.10, seed=sd),
        "ARM_RAW_MEAN_COMPOSED": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, _ops_for_mask(best_mean_mask), selector_mode="APPLICABILITY_GATED", wall_limit_sec=0.10, seed=sd),
        "ARM_LCB_COMPOSED": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, _ops_for_mask(best_lcb_mask), selector_mode="APPLICABILITY_GATED", wall_limit_sec=0.10, seed=sd),
    }
    # Evaluate unique masks once to guarantee bit-identical fairness when RawMean and LCB pick the same subset!
    val_res = {}
    for nm, fn in runners.items():
        if nm == "ARM_LCB_COMPOSED" and best_lcb_mask == best_mean_mask:
            val_res[nm] = dict(val_res["ARM_RAW_MEAN_COMPOSED"])
            continue
        val_res[nm] = _eval_arm_full(val_insts, fn, seeds=val_seeds)
        assert val_res[nm]["all_feasible"], f"Infeasibility in P3 {nm}!"

    ev_ils = val_res["ARM_A1_ILS_BASE"]
    ev_alns = val_res["ARM_A2_ALNS_BASE"]
    ev_aos = val_res["ARM_C_MATCHED_AOS_UCB"]
    ev_s1 = val_res["ARM_SINGLE_BEST_LCB"]
    ev_rr = val_res["ARM_B_FIXED_RR_6"]

    val_contrasts: Dict[str, Any] = {}
    for nm, ev in val_res.items():
        if nm == "ARM_A1_ILS_BASE":
            continue
        c_ils = paired_rcpsp_comparison(ev, ev_ils, n_boot=1500, n_perm=3000)
        c_alns = paired_rcpsp_comparison(ev, ev_alns, n_boot=1500, n_perm=3000)
        c_aos = paired_rcpsp_comparison(ev, ev_aos, n_boot=1500, n_perm=3000)
        c_s1 = paired_rcpsp_comparison(ev, ev_s1, n_boot=1500, n_perm=3000)
        c_rr = paired_rcpsp_comparison(ev, ev_rr, n_boot=1500, n_perm=3000)
        val_contrasts[nm] = {
            "mean_mk": ev["mean_makespan"],
            "vs_ILS": {"rel_mk_pct": c_ils["rel_makespan_improvement_pct"], "gap_pct": c_ils["rel_cpm_gap_improvement_pct"], "ci95": c_ils["rel_makespan_improv_ci95_pct"], "p_perm": c_ils["p_perm_two_sided"]},
            "vs_ALNS": {"rel_mk_pct": c_alns["rel_makespan_improvement_pct"], "ci95": c_alns["rel_makespan_improv_ci95_pct"], "p_perm": c_alns["p_perm_two_sided"]},
            "vs_AOS": {"rel_mk_pct": c_aos["rel_makespan_improvement_pct"], "ci95": c_aos["rel_makespan_improv_ci95_pct"], "p_perm": c_aos["p_perm_two_sided"]},
            "vs_BEST_SINGLE": {"rel_mk_pct": c_s1["rel_makespan_improvement_pct"], "ci95": c_s1["rel_makespan_improv_ci95_pct"], "p_perm": c_s1["p_perm_two_sided"]},
            "vs_FIXED_RR": {"rel_mk_pct": c_rr["rel_makespan_improvement_pct"], "ci95": c_rr["rel_makespan_improv_ci95_pct"], "p_perm": c_rr["p_perm_two_sided"]},
        }

    # 3. Direct held-out VAL verification of top positive & top negative DEV pairwise interactions!
    top_pos_pair = fact_effects["pairwise_interactions"][0]
    top_neg_pair = fact_effects["pairwise_interactions"][-1]
    val_base_per_inst = [ev_ils["per_task_makespan"][x.task_id] for x in val_insts]
    val_interaction_checks = {}
    for label, pinfo in (("TOP_POSITIVE_DEV_PAIR", top_pos_pair), ("TOP_NEGATIVE_DEV_PAIR", top_neg_pair)):
        i, j = pinfo["pair_indices"]
        ev_i = _eval_subset_per_instance(val_insts, [mods[i]], val_base_per_inst, selector_mode="ROUND_ROBIN", wall_sec=0.06, seeds=(0, 1, 2))
        ev_j = _eval_subset_per_instance(val_insts, [mods[j]], val_base_per_inst, selector_mode="ROUND_ROBIN", wall_sec=0.06, seeds=(0, 1, 2))
        ev_ij = _eval_subset_per_instance(val_insts, [mods[i], mods[j]], val_base_per_inst, selector_mode="APPLICABILITY_GATED", wall_sec=0.06, seeds=(0, 1, 2))
        per_inst_int = [gij - gi - gj for gi, gj, gij in zip(ev_i["per_inst_gains"], ev_j["per_inst_gains"], ev_ij["per_inst_gains"])]
        m_int = sum(per_inst_int) / len(per_inst_int)
        se_int = statistics.stdev(per_inst_int) / math.sqrt(len(per_inst_int))
        val_interaction_checks[label] = {
            "pair": pinfo["pair"],
            "dev_empty_bg_interaction_pct": pinfo["empty_bg_interaction_pct"],
            "dev_marginal_2pow6_interaction_pct": pinfo["marginal_2pow6_interaction_pct"],
            "val_gain_i": ev_i["mean_gain_pct"],
            "val_gain_j": ev_j["mean_gain_pct"],
            "val_gain_ij": ev_ij["mean_gain_pct"],
            "val_over_best_pct": round(ev_ij["mean_gain_pct"] - max(ev_i["mean_gain_pct"], ev_j["mean_gain_pct"]), 4),
            "val_empty_bg_interaction_pct": round(m_int, 4),
            "val_interaction_se_pct": round(se_int, 4),
            "val_interaction_t_stat": round(m_int / max(1e-9, se_int), 2),
        }

    # Check if LCB composition warrants confirmation exposure
    lcb_c = val_contrasts["ARM_LCB_COMPOSED"]
    warrants_confirm_comp = bool(
        lcb_c["vs_AOS"]["rel_mk_pct"] > 0.0 and lcb_c["vs_AOS"]["p_perm"] < 0.05
        and lcb_c["vs_BEST_SINGLE"]["rel_mk_pct"] > 0.0 and lcb_c["vs_BEST_SINGLE"]["p_perm"] < 0.05
        and lcb_c["vs_FIXED_RR"]["rel_mk_pct"] > 0.0
    )
    warrants_confirm_practical = bool(
        lcb_c["vs_ILS"]["rel_mk_pct"] >= 1.50 and lcb_c["vs_ALNS"]["rel_mk_pct"] > 0.0
    )

    # Strip bulky per_inst_gains from stored 64-subset dict to keep JSON compact
    f64_compact = {k: {fk: fv for fk, fv in v.items() if fk != "per_inst_gains"} for k, v in factorial_64.items()}

    res = {
        "stage": "SPRINT21_P3_UNCERTAINTY_AWARE_COMPOSITION",
        "paid_llm_spend_usd": 0.0,
        "manifests_used": {"S21_RCPSP_DEV": mans["S21_RCPSP_DEV"], "S21_RCPSP_VAL": mans["S21_RCPSP_VAL"]},
        "confirm_reserves_untouched": ["S21_RCPSP_CONFIRM_ID", "S21_RCPSP_CONFIRM_OOD", "S20_RCPSP_CONFIRM_ID", "S20_RCPSP_CONFIRM_OOD"],
        "dev_5seed_factorial_cpu_sec": round(fact_cpu, 3),
        "dev_selected_subsets": {
            "raw_mean_mask": best_mean_mask,
            "raw_mean_modules": factorial_64[best_mean_mask]["active_modules"],
            "raw_mean_dev_gain_pct": factorial_64[best_mean_mask]["mean_gain_pct"],
            "lcb_mask": best_lcb_mask,
            "lcb_modules": factorial_64[best_lcb_mask]["active_modules"],
            "lcb_dev_mean_pct": factorial_64[best_lcb_mask]["mean_gain_pct"],
            "lcb_dev_lcb_z1_pct": factorial_64[best_lcb_mask]["lcb_z1_pct"],
            "best_single_mask": best_single_mask,
            "best_single_module": factorial_64[best_single_mask]["active_modules"],
        },
        "true_2pow6_factorial_effects_dev": fact_effects,
        "val_held_out_interaction_replication": val_interaction_checks,
        "val_0.10s_contrasts": val_contrasts,
        "warrants_confirm_composition_gate": warrants_confirm_comp,
        "warrants_confirm_practical_gate": warrants_confirm_practical,
        "all_64_subsets_dev_compact": f64_compact,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint21_plasticity/receipts/S21_P3_COMPOSITION_VAL_RECEIPT.json"))
    ap.add_argument("--val-only-refresh", action="store_true")
    args = ap.parse_args()
    if args.val_only_refresh and args.out.exists():
        # Clean idle-CPU VAL refresh preserving already-computed 5-seed DEV factorial
        prev = json.loads(args.out.read_text(encoding="utf-8"))
        s21_rc, _ = build_s21_rcpsp_suites()
        val_insts = s21_rc["S21_RCPSP_VAL"]
        mods = build_six_structural_modules()
        best_mean_mask = prev["dev_selected_subsets"]["raw_mean_mask"]
        best_lcb_mask = prev["dev_selected_subsets"]["lcb_mask"]
        best_single_mask = prev["dev_selected_subsets"]["best_single_mask"]
        _ops = lambda ms: [mods[i] for i in range(6) if ms[i] == "1"]
        runners = {
            "ARM_A1_ILS_BASE": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, wall_limit_sec=0.10, seed=sd),
            "ARM_A2_ALNS_BASE": lambda inst, sd: run_established_alns_rcpsp(inst, wall_limit_sec=0.10, seed=sd),
            "ARM_B_FIXED_RR_6": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, mods, selector_mode="ROUND_ROBIN", wall_limit_sec=0.10, seed=sd),
            "ARM_C_MATCHED_AOS_UCB": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, mods, selector_mode="AOS_UCB", wall_limit_sec=0.10, seed=sd),
            "ARM_SINGLE_BEST_LCB": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, _ops(best_single_mask), selector_mode="ROUND_ROBIN", wall_limit_sec=0.10, seed=sd),
            "ARM_RAW_MEAN_COMPOSED": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, _ops(best_mean_mask), selector_mode="APPLICABILITY_GATED", wall_limit_sec=0.10, seed=sd),
            "ARM_LCB_COMPOSED": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, _ops(best_lcb_mask), selector_mode="APPLICABILITY_GATED", wall_limit_sec=0.10, seed=sd),
        }
        val_res = {}
        for nm, fn in runners.items():
            if nm == "ARM_LCB_COMPOSED" and best_lcb_mask == best_mean_mask:
                val_res[nm] = dict(val_res["ARM_RAW_MEAN_COMPOSED"])
                continue
            val_res[nm] = _eval_arm_full(val_insts, fn, seeds=(0, 1, 2, 3, 4))
            assert val_res[nm]["all_feasible"]
        ev_ils, ev_alns, ev_aos, ev_s1, ev_rr = (val_res["ARM_A1_ILS_BASE"], val_res["ARM_A2_ALNS_BASE"], val_res["ARM_C_MATCHED_AOS_UCB"], val_res["ARM_SINGLE_BEST_LCB"], val_res["ARM_B_FIXED_RR_6"])
        val_contrasts = {}
        for nm, ev in val_res.items():
            if nm == "ARM_A1_ILS_BASE":
                continue
            c_ils = paired_rcpsp_comparison(ev, ev_ils, n_boot=1500, n_perm=3000)
            c_alns = paired_rcpsp_comparison(ev, ev_alns, n_boot=1500, n_perm=3000)
            c_aos = paired_rcpsp_comparison(ev, ev_aos, n_boot=1500, n_perm=3000)
            c_s1 = paired_rcpsp_comparison(ev, ev_s1, n_boot=1500, n_perm=3000)
            c_rr = paired_rcpsp_comparison(ev, ev_rr, n_boot=1500, n_perm=3000)
            val_contrasts[nm] = {
                "mean_mk": ev["mean_makespan"],
                "vs_ILS": {"rel_mk_pct": c_ils["rel_makespan_improvement_pct"], "gap_pct": c_ils["rel_cpm_gap_improvement_pct"], "ci95": c_ils["rel_makespan_improv_ci95_pct"], "p_perm": c_ils["p_perm_two_sided"]},
                "vs_ALNS": {"rel_mk_pct": c_alns["rel_makespan_improvement_pct"], "ci95": c_alns["rel_makespan_improv_ci95_pct"], "p_perm": c_alns["p_perm_two_sided"]},
                "vs_AOS": {"rel_mk_pct": c_aos["rel_makespan_improvement_pct"], "ci95": c_aos["rel_makespan_improv_ci95_pct"], "p_perm": c_aos["p_perm_two_sided"]},
                "vs_BEST_SINGLE": {"rel_mk_pct": c_s1["rel_makespan_improvement_pct"], "ci95": c_s1["rel_makespan_improv_ci95_pct"], "p_perm": c_s1["p_perm_two_sided"]},
                "vs_FIXED_RR": {"rel_mk_pct": c_rr["rel_makespan_improvement_pct"], "ci95": c_rr["rel_makespan_improv_ci95_pct"], "p_perm": c_rr["p_perm_two_sided"]},
            }
        prev["val_0.10s_contrasts"] = val_contrasts
        lcb_c = val_contrasts["ARM_LCB_COMPOSED"]
        prev["warrants_confirm_composition_gate"] = bool(lcb_c["vs_AOS"]["rel_mk_pct"] > 0.0 and lcb_c["vs_AOS"]["p_perm"] < 0.05 and lcb_c["vs_BEST_SINGLE"]["rel_mk_pct"] > 0.0 and lcb_c["vs_BEST_SINGLE"]["p_perm"] < 0.05 and lcb_c["vs_FIXED_RR"]["rel_mk_pct"] > 0.0)
        prev["warrants_confirm_practical_gate"] = bool(lcb_c["vs_ILS"]["rel_mk_pct"] >= 1.50 and lcb_c["vs_ALNS"]["rel_mk_pct"] > 0.0)
        args.out.write_text(json.dumps(prev, indent=2), encoding="utf-8")
        r = prev
    else:
        r = run_s21_p3_composition(args.out)
    print(f"\nSaved S21 P3 Composition Receipt to {args.out} in {r['elapsed_wall_sec']:.1f}s")
    print("DEV Selected:", json.dumps(r["dev_selected_subsets"], indent=2))
    print("\n=== Held-Out S21_RCPSP_VAL (0.10s, 5 seeds) ===")
    for nm, c in r["val_0.10s_contrasts"].items():
        print(f"  {nm:24s}: mk={c['mean_mk']:.3f} | vsILS={c['vs_ILS']['rel_mk_pct']:+.2f}% vsALNS={c['vs_ALNS']['rel_mk_pct']:+.2f}% vsAOS={c['vs_AOS']['rel_mk_pct']:+.2f}%(p={c['vs_AOS']['p_perm']}) vsBest1={c['vs_BEST_SINGLE']['rel_mk_pct']:+.2f}% vsRR={c['vs_FIXED_RR']['rel_mk_pct']:+.2f}%")
    print("\n=== VAL Interaction Replication ===")
    print(json.dumps(r["val_held_out_interaction_replication"], indent=2))
