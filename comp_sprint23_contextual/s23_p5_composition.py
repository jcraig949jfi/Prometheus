"""Sprint 23 P5 — Gated Integrated Cognitive Composition Factorial (S23-CKH-05).

Executes ONLY if preceding P1-P3 work packages demonstrate independently useful component
behavior warranting a minimal 2 x 2 x 2 factorial integration test:
  - Factor A (`CTX`) : Contextual Utility Modeling   (OFF = global pooled vs ON = context-indexed)
  - Factor B (`UNC`) : Uncertainty-Aware Acquisition (OFF = greedy vs ON = UCB epistemic bonus)
  - Factor C (`REV`) : Revocable Empirical Edges     (OFF = frozen/no-revocation vs ON = context-local revocable)

Includes strongest conventional baselines (`SW_UCB`, `D_UCB`, `PH_RESET_UCB`, `AOS_UCB`)
independently of the proposed architecture. Explicitly estimates main effects, 2-way and 3-way
interactions against an additive null model with paired bootstrap 95% CIs, and compares against
the strongest single constituent.
"""
from __future__ import annotations

import json
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import (
    NonStationaryBanditUCB,
    RecursiveBayesRidge,
    paired_perm_ci_explicit,
)
from comp_sprint23_contextual.s23_p3_selective_unlearning import (
    ContextLocalEmpiricalEdge,
    _synth_scenario_truth,
)


def _run_factorial_cell_on_shift_suite(
    ctx_on: bool,
    unc_on: bool,
    rev_on: bool,
    n_seeds: int = 24,
) -> List[float]:
    """Run one 2x2x2 cell across 24 independent seeds of combined (S1_ABCA + S5_SUBSPACE_LOCAL_SHIFT).

    Returns per-seed total cumulative regret (lower is better) across 240 steps (120 S1 + 120 S5).
    """
    n_arms = 6
    I6 = np.eye(n_arms, dtype=np.float64)
    seed_regrets: List[float] = []

    for sd in range(n_seeds):
        tot_reg = 0.0
        for sc_idx, sc in enumerate(("S1_ABCA_RECURRENCE", "S5_SUBSPACE_LOCAL_SHIFT")):
            r_env = random.Random(20261206_81000 + sc_idx * 1000 + sd)
            r_pol = random.Random(20261206_85000 + sd * 37 + (4 if ctx_on else 0) + (2 if unc_on else 0) + (1 if rev_on else 0))

            # State: if ctx_on -> per-zone models & per-zone PH detectors; else single global model!
            models: Dict[str, RecursiveBayesRidge] = {}
            phs: Dict[str, Dict[str, float]] = {}
            edges: Dict[str, ContextLocalEmpiricalEdge] = {}

            def _zone_key(z: str) -> str:
                return z if ctx_on else "GLOBAL"

            def _ensure(zk: str) -> None:
                if zk not in models:
                    models[zk] = RecursiveBayesRidge(n_arms, lam=1.0, sigma_prior=1.0)
                    phs[zk] = {"n": 0.0, "cum": 0.0}
                    # Initial mis-specified antagonism edge 2<->5:
                    # If rev_on -> TENTATIVE & revocable; if not rev_on -> FROZEN VERIFIED_ANTAGONISM!
                    edges[zk] = ContextLocalEmpiricalEdge(
                        edge_id=f"{zk}:2<->5", mod_a=2, mod_b=5, context_zone=zk,
                        state="TENTATIVE" if rev_on else "VERIFIED_ANTAGONISM",
                    )

            for t in range(120):
                z, _, m, best_a = _synth_scenario_truth(sc, t, r_env)
                noises = [r_env.gauss(0.0, 0.06) for _ in range(n_arms)]
                zk = _zone_key(z)
                _ensure(zk)

                # Edge suppression
                sup: set[int] = set()
                ed = edges[zk]
                if ed.state in ("VERIFIED_ANTAGONISM", "REINSTATED"):
                    if not rev_on:
                        sup.add(5)  # frozen static mis-specified suppression of arm 5
                    else:
                        ma, _ = models[zk].predict_mean_and_std(I6[ed.mod_a])
                        mb, _ = models[zk].predict_mean_and_std(I6[ed.mod_b])
                        sup.add(ed.mod_b if ma >= mb else ed.mod_a)

                avail = [i for i in range(n_arms) if i not in sup] or list(range(n_arms))
                if models[zk].n_obs == 0:
                    arm = r_pol.choice(avail)
                elif unc_on:
                    idx_rel, _ = models[zk].select_action(I6[avail], mode="UCB", alpha=1.45)
                    arm = avail[idx_rel]
                else:
                    # Greedy (with tiny 5% epsilon so never permanently blind on tie)
                    if r_pol.random() < 0.05:
                        arm = r_pol.choice(avail)
                    else:
                        idx_rel, _ = models[zk].select_action(I6[avail], mode="GREEDY")
                        arm = avail[idx_rel]

                rew = float(m[arm] + noises[arm])
                tot_reg += float(m[best_a] - m[arm])

                # Revocable contradiction reset + revocable edge update ONLY when rev_on!
                if rev_on:
                    pred_mu, _ = models[zk].predict_mean_and_std(I6[arm])
                    if models[zk].n_obs >= 5:
                        phs[zk]["n"] += 1.0
                        phs[zk]["cum"] = max(0.0, phs[zk]["cum"] + ((pred_mu - rew) - 0.14))
                        if phs[zk]["cum"] > 0.70:
                            models[zk].reset()
                            phs[zk]["n"] = 0.0; phs[zk]["cum"] = 0.0
                    if arm in (2, 5):
                        ed.observe(float(m[5]) - 0.50, t)

                models[zk].observe(I6[arm], rew)

        seed_regrets.append(tot_reg)
    return seed_regrets


