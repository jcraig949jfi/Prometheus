"""Sprint 17 P0 — Integrity & Attribution Closure + Modular Hook Overhead Audit ($0.00 Spend).

Executes:
  1. P0.1 Matched-Noise A/B Factorial Ablation on BOTH historical `S16_VAL` and fresh `S17_VAL`
     at matched exploration noise `p in (0.25, 0.30, 0.35)` (closes Sprint 16 P0 Finding #3).
  2. P0.2 Complete Sprint 16 Methodological Corrections Ledger (Findings #1, #2, #5, #6 —
     preserving `SPRINT16_RESULTS_AND_EXTERNAL_REVIEW_REPORT.md` untouched).
  3. P0.3 Fresh `S17_DEV` & `S17_VAL` Baseline Saturation + Exact Modular Architecture Overhead
     (`FROZEN_AB` vs. `AB_NOOP_HOOK` across `0.03s`, `0.06s`, `0.12s` and fixed `20,000` flips).
     `S17_CONFIRM_ID` and `S17_CONFIRM_OOD` remain 100% UNTOUCHED.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence

from comp_sprint16_transitions.s16_sat_observatory import build_s16_sat_suites
from comp_sprint17_composition.s17_benchmarks import (
    build_s17_sat_suites,
    verify_disjoint_from_s16,
)
from comp_sprint17_composition.s17_modular_solver import (
    S17_HARNESS_SEAL_SHA256,
    ResidualHookBundle,
    evaluate_solver_suite,
    paired_task_comparison,
    run_matched_baseline_solver,
    run_modular_sat_solver,
)


def _fisher_exact_one_sided_2x2(a: int, b: int, c: int, d: int) -> float:
    """Exact Fisher right-tail p-value for 2x2 table [[a, b], [c, d]]."""
    r1, r2 = a + b, c + d
    c1, n = a + c, a + b + c + d
    denom = math.comb(n, c1)
    p = 0.0
    for x in range(a, min(r1, c1) + 1):
        y = c1 - x
        if 0 <= y <= r2:
            p += (math.comb(r1, x) * math.comb(r2, y)) / denom
    return p


def build_s16_corrections_ledger() -> Dict[str, Any]:
    """Formal P0 attribution corrections for Sprint 16 (without altering prior Sprint 16 reports)."""
    # Gate 1B (offset-blinded ONLY, excluding Gate 1 signedness-confounded run):
    # REAL: 4/4 passed counterfactual gate; SHUFFLED: 0/4; NONE: 0/4
    p_real_vs_shuf_g1b = _fisher_exact_one_sided_2x2(4, 0, 0, 4)
    return {
        "finding_1_confound_separation": {
            "defect": "Sprint 16 P4 CUMULATIVE received both prior knowledge text AND residual A+B traces, while MEMORYLESS received naive traces and no prior knowledge.",
            "correction": "Sprint 17 P5 implements a strict 2x2 factorial design (Prior Knowledge {No, Yes} x Residual Observations {No, Yes}) starting from the identical immutable executable A+B baseline.",
        },
        "finding_2_full_lineage_distributions": {
            "defect": "Sprint 16 headline highlighted best CUMULATIVE episode (EP03: 31.5% ID / 37.5% OOD) against MEMORYLESS mean (9.9% ID / 10.0% OOD).",
            "full_s16_p4_accounting": {
                "CUMULATIVE_6_episodes": {
                    "compiled_working": 1,
                    "compiled_buggy": 1,
                    "abstained_at_predict": 4,
                    "sealed_id_compiled_only": [0.028, 0.315],
                    "sealed_id_all_6_penalized_at_off_0028": [0.028, 0.028, 0.028, 0.028, 0.028, 0.315],
                    "mean_all_6_penalized_id": round((5 * 0.028 + 0.315) / 6.0, 4),
                    "total_lineage_spend_usd_approx": 1.97,
                    "note": "Only 1/6 episodes produced a working plugin; full lineage mean (penalizing abstentions at OFF=2.8%) is 7.6% ID vs MEMORYLESS 9.9% ID — demonstrating why cumulative advantage was NOT established in Sprint 16!",
                },
                "MEMORYLESS_6_episodes": {
                    "compiled_working": 6,
                    "abstained": 0,
                    "sealed_id_range": [0.046, 0.157],
                    "sealed_id_mean": 0.099,
                    "sealed_ood_range": [0.028, 0.222],
                    "sealed_ood_mean": 0.100,
                    "total_lineage_spend_usd_approx": 1.02,
                },
            },
            "correction": "Sprint 17 compares complete lineage distributions (all episodes including abstentions, failures, and total CPU/dollar costs).",
        },
        "finding_5_no_contaminated_pooling": {
            "defect": "Sprint 16 report cited pooled Gate 1 + Gate 1B Fisher exact p = 0.0014 even though Gate 1 contained a signedness clue.",
            "correction": "Gate 1 (S16_P3A_BLINDED_SAT) is strictly quarantined as diagnostic only. Primary confirmatory Gate 1B (S16_P3A_OFFSET_BLINDED, N=4/arm) yields REAL 4/4 vs SHUFFLED 0/4: exact one-sided Fisher p = "
            + f"{p_real_vs_shuf_g1b:.5f} (two-sided p = {2 * p_real_vs_shuf_g1b:.5f}).",
            "gate1b_only_fisher_one_sided_p": round(p_real_vs_shuf_g1b, 6),
        },
        "finding_6_predictive_gate_separation": {
            "defect": "In Sprint 16 P3A, NONE synthesized plugins directly without undergoing the same predictive gate as REAL and SHUFFLED.",
            "correction": "Future evidence-contribution tests enforce identical predictive gates on all trace arms and isolate direct unguided synthesis as a separate benchmark arm.",
        },
    }


def run_p0_closure(out_path: Path, *, seeds: Sequence[int] = (0, 1, 2, 3, 4)) -> Dict[str, Any]:
    t_start = time.perf_counter()
    c_start = time.process_time()

    s16_suites, s16_mans = build_s16_sat_suites()
    s17_suites, s17_mans = build_s17_sat_suites()
    ok_disj, overlap = verify_disjoint_from_s16()
    assert ok_disj and overlap == 0, f"S17 suites overlapped S16 by {overlap} instances!"

    # -----------------------------------------------------------------------
    # P0.1: Matched-Noise A/B Factorial Ablation (`p in {0.25, 0.30, 0.35}`)
    # -----------------------------------------------------------------------
    factorial_ab: Dict[str, Any] = {}
    for suite_name, insts, wlim, s_seeds in (
        ("S16_VAL_HISTORICAL", s16_suites["SAT_VAL"], 0.05, (0, 1, 2)),
        ("S17_VAL_FRESH", s17_suites["S17_VAL"], 0.06, seeds),
    ):
        factorial_ab[suite_name] = {"wall_limit_sec": wlim, "seeds": list(s_seeds), "by_noise": {}}
        ev_off = evaluate_solver_suite(
            insts,
            lambda inst, sd, _w=wlim: run_matched_baseline_solver(inst, "OFF_NAIVE", wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wlim,
            seeds=s_seeds,
        )
        factorial_ab[suite_name]["OFF_NAIVE"] = ev_off

        for p_noise in (0.25, 0.30, 0.35):
            pkey = f"p={p_noise:.2f}"
            ev_a = evaluate_solver_suite(
                insts,
                lambda inst, sd, _p=p_noise, _w=wlim: run_matched_baseline_solver(
                    inst, "WALKSAT_SKC", noise=_p, wall_limit_sec=_w, seed=sd
                ),
                wall_limit_sec=wlim,
                seeds=s_seeds,
            )
            ev_b = evaluate_solver_suite(
                insts,
                lambda inst, sd, _p=p_noise, _w=wlim: run_matched_baseline_solver(
                    inst, "AGE_ONLY_B", noise=_p, wall_limit_sec=_w, seed=sd
                ),
                wall_limit_sec=wlim,
                seeds=s_seeds,
            )
            ev_ab = evaluate_solver_suite(
                insts,
                lambda inst, sd, _p=p_noise, _w=wlim: run_matched_baseline_solver(
                    inst, "SCORE_AND_AGE_AB", noise=_p, wall_limit_sec=_w, seed=sd
                ),
                wall_limit_sec=wlim,
                seeds=s_seeds,
            )
            paired_ab_vs_a = paired_task_comparison(ev_ab, ev_a)
            factorial_ab[suite_name]["by_noise"][pkey] = {
                "A_WALKSAT_SKC": ev_a,
                "B_AGE_ONLY": ev_b,
                "AB_SCORE_AND_AGE": ev_ab,
                "paired_AB_vs_A": paired_ab_vs_a,
            }

    # -----------------------------------------------------------------------
    # P0.3: Fresh S17_VAL Multi-Budget Baseline Saturation & Modular Overhead
    # -----------------------------------------------------------------------
    val_insts = s17_suites["S17_VAL"]
    noop_bundle = ResidualHookBundle.noop_bundle(base_noise=0.30)
    multi_budget_baselines: Dict[str, Any] = {}

    for wb in (0.03, 0.06, 0.12):
        bkey = f"{wb:.2f}s"
        multi_budget_baselines[bkey] = {}
        for bname in ("OFF_NAIVE", "WALKSAT_SKC", "SCORE_AND_AGE_AB", "PROBSAT_CB23", "PAWS_WEIGHTED_AB"):
            multi_budget_baselines[bkey][bname] = evaluate_solver_suite(
                val_insts,
                lambda inst, sd, _bn=bname, _w=wb: run_matched_baseline_solver(
                    inst, _bn, noise=0.30, wall_limit_sec=_w, seed=sd
                ),
                wall_limit_sec=wb,
                seeds=seeds,
            )
        ev_noop = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_modular_sat_solver(
                inst, hooks=noop_bundle, wall_limit_sec=_w, seed=sd
            ),
            wall_limit_sec=wb,
            seeds=seeds,
        )
        multi_budget_baselines[bkey]["AB_NOOP_HOOK"] = ev_noop
        multi_budget_baselines[bkey]["overhead_NOOP_vs_FROZEN_AB"] = paired_task_comparison(
            ev_noop, multi_budget_baselines[bkey]["SCORE_AND_AGE_AB"]
        )
        multi_budget_baselines[bkey]["throughput_ratio_NOOP_over_AB"] = round(
            ev_noop["flips_per_cpu_sec"] / max(1e-6, multi_budget_baselines[bkey]["SCORE_AND_AGE_AB"]["flips_per_cpu_sec"]),
            4,
        )

    # Also measure fixed flip budget (20,000 flips) to separate algorithmic quality from Python dispatch speed
    fixed_flip_20k: Dict[str, Any] = {}
    for bname in ("WALKSAT_SKC", "SCORE_AND_AGE_AB", "PROBSAT_CB23", "PAWS_WEIGHTED_AB"):
        fixed_flip_20k[bname] = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _bn=bname: run_matched_baseline_solver(
                inst, _bn, noise=0.30, max_flips=20000, wall_limit_sec=None, seed=sd
            ),
            wall_limit_sec=0.10,  # nominal penalty scale for unsolved runs at 20k flips
            seeds=seeds,
        )
    fixed_flip_20k["AB_NOOP_HOOK"] = evaluate_solver_suite(
        val_insts,
        lambda inst, sd: run_modular_sat_solver(
            inst, hooks=noop_bundle, max_flips=20000, wall_limit_sec=None, seed=sd
        ),
        wall_limit_sec=0.10,
        seeds=seeds,
    )

    result = {
        "stage": "SPRINT17_P0_INTEGRITY_AND_ATTRIBUTION_CLOSURE",
        "paid_llm_spend_usd": 0.0,
        "harness_seal_sha256": S17_HARNESS_SEAL_SHA256,
        "s17_disjoint_from_s16": ok_disj,
        "s17_s16_overlap_count": overlap,
        "s16_manifests": s16_mans,
        "s17_manifests": s17_mans,
        "confirm_splits_untouched": ["S17_CONFIRM_ID", "S17_CONFIRM_OOD"],
        "s16_corrections_ledger": build_s16_corrections_ledger(),
        "p0_1_matched_noise_factorial_ab": factorial_ab,
        "p0_3_s17_val_multi_budget_baselines": multi_budget_baselines,
        "p0_3_s17_val_fixed_flips_20k": fixed_flip_20k,
        "elapsed_wall_sec": round(time.perf_counter() - t_start, 3),
        "elapsed_cpu_sec": round(time.process_time() - c_start, 3),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P0_CLOSURE_RECEIPT.json"))
    args = ap.parse_args()
    p = args.out
    res = run_p0_closure(p)
    print(f"Saved P0 closure receipt to {p} in {res['elapsed_wall_sec']:.1f}s wall / {res['elapsed_cpu_sec']:.1f}s CPU")
    for sname, blk in res["p0_1_matched_noise_factorial_ab"].items():
        print(f"\n=== P0.1 Matched-Noise Factorial A/B ({sname}, wall={blk['wall_limit_sec']}s) ===")
        for pk, d in blk["by_noise"].items():
            a, b, ab, cmp = d["A_WALKSAT_SKC"], d["B_AGE_ONLY"], d["AB_SCORE_AND_AGE"], d["paired_AB_vs_A"]
            print(
                f"  {pk}: A={a['solve_rate']*100:5.1f}% (PAR2 {a['par2_sec']:.4f}s) | "
                f"B={b['solve_rate']*100:4.1f}% | AB={ab['solve_rate']*100:5.1f}% (PAR2 {ab['par2_sec']:.4f}s) | "
                f"AB vs A: {cmp['rel_par2_improvement_pct']:+5.1f}% CI={cmp['rel_par2_improv_ci95_pct']} W/L/T={cmp['task_w_l_t']}"
            )
    print("\n=== P0.3 S17_VAL Multi-Budget Baselines & Modular Overhead ===")
    for bkey, d in res["p0_3_s17_val_multi_budget_baselines"].items():
        print(f"  Budget {bkey} (NOOP throughput ratio = {d['throughput_ratio_NOOP_over_AB']}x):")
        for nm in ("OFF_NAIVE", "WALKSAT_SKC", "SCORE_AND_AGE_AB", "AB_NOOP_HOOK", "PROBSAT_CB23", "PAWS_WEIGHTED_AB"):
            ev = d[nm]
            print(f"    {nm:18s}: sol={ev['solve_rate']*100:5.1f}% {ev['solve_rate_ci95']} | PAR2={ev['par2_sec']:.4f}s | flips/cpu={ev['flips_per_cpu_sec']:9.0f}")
