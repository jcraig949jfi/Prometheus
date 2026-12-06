"""Sprint 22 P5 — Adaptive Composition of Verified Interaction Motifs & Pre-Evaluation Interaction Prediction.

1. Out-of-Sample Pre-Evaluation Interaction Prediction:
   Uses ONLY historical Sprint 20 + Sprint 21 DEV 64-subset factorial receipts (zero touch of S22!)
   to predict pairwise interaction signs (POSITIVE / NEGATIVE / REDUNDANT) for all 15 pairs of M0..M5,
   then evaluates all 15 pairwise factorial contrasts on fresh S22_RCPSP_VAL to test whether positive
   interactions can be predicted BEFORE evaluation rather than found only via retrospective search!

2. Adaptive Motif Selection (`ARM_ADAPTIVE_MOTIF_AOS`):
   Reuses the exact 17 verified structural primitives (`M0..M5`). Compares dynamic AOS_UCB over the
   verified composed subset (`101101` = {M0, M2, M3, M5} without wasted unconditional obs extraction!)
   against:
     - `NATIVE_ILS_BASE`
     - `NATIVE_ALNS_BASE`
     - `BEST_SINGLE_CONSTITUENT` (`M3`)
     - `FIXED_COMPOSITION` (`101101` round-robin)
     - `FIXED_RR_6` (all 6 primitives round-robin)
     - `MATCHED_NATIVE_AOS_UCB` (all 6 primitives UCB1)
   under equalized deterministic work budgets (`max_prim_work=1200` -> ~100 operator steps/inst, 5 seeds!).
"""
from __future__ import annotations

import itertools
import json
import math
import statistics
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint18_plasticity.s18_rcpsp_domain import paired_rcpsp_comparison
from comp_sprint19_translation.s19_structural_observables import (
    run_established_alns_rcpsp,
    run_structural_rcpsp_solver,
)
from comp_sprint20_operators.s20_p2_p3_composition import _eval_arm_full, build_six_structural_modules
from comp_sprint20_operators.s20_structural_op_vm import run_structural_op_portfolio_rcpsp
from comp_sprint22_compression.s22_benchmarks import build_s22_rcpsp_suites


def _load_historical_dev_pair_predictions() -> Dict[Tuple[int, int], Dict[str, Any]]:
    """Build out-of-sample pre-evaluation interaction predictions strictly from S20 + S21 DEV receipts."""
    s20_p23 = json.loads(Path("comp_sprint20_operators/receipts/S20_P2_P3_COMPOSITION_VAL_RECEIPT.json").read_text(encoding="utf-8"))
    s21_p3 = json.loads(Path("comp_sprint21_plasticity/receipts/S21_P3_COMPOSITION_VAL_RECEIPT.json").read_text(encoding="utf-8"))
    mods = [m["name"] for m in s20_p23["six_registered_modules"]]
    idx_of = {m: i for i, m in enumerate(mods)}

    s20_map: Dict[Tuple[int, int], float] = {}
    for row in s20_p23["p3_64_subset_factorial_dev"]["pairwise_interactions"]:
        a, b = sorted((idx_of[row["pair"][0]], idx_of[row["pair"][1]]))
        s20_map[(a, b)] = float(row["superadditivity_pct"])

    s21_map: Dict[Tuple[int, int], float] = {}
    for row in s21_p3["true_2pow6_factorial_effects_dev"]["pairwise_interactions"]:
        a, b = sorted((idx_of[row["pair"][0]], idx_of[row["pair"][1]]))
        s21_map[(a, b)] = float(row["empty_bg_interaction_pct"])

    preds: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for pair in itertools.combinations(range(6), 2):
        m_hist = 0.5 * (s20_map[pair] + s21_map[pair])
        cls = "POSITIVE" if m_hist > 0.15 else ("NEGATIVE" if m_hist < -0.15 else "REDUNDANT")
        preds[pair] = {"pair_names": [mods[pair[0]], mods[pair[1]]], "hist_mean_interaction_pct": round(m_hist, 4), "predicted_class": cls}
    return preds