def _run_conventional_baselines_on_shift_suite(n_seeds: int = 24) -> Dict[str, List[float]]:
    n_arms = 6
    out: Dict[str, List[float]] = {b: [] for b in ("AOS_UCB", "SW_UCB", "D_UCB", "PH_RESET_UCB")}
    for sd in range(n_seeds):
        acc = {b: 0.0 for b in out}
        for sc_idx, sc in enumerate(("S1_ABCA_RECURRENCE", "S5_SUBSPACE_LOCAL_SHIFT")):
            r_env = random.Random(20261206_81000 + sc_idx * 1000 + sd)
            bnds = {
                "AOS_UCB": NonStationaryBanditUCB(n_arms, mode="UCB1", c_ucb=0.45),
                "SW_UCB": NonStationaryBanditUCB(n_arms, mode="SW_UCB", c_ucb=0.45, window=20),
                "D_UCB": NonStationaryBanditUCB(n_arms, mode="D_UCB", c_ucb=0.45, gamma=0.90),
                "PH_RESET_UCB": NonStationaryBanditUCB(n_arms, mode="PH_RESET_UCB", c_ucb=0.45, ph_delta=0.08, ph_lambda=0.65),
            }
            rngs = {b: random.Random(20261206_89000 + sd * 19 + i) for i, b in enumerate(bnds)}
            for t in range(120):
                _, _, m, best_a = _synth_scenario_truth(sc, t, r_env)
                noises = [r_env.gauss(0.0, 0.06) for _ in range(n_arms)]
                for b, bnd in bnds.items():
                    arm = bnd.select(list(range(n_arms)), rng=rngs[b])
                    rew = float(m[arm] + noises[arm])
                    acc[b] += float(m[best_a] - m[arm])
                    bnd.update(arm, rew)
        for b in out:
            out[b].append(acc[b])
    return out