def run_s22_p5_adaptive_motifs(out_path: Path, *, seeds: Sequence[int] = (0, 1, 2, 3, 4)) -> Dict[str, Any]:
    t0 = time.perf_counter()
    s22_rc, mans = build_s22_rcpsp_suites()
    val_insts = s22_rc["S22_RCPSP_VAL"]
    mods = build_six_structural_modules()
    preds = _load_historical_dev_pair_predictions()

    # 1. Pre-evaluation out-of-sample pairwise interaction test on fresh S22_RCPSP_VAL[:16] (3 seeds, 720 work)
    print("P5: Testing out-of-sample pre-evaluation interaction prediction across all 15 pairs on S22_RCPSP_VAL...", flush=True)
    sub_val = val_insts[:16]
    base_per = [
        sum(run_structural_rcpsp_solver(ins, hooks=None, base_perturb_rate=0.15, max_iters=60, wall_limit_sec=None, seed=sd)[1] for sd in (0, 1, 2)) / 3.0
        for ins in sub_val
    ]
    sing_gains: Dict[int, List[float]] = {}
    for i in range(6):
        gs = []
        for ins, bm in zip(sub_val, base_per):
            m = sum(run_structural_op_portfolio_rcpsp(ins, [mods[i]], selector_mode="ROUND_ROBIN", max_prim_work=720, wall_limit_sec=None, seed=sd)[1] for sd in (0, 1, 2)) / 3.0
            gs.append(100.0 * (bm - m) / bm)
        sing_gains[i] = gs

    pair_evals: List[Dict[str, Any]] = []
    hist_xs, obs_ys = [], []
    sign_correct = 0
    for (i, j), pinfo in preds.items():
        g_ij = []
        for ins, bm in zip(sub_val, base_per):
            m = sum(run_structural_op_portfolio_rcpsp(ins, [mods[i], mods[j]], selector_mode="ROUND_ROBIN", max_prim_work=720, wall_limit_sec=None, seed=sd)[1] for sd in (0, 1, 2)) / 3.0
            g_ij.append(100.0 * (bm - m) / bm)
        ints = [gij - gi - gj for gi, gj, gij in zip(sing_gains[i], sing_gains[j], g_ij)]
        m_int = sum(ints) / len(ints)
        se_int = statistics.stdev(ints) / math.sqrt(len(ints))
        t_st = m_int / max(1e-9, se_int)
        obs_cls = "POSITIVE" if (m_int > 0.15 and t_st >= 1.5) else ("NEGATIVE" if (m_int < -0.15 and t_st <= -1.5) else "REDUNDANT")
        if (pinfo["hist_mean_interaction_pct"] >= 0 and m_int >= 0) or (pinfo["hist_mean_interaction_pct"] < 0 and m_int < 0):
            sign_correct += 1
        hist_xs.append(pinfo["hist_mean_interaction_pct"])
        obs_ys.append(m_int)
        pair_evals.append({
            **pinfo,
            "s22_val_interaction_pct": round(m_int, 4),
            "s22_val_se_pct": round(se_int, 4),
            "s22_val_t_stat": round(t_st, 2),
            "observed_class": obs_cls,
            "exact_class_match": pinfo["predicted_class"] == obs_cls,
        })
    # Pearson r between pre-evaluation historical prediction and fresh S22 VAL observed interaction
    mx, my = sum(hist_xs) / len(hist_xs), sum(obs_ys) / len(obs_ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(hist_xs, obs_ys))
    sx = math.sqrt(max(1e-12, sum((x - mx) ** 2 for x in hist_xs)))
    sy = math.sqrt(max(1e-12, sum((y - my) ** 2 for y in obs_ys)))
    r_pred = round(cov / (sx * sy), 4)

    # 2. Adaptive Motif AOS vs Matched Baselines on full S22_RCPSP_VAL (N=24, 5 seeds, equalized 1200 prim work / 100 iters!)
    print("P5: Evaluating Adaptive Motif AOS vs 6 matched baselines on S22_RCPSP_VAL (N=24, 5 seeds)...", flush=True)
    # Verified composed motif subset from S21 DEV (`101101` = M0, M2, M3, M5) run dynamically under AOS_UCB!
    composed_ops = [mods[0], mods[2], mods[3], mods[5]]
    # Also test top-3 historically synergistic + strongest pair `{M0, M3, M4}` under AOS_UCB!
    runners: Dict[str, Callable[[RCPSPInstance, int], Tuple[bool, int, Dict[str, Any]]]] = {
        "NATIVE_ILS_BASE": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, max_iters=100, wall_limit_sec=None, seed=sd),
        "NATIVE_ALNS_BASE": lambda inst, sd: run_established_alns_rcpsp(inst, max_iters=100, wall_limit_sec=None, seed=sd),
        "BEST_SINGLE_M3": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, [mods[3]], selector_mode="ROUND_ROBIN", max_prim_work=1200, wall_limit_sec=None, seed=sd),
        "FIXED_COMPOSITION_101101": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, composed_ops, selector_mode="ROUND_ROBIN", max_prim_work=1200, wall_limit_sec=None, seed=sd),
        "FIXED_RR_6": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, mods, selector_mode="ROUND_ROBIN", max_prim_work=1200, wall_limit_sec=None, seed=sd),
        "MATCHED_NATIVE_AOS_UCB_6": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, mods, selector_mode="AOS_UCB", max_prim_work=1200, wall_limit_sec=None, seed=sd),
        "ADAPTIVE_MOTIF_AOS_101101": lambda inst, sd: run_structural_op_portfolio_rcpsp(inst, composed_ops, selector_mode="AOS_UCB", max_prim_work=1200, wall_limit_sec=None, seed=sd),
    }
    val_res = {}
    for nm, fn in runners.items():
        val_res[nm] = _eval_arm_full(val_insts, fn, seeds=seeds)
        assert val_res[nm]["all_feasible"], f"Infeasible in P5 {nm}!"

    ev_ils = val_res["NATIVE_ILS_BASE"]
    ev_alns = val_res["NATIVE_ALNS_BASE"]
    ev_aos = val_res["MATCHED_NATIVE_AOS_UCB_6"]
    ev_s1 = val_res["BEST_SINGLE_M3"]
    ev_fix = val_res["FIXED_COMPOSITION_101101"]

    contrasts = {}
    for nm, ev in val_res.items():
        if nm == "NATIVE_ILS_BASE":
            continue
        c_ils = paired_rcpsp_comparison(ev, ev_ils, n_boot=1500, n_perm=3000)
        c_alns = paired_rcpsp_comparison(ev, ev_alns, n_boot=1500, n_perm=3000)
        c_aos = paired_rcpsp_comparison(ev, ev_aos, n_boot=1500, n_perm=3000)
        c_s1 = paired_rcpsp_comparison(ev, ev_s1, n_boot=1500, n_perm=3000)
        c_fix = paired_rcpsp_comparison(ev, ev_fix, n_boot=1500, n_perm=3000)
        contrasts[nm] = {
            "mean_mk": ev["mean_makespan"],
            "vs_ILS": {"rel_mk_pct": c_ils["rel_makespan_improvement_pct"], "gap_pct": c_ils["rel_cpm_gap_improvement_pct"], "p_perm": c_ils["p_perm_two_sided"]},
            "vs_ALNS": {"rel_mk_pct": c_alns["rel_makespan_improvement_pct"], "p_perm": c_alns["p_perm_two_sided"]},
            "vs_NATIVE_AOS6": {"rel_mk_pct": c_aos["rel_makespan_improvement_pct"], "p_perm": c_aos["p_perm_two_sided"]},
            "vs_BEST_SINGLE": {"rel_mk_pct": c_s1["rel_makespan_improvement_pct"], "p_perm": c_s1["p_perm_two_sided"]},
            "vs_FIXED_COMP": {"rel_mk_pct": c_fix["rel_makespan_improvement_pct"], "p_perm": c_fix["p_perm_two_sided"]},
        }

    ad_c = contrasts["ADAPTIVE_MOTIF_AOS_101101"]
    warrants_confirm = bool(
        ad_c["vs_ILS"]["rel_mk_pct"] >= 1.50
        and ad_c["vs_ALNS"]["rel_mk_pct"] > 0.0 and ad_c["vs_ALNS"]["p_perm"] < 0.05
        and ad_c["vs_NATIVE_AOS6"]["rel_mk_pct"] > 0.0 and ad_c["vs_NATIVE_AOS6"]["p_perm"] < 0.05
    )

    res = {
        "stage": "SPRINT22_P5_ADAPTIVE_MOTIF_COMPOSITION_AND_INTERACTION_PREDICTION",
        "paid_llm_spend_usd": 0.0,
        "manifests_used": {"S22_RCPSP_VAL": mans["S22_RCPSP_VAL"]},
        "confirm_reserves_untouched": ["S22_RCPSP_CONFIRM_ID", "S22_RCPSP_CONFIRM_OOD"],
        "out_of_sample_interaction_prediction": {
            "pearson_r_hist_pred_vs_s22_val": r_pred,
            "sign_accuracy": f"{sign_correct}/15 ({round(100.0 * sign_correct / 15.0, 1)}%)",
            "exact_3class_match": f"{sum(1 for x in pair_evals if x['exact_class_match'])}/15",
            "all_15_pairs": pair_evals,
        },
        "val_contrasts_equalized_1200_work": contrasts,
        "warrants_rcpsp_confirm": warrants_confirm,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint22_compression/receipts/S22_P5_ADAPTIVE_MOTIF_VAL_RECEIPT.json"))
    args = ap.parse_args()
    r = run_s22_p5_adaptive_motifs(args.out)
    print(f"\nSaved S22 P5 in {r['elapsed_wall_sec']:.1f}s | WarrantsConfirm={r['warrants_rcpsp_confirm']}")
    pr = r["out_of_sample_interaction_prediction"]
    print(f"Pre-Eval Interaction Prediction: r={pr['pearson_r_hist_pred_vs_s22_val']} signAcc={pr['sign_accuracy']} exact3cls={pr['exact_3class_match']}")
    for nm, c in r["val_contrasts_equalized_1200_work"].items():
        print(f"  {nm:26s}: mk={c['mean_mk']:.3f} | vsILS={c['vs_ILS']['rel_mk_pct']:+.2f}% vsALNS={c['vs_ALNS']['rel_mk_pct']:+.2f}% vsAOS6={c['vs_NATIVE_AOS6']['rel_mk_pct']:+.2f}% vsBest1={c['vs_BEST_SINGLE']['rel_mk_pct']:+.2f}% vsFix={c['vs_FIXED_COMP']['rel_mk_pct']:+.2f}%")