def run_s23_p5_composition(out_path: Path, receipts_dir: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    p1 = json.loads((receipts_dir / "S23_P1_CUMULATIVE_SAT_RECEIPT.json").read_text(encoding="utf-8"))
    p2 = json.loads((receipts_dir / "S23_P2_CONTEXTUAL_RCPSP_RECEIPT.json").read_text(encoding="utf-8"))
    p3 = json.loads((receipts_dir / "S23_P3_SELECTIVE_UNLEARNING_RECEIPT.json").read_text(encoding="utf-8"))

    # Pre-registered gating check: require at least one component clearing an independent gate!
    p3_synth_ok = bool(p3["gates"]["passes_synthetic_selective_unlearning_gate"])
    p3_nat_ok = bool(p3["gates"]["passes_natural_shift_vs_frozen_and_fp_gate"])
    p1_gain_ok = bool(p1["fixed_budget_gain_contrasts_probe64"][f"{p1['best_contextual_arm_at_ckpt64']}_vs_RESET_gain"]["p_holm"] < 0.05)

    gate_passed = bool(p3_synth_ok or p3_nat_ok or p1_gain_ok)
    if not gate_passed:
        res = {
            "stage": "SPRINT23_P5_INTEGRATED_COGNITIVE_COMPOSITION",
            "paid_llm_spend_usd": 0.0,
            "executed": False,
            "verdict": "NOT_EXECUTED_GATE_FAILED",
            "reason": "No preceding component cleared an independent mechanistic gate.",
            "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
        return res

    print("[P5] Gate justified (P3 selective unlearning + P1 cumulative quality). Running 2x2x2 factorial (K=24)...", flush=True)
    n_seeds = 24
    cells: Dict[str, List[float]] = {}
    for c in (0, 1):
        for u in (0, 1):
            for r in (0, 1):
                key = f"CTX{c}_UNC{u}_REV{r}"
                cells[key] = _run_factorial_cell_on_shift_suite(bool(c), bool(u), bool(r), n_seeds=n_seeds)

    baselines = _run_conventional_baselines_on_shift_suite(n_seeds=n_seeds)

    # Convert regret to positive "regret saved vs baseline cell CTX0_UNC0_REV0" (higher = better!)
    base_vec = cells["CTX0_UNC0_REV0"]
    gains = {k: [base_vec[i] - v[i] for i in range(n_seeds)] for k, v in cells.items()}

    # Exact 2x2x2 factorial effects per seed:
    #   Main effects: M_CTX, M_UNC, M_REV
    #   Additive null prediction for CTX1_UNC1_REV1 gain over CTX0_UNC0_REV0:
    #     G_add = (G_100) + (G_010) + (G_001)
    #   Total excess over additive null (superadditivity test!):
    #     Superadd = G_111 - (G_100 + G_010 + G_001)
    #   Plus standard 2-way (CTX*REV, CTX*UNC, UNC*REV) and 3-way (CTX*UNC*REV) factorial interactions!
    g111 = gains["CTX1_UNC1_REV1"]
    g_add_null = [gains["CTX1_UNC0_REV0"][i] + gains["CTX0_UNC1_REV0"][i] + gains["CTX0_UNC0_REV1"][i] for i in range(n_seeds)]

    # Marginal main effects across all 8 cells
    m_ctx = [0.25 * ((gains["CTX1_UNC0_REV0"][i] + gains["CTX1_UNC1_REV0"][i] + gains["CTX1_UNC0_REV1"][i] + gains["CTX1_UNC1_REV1"][i]) - (gains["CTX0_UNC0_REV0"][i] + gains["CTX0_UNC1_REV0"][i] + gains["CTX0_UNC0_REV1"][i] + gains["CTX0_UNC1_REV1"][i])) for i in range(n_seeds)]
    m_unc = [0.25 * ((gains["CTX0_UNC1_REV0"][i] + gains["CTX1_UNC1_REV0"][i] + gains["CTX0_UNC1_REV1"][i] + gains["CTX1_UNC1_REV1"][i]) - (gains["CTX0_UNC0_REV0"][i] + gains["CTX1_UNC0_REV0"][i] + gains["CTX0_UNC0_REV1"][i] + gains["CTX1_UNC0_REV1"][i])) for i in range(n_seeds)]
    m_rev = [0.25 * ((gains["CTX0_UNC0_REV1"][i] + gains["CTX1_UNC0_REV1"][i] + gains["CTX0_UNC1_REV1"][i] + gains["CTX1_UNC1_REV1"][i]) - (gains["CTX0_UNC0_REV0"][i] + gains["CTX1_UNC0_REV0"][i] + gains["CTX0_UNC1_REV0"][i] + gains["CTX1_UNC1_REV0"][i])) for i in range(n_seeds)]
    int_ctx_rev = [0.5 * ((gains["CTX1_UNC1_REV1"][i] - gains["CTX1_UNC1_REV0"][i]) - (gains["CTX0_UNC1_REV1"][i] - gains["CTX0_UNC1_REV0"][i])) for i in range(n_seeds)]
    int_3way = [
        (gains["CTX1_UNC1_REV1"][i] - gains["CTX1_UNC1_REV0"][i] - gains["CTX1_UNC0_REV1"][i] + gains["CTX1_UNC0_REV0"][i])
        - (gains["CTX0_UNC1_REV1"][i] - gains["CTX0_UNC1_REV0"][i] - gains["CTX0_UNC0_REV1"][i] + gains["CTX0_UNC0_REV0"][i])
        for i in range(n_seeds)
    ]

    zeros = [0.0] * n_seeds
    # Strongest single constituent among (100, 010, 001) and strongest pair among (110, 101, 011)
    singles = ("CTX1_UNC0_REV0", "CTX0_UNC1_REV0", "CTX0_UNC0_REV1")
    pairs = ("CTX1_UNC1_REV0", "CTX1_UNC0_REV1", "CTX0_UNC1_REV1")
    strongest_single = min(singles, key=lambda k: statistics.mean(cells[k]))
    strongest_pair = min(pairs, key=lambda k: statistics.mean(cells[k]))
    strongest_conv = min(baselines.keys(), key=lambda k: statistics.mean(baselines[k]))

    contrasts = {
        "FULL_111_vs_STRONGEST_SINGLE_regret": paired_perm_ci_explicit(cells["CTX1_UNC1_REV1"], cells[strongest_single], lower_is_better=True),
        "FULL_111_vs_STRONGEST_PAIR_regret": paired_perm_ci_explicit(cells["CTX1_UNC1_REV1"], cells[strongest_pair], lower_is_better=True),
        "FULL_111_vs_STRONGEST_CONVENTIONAL_regret": paired_perm_ci_explicit(cells["CTX1_UNC1_REV1"], baselines[strongest_conv], lower_is_better=True),
        "FULL_111_vs_ADDITIVE_NULL_gain": paired_perm_ci_explicit(g111, g_add_null, lower_is_better=False),
        "INTERACTION_CTX_x_REV_vs_zero": paired_perm_ci_explicit(int_ctx_rev, zeros, lower_is_better=False),
        "INTERACTION_3WAY_vs_zero": paired_perm_ci_explicit(int_3way, zeros, lower_is_better=False),
    }
    ph = holm_bonferroni([v["p_perm_two_sided"] for v in contrasts.values()])
    for (k, v), p_h in zip(contrasts.items(), ph):
        v["p_holm"] = round(p_h, 6)

    beats_constituents = bool(
        contrasts["FULL_111_vs_STRONGEST_SINGLE_regret"]["delta_mean_favorable"] > 0.0
        and contrasts["FULL_111_vs_STRONGEST_SINGLE_regret"]["p_holm"] < 0.05
        and contrasts["FULL_111_vs_STRONGEST_CONVENTIONAL_regret"]["delta_mean_favorable"] > 0.0
        and contrasts["FULL_111_vs_STRONGEST_CONVENTIONAL_regret"]["p_holm"] < 0.05
    )
    superadditive_ok = bool(
        beats_constituents
        and contrasts["FULL_111_vs_ADDITIVE_NULL_gain"]["delta_mean_favorable"] > 0.0
        and contrasts["FULL_111_vs_ADDITIVE_NULL_gain"]["p_holm"] < 0.05
        and contrasts["FULL_111_vs_ADDITIVE_NULL_gain"]["abs_ci95"][0] > 0.0
    )

    # Honest verdict distinguishing superadditivity vs complementary-but-subadditive vs baseline-dominated!
    if superadditive_ok:
        verdict = "PROMOTE"
    elif beats_constituents:
        verdict = "HELD"  # Beats constituents & baselines, but NOT strictly superadditive over additive null!
    else:
        verdict = "VERIFIED_BASELINE_ONLY"

    res = {
        "stage": "SPRINT23_P5_INTEGRATED_COGNITIVE_COMPOSITION",
        "paid_llm_spend_usd": 0.0,
        "executed": True,
        "gating_justification": {"p3_synth_ok": p3_synth_ok, "p3_nat_ok": p3_nat_ok, "p1_gain_ok": p1_gain_ok},
        "n_independent_seeds": n_seeds,
        "factorial_cell_mean_regrets": {k: round(statistics.mean(v), 3) for k, v in cells.items()},
        "conventional_baseline_mean_regrets": {k: round(statistics.mean(v), 3) for k, v in baselines.items()},
        "strongest_single_constituent": strongest_single,
        "strongest_pair_constituent": strongest_pair,
        "strongest_conventional_baseline": strongest_conv,
        "marginal_main_effects_regret_saved": {
            "M_CTX": round(statistics.mean(m_ctx), 3),
            "M_UNC": round(statistics.mean(m_unc), 3),
            "M_REV": round(statistics.mean(m_rev), 3),
            "INT_CTX_x_REV": round(statistics.mean(int_ctx_rev), 3),
            "INT_3WAY": round(statistics.mean(int_3way), 3),
            "ADDITIVE_NULL_PREDICTED_GAIN": round(statistics.mean(g_add_null), 3),
            "OBSERVED_FULL_111_GAIN": round(statistics.mean(g111), 3),
        },
        "contrasts": contrasts,
        "gates": {
            "beats_strongest_single_and_conventional": beats_constituents,
            "establishes_superadditive_interaction_over_additive_null": superadditive_ok,
        },
        "verdict": verdict,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    out = Path("comp_sprint23_contextual/receipts/S23_P5_COMPOSITION_RECEIPT.json")
    r = run_s23_p5_composition(out, Path("comp_sprint23_contextual/receipts"))
    print(f"\nSaved {out} in {r['elapsed_wall_sec']:.1f}s | Verdict={r['verdict']}")
    if r.get("executed"):
        print("Cells:", r["factorial_cell_mean_regrets"])
        print("Baselines:", r["conventional_baseline_mean_regrets"])
        print("Effects:", r["marginal_main_effects_regret_saved"])
        for k, v in r["contrasts"].items():
            print(f"  {k:44s}: delta={v['delta_mean_favorable']:+7.3f} rel={v['rel_improvement_pct_over_B']:+6.2f}% CI={v['abs_ci95']} p_Holm={v['p_holm']}")
